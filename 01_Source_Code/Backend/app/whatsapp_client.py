"""Twilio WhatsApp integration supporting BOTH Sandbox demo and Production approved templates.

Features:
1. Outbound OTP delivery (approved Meta ContentSid template in production, body text in sandbox).
2. Outbound grievance status alerts + signed HTTPS image URLs (strictly scoped to owning citizen).
3. Inbound two-way WhatsApp support (opt-in/out, queued OTP flush, ticket status, new complaint intake).
4. Strict HMAC-SHA1 X-Twilio-Signature validation & SSRF-protected media downloads.
5. Zero-PII storage: `WhatsAppBinding` stores only `phone_hmac` + AES-256-GCM encrypted WhatsApp ID.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
from pathlib import Path
import re
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple
from urllib.parse import quote, urlparse
import uuid
from xml.sax.saxutils import escape as xml_escape

import httpx
from sqlalchemy import delete
from sqlmodel import select

from app.config import settings
from app.db.models import CitizenUser, PIIVault, WhatsAppBinding, WhatsAppSession, utcnow
import app.db.session as db_session
from app.security.pii_vault import (
    compute_blind_index,
    decrypt_pii,
    encrypt_pii,
    normalize_phone,
    validate_indian_mobile,
)

logger = logging.getLogger(__name__)

# L1 cache: phone_hmac -> (whatsapp_address, opted_in, mode)
_BLIND_TO_WA: Dict[str, Tuple[str, bool, str]] = {}
# Queued OTPs waiting for sandbox join / user reply: phone_hmac -> (otp_code, expires_at, masked_phone)
_PENDING_WA_OTP: Dict[str, Tuple[str, float, str]] = {}
_DELIVERED_WA_OTP_BLINDS: Dict[str, float] = {}

_PHOTO_MIME_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}
_EXT_FROM_MIME = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "video/mp4": ".mp4",
    "video/webm": ".webm",
    "video/quicktime": ".mov",
}
_ALLOWED_TWILIO_MEDIA_HOSTS = (
    "api.twilio.com",
    "media.twiliocdn.com",
    "mms.twiliocdn.com",
)
_MAX_WA_MEDIA_BYTES = 8 * 1024 * 1024


def _prune_otp_queues() -> None:
    now = time.time()
    for k in [k for k, v in _PENDING_WA_OTP.items() if v[1] < now]:
        _PENDING_WA_OTP.pop(k, None)
    for k in [k for k, exp in _DELIVERED_WA_OTP_BLINDS.items() if exp < now]:
        _DELIVERED_WA_OTP_BLINDS.pop(k, None)


def whatsapp_mode() -> str:
    raw = (settings.TWILIO_WHATSAPP_MODE or "sandbox").strip().lower()
    return "production" if raw in {"prod", "production", "live"} else "sandbox"


def active_whatsapp_sender() -> str:
    raw = (settings.TWILIO_WHATSAPP_FROM or "").strip()
    if not raw:
        return ""
    return raw if raw.lower().startswith("whatsapp:") else f"whatsapp:{raw}"


def masked_whatsapp_sender() -> str:
    sender = active_whatsapp_sender()
    digits = re.sub(r"\D+", "", sender)
    if len(digits) < 4:
        return ""
    return f"+{'*' * max(0, len(digits) - 4)}{digits[-4:]}"


def _twilio_rest_auth() -> Optional[Tuple[str, str]]:
    """Return `(username, secret)` preferring API Key (`SK...`) + Secret or Account SID + Auth Token."""
    acct = (settings.TWILIO_ACCOUNT_SID or "").strip()
    api_sid = (settings.TWILIO_API_KEY_SID or "").strip()
    api_sec = (settings.TWILIO_API_KEY_SECRET or "").strip()
    tok = (settings.TWILIO_AUTH_TOKEN or "").strip()
    if api_sid and api_sec:
        return (api_sid, api_sec)
    if acct and tok:
        return (acct, tok)
    return None


def is_whatsapp_configured() -> bool:
    return bool(
        (settings.TWILIO_ACCOUNT_SID or "").strip()
        and _twilio_rest_auth() is not None
        and active_whatsapp_sender()
    )


def whatsapp_join_deep_link() -> Optional[str]:
    """Build wa.me link for one-tap sandbox join or direct bot chat."""
    sender_digits = re.sub(r"\D+", "", active_whatsapp_sender())
    if not sender_digits:
        return None
    join_code = (settings.TWILIO_WHATSAPP_SANDBOX_JOIN_CODE or "").strip()
    if whatsapp_mode() == "sandbox" and join_code:
        return f"https://wa.me/{sender_digits}?text={quote(join_code)}"
    return f"https://wa.me/{sender_digits}?text={quote('Hi NewNivaran')}"


def normalize_whatsapp_address(raw_phone_or_wa: str) -> str:
    """Convert raw Indian mobile or E.164 WhatsApp string into `whatsapp:+<digits>` format."""
    text = str(raw_phone_or_wa or "").strip()
    if text.lower().startswith("whatsapp:"):
        text = text.split(":", 1)[1].strip()
    digits = re.sub(r"\D+", "", text)
    if not digits:
        raise ValueError("Invalid WhatsApp phone number.")
    if len(digits) == 10 and digits[0] in "6789":
        return f"whatsapp:+91{digits}"
    if len(digits) == 11 and digits.startswith("0") and digits[1] in "6789":
        return f"whatsapp:+91{digits[1:]}"
    if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
        return f"whatsapp:+{digits}"
    if 10 <= len(digits) <= 15:
        return f"whatsapp:+{digits}"
    raise ValueError("Invalid WhatsApp phone number length.")


def extract_indian_mobile_from_wa(wa_address: str) -> Optional[str]:
    """Return validated 10-digit Indian mobile if sender is an Indian number, else None."""
    digits = re.sub(r"\D+", "", str(wa_address or ""))
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    try:
        return validate_indian_mobile(digits)
    except ValueError:
        try:
            norm = normalize_phone(digits)
            return norm if len(norm) == 10 else None
        except Exception:
            return None


def queue_pending_wa_otp(blind_idx: str, otp_code: str, expires_at: float, masked_phone: str) -> None:
    if not blind_idx or not otp_code:
        return
    _prune_otp_queues()
    _DELIVERED_WA_OTP_BLINDS.pop(blind_idx, None)
    _PENDING_WA_OTP[blind_idx] = (otp_code, float(expires_at), masked_phone)


def pop_pending_wa_otp(blind_idx: str) -> Optional[Tuple[str, float, str]]:
    _prune_otp_queues()
    return _PENDING_WA_OTP.pop(blind_idx, None)


def mark_wa_otp_delivered(blind_idx: str, expires_at: float) -> None:
    if not blind_idx:
        return
    _prune_otp_queues()
    _DELIVERED_WA_OTP_BLINDS[blind_idx] = float(expires_at)


def has_wa_otp_delivered(blind_idx: str) -> bool:
    _prune_otp_queues()
    return bool(_DELIVERED_WA_OTP_BLINDS.get(blind_idx, 0.0) > time.time())


def compute_twilio_signature(auth_token: str, url: str, params: Mapping[str, Any]) -> str:
    """Exact Twilio X-Twilio-Signature algorithm: HMAC-SHA1(url + sorted k+v pairs) base64."""
    data = url
    for key in sorted(params.keys()):
        val = params[key]
        if isinstance(val, (list, tuple)):
            for item in val:
                data += f"{key}{item}"
        else:
            data += f"{key}{val}"
    digest = hmac.new(auth_token.encode("utf-8"), data.encode("utf-8"), hashlib.sha1).digest()
    return base64.b64encode(digest).decode("ascii")


def verify_twilio_signature(
    candidate_urls: Sequence[str],
    params: Mapping[str, Any],
    signature_header: str,
) -> bool:
    """Verify Twilio webhook signature against canonical/forwarded URLs."""
    if not settings.TWILIO_WHATSAPP_VALIDATE_SIGNATURE:
        return True
    token = (settings.TWILIO_AUTH_TOKEN or "").strip()
    if not token:
        return False
    sig = (signature_header or "").strip()
    if not sig:
        return False
    for url in candidate_urls:
        clean_url = (url or "").strip()
        if not clean_url:
            continue
        expected = compute_twilio_signature(token, clean_url, params)
        if hmac.compare_digest(expected, sig):
            return True
    return False


def sign_media_token(attachment_key: str, *, ttl_seconds: Optional[int] = None) -> str:
    """Generate ephemeral HMAC token allowing Twilio to fetch a specific grievance image securely."""
    clean_name = Path(str(attachment_key or "")).name
    ttl = max(60, int(ttl_seconds or settings.TWILIO_MEDIA_TOKEN_TTL_SECONDS or 3600))
    exp = int(time.time()) + ttl
    payload = f"wam1:{clean_name}:{exp}"
    sig = hmac.new(settings.resolved_vault_key, payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{exp}.{sig}"


def verify_media_token(attachment_key: str, token: str) -> bool:
    clean_name = Path(str(attachment_key or "")).name
    raw = (token or "").strip()
    if not clean_name or "." not in raw:
        return False
    exp_str, sig = raw.split(".", 1)
    try:
        exp = int(exp_str)
    except ValueError:
        return False
    if exp < int(time.time()):
        return False
    payload = f"wam1:{clean_name}:{exp}"
    expected = hmac.new(settings.resolved_vault_key, payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)


def build_signed_media_url(attachment_key: str) -> Optional[str]:
    base_url = (settings.PUBLIC_BASE_URL or "").strip().rstrip("/")
    clean_name = Path(str(attachment_key or "")).name
    if not base_url.startswith("https://") or not clean_name:
        return None
    if Path(clean_name).suffix.lower() not in _PHOTO_MIME_TYPES:
        return None
    tok = sign_media_token(clean_name)
    return f"{base_url}/api/v1/whatsapp/media/{quote(clean_name)}?token={quote(tok)}"


async def store_whatsapp_binding(
    phone_hmac: str,
    wa_address: str,
    *,
    opted_in: bool = True,
    mode: Optional[str] = None,
) -> None:
    """Persist AES-256-GCM encrypted WhatsApp address keyed solely by phone_hmac."""
    if not phone_hmac or not wa_address:
        return
    eff_mode = (mode or whatsapp_mode()).strip().lower()
    _BLIND_TO_WA[phone_hmac] = (wa_address, bool(opted_in), eff_mode)
    enc_b64, nonce_b64 = encrypt_pii({"wa_address": wa_address, "opted_in": bool(opted_in), "mode": eff_mode})
    try:
        async with db_session.sqlite_write_lock():
            async with db_session.async_session_factory() as session:
                row = await session.get(WhatsAppBinding, phone_hmac)
                if row is None:
                    row = WhatsAppBinding(
                        phone_hmac=phone_hmac,
                        encrypted_wa_b64=enc_b64,
                        nonce_b64=nonce_b64,
                        mode=eff_mode,
                        opted_in=bool(opted_in),
                        updated_at=utcnow(),
                    )
                else:
                    row.encrypted_wa_b64 = enc_b64
                    row.nonce_b64 = nonce_b64
                    row.mode = eff_mode
                    row.opted_in = bool(opted_in)
                    row.updated_at = utcnow()
                session.add(row)
                await session.commit()
    except Exception as exc:
        logger.warning("Could not persist WhatsAppBinding to DB (kept in L1): %s", exc)


async def lookup_whatsapp_binding(phone_hmac: str) -> Optional[Tuple[str, bool, str]]:
    if not phone_hmac:
        return None
    cached = _BLIND_TO_WA.get(phone_hmac)
    if cached is not None:
        return cached
    try:
        async with db_session.async_session_factory() as session:
            row = await session.get(WhatsAppBinding, phone_hmac)
            if row is not None:
                data = decrypt_pii(row.encrypted_wa_b64, row.nonce_b64)
                wa_addr = str(data.get("wa_address") or "").strip()
                if wa_addr:
                    val = (wa_addr, bool(row.opted_in), str(row.mode or "sandbox"))
                    _BLIND_TO_WA[phone_hmac] = val
                    return val
    except Exception as exc:
        logger.debug("WhatsAppBinding lookup skipped: %s", exc)
    return None


async def is_phone_linked_to_whatsapp(phone_hmac: str) -> bool:
    info = await lookup_whatsapp_binding(phone_hmac)
    return bool(info and info[1])


async def purge_all_user_whatsapp_data(
    session: Any,
    phone_hmac: str,
    *,
    raw_phone: str = "",
) -> bool:
    """Remove ONLY this user's WhatsApp binding and queued OTPs on account deletion."""
    blinds: set[str] = {b for b in (phone_hmac,) if b}
    if raw_phone:
        digits = re.sub(r"\D+", "", raw_phone)
        if len(digits) == 10:
            for cand in (digits, f"+91{digits}", f"91{digits}", f"0{digits}"):
                blinds.add(compute_blind_index(cand))
    for b in blinds:
        _BLIND_TO_WA.pop(b, None)
        _PENDING_WA_OTP.pop(b, None)
        _DELIVERED_WA_OTP_BLINDS.pop(b, None)
    if not blinds:
        return False
    rows = list(
        (await session.exec(select(WhatsAppBinding).where(WhatsAppBinding.phone_hmac.in_(list(blinds))))).all()
    )
    deleted_any = False
    if rows:
        await session.exec(delete(WhatsAppBinding).where(WhatsAppBinding.phone_hmac.in_(list(blinds))))
        deleted_any = True
    sess_rows = list(
        (await session.exec(select(WhatsAppSession).where(WhatsAppSession.phone_hmac.in_(list(blinds))))).all()
    )
    if sess_rows:
        await session.exec(delete(WhatsAppSession).where(WhatsAppSession.phone_hmac.in_(list(blinds))))
        deleted_any = True
    return deleted_any


