"""Twilio WhatsApp API router: status, signed media proxy, citizen opt-in, and full 2-way bot webhook."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import Response as RawResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.media_store import get_media_asset_bytes, mime_for_key
from app.db.models import CitizenUser
from app.db.session import get_session, sqlite_write_lock
from app.security.auth import get_current_citizen
from app.security.pii_vault import compute_blind_index, decrypt_pii, encrypt_pii
from app.whatsapp_bot import handle_incoming_whatsapp_message
from app.whatsapp_client import (
    build_twiml_reply,
    extract_indian_mobile_from_wa,
    is_whatsapp_configured,
    masked_whatsapp_sender,
    normalize_whatsapp_address,
    store_whatsapp_binding,
    verify_media_token,
    verify_twilio_signature,
    whatsapp_join_deep_link,
    whatsapp_mode,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["WhatsApp Twilio"])


class WhatsAppOptInRequest(BaseModel):
    opted_in: bool = True


def _build_candidate_webhook_urls(request: Request) -> List[str]:
    urls: List[str] = [str(request.url)]
    proto = (request.headers.get("x-forwarded-proto") or "").split(",", 1)[0].strip()
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").split(",", 1)[0].strip()
    if proto and host:
        path_q = request.url.path + (f"?{request.url.query}" if request.url.query else "")
        urls.append(f"{proto}://{host}{path_q}")
    pub = (settings.PUBLIC_BASE_URL or "").strip().rstrip("/")
    if pub:
        path_q = request.url.path + (f"?{request.url.query}" if request.url.query else "")
        urls.append(f"{pub}{path_q}")
    return list(dict.fromkeys(urls))


@router.get("/api/v1/whatsapp/status")
async def get_whatsapp_integration_status() -> Dict[str, Any]:
    """Return safe Twilio WhatsApp integration metadata (never exposes SID or Secret)."""
    mode = whatsapp_mode()
    base = (settings.PUBLIC_BASE_URL or "").strip().rstrip("/")
    join_code = (settings.TWILIO_WHATSAPP_SANDBOX_JOIN_CODE or "").strip() if mode == "sandbox" else ""
    return {
        "configured": is_whatsapp_configured(),
        "mode": mode,
        "from_number_masked": masked_whatsapp_sender() or None,
        "join_code": join_code or None,
        "join_url": whatsapp_join_deep_link(),
        "template_otp_ready": bool((settings.TWILIO_WHATSAPP_OTP_CONTENT_SID or "").strip()),
        "template_status_ready": bool((settings.TWILIO_WHATSAPP_STATUS_CONTENT_SID or "").strip()),
        "signature_validation": bool(settings.TWILIO_WHATSAPP_VALIDATE_SIGNATURE),
        "two_way_enabled": True,
        "supported_languages": ["en", "mr", "hi", "hg", "mg"],
        "prescribed_tasks": [
            {"id": "1", "command": "NEW", "label": "File New Grievance (Draft + Voice/Photo/GPS)"},
            {"id": "2", "command": "MY", "label": "My Grievances Count & List"},
            {"id": "3", "command": "TRACK", "label": "Track Ticket, Updates & Repair Photos"},
            {"id": "4", "command": "DRAFT", "label": "Resume Unfinished Draft"},
            {"id": "5", "command": "ASK", "label": "Ask NIVA Assistant (5 Languages)"},
            {"id": "6", "command": "STATS", "label": "District Summary & Policy"},
            {"id": "7", "command": "LANG", "label": "Switch Language (EN/MR/HI/HG/MG)"},
            {"id": "8", "command": "OTP", "label": "Check Queued Registration OTP"},
        ],
        "webhook_url": f"{base}/api/v1/whatsapp/webhook" if base else "/api/v1/whatsapp/webhook",
    }


@router.get("/api/v1/whatsapp/media/{attachment_key}")
async def serve_signed_whatsapp_media(
    attachment_key: str,
    token: str = Query(..., min_length=16, max_length=256),
    session: AsyncSession = Depends(get_session),
) -> RawResponse:
    """Serve grievance evidence photos to Twilio servers ONLY via short-lived HMAC-signed URL."""
    clean_name = Path(str(attachment_key or "")).name
    if not clean_name or not verify_media_token(clean_name, token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or expired WhatsApp media token.")
    loaded = await get_media_asset_bytes(session, clean_name)
    if loaded is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found.")
    data, content_type, _geo, _mtype = loaded
    return RawResponse(
        content=data,
        media_type=content_type or mime_for_key(clean_name, "image/jpeg"),
        headers={"Cache-Control": "private, max-age=300"},
    )


@router.post("/api/v1/whatsapp/opt-in")
async def update_citizen_whatsapp_opt_in(
    body: WhatsAppOptInRequest,
    citizen: CitizenUser = Depends(get_current_citizen),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Allow the signed-in citizen to opt in or out of WhatsApp OTP/status alerts for their own mobile."""
    try:
        profile = decrypt_pii(citizen.encrypted_profile_b64, citizen.nonce_b64)
    except Exception:
        profile = {}
    raw_phone = str(profile.get("phone") or "").strip()
    if not raw_phone:
        raise HTTPException(status_code=400, detail="No verified mobile number found on your profile.")
    try:
        wa_addr = normalize_whatsapp_address(raw_phone)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    profile["whatsapp_alerts"] = bool(body.opted_in)
    enc_b64, nonce_b64 = encrypt_pii(profile)
    async with sqlite_write_lock():
        citizen.encrypted_profile_b64 = enc_b64
        citizen.nonce_b64 = nonce_b64
        session.add(citizen)
        await session.commit()
    await store_whatsapp_binding(
        citizen.phone_hmac,
        wa_addr,
        opted_in=bool(body.opted_in),
        mode=whatsapp_mode(),
    )
    return {
        "opted_in": bool(body.opted_in),
        "mode": whatsapp_mode(),
        "join_url": whatsapp_join_deep_link(),
        "join_code": (settings.TWILIO_WHATSAPP_SANDBOX_JOIN_CODE or "").strip() if whatsapp_mode() == "sandbox" else None,
    }


