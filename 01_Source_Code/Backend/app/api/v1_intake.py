from __future__ import annotations

from datetime import timedelta
import inspect
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple
import uuid

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.agents.image_verifier import verify_grievance_images
from app.agents.intake_agent import build_conversational_draft, transcribe_audio
from app.api.common import (
    call_maybe_async,
    enforce_abac,
    extract_scrubbed_pii,
    safe_append_audit_log,
    serialize_grievance_public,
    strip_pii_keys,
)
from app.config import settings
from app.db.cache import invalidate_public_stats
from app.db.media_store import get_media_asset_bytes, get_media_asset_meta, link_media_assets_to_grievance, save_media_asset
from app.db.models import CitizenDraft, CitizenUser, Grievance, OfficerUser, PIIVault, WorkOrder, utcnow
from app.db.repository import (
    generate_next_grievance_id,
    get_category,
    get_department,
    get_grievance,
    list_categories,
)
import app.db.session as db_session
from app.db.session import get_session, sqlite_write_lock
from app.security.auth import (
    get_optional_citizen,
    get_optional_officer,
    require_abac_case_access,
)
from app.security.pii_vault import encrypt_pii, generate_reporter_token
from app.security.prompt_guard import inspect_and_sanitize
from app.workers.event_bus import event_bus
from app.workers.tasks import process_grievance_task

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Citizen Intake & Uploads"])

MAX_PHOTO_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_VIDEO_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_AUDIO_BYTES = 15 * 1024 * 1024  # 15 MB
ALLOWED_AUDIO_EXTS = {".webm", ".wav", ".mp3", ".m4a", ".ogg", ".opus", ".mp4"}
SAFE_FILENAME_RE = re.compile(r"^[a-zA-Z0-9._\-]+\.(jpg|jpeg|png|webp|webm|mp4|mov)$", re.IGNORECASE)


class IntakeDraftRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    text: str = Field(default="", max_length=5000)
    complaint_text: Optional[str] = Field(default=None, max_length=5000)
    language: str = Field(default="auto", max_length=16)
    taluka: str = Field(default="", max_length=80)
    broad_location_taluka: Optional[str] = Field(default=None, max_length=80)
    locality: str = Field(default="", max_length=120)
    broad_location_locality: Optional[str] = Field(default=None, max_length=120)
    department_id: Optional[str] = Field(default=None, max_length=16)
    history: List[Dict[str, Any]] = Field(default_factory=list)


class GrievanceCreateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    draft_id: Optional[str] = Field(default=None, max_length=32)
    complaint_text: str = Field(..., min_length=3, max_length=5000)
    summary: Optional[str] = Field(default=None, max_length=1000)
    language: Optional[str] = Field(default=None, max_length=16)
    detected_language: Optional[str] = Field(default=None, max_length=16)
    taluka: Optional[str] = Field(default=None, max_length=80)
    broad_location_taluka: Optional[str] = Field(default=None, max_length=80)
    locality: Optional[str] = Field(default=None, max_length=120)
    broad_location_locality: Optional[str] = Field(default=None, max_length=120)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    location_source: Optional[str] = Field(default=None, max_length=40)
    category_id: Optional[str] = Field(default=None, max_length=16)
    department_id: Optional[str] = Field(default=None, max_length=16)
    priority: Optional[str] = Field(default=None, max_length=16)
    structured_draft: Optional[Dict[str, Any]] = None
    attachment_keys: List[str] = Field(default_factory=list)
    before_image_hint: Optional[str] = Field(default=None, max_length=500)
    reporter_name: Optional[str] = Field(default=None, max_length=120)
    reporter_phone: Optional[str] = Field(default=None, max_length=40)
    reporter_email: Optional[str] = Field(default=None, max_length=120)
    confidential: bool = False
    identity_hiding: bool = False
    idempotency_key: Optional[str] = Field(default=None, max_length=96)
    field_answers: Optional[Dict[str, Any]] = None


def _run_prompt_guard(text: str) -> Tuple[str, bool, str, List[str]]:
    """Normalize prompt_guard.inspect_and_sanitize return shape."""
    res = inspect_and_sanitize(text)
    if isinstance(res, dict):
        sanitized = str(res.get("sanitized_text") or res.get("text") or text)
        flagged = not bool(res.get("safe", True)) or bool(res.get("flagged") or res.get("is_injection"))
        reason = str(res.get("blocked_reason") or res.get("reason") or "")
        flags = list(res.get("flags") or [])
        return sanitized, flagged, reason, flags
    if isinstance(res, tuple):
        sanitized = str(res[0]) if len(res) > 0 else text
        flagged = bool(res[1]) if len(res) > 1 else False
        reason = str(res[2]) if len(res) > 2 else ""
        return sanitized, flagged, reason, []
    return str(res or text), False, "", []