async def send_whatsapp_message(
    to_phone_or_wa: str,
    body: str = "",
    *,
    content_sid: str = "",
    content_variables: Optional[Dict[str, str]] = None,
    media_urls: Optional[Sequence[str]] = None,
) -> Tuple[bool, str, Optional[str]]:
    """Send a WhatsApp message via Twilio REST API (supports Sandbox Body+Media and Production ContentSid)."""
    if not is_whatsapp_configured():
        return False, "whatsapp_not_configured", None
    try:
        to_addr = normalize_whatsapp_address(to_phone_or_wa)
    except ValueError:
        return False, "invalid_phone", None

    sid = (settings.TWILIO_ACCOUNT_SID or "").strip()
    auth = _twilio_rest_auth()
    if not sid or auth is None:
        return False, "whatsapp_not_configured", None
    sender = active_whatsapp_sender()
    endpoint = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"

    form_items: List[Tuple[str, str]] = [
        ("From", sender),
        ("To", to_addr),
    ]
    eff_content_sid = (content_sid or "").strip()
    if eff_content_sid:
        form_items.append(("ContentSid", eff_content_sid))
        if content_variables:
            form_items.append(("ContentVariables", json.dumps(content_variables, ensure_ascii=False)))
    else:
        form_items.append(("Body", str(body or "")[:1550]))

    for m_url in (media_urls or [])[:4]:
        clean = str(m_url or "").strip()
        if clean.startswith("https://"):
            form_items.append(("MediaUrl", clean))

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(endpoint, data=form_items, auth=auth)
            if resp.status_code in (200, 201):
                data = resp.json()
                return True, "delivered", str(data.get("sid") or "")
            err_code = None
            try:
                err_json = resp.json()
                err_code = err_json.get("code")
            except Exception:
                err_code = None
            if err_code == 63015:
                return False, "sandbox_join_required", None
            if err_code in (63016, 21654):
                return (
                    False,
                    "sandbox_join_required" if whatsapp_mode() == "sandbox" else "template_required",
                    None,
                )
            return False, f"twilio_http_{resp.status_code}_{err_code or 'err'}", None
    except Exception as exc:
        logger.warning("Twilio WhatsApp send failed: %s", exc)
        return False, "send_error", None