@router.api_route("/api/v1/whatsapp/webhook", methods=["POST", "GET"])
async def twilio_whatsapp_webhook(request: Request) -> Response:
    """Two-way Twilio WhatsApp bot (POST & GET TwiML): prescribed menu, 5-lang draft intake, tracking."""
    if request.method == "GET":
        params: Dict[str, Any] = {str(k): str(v) for k, v in request.query_params.items()}
    else:
        form = await request.form()
        params = {str(k): str(v) for k, v in form.multi_items()}

    sig_header = request.headers.get("X-Twilio-Signature", "")
    if settings.TWILIO_WHATSAPP_VALIDATE_SIGNATURE and (settings.TWILIO_AUTH_TOKEN or "").strip():
        candidates = _build_candidate_webhook_urls(request)
        if not verify_twilio_signature(candidates, params, sig_header):
            logger.warning("Rejected invalid Twilio webhook signature on %s", request.url.path)
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid Twilio signature.")

    from_raw = str(params.get("From") or "").strip()
    body_text = str(params.get("Body") or "").strip()
    try:
        num_media = max(0, min(4, int(params.get("NumMedia") or 0)))
    except ValueError:
        num_media = 0

    try:
        wa_addr = normalize_whatsapp_address(from_raw)
    except ValueError:
        return RawResponse(content=build_twiml_reply("Invalid WhatsApp sender number."), media_type="text/xml; charset=utf-8")

    indian_mobile = extract_indian_mobile_from_wa(wa_addr)
    phone_hmac = compute_blind_index(indian_mobile) if indian_mobile else compute_blind_index(wa_addr)
    profile_name = str(params.get("ProfileName") or "WhatsApp Citizen").strip() or "WhatsApp Citizen"

    reply_text, reply_media = await handle_incoming_whatsapp_message(
        wa_address=wa_addr,
        phone_hmac=phone_hmac,
        indian_mobile=indian_mobile,
        profile_name=profile_name,
        raw_body=body_text,
        num_media=num_media,
        params=params,
    )
    return RawResponse(content=build_twiml_reply(reply_text, media_urls=reply_media), media_type="text/xml; charset=utf-8")
