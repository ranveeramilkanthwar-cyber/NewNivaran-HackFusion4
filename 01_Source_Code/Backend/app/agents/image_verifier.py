"""Gemini Multimodal Image-to-Grievance Authenticity & Relevance Verifier.

Scans citizen-uploaded and geo-tagged camera images using the official `google-genai`
Interactions API (`gemini-3.5-flash-lite` primary, `gemini-3.1-flash-lite` fallback)
and compares visual evidence against the citizen's typed/spoken grievance.

Threshold rule:
  - match_score >= 70% -> VERIFIED (continue standard routing, SLA & priority workflow)
  - match_score <  70% -> REJECTED_FAKE_OR_UNRELATED (auto-resolve ticket & prompt
                          citizen to generate a new grievance with a correct image)
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.media_store import get_media_asset_bytes

logger = logging.getLogger(__name__)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_SCAN_IMAGES = 3
MAX_IMAGE_EDGE_PX = 1024


class GeminiImageCheckSchema(BaseModel):
    match_score: int = Field(
        ge=0,
        le=100,
        description=(
            "Integer 0 to 100 indicating how strongly the attached/geo-tagged image(s) "
            "genuinely show and match the civic grievance described by the citizen. "
            "Use 70-100 ONLY when the image clearly shows the described civic issue or closely related real-world scene; "
            "use 0-69 when the image is unrelated, fake, a selfie/portrait, blank/black, cartoon/meme/graphic, "
            "indoor random object, screenshot of unrelated content, or shows a completely different issue."
        ),
    )
    is_related: bool = Field(
        description="True only if the image genuinely matches the described civic grievance (>= 70% match)."
    )
    is_fake_or_unrelated: bool = Field(
        description="True if the image appears fake, fabricated, meme/cartoon/stock/selfie, or unrelated to the grievance."
    )
    detected_subject: str = Field(
        description="Short 3-10 word label of what the image actually depicts."
    )
    image_description: str = Field(
        description="One concise factual sentence describing what is visible in the image(s)."
    )
    comparison_reason: str = Field(
        description="One to two clear sentences comparing the image content against the citizen's grievance."
    )


def _is_image_key(key: str) -> bool:
    return Path(str(key or "")).suffix.lower() in IMAGE_EXTS


def _is_citizen_image_key(key: str) -> bool:
    clean = Path(str(key or "")).name
    if not clean or not _is_image_key(clean):
        return False
    low = clean.lower()
    if low.startswith("field_") or low.startswith("after_"):
        return False
    return True


def _prepare_jpeg_b64(raw_bytes: bytes, content_type: str) -> Tuple[str, str]:
    """Downscale large camera photos cleanly in memory so Gemini scans in ~1.5s."""
    try:
        from PIL import Image

        with Image.open(io.BytesIO(raw_bytes)) as img:
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            elif img.mode == "L":
                img = img.convert("RGB")
            w, h = img.size
            if max(w, h) > MAX_IMAGE_EDGE_PX or len(raw_bytes) > 450_000:
                img.thumbnail((MAX_IMAGE_EDGE_PX, MAX_IMAGE_EDGE_PX))
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=82, optimize=True)
            return base64.b64encode(out.getvalue()).decode("ascii"), "image/jpeg"
    except Exception:
        mime = content_type if content_type in ("image/jpeg", "image/png", "image/webp") else "image/jpeg"
        return base64.b64encode(raw_bytes).decode("ascii"), mime


def format_fake_image_resolution_copy(
    lang: str,
    *,
    match_score: int,
    threshold: int,
    image_description: str,
    comparison_reason: str,
    geo_tagged: bool = False,
) -> Tuple[str, str]:
    """Return (notification_subject, resolution_message) in the citizen's language."""
    norm = (lang or "en").strip().lower()
    if norm in ("hinglish", "hg", "hl"):
        norm = "hg"
    elif norm in ("minglish", "mg", "ml"):
        norm = "mg"
    elif norm[:2] in ("mr", "hi", "en"):
        norm = norm[:2]
    else:
        norm = "en"

    src_tag = "geo-tagged photo" if geo_tagged else "attached photo"
    detail = f"{comparison_reason or image_description}".strip()
    if detail and not detail.endswith("."):
        detail += "."

    if norm == "mr":
        subj = f"तक्रार आपोआप बंद (चुकीचा/असंबंधित फोटो • {match_score}% जुळणी)"
        msg = (
            f"तुम्ही जोडलेला फोटो तुमच्या तक्रारीशी जुळत नाही किंवा बनावट/असंबंधित आहे "
            f"(तपासणी जुळणी: {match_score}%, किमान आवश्यकता {threshold}%). "
            f"तपासणी निष्कर्ष: {detail} "
            f"ही तक्रार आपोआप सोडवलेली (Resolved) म्हणून बंद करण्यात आली आहे. "
            f"कृपया समस्येचा खरा व योग्य फोटो जोडून नवीन तक्रार नोंदवा."
        )
        return subj, msg

    if norm == "hi":
        subj = f"शिकायत स्वतः बंद (फर्जी/असंबंधित फोटो • {match_score}% मिलान)"
        msg = (
            f"आपके द्वारा संलग्न फोटो आपकी शिकायत से मेल नहीं खाता या फर्जी/असंबंधित है "
            f"(मिलान स्कोर: {match_score}%, न्यूनतम आवश्यक {threshold}%). "
            f"जाँच विवरण: {detail} "
            f"यह शिकायत स्वतः निस्तारित (Resolved) कर दी गई है। "
            f"कृपया समस्या की सही और वास्तविक तस्वीर के साथ नई शिकायत दर्ज करें।"
        )
        return subj, msg

    if norm == "hg":
        subj = f"Complaint Auto-Resolved (Fake / Unrelated Photo • {match_score}% Match)"
        msg = (
            f"Aapka {src_tag} aapki shikayat se match nahi karta ya fake/unrelated hai "
            f"(Match score: {match_score}% < {threshold}%). "
            f"Scan result: {detail} "
            f"Yeh complaint automatically Resolved mark kar di gayi hai. "
            f"Kripya sahi aur asli photo ke saath nayi grievance generate karein."
        )
        return subj, msg

    if norm == "mg":
        subj = f"Takrar Auto-Resolved (Fake / Asambandhit Photo • {match_score}% Match)"
        msg = (
            f"Tumcha {src_tag} tumchya takrarishi match hot nahi kinwa fake/unrelated aahe "
            f"(Match score: {match_score}% < {threshold}%). "
            f"Scan mahiti: {detail} "
            f"Hi takrar automatically Resolved keli aahe. "
            f"Krupaya kharya ani yogya photo sobat navin takrar generate kara."
        )
        return subj, msg

    subj = f"Auto-Resolved: Fake or Unrelated Image ({match_score}% Match)"
    msg = (
        f"Fake or unrelated image detected: your {src_tag} does not match the grievance you provided "
        f"(Match score: {match_score}% — below the {threshold}% verification threshold). "
        f"Gemini scan: {detail} "
        f"This grievance has been automatically resolved. Please generate a new grievance with a correct, genuine image of the issue."
    )
    return subj, msg