async def send_otp_via_whatsapp(
    phone_norm: str,
    otp_code: str,
    *,
    expires_minutes: int = 5,
) -> Tuple[bool, str]:
    """Send registration OTP via Twilio WhatsApp (auto-selects approved template in production mode)."""
    if not is_whatsapp_configured():
        return False, "whatsapp_not_configured"
    masked = f"+91 ******{phone_norm[-4:]}"
    mode = whatsapp_mode()
    otp_tpl = (settings.TWILIO_WHATSAPP_OTP_CONTENT_SID or "").strip()

    if otp_tpl:
        ok, reason, _sid = await send_whatsapp_message(
            phone_norm,
            content_sid=otp_tpl,
            content_variables={"1": str(otp_code)},
        )
        if ok:
            return True, "delivered_template"
        # Fall through to plain body only if non-sandbox template error isn't fatal
        if reason not in {"template_required", "sandbox_join_required"}:
            logger.info("WhatsApp OTP template returned %s; trying body fallback", reason)
        else:
            return False, reason

    text = (
        f"NewNivaran Private OTP: {otp_code}\n"
        f"Mobile: {masked}\n"
        f"Valid for {expires_minutes} minutes. Never share this code with anyone."
    )
    ok, reason, _sid = await send_whatsapp_message(phone_norm, body=text)
    if ok:
        blind_idx = compute_blind_index(phone_norm)
        mark_wa_otp_delivered(blind_idx, time.time() + expires_minutes * 60)
        try:
            await store_whatsapp_binding(
                blind_idx,
                normalize_whatsapp_address(phone_norm),
                opted_in=True,
                mode=mode,
            )
        except Exception:
            pass
    return ok, reason