def _detect_image_ext(data: bytes) -> Optional[str]:
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def _detect_media_ext(data: bytes) -> Optional[Tuple[str, str, str]]:
    """Detect (extension, mime_type, media_type) using magic bytes for images and videos."""
    img_ext = _detect_image_ext(data)
    if img_ext == ".jpg":
        return (".jpg", "image/jpeg", "image")
    if img_ext == ".png":
        return (".png", "image/png", "image")
    if img_ext == ".webp":
        return (".webp", "image/webp", "image")
    # WebM / Matroska EBML header
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return (".webm", "video/webm", "video")
    # MP4 / MOV ISO BMFF ftyp box
    if len(data) >= 12 and data[4:8] == b"ftyp":
        return (".mp4", "video/mp4", "video")
    return None


def _mime_for_suffix(path: Path) -> Optional[str]:
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".webm": "video/webm",
        ".mp4": "video/mp4",
        ".mov": "video/mp4",
    }.get(path.suffix.lower())


@router.post("/api/v1/intake/transcribe")
async def transcribe_citizen_audio(
    audio: Optional[UploadFile] = File(default=None),
    file: Optional[UploadFile] = File(default=None),
    language: str = Form(default="auto"),
) -> Dict[str, Any]:
    """Transcribe Marathi, Hindi, or English voice audio via Groq Whisper or fallback."""
    upload = audio or file
    if upload is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please upload an audio file under field 'audio' or 'file'.",
        )

    filename = Path(upload.filename or "recording.webm").name
    ext = Path(filename).suffix.lower() or ".webm"
    if ext not in ALLOWED_AUDIO_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported audio format '{ext}'. Allowed: {sorted(ALLOWED_AUDIO_EXTS)}",
        )

    content = await upload.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded audio file is empty.")
    if len(content) > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Audio file exceeds 15 MB limit.",
        )

    result = await call_maybe_async(
        transcribe_audio,
        audio_bytes=content,
        filename=filename,
        language=language,
    )
    if isinstance(result, str):
        return {"text": result, "transcript": result, "language": language, "provider": "intake_agent"}
    return dict(result)


class IntakeVerifyImageRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    attachment_keys: List[str] = Field(default_factory=list, max_length=6)
    complaint_text: str = Field(default="", max_length=5000)
    summary: str = Field(default="", max_length=1000)
    category_id: Optional[str] = Field(default=None, max_length=16)
    department_id: Optional[str] = Field(default=None, max_length=16)
    taluka: str = Field(default="Nanded", max_length=64)
    locality: str = Field(default="", max_length=128)
    language: str = Field(default="en", max_length=16)