def _call_gemini_vision_sync(
    *,
    api_key: str,
    model_candidates: Sequence[str],
    prompt_text: str,
    prepared_images: Sequence[Tuple[str, str]],
) -> Tuple[Dict[str, Any], str]:
    """Call Gemini Interactions API (current google-genai SDK) with strict JSON schema."""
    from google import genai

    client = genai.Client(api_key=api_key, http_options={"timeout": 25_000})
    input_parts: List[Dict[str, Any]] = [{"type": "text", "text": prompt_text}]
    for b64_data, mime_type in prepared_images:
        input_parts.append(
            {
                "type": "image",
                "data": b64_data,
                "mime_type": mime_type,
            }
        )

    schema = GeminiImageCheckSchema.model_json_schema()
    last_exc: Optional[Exception] = None

    for model_name in model_candidates:
        if not model_name:
            continue
        try:
            interaction = client.interactions.create(
                model=model_name,
                input=input_parts,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema,
                },
                store=False,
            )
            raw_text = (interaction.output_text or "").strip()
            if not raw_text:
                raise ValueError("Empty response from Gemini Interactions API.")
            parsed = GeminiImageCheckSchema.model_validate_json(raw_text)
            return parsed.model_dump(), model_name
        except Exception as exc:
            last_exc = exc
            logger.warning("Gemini vision model '%s' failed: %s", model_name, exc)

    raise RuntimeError(f"All Gemini vision models failed: {last_exc}")