async def _resolve_owner_whatsapp_context(
    grievance_id: str,
    citizen_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Resolve ONLY the owning citizen's `(phone_hmac, wa_addr, name, lang, ticket_meta)` safely."""
    ctx: Dict[str, Any] = {
        "phone_hmac": None,
        "wa_addr": None,
        "name": "",
        "lang": "en",
        "dept": "",
        "taluka": "",
        "status": "",
    }
    try:
        from app.db.models import Grievance
        from app.db.repository import get_department

        async with db_session.async_session_factory() as session:
            grv = await session.get(Grievance, grievance_id) if grievance_id else None
            if grv is not None:
                ctx["lang"] = str(grv.detected_language or "en")
                ctx["taluka"] = str(grv.broad_location_taluka or "Nanded")
                ctx["status"] = str(grv.status or "")
                if grv.department_id:
                    dept = await get_department(session, grv.department_id)
                    ctx["dept"] = dept.department_name if dept else grv.department_id
            if citizen_id:
                user = await session.get(CitizenUser, citizen_id)
                if user is not None and user.phone_hmac:
                    ctx["phone_hmac"] = user.phone_hmac
                    ctx["lang"] = str(user.preferred_language or ctx["lang"] or "en")
                    try:
                        profile = decrypt_pii(user.encrypted_profile_b64, user.nonce_b64)
                    except Exception:
                        profile = {}
                    if profile.get("whatsapp_alerts") is False:
                        return ctx
                    ctx["name"] = str(profile.get("full_name") or "").strip()
                    raw_phone = str(profile.get("phone") or "").strip()
                    if raw_phone:
                        try:
                            ctx["wa_addr"] = normalize_whatsapp_address(raw_phone)
                            return ctx
                        except ValueError:
                            pass
                    binding = await lookup_whatsapp_binding(user.phone_hmac)
                    if binding and binding[1]:
                        ctx["wa_addr"] = binding[0]
                        return ctx
            if grievance_id:
                vault = (
                    await session.exec(select(PIIVault).where(PIIVault.grievance_id == grievance_id))
                ).first()
                if vault is not None:
                    try:
                        data = decrypt_pii(vault.encrypted_payload_b64, vault.nonce_b64)
                    except Exception:
                        data = {}
                    if not ctx["name"]:
                        ctx["name"] = str(data.get("reporter_name") or "").strip()
                    raw_phone = str(data.get("reporter_phone") or "").strip()
                    if raw_phone:
                        try:
                            norm = validate_indian_mobile(raw_phone)
                            ctx["phone_hmac"] = compute_blind_index(norm)
                            ctx["wa_addr"] = normalize_whatsapp_address(norm)
                            return ctx
                        except ValueError:
                            pass
    except Exception as exc:
        logger.debug("WhatsApp owner lookup skipped for %s: %s", grievance_id, exc)
    return ctx


def _wa_personalized_greeting(lang: str, name: str, masked: bool) -> str:
    clean = "" if masked else (name or "").strip()
    if not clean or clean.lower() in {"citizen", "whatsapp citizen"}:
        return {
            "mr": "नमस्कार नागरिक,",
            "hi": "नमस्ते नागरिक,",
            "hg": "Namaste Citizen,",
            "mg": "Namaskar Citizen,",
        }.get(lang, "Namaste Citizen,")
    return {
        "mr": f"नमस्कार {clean} जी,",
        "hi": f"नमस्ते {clean} जी,",
        "hg": f"Namaste {clean} ji,",
        "mg": f"Namaskar {clean} ji,",
    }.get(lang, f"Namaste {clean},")


def schedule_whatsapp_notification(
    *,
    grievance_id: str,
    citizen_id: Optional[str] = None,
    subject: str,
    message_preview: str,
    masked: bool = False,
    attachment_keys: Optional[Sequence[str]] = None,
) -> None:
    """Fire-and-forget personalized WhatsApp notification (text + signed images) to the owning citizen."""
    if not is_whatsapp_configured():
        return

    img_keys = [] if masked else [Path(str(k or "")).name for k in (attachment_keys or []) if k]

    async def _send() -> None:
        ctx = await _resolve_owner_whatsapp_context(grievance_id, citizen_id=citizen_id)
        blind_idx = ctx.get("phone_hmac")
        wa_addr = ctx.get("wa_addr")
        if not wa_addr:
            return
        if blind_idx:
            binding = await lookup_whatsapp_binding(blind_idx)
            if binding is not None and not binding[1]:
                # Citizen explicitly sent STOP / opted out
                return

        safe_preview = (
            f"Protected grievance {grievance_id} update recorded. Open NewNivaran Tracker with your Ticket ID."
            if masked
            else message_preview[:300]
        )
        media_urls: List[str] = []
        for k in img_keys:
            signed_url = build_signed_media_url(k)
            if signed_url:
                media_urls.append(signed_url)
            if len(media_urls) >= 4:
                break

        mode = whatsapp_mode()
        status_tpl = (settings.TWILIO_WHATSAPP_STATUS_CONTENT_SID or "").strip()
        if status_tpl:
            ok, reason, _ = await send_whatsapp_message(
                wa_addr,
                content_sid=status_tpl,
                content_variables={
                    "1": str(grievance_id),
                    "2": str(subject)[:120],
                    "3": safe_preview[:240],
                },
                media_urls=media_urls or None,
            )
            if ok:
                return
            if reason == "sandbox_join_required":
                return

        greeting = _wa_personalized_greeting(str(ctx.get("lang") or "en"), str(ctx.get("name") or ""), masked)
        meta_parts = [p for p in (ctx.get("dept"), ctx.get("taluka"), ctx.get("status")) if p]
        meta_line = f"\n🏛️ {' • '.join(meta_parts)}" if (meta_parts and not masked) else ""
        body = (
            f"🏛️ *NewNivaran (Nanded) • {grievance_id}*\n"
            f"{greeting}\n"
            f"*{subject}*{meta_line}\n"
            f"{safe_preview}"
        )
        base_url = (settings.PUBLIC_BASE_URL or "").strip().rstrip("/")
        if base_url.startswith("https://"):
            body += f"\n🔗 Track live: {base_url}/track/{grievance_id}"
        body += "\n_Reply STATUS " + grievance_id + " or MENU anytime._"
        await send_whatsapp_message(wa_addr, body=body, media_urls=media_urls or None)

    try:
        loop = asyncio.get_running_loop()
        loop.create_task(_send())
    except RuntimeError:
        pass


def _is_allowed_twilio_media_url(media_url: str) -> bool:
    try:
        parsed = urlparse(media_url)
    except Exception:
        return False
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    return any(host == h or host.endswith(f".{h}") for h in _ALLOWED_TWILIO_MEDIA_HOSTS)


def _magic_detect_ext(data: bytes, fallback_mime: str) -> Tuple[str, str, str]:
    """Verify media magic bytes safely; returns (ext, content_type, media_type)."""
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg", "image/jpeg", "image"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png", "image/png", "image"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp", "image/webp", "image"
    if len(data) >= 12 and data[4:8] == b"ftyp":
        return ".mp4", "video/mp4", "video"
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return ".webm", "video/webm", "video"
    low = (fallback_mime or "").lower().split(";", 1)[0].strip()
    if low in _EXT_FROM_MIME:
        ext = _EXT_FROM_MIME[low]
        return ext, low, ("video" if low.startswith("video/") else "image")
    return "", "", ""


async def download_twilio_media_and_store(
    session: Any,
    media_url: str,
    content_type: str = "",
    *,
    grievance_id: Optional[str] = None,
    geo_tag: Optional[Dict[str, Any]] = None,
) -> Optional[str]:
    """Download incoming WhatsApp photo/video safely from Twilio and persist into MediaAsset DB."""
    from app.db.media_store import save_media_asset

    if not _is_allowed_twilio_media_url(media_url):
        logger.warning("Blocked non-Twilio media URL in WhatsApp webhook")
        return None
    auth = _twilio_rest_auth()
    try:
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
            resp = await client.get(media_url, auth=auth)
            if resp.status_code != 200:
                return None
            # Verify final host after redirect stays inside trusted Twilio/S3 CDN allowlist
            final_host = (resp.url.host or "").lower()
            if not (
                any(final_host == h or final_host.endswith(f".{h}") for h in _ALLOWED_TWILIO_MEDIA_HOSTS)
                or final_host.endswith(".amazonaws.com")
            ):
                logger.warning("Blocked unexpected redirect host for Twilio media: %s", final_host)
                return None
            raw_bytes = resp.content
            if not raw_bytes or len(raw_bytes) > _MAX_WA_MEDIA_BYTES:
                return None
            mime_hdr = resp.headers.get("content-type", content_type)
            ext, det_mime, media_type = _magic_detect_ext(raw_bytes, mime_hdr)
            if not ext:
                return None
            key = f"wa_{uuid.uuid4().hex[:14]}{ext}"
            await save_media_asset(
                session,
                attachment_key=key,
                content=raw_bytes,
                content_type=det_mime,
                media_type=media_type,
                uploader_role="CITIZEN",
                grievance_id=grievance_id,
                geo_tag=geo_tag,
            )
            return key
    except Exception as exc:
        logger.warning("Failed downloading Twilio WhatsApp media: %s", exc)
        return None


async def download_twilio_audio_bytes(
    media_url: str,
    content_type: str = "",
) -> Optional[Tuple[bytes, str]]:
    """Download incoming WhatsApp voice note safely from Twilio CDN for transcription."""
    if not _is_allowed_twilio_media_url(media_url):
        return None
    auth = _twilio_rest_auth()
    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get(media_url, auth=auth)
            if resp.status_code != 200:
                return None
            final_host = (resp.url.host or "").lower()
            if not (
                any(final_host == h or final_host.endswith(f".{h}") for h in _ALLOWED_TWILIO_MEDIA_HOSTS)
                or final_host.endswith(".amazonaws.com")
            ):
                return None
            raw = resp.content
            if not raw or len(raw) > 15 * 1024 * 1024:
                return None
            ct = (resp.headers.get("content-type") or content_type or "audio/ogg").split(";", 1)[0].strip().lower()
            ext = ".ogg" if "ogg" in ct else (".mp3" if "mpeg" in ct or "mp3" in ct else (".mp4" if "mp4" in ct or "m4a" in ct else ".webm"))
            return raw, f"wa_voice{ext}"
    except Exception as exc:
        logger.warning("Failed downloading Twilio audio: %s", exc)
        return None


async def load_whatsapp_session(session: Any, phone_hmac: str) -> Tuple[str, str, Dict[str, Any]]:
    """Load `(state, language, draft_payload)` decrypted strictly for this user's WhatsApp session."""
    if not phone_hmac:
        return "IDLE", "en", {}
    row = await session.get(WhatsAppSession, phone_hmac)
    if row is None:
        return "IDLE", "en", {}
    payload: Dict[str, Any] = {}
    if row.encrypted_state_b64 and row.nonce_b64:
        try:
            payload = decrypt_pii(row.encrypted_state_b64, row.nonce_b64)
            if not isinstance(payload, dict):
                payload = {}
        except Exception:
            payload = {}
    return str(row.state or "IDLE"), str(row.language or "en"), payload


async def save_whatsapp_session(
    session: Any,
    phone_hmac: str,
    *,
    state: str,
    language: str,
    payload: Optional[Dict[str, Any]] = None,
) -> None:
    """Persist AES-256-GCM encrypted interactive WhatsApp session & unfinished draft."""
    if not phone_hmac:
        return
    enc_b64, nonce_b64 = encrypt_pii(payload or {})
    row = await session.get(WhatsAppSession, phone_hmac)
    if row is None:
        row = WhatsAppSession(
            phone_hmac=phone_hmac,
            state=state[:32],
            language=language[:16],
            encrypted_state_b64=enc_b64,
            nonce_b64=nonce_b64,
            updated_at=utcnow(),
        )
    else:
        row.state = state[:32]
        row.language = language[:16]
        row.encrypted_state_b64 = enc_b64
        row.nonce_b64 = nonce_b64
        row.updated_at = utcnow()
    session.add(row)


def build_twiml_reply(message: str, media_urls: Optional[Sequence[str]] = None) -> str:
    """Return safe XML-escaped TwiML response (with optional signed Media attachments)."""
    safe_body = xml_escape(str(message or "")[:1520])
    media_xml = ""
    for m in (media_urls or [])[:3]:
        clean = str(m or "").strip()
        if clean.startswith("https://"):
            media_xml += f"<Media>{xml_escape(clean)}</Media>"
    return f'<?xml version="1.0" encoding="UTF-8"?><Response><Message><Body>{safe_body}</Body>{media_xml}</Message></Response>'