@router.post("/api/v1/intake/verify-image")
async def verify_intake_images_live(
    body: IntakeVerifyImageRequest,
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Scan uploaded/geo-tagged images with Gemini Vision against the citizen's grievance text (70% threshold)."""
    safe_keys = [
        Path(str(k)).name
        for k in (body.attachment_keys or [])
        if SAFE_FILENAME_RE.match(Path(str(k)).name)
    ]
    cat_name = ""
    subcat_name = ""
    dept_name = ""
    if body.category_id:
        cat_row = await call_maybe_async(get_category, session, body.category_id.strip())
        if cat_row is not None:
            cat_name = cat_row.category or ""
            subcat_name = cat_row.subcategory or ""
            if not body.department_id and cat_row.responsible_department_id:
                d_row = await call_maybe_async(get_department, session, cat_row.responsible_department_id)
                if d_row is not None:
                    dept_name = d_row.department_name or ""
    if body.department_id and not dept_name:
        d_row = await call_maybe_async(get_department, session, body.department_id.strip().upper())
        if d_row is not None:
            dept_name = d_row.department_name or ""

    return await verify_grievance_images(
        session,
        attachment_keys=safe_keys,
        complaint_text=(body.complaint_text or body.summary or "").strip(),
        summary=(body.summary or "").strip(),
        category=cat_name,
        subcategory=subcat_name,
        department_name=dept_name,
        taluka=(body.taluka or "Nanded").strip() or "Nanded",
        locality=(body.locality or "").strip(),
        language=(body.language or "en").strip() or "en",
    )


@router.post("/api/v1/intake/draft")
async def generate_intake_draft(
    body: IntakeDraftRequest,
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Convert messy multilingual voice/text into a structured confirmation draft."""
    raw_text = (body.text or body.complaint_text or "").strip()
    if not raw_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Complaint text cannot be empty.",
        )

    sanitized_text, flagged, guard_reason, flags = _run_prompt_guard(raw_text)
    categories = list(await call_maybe_async(list_categories, session))

    taluka = (body.taluka or body.broad_location_taluka or "").strip() or None
    locality = (body.locality or body.broad_location_locality or "").strip() or None
    req_dept_id = (body.department_id or "").strip().upper() or None

    draft = await call_maybe_async(
        build_conversational_draft,
        text=sanitized_text,
        language=body.language,
        taluka=taluka,
        locality=locality,
        history=body.history,
        categories=categories,
        department_id=req_dept_id,
    )
    if not isinstance(draft, dict):
        draft = {"summary": str(draft)}
    if req_dept_id and draft.get("responsible_department_id") == req_dept_id:
        dept_obj = await call_maybe_async(get_department, session, req_dept_id)
        if dept_obj is not None:
            draft["responsible_department"] = dept_obj.department_name
            if isinstance(draft.get("draft"), dict):
                draft["draft"]["responsible_department"] = dept_obj.department_name

    # Apply live active policy snapshot (V1–V4) local_rules + dynamic fields.csv questions immediately
    from app.policy.live_engine import (
        get_active_field_defs,
        get_active_policy_version,
        lookup_active_local_rule,
    )

    active_ver = await get_active_policy_version(session)
    draft["policy_version"] = active_ver
    eff_cat_id = str(draft.get("category_id") or (draft.get("draft") or {}).get("category_id") or "").strip()
    eff_taluka = str(taluka or draft.get("broad_location_taluka") or "Nanded").strip() or "Nanded"
    if eff_cat_id:
        cat_row = await call_maybe_async(get_category, session, eff_cat_id)
        if cat_row is not None:
            lr = await lookup_active_local_rule(session, eff_cat_id, eff_taluka, active_ver)
            if lr is not None:
                lr_dept = await call_maybe_async(get_department, session, lr.department_id)
                draft["responsible_department_id"] = lr.department_id
                draft["responsible_department"] = lr_dept.department_name if lr_dept else lr.department_id
                draft["sla_days"] = int(lr.sla_days)
                draft["local_rule_matched"] = True
                draft["require_human_review"] = bool(
                    cat_row.sensitive or cat_row.identity_hiding or (not cat_row.auto_resolution_allowed) or lr.require_review
                )
            else:
                draft["responsible_department_id"] = cat_row.responsible_department_id
                draft["responsible_department"] = cat_row.responsible_department
                draft["sla_days"] = int(cat_row.sla_days)
                draft["local_rule_matched"] = False
                draft["require_human_review"] = bool(
                    cat_row.sensitive or cat_row.identity_hiding or (not cat_row.auto_resolution_allowed)
                )
            fdefs = await get_active_field_defs(session, active_ver)
            req_fids = [x.strip() for x in (cat_row.required_fields or "").split("|") if x.strip()]
            draft["required_fields"] = [
                fdefs.get(fid, {"field_id": fid, "prompt": fid, "type": "text", "constraint": ""})
                for fid in req_fids
            ]
            draft["evidence_mode"] = cat_row.evidence_mode or "standard"
            draft["escalation_hours"] = cat_row.escalation_hours or "24|12"

    draft["prompt_guard_flagged"] = flagged
    draft["department_locked"] = bool(
        eff_cat_id and draft.get("responsible_department_id") and draft.get("problem_relevant", True) is not False
    )
    if draft["department_locked"]:
        draft["department_lock_reason"] = "Department is automatically locked based on your grievance input."
    if flags:
        draft["prompt_flags"] = flags
    if flagged:
        draft["prompt_guard_note"] = guard_reason or "Instruction-like text neutralized safely."
    return draft


@router.post("/api/v1/uploads/photo")
@router.post("/api/v1/uploads/media")
async def upload_evidence_photo(
    file: Optional[UploadFile] = File(default=None),
    photo: Optional[UploadFile] = File(default=None),
    grievance_id: Optional[str] = Form(default=None),
    uploader_role: Optional[str] = Form(default="CITIZEN"),
    latitude: Optional[float] = Form(default=None),
    longitude: Optional[float] = Form(default=None),
    accuracy_m: Optional[float] = Form(default=None),
    captured_at: Optional[str] = Form(default=None),
    location_label: Optional[str] = Form(default=None),
    source: Optional[str] = Form(default="upload"),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Validate jpg/png/webp (<=5MB) or webm/mp4 (<=25MB), save to DB + disk, and save optional geo-tag."""
    upload = file or photo
    if upload is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please upload an image or video under field 'file' or 'photo'.",
        )

    content = await upload.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded media file is empty.")

    detected = _detect_media_ext(content)
    if detected is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid media file. Accepted formats: JPG, PNG, WEBP, WEBM, MP4.",
        )

    detected_ext, mime_type, media_type = detected
    if media_type == "image" and len(content) > MAX_PHOTO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Photo exceeds maximum allowed size of 5 MB.",
        )
    if media_type == "video" and len(content) > MAX_VIDEO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Video exceeds maximum allowed size of 25 MB.",
        )

    attachment_key = f"{uuid.uuid4().hex}{detected_ext}"
    upload_dir = settings.UPLOAD_DIR.resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    target_path = (upload_dir / attachment_key).resolve()
    if target_path.parent != upload_dir:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid upload path.")

    geo_tag: Optional[Dict[str, Any]] = None
    if latitude is not None or captured_at or (source or "").strip().lower() == "geo_camera":
        geo_tag = {
            "latitude": round(float(latitude), 6) if latitude is not None else None,
            "longitude": round(float(longitude), 6) if longitude is not None else None,
            "accuracy_m": round(float(accuracy_m), 1) if accuracy_m is not None else None,
            "captured_at": (captured_at or utcnow().isoformat())[:64],
            "location_label": _run_prompt_guard(location_label or "")[0][:160],
            "source": (source or "upload")[:32],
            "geo_tagged": True,
        }
    elif media_type == "image":
        # Auto-extract embedded EXIF GPS & capture time from camera photos so uploaded geo-photos also qualify!
        try:
            import io
            from PIL import Image
            from app.agents.forensic_verifier import extract_exif_metadata

            meta = extract_exif_metadata(Image.open(io.BytesIO(content)))
            if meta.get("lat") is not None and meta.get("lng") is not None:
                geo_tag = {
                    "latitude": round(float(meta["lat"]), 6),
                    "longitude": round(float(meta["lng"]), 6),
                    "captured_at": (meta.get("timestamp") or utcnow().isoformat())[:64],
                    "source": "exif_gps",
                    "geo_tagged": True,
                }
        except Exception:
            pass

    clean_role = (uploader_role or "CITIZEN").strip().upper()
    if clean_role not in {"CITIZEN", "FIELD_WORKER", "OFFICER"}:
        clean_role = "CITIZEN"
    clean_gid = grievance_id.strip().upper()[:32] if grievance_id and grievance_id.strip() else None

    async with sqlite_write_lock():
        await save_media_asset(
            session,
            attachment_key=attachment_key,
            content=content,
            content_type=mime_type,
            media_type=media_type,
            uploader_role=clean_role,
            grievance_id=clean_gid,
            geo_tag=geo_tag,
        )
        await session.commit()

    return {
        "attachment_key": attachment_key,
        "url": f"/uploads/{attachment_key}",
        "media_type": media_type,
        "size_bytes": len(content),
        "content_type": mime_type,
        "stored_in_db": True,
        "geo_tag": geo_tag,
    }