async def verify_grievance_images(
    session: AsyncSession,
    *,
    attachment_keys: Sequence[str],
    complaint_text: str,
    translated_english_text: str = "",
    summary: str = "",
    category: str = "",
    subcategory: str = "",
    department_name: str = "",
    taluka: str = "Nanded",
    locality: str = "",
    language: str = "en",
) -> Dict[str, Any]:
    """Scan all citizen-submitted images (regular & geo-tagged) against the grievance text.

    Returns a structured dictionary persisted inside `structured_draft_json["image_verification"]`.
    """
    threshold = int(getattr(settings, "GEMINI_IMAGE_MATCH_THRESHOLD", 70) or 70)
    citizen_keys = [
        Path(str(k)).name
        for k in (attachment_keys or [])
        if _is_citizen_image_key(str(k))
    ][:MAX_SCAN_IMAGES]

    if not citizen_keys:
        return {
            "checked": False,
            "status": "NO_CITIZEN_IMAGES",
            "passed": True,
            "auto_resolved_fake": False,
            "match_score": None,
            "threshold": threshold,
            "scanned_keys": [],
            "geo_tagged": False,
        }

    api_key = (settings.GEMINI_API_KEY or "").strip()
    if not api_key:
        return {
            "checked": False,
            "status": "GEMINI_KEY_UNCONFIGURED",
            "passed": True,
            "auto_resolved_fake": False,
            "match_score": None,
            "threshold": threshold,
            "scanned_keys": citizen_keys,
            "geo_tagged": False,
        }

    prepared_images: List[Tuple[str, str]] = []
    scanned_keys: List[str] = []
    geo_summaries: List[str] = []
    any_geo_tagged = False

    for key in citizen_keys:
        loaded = await get_media_asset_bytes(session, key)
        if loaded is None:
            continue
        raw_bytes, c_type, geo_tag, _linked = loaded
        if not raw_bytes:
            continue
        b64_img, norm_mime = _prepare_jpeg_b64(raw_bytes, c_type)
        prepared_images.append((b64_img, norm_mime))
        scanned_keys.append(key)
        if isinstance(geo_tag, dict):
            lat = geo_tag.get("latitude") if geo_tag.get("latitude") is not None else geo_tag.get("lat")
            lng = geo_tag.get("longitude") if geo_tag.get("longitude") is not None else geo_tag.get("lng")
            if (lat is not None and lng is not None) or geo_tag.get("geo_tagged") or geo_tag.get("source") == "geo_camera":
                any_geo_tagged = True
                loc_lbl = geo_tag.get("location_label") or ""
                cap_at = geo_tag.get("captured_at") or ""
                geo_summaries.append(
                    f"Image '{key}' was captured via Geo-Tagged Camera (lat={lat}, lng={lng}, label='{loc_lbl}', captured_at='{cap_at}')."
                )

    if not prepared_images:
        return {
            "checked": False,
            "status": "IMAGES_NOT_FOUND",
            "passed": True,
            "auto_resolved_fake": False,
            "match_score": None,
            "threshold": threshold,
            "scanned_keys": [],
            "geo_tagged": False,
        }

    grievance_block = "\n".join(
        line
        for line in [
            f"- Citizen Grievance Text (raw): {complaint_text.strip()[:1200]}",
            f"- English Translation: {translated_english_text.strip()[:800]}" if translated_english_text and translated_english_text.strip() != complaint_text.strip() else "",
            f"- Draft Summary: {summary.strip()[:400]}" if summary and summary.strip() else "",
            f"- Category / Subcategory: {category} / {subcategory}".strip(" /") if (category or subcategory) else "",
            f"- Department: {department_name}" if department_name else "",
            f"- Reported Location: {locality + ', ' if locality else ''}{taluka}, Nanded District",
            f"- Geo-Tag Metadata: {' '.join(geo_summaries)}" if geo_summaries else "- Geo-Tag Metadata: Standard attached image (no camera GPS stamp).",
        ]
        if line
    )

    prompt_text = (
        "You are NewNivaran's Civic Evidence Verification Auditor.\n"
        "Carefully inspect the attached citizen image(s) (including any visible GPS/date watermark if geo-tagged) "
        "and compare them strictly against the citizen's typed/spoken civic grievance below.\n\n"
        f"{grievance_block}\n\n"
        "Scoring rules (0 to 100):\n"
        "- 85 to 100: Clear, genuine real-world photo directly depicting the exact civic issue described (e.g., actual pothole/damaged road for a road complaint, leaking pipe/waterlogging for water, garbage pile for sanitation, broken wire/pole for electricity, hospital/school/document issue matching the text).\n"
        "- 70 to 84: Real-world scene plausibly related to the described civic issue (even if slightly blurry, dim, or angled, or showing the affected area/facility).\n"
        "- 30 to 69: Weakly related, ambiguous, wrong civic problem (e.g., road photo for an electricity bill complaint), heavily edited, or generic unrelated scene.\n"
        "- 0 to 29: Clearly FAKE or UNRELATED image — e.g., selfie/portrait, pet/animal, indoor desk/laptop/food, cartoon/meme/clipart, blank/solid-color image, random screenshot, or completely unrelated object.\n"
        "Note: Being geo-tagged proves camera capture metadata ONLY; a geo-tagged selfie, blank wall, laptop, or unrelated object MUST STILL receive a low score (< 70) if it does not show the reported civic grievance!\n"
        "Evaluate objectively and return ONLY the structured JSON matching the schema."
    )

    primary_model = (getattr(settings, "GEMINI_VISION_MODEL", "") or "gemini-3.5-flash-lite").strip()
    candidates = list(dict.fromkeys([primary_model, "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]))

    try:
        parsed, model_used = await asyncio.to_thread(
            _call_gemini_vision_sync,
            api_key=api_key,
            model_candidates=candidates,
            prompt_text=prompt_text,
            prepared_images=prepared_images,
        )
    except Exception as exc:
        logger.warning("Gemini image verification unavailable (failing open): %s", exc)
        return {
            "checked": False,
            "status": "SCAN_UNAVAILABLE",
            "passed": True,
            "auto_resolved_fake": False,
            "match_score": None,
            "threshold": threshold,
            "scanned_keys": scanned_keys,
            "geo_tagged": any_geo_tagged,
            "error": str(exc)[:200],
        }

    match_score = max(0, min(100, int(parsed.get("match_score") or 0)))
    passed = match_score >= threshold
    auto_resolved_fake = not passed
    detected_subject = str(parsed.get("detected_subject") or "").strip()
    image_desc = str(parsed.get("image_description") or "").strip()
    comparison_reason = str(parsed.get("comparison_reason") or "").strip()

    notif_subject = ""
    resolution_message = ""
    if auto_resolved_fake:
        notif_subject, resolution_message = format_fake_image_resolution_copy(
            language,
            match_score=match_score,
            threshold=threshold,
            image_description=image_desc,
            comparison_reason=comparison_reason,
            geo_tagged=any_geo_tagged,
        )

    return {
        "checked": True,
        "status": "VERIFIED" if passed else "REJECTED_FAKE_OR_UNRELATED",
        "passed": passed,
        "auto_resolved_fake": auto_resolved_fake,
        "match_score": match_score,
        "threshold": threshold,
        "is_related": bool(passed),
        "is_fake_or_unrelated": bool(auto_resolved_fake),
        "detected_subject": detected_subject,
        "image_description": image_desc,
        "comparison_reason": comparison_reason,
        "resolution_message": resolution_message,
        "notification_subject": notif_subject,
        "action_prompt": (
            "Please generate a new grievance with a correct image matching your civic issue."
            if auto_resolved_fake
            else "Image matches your grievance (>= 70% verified)."
        ),
        "scanned_keys": scanned_keys,
        "geo_tagged": any_geo_tagged,
        "model_used": model_used,
    }