async def _authorize_upload_access(
    attachment_key: str,
    officer: Optional[OfficerUser],
    citizen: Optional[CitizenUser],
    session: AsyncSession,
    *,
    include_bytes: bool = True,
) -> Tuple[str, bytes, str, Optional[Dict[str, Any]]]:
    clean_name = Path(attachment_key).name
    if clean_name != attachment_key or not SAFE_FILENAME_RE.match(clean_name):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found.")

    if include_bytes:
        media_tuple = await get_media_asset_bytes(session, clean_name)
        if media_tuple is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found.")
        content_bytes, content_type, geo_tag, linked_gid = media_tuple
    else:
        meta_tuple = await get_media_asset_meta(session, clean_name)
        if meta_tuple is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found.")
        content_type, geo_tag, linked_gid, _size = meta_tuple
        content_bytes = b""

    matches = list(
        (
            await session.exec(
                select(Grievance).where(Grievance.attachment_keys_json.contains(clean_name))
            )
        ).all()
    )
    if linked_gid and not any(g.grievance_id == linked_gid for g in matches):
        g_extra = await call_maybe_async(get_grievance, session, linked_gid)
        if g_extra is not None:
            matches.append(g_extra)

    for g in matches:
        if g.sensitive or g.identity_hiding:
            if citizen is not None and g.citizen_id and g.citizen_id == citizen.citizen_id:
                continue
            if officer is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication required to view protected evidence.",
                )
            if str(officer.role or "").upper() == "FIELD_WORKER":
                assigned_wo = (
                    await session.exec(
                        select(WorkOrder).where(
                            WorkOrder.grievance_id == g.grievance_id,
                            (WorkOrder.assigned_worker_id == officer.user_id)
                            | (WorkOrder.department_id == officer.department_id),
                        )
                    )
                ).first()
                if assigned_wo is not None:
                    continue
            await enforce_abac(require_abac_case_access, officer, g)

    return clean_name, content_bytes, content_type, geo_tag


@router.get("/api/v1/uploads/{attachment_key}/meta")
async def fetch_upload_meta(
    attachment_key: str,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Return geo-tag metadata sidecar for an attachment without transferring binary BLOBs."""
    clean_name, _bytes, _ctype, geo_tag = await _authorize_upload_access(
        attachment_key, officer, citizen, session, include_bytes=False
    )
    return {"attachment_key": clean_name, "geo_tag": geo_tag}


@router.get("/uploads/{attachment_key}")
async def fetch_protected_upload(
    attachment_key: str,
    request: Request,
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Serve uploaded evidence securely from DB/disk with Range support for video and ABAC guards."""
    clean_name, content_bytes, content_type, _geo = await _authorize_upload_access(attachment_key, officer, citizen, session)
    total_len = len(content_bytes)
    base_headers = {
        "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f'inline; filename="{clean_name}"',
        "Accept-Ranges": "bytes",
        "Cache-Control": "private, max-age=3600",
    }
    range_hdr = (request.headers.get("range") or "").strip()
    if range_hdr.lower().startswith("bytes=") and total_len > 0:
        spec = range_hdr[6:].split(",", 1)[0].strip()
        if "-" in spec:
            start_s, end_s = spec.split("-", 1)
            try:
                if start_s == "" and end_s:
                    suffix_len = min(total_len, max(1, int(end_s)))
                    start, end = total_len - suffix_len, total_len - 1
                else:
                    start = int(start_s) if start_s else 0
                    end = int(end_s) if end_s else (total_len - 1)
                    end = min(end, total_len - 1)
                if 0 <= start <= end < total_len:
                    chunk = content_bytes[start : end + 1]
                    return Response(
                        content=chunk,
                        status_code=status.HTTP_206_PARTIAL_CONTENT,
                        media_type=content_type,
                        headers={
                            **base_headers,
                            "Content-Range": f"bytes {start}-{end}/{total_len}",
                            "Content-Length": str(len(chunk)),
                        },
                    )
            except ValueError:
                pass

    return Response(
        content=content_bytes,
        status_code=status.HTTP_200_OK,
        media_type=content_type,
        headers={**base_headers, "Content-Length": str(total_len)},
    )


@router.post("/api/grievances")
async def create_grievance(
    body: GrievanceCreateRequest,
    sync: bool = Query(default=False, description="Run 6-agent pipeline synchronously when true"),
    x_idempotency_key: Optional[str] = Header(default=None, alias="X-Idempotency-Key"),
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
) -> JSONResponse:
    """Persist confirmed citizen complaint and trigger multi-agent redressal pipeline."""
    from app.agents.dag_planner import create_linked_tasks_for_grievance, detect_compound_template
    from app.core.clock import clock
    from app.db.models import AdversarialSecurityEvent, SubmissionIdempotency
    from app.policy.live_engine import (
        get_active_field_defs,
        get_active_policy_version,
        lookup_active_local_rule,
        validate_answers_for_category,
    )
    from app.workers.silence_monitor import ensure_followup_tracker

    idem_key = (x_idempotency_key or body.idempotency_key or "").strip()[:96]
    if idem_key:
        async with db_session.async_session_factory() as check_session:
            prev_idem = await check_session.get(SubmissionIdempotency, idem_key)
            if prev_idem is not None:
                async with sqlite_write_lock():
                    prev_idem.replay_count += 1
                    check_session.add(prev_idem)
                    await check_session.commit()
                cached_payload = json.loads(prev_idem.response_json or "{}")
                cached_payload["idempotent_replay"] = True
                cached_payload["idempotency_key"] = idem_key
                return JSONResponse(status_code=status.HTTP_200_OK, content=cached_payload)

    guard_res = inspect_and_sanitize(body.complaint_text)
    sanitized_text = str(guard_res.get("sanitized_text") or body.complaint_text)
    guard_flagged = not bool(guard_res.get("safe", True))
    guard_reason = str(guard_res.get("blocked_reason") or "")
    guard_flags = list(guard_res.get("flags") or [])
    guard_categories = list(guard_res.get("categories") or [])

    has_pii_fields = any(
        bool(val and val.strip())
        for val in (body.reporter_name, body.reporter_phone, body.reporter_email)
    )
    taluka = (body.broad_location_taluka or body.taluka or "Nanded").strip() or "Nanded"
    locality = (body.broad_location_locality or body.locality or "").strip()
    language = (body.detected_language or body.language or "en").strip() or "en"
    safe_attachments = [
        Path(key).name
        for key in body.attachment_keys
        if SAFE_FILENAME_RE.match(Path(key).name)
    ]
    clean_draft = strip_pii_keys(body.structured_draft or {})
    req_dept_id = (body.department_id or str(clean_draft.get("selected_department_id") or "")).strip().upper() or None
    if req_dept_id:
        clean_draft["selected_department_id"] = req_dept_id
    if guard_flags:
        clean_draft["prompt_flags"] = guard_flags
    scrubbed_text, extracted_pii = extract_scrubbed_pii(sanitized_text)

    async with sqlite_write_lock():
        async with db_session.async_session_factory() as session:
            active_ver = await get_active_policy_version(session)
            field_defs = await get_active_field_defs(session, active_ver)
            category_row = None
            if body.category_id:
                category_row = await call_maybe_async(get_category, session, body.category_id.strip())
            selected_dept_row = (
                await call_maybe_async(get_department, session, req_dept_id)
                if req_dept_id
                else None
            )
            if category_row is None and selected_dept_row is not None:
                all_cats = list(await call_maybe_async(list_categories, session))
                dept_cats = [c for c in all_cats if c.responsible_department_id == selected_dept_row.department_id and not c.sensitive]
                if len(dept_cats) == 1:
                    category_row = dept_cats[0]

            local_rule = (
                await lookup_active_local_rule(session, category_row.category_id, taluka, active_ver)
                if category_row is not None
                else None
            )

            is_protected_identity = bool(
                body.confidential
                or body.identity_hiding
                or (category_row is not None and (category_row.identity_hiding or category_row.sensitive))
            )
            stored_text = scrubbed_text if is_protected_identity else sanitized_text
            grievance_id = str(await call_maybe_async(generate_next_grievance_id, session))
            reporter_token = (
                generate_reporter_token()
                if (is_protected_identity or has_pii_fields)
                else "CITIZEN-STANDARD"
            )
            sla_days = int(local_rule.sla_days) if local_rule else (category_row.sla_days if category_row else 5)
            now = clock.now()
            sla_due_at = now + timedelta(days=sla_days)

            raw_summary = body.summary.strip() if body.summary and body.summary.strip() else None
            safe_summary = (
                extract_scrubbed_pii(raw_summary)[0]
                if is_protected_identity and raw_summary
                else raw_summary
            )
            if local_rule is not None:
                lr_dept = await call_maybe_async(get_department, session, local_rule.department_id)
                resolved_dept_id = local_rule.department_id
                resolved_dept_assignee = (
                    f"{lr_dept.department_name} - Duty Officer (Demo)" if lr_dept else f"{local_rule.department_id} - Duty Officer (Demo)"
                )
                clean_draft["department_locked"] = True
                clean_draft["department_lock_source"] = "active_policy_rule"
            elif category_row is not None:
                # Server-side lock: once grievance input maps to a category, its responsible department CANNOT be overridden manually!
                resolved_dept_id = category_row.responsible_department_id
                resolved_dept_assignee = category_row.default_assignee
                clean_draft["department_locked"] = True
                clean_draft["department_lock_source"] = "grievance_input"
            else:
                # Only allow manual department choice when no grievance category was inferred from input
                resolved_dept_id = selected_dept_row.department_id if selected_dept_row is not None else None
                resolved_dept_assignee = (
                    f"{selected_dept_row.department_name} - Duty Officer (Demo)" if selected_dept_row is not None else None
                )
                clean_draft["department_locked"] = False
                clean_draft["department_lock_source"] = "manual_no_category" if selected_dept_row is not None else "unclassified"

            # Check if any attached MediaAsset carries verified geo-tag proof -> HIGHEST PRIORITY (CRITICAL)
            geo_verified_proof = False
            geo_h3_cell: Optional[str] = None
            geo_coords: Optional[Dict[str, float]] = None
            for att_key in safe_attachments:
                loaded_m = await get_media_asset_bytes(session, att_key)
                if loaded_m is not None:
                    _, _, m_geo, _ = loaded_m
                    if isinstance(m_geo, dict):
                        glat = m_geo.get("latitude") if m_geo.get("latitude") is not None else m_geo.get("lat")
                        glng = m_geo.get("longitude") if m_geo.get("longitude") is not None else m_geo.get("lng")
                        if (glat is not None and glng is not None) or m_geo.get("geo_tagged") or m_geo.get("source") == "geo_camera":
                            geo_verified_proof = True
                            if glat is not None and glng is not None:
                                try:
                                    import h3
                                    geo_coords = {"lat": float(glat), "lng": float(glng)}
                                    geo_h3_cell = str(h3.latlng_to_cell(float(glat), float(glng), 7))
                                except Exception:
                                    pass
                            break

            if geo_verified_proof:
                clean_draft["geo_verified_proof"] = True
                if geo_coords:
                    clean_draft["geo_coords"] = geo_coords

            # Persist exact citizen-marked Leaflet/GPS coordinates (or geo-camera coords) for Citizen, Officer & Field Worker map view
            req_lat = body.latitude
            req_lng = body.longitude
            req_loc_src = (body.location_source or "").strip().lower()
            if req_lat is None or req_lng is None:
                draft_ml = clean_draft.get("map_location")
                if isinstance(draft_ml, dict) and draft_ml.get("lat") is not None and draft_ml.get("lng") is not None:
                    try:
                        req_lat = float(draft_ml["lat"])
                        req_lng = float(draft_ml["lng"])
                        req_loc_src = req_loc_src or str(draft_ml.get("source") or "map_pin")
                    except Exception:
                        req_lat, req_lng = None, None
            if (req_lat is None or req_lng is None) and geo_coords:
                req_lat = float(geo_coords["lat"])
                req_lng = float(geo_coords["lng"])
                req_loc_src = "geo_camera"

            if req_lat is not None and req_lng is not None and -90.0 <= req_lat <= 90.0 and -180.0 <= req_lng <= 180.0 and (req_lat != 0.0 or req_lng != 0.0):
                clean_draft["map_location"] = {
                    "lat": round(float(req_lat), 6),
                    "lng": round(float(req_lng), 6),
                    "taluka": taluka,
                    "locality": "" if is_protected_identity else locality,
                    "source": req_loc_src or "map_pin",
                }
                if not geo_h3_cell:
                    try:
                        import h3
                        geo_h3_cell = str(h3.latlng_to_cell(float(req_lat), float(req_lng), 7))
                    except Exception:
                        pass

            resolved_priority = (
                "CRITICAL"
                if geo_verified_proof
                else (body.priority or (category_row.default_priority if category_row else "MEDIUM")).upper()
            )

            field_ans = body.field_answers if isinstance(body.field_answers, dict) else {}
            req_fields_str = (category_row.required_fields or "") if category_row is not None else ""
            f_check = validate_answers_for_category(req_fields_str, field_ans, field_defs)
            missing_needed = f_check["missing_fields"] + f_check["invalid_fields"]

            adv_events_list = list(guard_res.get("quarantined_events") or [])
            grievance = Grievance(
                grievance_id=grievance_id,
                citizen_id=citizen.citizen_id if citizen is not None else None,
                reporter_token=reporter_token,
                complaint_text=stored_text,
                detected_language=language,
                structured_draft_json=json.dumps(clean_draft, ensure_ascii=False),
                category_id=category_row.category_id if category_row else None,
                category=category_row.category if category_row else (selected_dept_row.department_name if selected_dept_row else None),
                subcategory=category_row.subcategory if category_row else (selected_dept_row.service_scope[:120] if selected_dept_row else None),
                department_id=resolved_dept_id,
                assigned_officer=resolved_dept_assignee,
                broad_location_taluka=taluka,
                broad_location_locality="" if is_protected_identity else locality,
                h3_cell_index=geo_h3_cell,
                attachment_keys_json=json.dumps(safe_attachments),
                before_image_hint=body.before_image_hint,
                submission_date=now,
                sla_due_at=sla_due_at,
                original_sla_due_at=sla_due_at,
                status="Submitted",
                priority=resolved_priority,
                sla_days=sla_days,
                sensitive=bool(category_row.sensitive) if category_row else bool(body.confidential),
                identity_hiding=is_protected_identity,
                ai_summary=safe_summary,
                data_origin="LIVE_SUBMISSION",
                policy_version=active_ver,
                field_answers_json=json.dumps(field_ans, ensure_ascii=False),
                missing_fields_json=json.dumps(missing_needed, ensure_ascii=False),
                evidence_mode=(category_row.evidence_mode or "standard") if category_row else "standard",
                adversarial_events_json=json.dumps(adv_events_list, ensure_ascii=False),
            )
            session.add(grievance)
            await session.flush()

            if geo_verified_proof:
                await safe_append_audit_log(
                    session,
                    grievance_id=grievance_id,
                    actor="AI_SYSTEM",
                    agent_or_officer_name="GeoPriorityBooster",
                    action_type="GEO_TAG_PRIORITY_BOOST",
                    policy_rule_applied="GEO_VERIFIED_HIGHEST_PRIORITY",
                    reasoning=(
                        f"Geo-tagged photo/video proof verified ({geo_coords or 'geo_camera'}); "
                        "elevated grievance to HIGHEST priority (CRITICAL) for rapid field crew dispatch."
                    ),
                )

            if guard_flagged:
                session.add(AdversarialSecurityEvent(
                    grievance_id=grievance_id,
                    source="CITIZEN_INPUT",
                    categories_json=json.dumps(guard_categories),
                    flags_json=json.dumps(guard_flags),
                    blocked_reason=guard_reason,
                    user_role_before="CITIZEN",
                    user_role_after="CITIZEN",
                    created_at=now,
                ))
                await safe_append_audit_log(
                    session,
                    grievance_id=grievance_id,
                    actor="AI_SYSTEM",
                    agent_or_officer_name="AdversarialFirewall",
                    action_type="ADVERSARIAL_ACTION_BLOCKED",
                    policy_rule_applied="DUAL_PLANE_PERMISSION_ISOLATION",
                    reasoning=f"Quarantined unauthorized directives ({guard_reason}). Genuine complaint preserved; user permissions unchanged (CITIZEN).",
                )

            if missing_needed:
                await ensure_followup_tracker(
                    session,
                    grievance,
                    kind="MISSING_FIELDS",
                    missing_fields=missing_needed,
                )

            if detect_compound_template(stored_text) is not None:
                await create_linked_tasks_for_grievance(session, grievance)

            await link_media_assets_to_grievance(
                session, safe_attachments, grievance_id, uploader_role="CITIZEN"
            )

            if has_pii_fields or is_protected_identity or extracted_pii.get("pii_detected"):
                pii_payload = {
                    "reporter_name": (body.reporter_name or "").strip(),
                    "reporter_phone": (body.reporter_phone or "").strip(),
                    "reporter_email": (body.reporter_email or "").strip(),
                    "exact_locality": locality,
                    "inline_extracted": extracted_pii,
                    "confidential_requested": bool(body.confidential or body.identity_hiding),
                }
                encrypted_b64, nonce_b64 = encrypt_pii(pii_payload)
                session.add(
                    PIIVault(
                        grievance_id=grievance_id,
                        reporter_token=reporter_token,
                        encrypted_payload_b64=encrypted_b64,
                        nonce_b64=nonce_b64,
                    )
                )

            intake_reason = (
                f"Citizen confirmed grievance draft in '{language}' for taluka '{taluka}'. "
                f"PII vault active={has_pii_fields or is_protected_identity}."
            )
            if guard_flagged:
                intake_reason += f" Prompt-guard neutralized suspicious phrasing ({guard_reason})."

            await safe_append_audit_log(
                session,
                grievance_id=grievance_id,
                actor="CITIZEN",
                agent_or_officer_name="Citizen Intake Portal",
                action_type="INTAKE_CONFIRMED",
                policy_rule_applied=(
                    "IDENTITY_HIDING_VAULT" if is_protected_identity else "STANDARD_INTAKE"
                ),
                reasoning=intake_reason,
            )
            if citizen is not None and body.draft_id:
                clean_draft_id = body.draft_id.strip().upper()
                if clean_draft_id:
                    draft_row = (
                        await session.exec(
                            select(CitizenDraft).where(
                                CitizenDraft.draft_id == clean_draft_id,
                                CitizenDraft.citizen_id == citizen.citizen_id,
                            )
                        )
                    ).first()
                    if draft_row is not None:
                        await session.delete(draft_row)
            await session.commit()
            initial_status = grievance.status
    await invalidate_public_stats()

    if sync:
        await process_grievance_task(grievance_id)
        async with db_session.async_session_factory() as read_session:
            updated = await call_maybe_async(get_grievance, read_session, grievance_id)
            dept = (
                await call_maybe_async(get_department, read_session, updated.department_id)
                if updated and updated.department_id
                else None
            )
            payload = serialize_grievance_public(
                updated or grievance,
                department_name=dept.department_name if dept else None,
            )
        payload.update(
            {
                "stream_url": f"/api/grievances/{grievance_id}/stream",
                "track_url": f"/track/{grievance_id}",
                "mode": "sync",
                "policy_version": active_ver,
                "missing_fields": missing_needed,
                "adversarial_blocked": guard_flagged,
                "permissions_unchanged": True,
                "idempotency_key": idem_key or None,
                "idempotent_replay": False,
            }
        )
        if idem_key:
            async with sqlite_write_lock():
                async with db_session.async_session_factory() as idem_sess:
                    idem_sess.add(SubmissionIdempotency(
                        idempotency_key=idem_key,
                        citizen_scope=citizen.citizen_id if citizen else "ANON",
                        grievance_id=grievance_id,
                        response_json=json.dumps(payload, ensure_ascii=False, default=str),
                    ))
                    await idem_sess.commit()
        return JSONResponse(status_code=status.HTTP_201_CREATED, content=payload)

    await event_bus.publish_grievance_submitted(grievance_id)
    async_payload = {
        "grievance_id": grievance_id,
        "status": initial_status,
        "confidential": is_protected_identity,
        "identity_protected": is_protected_identity,
        "stream_url": f"/api/grievances/{grievance_id}/stream",
        "track_url": f"/track/{grievance_id}",
        "detail_url": f"/api/grievances/{grievance_id}",
        "mode": "async",
        "policy_version": active_ver,
        "missing_fields": missing_needed,
        "adversarial_blocked": guard_flagged,
        "permissions_unchanged": True,
        "idempotency_key": idem_key or None,
        "idempotent_replay": False,
    }
    if idem_key:
        async with sqlite_write_lock():
            async with db_session.async_session_factory() as idem_sess:
                idem_sess.add(SubmissionIdempotency(
                    idempotency_key=idem_key,
                    citizen_scope=citizen.citizen_id if citizen else "ANON",
                    grievance_id=grievance_id,
                    response_json=json.dumps(async_payload, ensure_ascii=False, default=str),
                ))
                await idem_sess.commit()
    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED,
        content=async_payload,
    )
