from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.api.common import (
    _scrub_nested_strings,
    call_maybe_async,
    extract_scrubbed_pii,
    safe_json_loads,
    safe_scrub_text,
    serialize_grievance_public,
    strip_pii_keys,
)
from app.config import settings
from app.telegram_bot import (
    bot_deep_link,
    check_otp_delivery_status,
    is_phone_linked_to_telegram,
    is_telegram_configured,
    link_phone_chat_verified,
    lookup_chat_id_by_blind,
    mark_otp_delivered,
    process_telegram_update,
    purge_all_user_telegram_data,
    queue_pending_otp,
    send_otp_via_telegram,
    unlink_and_purge_user_telegram,
)
from app.whatsapp_client import (
    has_wa_otp_delivered,
    is_phone_linked_to_whatsapp,
    is_whatsapp_configured,
    purge_all_user_whatsapp_data,
    queue_pending_wa_otp,
    send_otp_via_whatsapp,
    whatsapp_join_deep_link,
    whatsapp_mode,
)
from app.db.cache import invalidate_public_stats
from app.db.models import (
    AssistantChatMessage,
    CitizenDraft,
    CitizenUser,
    Grievance,
    MediaAsset,
    NotificationLog,
    PIIVault,
    WorkOrder,
    utcnow,
)
from app.db.repository import list_departments
from app.db.session import get_session, sqlite_write_lock
from app.db.vector_store import vector_store
from app.security.prompt_guard import inspect_and_sanitize
from app.security.auth import (
    CITIZEN_COOKIE_NAME,
    async_hash_password,
    async_verify_password,
    check_login_attempts,
    clear_login_failures,
    create_access_token,
    evict_citizen_cache,
    extract_client_ip,
    get_current_citizen,
    record_failed_login,
)
from app.security.pii_vault import (
    compute_blind_index,
    decrypt_pii,
    encrypt_pii,
    normalize_phone,
    validate_indian_mobile,
)

router = APIRouter(tags=["Citizen Auth & Encrypted Vault"])

# In-memory short-lived OTP verification store keyed by HMAC blind index of normalized 10-digit Indian phone
_OTP_CHALLENGES: Dict[str, Dict[str, Any]] = {}
_OTP_TTL_SECONDS = 300
_OTP_RESEND_COOLDOWN_SECONDS = 60
_OTP_MAX_ATTEMPTS = 5
_PHONE_TOKEN_TTL_SECONDS = 600


class CitizenOtpSendRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)


class CitizenOtpVerifyRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)
    otp: str = Field(..., min_length=4, max_length=10)


class CitizenRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=10, max_length=20)
    password: str = Field(..., min_length=6, max_length=128)
    taluka: str = Field(default="Nanded", max_length=64)
    preferred_language: str = Field(default="mr", max_length=8)
    is_senior: bool = False
    phone_verification_token: Optional[str] = Field(default=None, max_length=512)
    require_otp: bool = False


class CitizenLoginRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)
    password: str = Field(..., min_length=1, max_length=128)


class CitizenProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[str] = Field(default=None, max_length=160)
    taluka: Optional[str] = Field(default=None, max_length=64)
    ward: Optional[str] = Field(default=None, max_length=120)
    preferred_language: Optional[str] = Field(default=None, max_length=16)
    preferred_theme: Optional[str] = Field(default=None, max_length=32)
    telegram_alerts: Optional[bool] = None
    whatsapp_alerts: Optional[bool] = None
    is_senior: Optional[bool] = None


class CitizenPasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=6, max_length=128)


class CitizenDraftSaveRequest(BaseModel):
    draft_id: Optional[str] = Field(default=None, max_length=32)
    complaint_text: str = Field(..., min_length=2, max_length=5000)
    summary: str = Field(default="", max_length=1000)
    category_id: str = Field(default="", max_length=16)
    taluka: str = Field(default="Nanded", max_length=80)
    locality: str = Field(default="", max_length=120)
    attachment_keys: List[str] = Field(default_factory=list)


def _is_https_request(request: Request | None) -> bool:
    if request is None:
        return False
    proto = (request.headers.get("x-forwarded-proto") or "").strip().lower()
    return request.url.scheme == "https" or proto == "https"


def _set_citizen_cookie(response: Response, token: str, request: Request | None = None) -> None:
    response.set_cookie(
        key=CITIZEN_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=_is_https_request(request),
        max_age=settings.JWT_EXPIRE_MINUTES * 60,
        path="/",
    )


def _clear_citizen_cookie(response: Response, request: Request | None = None) -> None:
    response.delete_cookie(
        key=CITIZEN_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=_is_https_request(request),
    )


def _decrypt_citizen_profile(c: CitizenUser) -> Dict[str, Any]:
    try:
        profile = decrypt_pii(c.encrypted_profile_b64, c.nonce_b64)
    except Exception:
        profile = {"full_name": "Citizen", "phone": "", "taluka": "Nanded"}
    return {
        "citizen_id": c.citizen_id,
        "full_name": profile.get("full_name", "Citizen"),
        "phone": profile.get("phone", ""),
        "email": profile.get("email", ""),
        "taluka": profile.get("taluka", "Nanded"),
        "ward": profile.get("ward", ""),
        "preferred_language": c.preferred_language,
        "preferred_theme": profile.get("preferred_theme", "river"),
        "telegram_alerts": bool(profile.get("telegram_alerts", True)),
        "whatsapp_alerts": bool(profile.get("whatsapp_alerts", True)),
        "is_senior": bool(c.is_senior),
    }


def _issue_phone_verification_token(blind_idx: str) -> str:
    exp = int(time.time()) + _PHONE_TOKEN_TTL_SECONDS
    nonce = secrets.token_hex(8)
    body = f"pvv1:{blind_idx}:{exp}:{nonce}"
    sig = hmac.new(settings.resolved_vault_key, body.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{body}:{sig}"


def _verify_phone_verification_token(token: str, expected_blind_idx: str) -> bool:
    parts = (token or "").strip().split(":")
    if len(parts) != 5 or parts[0] != "pvv1":
        return False
    _ver, token_blind, exp_str, _nonce, sig = parts
    try:
        exp = int(exp_str)
    except ValueError:
        return False
    if exp < int(time.time()):
        return False
    body = f"pvv1:{token_blind}:{exp_str}:{_nonce}"
    expected_sig = hmac.new(settings.resolved_vault_key, body.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return False
    return hmac.compare_digest(token_blind, expected_blind_idx)


@router.post("/api/v1/citizen/register/send-otp")
async def send_citizen_registration_otp(
    body: CitizenOtpSendRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Validate genuine Indian mobile number and send a 6-digit OTP challenge for registration."""
    try:
        norm_phone = validate_indian_mobile(body.phone)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    blind_idx = compute_blind_index(norm_phone)
    existing = (
        await session.exec(select(CitizenUser).where(CitizenUser.phone_hmac == blind_idx))
    ).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account for this Indian mobile number already exists. Please sign in.",
        )

    client_ip = extract_client_ip(request)
    throttle_key = f"otp:{client_ip}:{blind_idx[:12]}"
    check_login_attempts(throttle_key)

    now = time.time()
    # Prune stale OTP records opportunistically
    for k in [k for k, v in _OTP_CHALLENGES.items() if v.get("expires_at", 0) < now]:
        _OTP_CHALLENGES.pop(k, None)

    prev_challenge = _OTP_CHALLENGES.get(blind_idx)
    if prev_challenge:
        prev_sent = float(prev_challenge.get("sent_at") or 0.0)
        elapsed = now - prev_sent
        if 0 <= elapsed < _OTP_RESEND_COOLDOWN_SECONDS:
            retry_after = max(1, int(_OTP_RESEND_COOLDOWN_SECONDS - elapsed + 0.999))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {retry_after}s before requesting a new OTP.",
                headers={"Retry-After": str(retry_after)},
            )

    code = f"{secrets.randbelow(900000) + 100000}"
    otp_digest = hmac.new(
        settings.resolved_vault_key,
        f"{blind_idx}:{code}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    _OTP_CHALLENGES[blind_idx] = {
        "otp_hash": otp_digest,
        "sent_at": now,
        "expires_at": now + _OTP_TTL_SECONDS,
        "attempts": 0,
    }

    masked = f"+91 ******{norm_phone[-4:]}"
    sms_webhook = os.getenv("SMS_WEBHOOK_URL", "").strip()
    tg_enabled = is_telegram_configured()
    wa_enabled = is_whatsapp_configured()
    bot_url = bot_deep_link("verify")
    wa_join_url = whatsapp_join_deep_link()
    wa_mode = whatsapp_mode()

    resp_payload: Dict[str, Any] = {
        "otp_sent": True,
        "masked_phone": masked,
        "expires_in_seconds": _OTP_TTL_SECONDS,
        "cooldown_seconds": _OTP_RESEND_COOLDOWN_SECONDS,
        "delivery_channel": "sandbox_sms_preview",
        "telegram_enabled": tg_enabled,
        "whatsapp_enabled": wa_enabled,
        "whatsapp_mode": wa_mode if wa_enabled else None,
        "whatsapp_join_url": wa_join_url if wa_enabled else None,
        "bot_url": bot_url,
    }

    wa_ok = False
    wa_reason = ""
    if wa_enabled:
        wa_ok, wa_reason = await send_otp_via_whatsapp(norm_phone, code, expires_minutes=max(1, _OTP_TTL_SECONDS // 60))
        resp_payload["whatsapp_sent"] = wa_ok
        resp_payload["whatsapp_reason"] = wa_reason
        if wa_ok:
            resp_payload["delivery_channel"] = "whatsapp_twilio"
            resp_payload["otp_sent"] = True
        else:
            # Queue so the moment user joins Twilio Sandbox / replies HI on WhatsApp, OTP flushes automatically
            queue_pending_wa_otp(blind_idx, code, now + _OTP_TTL_SECONDS, masked)
            resp_payload["otp_queued_for_whatsapp"] = True
            if wa_mode == "sandbox":
                resp_payload["whatsapp_join_code"] = (settings.TWILIO_WHATSAPP_SANDBOX_JOIN_CODE or "").strip() or None

    if tg_enabled:
        tg_ok, tg_reason = await send_otp_via_telegram(norm_phone, code)
        if tg_ok:
            mark_otp_delivered(blind_idx, now + _OTP_TTL_SECONDS)
            resp_payload["delivery_channel"] = "whatsapp_and_telegram" if wa_ok else "telegram_bot"
            resp_payload["telegram_sent"] = True
            return resp_payload
        if wa_ok:
            resp_payload["telegram_sent"] = False
            resp_payload["telegram_reason"] = tg_reason
            return resp_payload
        # Strictly private per-user delivery: queue OTP for auto-send the moment citizen verifies in Telegram
        queue_pending_otp(blind_idx, code, now + _OTP_TTL_SECONDS, masked)
        otp_bot_url = bot_deep_link("otp") or bot_url
        resp_payload["otp_sent"] = False
        resp_payload["telegram_sent"] = False
        resp_payload["needs_telegram_link"] = True
        resp_payload["otp_queued_for_telegram"] = True
        resp_payload["bot_url"] = otp_bot_url
        resp_payload["delivery_channel"] = "whatsapp_join_required" if wa_enabled else "telegram_link_required"
        resp_payload["telegram_reason"] = tg_reason
        resp_payload["message"] = (
            "Verify your number once via WhatsApp or @Newnivaran_bot on Telegram to receive OTP & ticket updates."
            if wa_enabled
            else "Verify your number once via @Newnivaran_bot on Telegram to receive OTP & ticket updates."
        )
        return resp_payload

    if wa_enabled:
        if wa_ok:
            return resp_payload
        resp_payload["otp_sent"] = False
        resp_payload["needs_whatsapp_join"] = (wa_reason == "sandbox_join_required")
        resp_payload["delivery_channel"] = "whatsapp_join_required" if wa_reason == "sandbox_join_required" else "whatsapp_pending"
        resp_payload["message"] = (
            "Send the Twilio Sandbox join message on WhatsApp once to receive your OTP automatically."
            if wa_reason == "sandbox_join_required"
            else f"WhatsApp OTP queued ({wa_reason}). Reply HI on WhatsApp to receive it instantly."
        )
        return resp_payload

    if sms_webhook:
        try:
            import httpx

            async with httpx.AsyncClient(timeout=4.0) as client:
                await client.post(
                    sms_webhook,
                    json={"to": f"+91{norm_phone}", "otp": code, "purpose": "NewNivaran Citizen Registration"},
                )
            resp_payload["delivery_channel"] = "sms_webhook"
        except Exception:
            resp_payload["demo_otp"] = code
    else:
        resp_payload["demo_otp"] = code
    return resp_payload


@router.get("/api/v1/citizen/register/otp-status")
async def check_citizen_registration_otp_status(phone: str) -> Dict[str, Any]:
    """Check whether the citizen's queued Telegram or WhatsApp registration OTP has been delivered privately."""
    try:
        norm_phone = validate_indian_mobile(phone)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    blind_idx = compute_blind_index(norm_phone)
    st = await check_otp_delivery_status(norm_phone)
    wa_sent = has_wa_otp_delivered(blind_idx)
    wa_linked = await is_phone_linked_to_whatsapp(blind_idx)
    return {
        "otp_sent": bool(st["otp_sent"] or wa_sent),
        "telegram_linked": bool(st["telegram_linked"]),
        "whatsapp_linked": bool(wa_linked),
        "whatsapp_sent": bool(wa_sent),
        "masked_phone": f"+91 ******{norm_phone[-4:]}",
        "bot_url": bot_deep_link("otp") or bot_deep_link("verify"),
        "whatsapp_join_url": whatsapp_join_deep_link() if is_whatsapp_configured() else None,
    }


@router.post("/api/v1/citizen/register/verify-otp")
async def verify_citizen_registration_otp(
    body: CitizenOtpVerifyRequest,
    request: Request,
) -> Dict[str, Any]:
    """Verify the 6-digit Indian mobile OTP and issue a signed verification token bound to this phone."""
    try:
        norm_phone = validate_indian_mobile(body.phone)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    blind_idx = compute_blind_index(norm_phone)
    challenge = _OTP_CHALLENGES.get(blind_idx)
    if not challenge or challenge.get("expires_at", 0) < time.time():
        _OTP_CHALLENGES.pop(blind_idx, None)
        raise HTTPException(status_code=400, detail="OTP expired or not requested. Click Send OTP first.")

    challenge["attempts"] = int(challenge.get("attempts", 0)) + 1
    if challenge["attempts"] > _OTP_MAX_ATTEMPTS:
        _OTP_CHALLENGES.pop(blind_idx, None)
        raise HTTPException(status_code=429, detail="Too many wrong OTP attempts. Please request a new OTP.")

    candidate_code = "".join(ch for ch in (body.otp or "") if ch.isdigit())
    if len(candidate_code) != 6:
        raise HTTPException(status_code=400, detail="Enter the 6-digit OTP sent to your mobile.")

    expected_digest = challenge["otp_hash"]
    actual_digest = hmac.new(
        settings.resolved_vault_key,
        f"{blind_idx}:{candidate_code}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(actual_digest, expected_digest):
        raise HTTPException(status_code=400, detail="Incorrect OTP code. Please check and retry.")

    _OTP_CHALLENGES.pop(blind_idx, None)
    clear_login_failures(f"otp:{extract_client_ip(request)}:{blind_idx[:12]}")
    return {
        "verified": True,
        "masked_phone": f"+91 ******{norm_phone[-4:]}",
        "phone_verification_token": _issue_phone_verification_token(blind_idx),
    }


@router.post("/api/v1/citizen/register", status_code=status.HTTP_201_CREATED)
async def register_citizen(
    body: CitizenRegisterRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Create an encrypted CitizenUser account (Indian Mobile validation + optional OTP + Argon2id + AES-256-GCM)."""
    try:
        norm_phone = validate_indian_mobile(body.phone)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    blind_idx = compute_blind_index(norm_phone)
    phone_verified = False
    if body.require_otp or body.phone_verification_token is not None:
        if not body.phone_verification_token or not _verify_phone_verification_token(
            body.phone_verification_token, blind_idx
        ):
            raise HTTPException(
                status_code=400,
                detail="Mobile OTP authentication required or expired. Please verify your Indian mobile OTP.",
            )
        phone_verified = True

    existing = (
        await session.exec(select(CitizenUser).where(CitizenUser.phone_hmac == blind_idx))
    ).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account for this mobile number already exists. Please sign in.",
        )

    raw_lang = body.preferred_language.strip().lower()
    if raw_lang in {"hg", "hl", "hinglish"}:
        lang = "hg"
    elif raw_lang in {"mg", "ml", "minglish"}:
        lang = "mg"
    elif raw_lang[:2] in {"mr", "hi", "en"}:
        lang = raw_lang[:2]
    else:
        lang = "mr"

    enc_b64, nonce_b64 = encrypt_pii(
        {
            "full_name": inspect_and_sanitize(body.full_name.strip())["sanitized_text"],
            "phone": norm_phone,
            "taluka": body.taluka.strip() or "Nanded",
            "phone_verified": phone_verified,
        }
    )
    citizen = CitizenUser(
        citizen_id=f"CIT-{uuid.uuid4().hex[:10].upper()}",
        phone_hmac=blind_idx,
        encrypted_profile_b64=enc_b64,
        nonce_b64=nonce_b64,
        password_hash=await async_hash_password(body.password),
        preferred_language=lang,
        is_senior=bool(body.is_senior),
        is_active=True,
    )
    session.add(citizen)
    await session.commit()
    await session.refresh(citizen)

    token = create_access_token({"sub": citizen.citizen_id}, token_type="citizen")
    _set_citizen_cookie(response, token, request)
    return {"citizen": _decrypt_citizen_profile(citizen), "token_type": "cookie"}


@router.post("/api/v1/citizen/login")
async def login_citizen(
    body: CitizenLoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Authenticate a citizen using HMAC phone lookup + Argon2id password + brute-force guard."""
    norm_phone = normalize_phone(body.phone)
    client_ip = extract_client_ip(request)
    throttle_key = f"cit:{client_ip}:{norm_phone}"
    check_login_attempts(throttle_key)

    blind_idx = compute_blind_index(norm_phone) if len(norm_phone) == 10 else ""
    citizen = (
        await session.exec(select(CitizenUser).where(CitizenUser.phone_hmac == blind_idx))
    ).first() if blind_idx else None

    if citizen is None or not citizen.is_active or not await async_verify_password(body.password, citizen.password_hash):
        record_failed_login(throttle_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid mobile number or password.",
        )

    clear_login_failures(throttle_key)
    token = create_access_token({"sub": citizen.citizen_id}, token_type="citizen")
    _set_citizen_cookie(response, token, request)
    return {"citizen": _decrypt_citizen_profile(citizen), "token_type": "cookie"}


@router.post("/api/v1/citizen/logout")
async def logout_citizen(request: Request, response: Response) -> Dict[str, str]:
    _clear_citizen_cookie(response, request)
    return {"status": "logged_out"}


@router.get("/api/v1/citizen/me")
async def get_citizen_me(
    citizen: CitizenUser = Depends(get_current_citizen),
) -> Dict[str, Any]:
    prof = _decrypt_citizen_profile(citizen)
    prof["telegram_linked"] = await is_phone_linked_to_telegram(citizen.phone_hmac)
    prof["telegram_bot_url"] = bot_deep_link("verify")
    prof["whatsapp_linked"] = await is_phone_linked_to_whatsapp(citizen.phone_hmac)
    prof["whatsapp_configured"] = is_whatsapp_configured()
    prof["whatsapp_mode"] = whatsapp_mode()
    prof["whatsapp_join_url"] = whatsapp_join_deep_link()
    return {"citizen": prof}


@router.patch("/api/v1/citizen/me")
async def update_citizen_me(
    body: CitizenProfileUpdateRequest,
    citizen: CitizenUser = Depends(get_current_citizen),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Update encrypted Citizen profile fields (name, email, taluka, ward, language, theme, Telegram alerts, senior flag)."""
    try:
        profile = decrypt_pii(citizen.encrypted_profile_b64, citizen.nonce_b64)
    except Exception:
        profile = {"full_name": "Citizen", "phone": "", "taluka": "Nanded"}

    if body.full_name is not None and body.full_name.strip():
        profile["full_name"] = inspect_and_sanitize(body.full_name.strip())["sanitized_text"]
    if body.email is not None:
        clean_email = inspect_and_sanitize(body.email.strip())["sanitized_text"][:160]
        profile["email"] = clean_email
    if body.taluka is not None and body.taluka.strip():
        profile["taluka"] = inspect_and_sanitize(body.taluka.strip())["sanitized_text"][:64]
    if body.ward is not None:
        profile["ward"] = inspect_and_sanitize(body.ward.strip())["sanitized_text"][:120]
    if body.preferred_theme is not None:
        raw_theme = body.preferred_theme.strip().lower()
        if raw_theme in {"river", "saffron", "midnight", "emerald-night"}:
            profile["preferred_theme"] = raw_theme
    if body.telegram_alerts is not None:
        profile["telegram_alerts"] = bool(body.telegram_alerts)
    if body.whatsapp_alerts is not None:
        profile["whatsapp_alerts"] = bool(body.whatsapp_alerts)

    if body.preferred_language is not None:
        raw_lang = body.preferred_language.strip().lower()
        if raw_lang in {"hg", "hl", "hinglish"}:
            citizen.preferred_language = "hg"
        elif raw_lang in {"mg", "ml", "minglish"}:
            citizen.preferred_language = "mg"
        elif raw_lang[:2] in {"mr", "hi", "en"}:
            citizen.preferred_language = raw_lang[:2]

    if body.is_senior is not None:
        citizen.is_senior = bool(body.is_senior)

    enc_b64, nonce_b64 = encrypt_pii(profile)
    citizen.encrypted_profile_b64 = enc_b64
    citizen.nonce_b64 = nonce_b64
    session.add(citizen)
    await session.commit()
    await session.refresh(citizen)
    prof = _decrypt_citizen_profile(citizen)
    prof["telegram_linked"] = await is_phone_linked_to_telegram(citizen.phone_hmac)
    prof["telegram_bot_url"] = bot_deep_link("verify")
    prof["whatsapp_linked"] = await is_phone_linked_to_whatsapp(citizen.phone_hmac)
    prof["whatsapp_configured"] = is_whatsapp_configured()
    prof["whatsapp_mode"] = whatsapp_mode()
    prof["whatsapp_join_url"] = whatsapp_join_deep_link()
    return {"citizen": prof}


@router.post("/api/v1/citizen/me/password")
async def change_citizen_password(
    body: CitizenPasswordChangeRequest,
    citizen: CitizenUser = Depends(get_current_citizen),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Verify current Argon2id password and update to a new hashed password."""
    if not await async_verify_password(body.current_password, citizen.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )
    citizen.password_hash = await async_hash_password(body.new_password)
    session.add(citizen)
    await session.commit()
    return {"updated": True}


@router.delete("/api/v1/citizen/me")
async def delete_citizen_account(
    request: Request,
    response: Response,
    citizen: CitizenUser = Depends(get_current_citizen),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Permanently delete citizen profile, drafts, PII vault, NIVA chat history & Telegram bot link while preserving grievances anonymized as Guest history."""
    cit_id = citizen.citizen_id
    phone_hmac = citizen.phone_hmac
    saved_chat_id = await lookup_chat_id_by_blind(phone_hmac)
    raw_phone = ""
    try:
        raw_phone = normalize_phone(str(_decrypt_citizen_profile(citizen).get("phone") or ""))
    except Exception:
        raw_phone = ""

    all_phone_blinds: set[str] = {b for b in (phone_hmac,) if b}
    if raw_phone and len(raw_phone) == 10:
        for cand in (raw_phone, f"+91{raw_phone}", f"91{raw_phone}", f"0{raw_phone}"):
            all_phone_blinds.add(compute_blind_index(cand))

    preserved_grievance_docs: List[Dict[str, Any]] = []
    preserved_media_keys: set[str] = set()
    draft_only_files: set[str] = set()
    all_cit_ids: List[str] = []
    preserved_gids: List[str] = []
    draft_count = 0
    tg_found_chat: Optional[str] = None
    tg_db_purged = False

    async with sqlite_write_lock():
        cit_rows = list(
            (
                await session.exec(
                    select(CitizenUser).where(
                        (CitizenUser.citizen_id == cit_id)
                        | (CitizenUser.phone_hmac.in_(list(all_phone_blinds)))
                    )
                )
            ).all()
        )
        if not cit_rows:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Citizen account not found.")

        all_cit_ids = [c.citizen_id for c in cit_rows]
        grv_rows = list(
            (await session.exec(select(Grievance).where(Grievance.citizen_id.in_(all_cit_ids)))).all()
        )
        grv_by_id: Dict[str, Grievance] = {g.grievance_id: g for g in grv_rows}

        pii_vault_ids_to_delete: set[str] = set()
        if grv_by_id:
            linked_vaults = list(
                (await session.exec(select(PIIVault).where(PIIVault.grievance_id.in_(list(grv_by_id.keys()))))).all()
            )
            for v in linked_vaults:
                pii_vault_ids_to_delete.add(v.vault_id)

        if raw_phone:
            all_vaults = list((await session.exec(select(PIIVault))).all())
            for v in all_vaults:
                if v.vault_id in pii_vault_ids_to_delete:
                    continue
                try:
                    v_data = decrypt_pii(v.encrypted_payload_b64, v.nonce_b64)
                    if normalize_phone(str(v_data.get("reporter_phone") or "")) == raw_phone:
                        parent_g = grv_by_id.get(v.grievance_id) or await session.get(Grievance, v.grievance_id)
                        if parent_g is None or parent_g.citizen_id is None or parent_g.citizen_id in all_cit_ids:
                            pii_vault_ids_to_delete.add(v.vault_id)
                            if parent_g is not None:
                                grv_by_id[parent_g.grievance_id] = parent_g
                except Exception:
                    continue

        preserved_gids = list(grv_by_id.keys())

        # Preserve every grievance in site history as anonymized Guest data (scrubbing ALL user PII, retaining media & audit records)
        for g in grv_by_id.values():
            g.citizen_id = None
            g.reporter_token = "GUEST-ANONYMOUS"
            scrubbed_complaint = extract_scrubbed_pii(safe_scrub_text(g.complaint_text or ""))[0]
            g.complaint_text = scrubbed_complaint or "Civic grievance archived as guest history."
            if g.translated_english_text:
                g.translated_english_text = extract_scrubbed_pii(safe_scrub_text(g.translated_english_text))[0]
            if g.ai_summary:
                g.ai_summary = extract_scrubbed_pii(safe_scrub_text(g.ai_summary))[0]
            if g.broad_location_locality:
                g.broad_location_locality = (
                    ""
                    if (g.sensitive or g.identity_hiding)
                    else extract_scrubbed_pii(g.broad_location_locality)[0]
                )

            draft_obj = safe_json_loads(g.structured_draft_json, {})
            if not isinstance(draft_obj, dict):
                draft_obj = {}
            draft_clean = _scrub_nested_strings(strip_pii_keys(draft_obj))
            if not isinstance(draft_clean, dict):
                draft_clean = {}
            draft_clean["guest_history"] = True
            draft_clean["former_citizen_deleted"] = True
            g.structured_draft_json = json.dumps(draft_clean, ensure_ascii=False)

            try:
                for k in json.loads(g.attachment_keys_json or "[]"):
                    if k:
                        preserved_media_keys.add(Path(str(k)).name)
            except Exception:
                pass

            session.add(g)
            preserved_grievance_docs.append(
                {
                    "grievance_id": g.grievance_id,
                    "complaint_text": g.complaint_text,
                    "translated_english_text": g.translated_english_text or "",
                    "category_id": g.category_id or "",
                    "category": g.category or "",
                    "subcategory": g.subcategory or "",
                    "department_id": g.department_id or "",
                    "broad_location_taluka": g.broad_location_taluka,
                    "broad_location_locality": g.broad_location_locality,
                    "status": g.status,
                    "resolution_text": g.resolution_text or "",
                    "resolution_actor": g.resolution_actor,
                    "citizen_feedback": g.citizen_feedback,
                    "priority": g.priority,
                    "sla_days": g.sla_days,
                    "sensitive": g.sensitive,
                    "identity_hiding": g.identity_hiding,
                    "submission_date": g.submission_date.isoformat() if g.submission_date else "",
                }
            )

        # Flush anonymized Guest updates before deleting CitizenUser / PIIVault / TelegramBinding
        await session.flush()

        if preserved_gids:
            await session.exec(
                update(NotificationLog)
                .where(NotificationLog.grievance_id.in_(preserved_gids))
                .values(recipient_masked="Guest Citizen")
            )

        if pii_vault_ids_to_delete:
            await session.exec(delete(PIIVault).where(PIIVault.vault_id.in_(list(pii_vault_ids_to_delete))))

        draft_rows = list(
            (await session.exec(select(CitizenDraft).where(CitizenDraft.citizen_id.in_(all_cit_ids)))).all()
        )
        draft_count = len(draft_rows)
        for dr in draft_rows:
            try:
                dec = decrypt_pii(dr.encrypted_draft_b64, dr.nonce_b64)
                for k in dec.get("attachment_keys") or []:
                    fname = Path(str(k)).name
                    if fname and fname not in preserved_media_keys:
                        draft_only_files.add(fname)
            except Exception:
                pass

        if draft_rows:
            await session.exec(delete(CitizenDraft).where(CitizenDraft.citizen_id.in_(all_cit_ids)))

        await session.exec(
            delete(AssistantChatMessage).where(
                AssistantChatMessage.owner_type == "CITIZEN",
                AssistantChatMessage.owner_id.in_(all_cit_ids),
            )
        )
        if draft_only_files:
            await session.exec(
                delete(MediaAsset).where(MediaAsset.attachment_key.in_(list(draft_only_files)))
            )

        tg_db_purged, tg_found_chat = await purge_all_user_telegram_data(
            session, phone_hmac, raw_phone=raw_phone
        )
        await purge_all_user_whatsapp_data(session, phone_hmac, raw_phone=raw_phone)

        await session.exec(
            delete(CitizenUser).where(
                (CitizenUser.citizen_id.in_(all_cit_ids))
                | (CitizenUser.phone_hmac.in_(list(all_phone_blinds)))
            )
        )
        await session.commit()

    # Keep vector search synced with anonymized guest text (without deleting historical grievance records)
    for doc in preserved_grievance_docs:
        try:
            vector_store.remove_grievances([doc["grievance_id"]], persist=False)
            vector_store.add_document(doc, persist=False)
        except Exception:
            pass

    # Delete ONLY abandoned draft-only files (never delete submitted grievance images/videos)
    if draft_only_files:
        upload_dir = settings.UPLOAD_DIR.resolve()
        for fname in draft_only_files:
            try:
                fp = (upload_dir / fname).resolve()
                if fp.parent == upload_dir and fp.exists():
                    fp.unlink()
                meta_fp = (upload_dir / f"{fname}.meta.json").resolve()
                if meta_fp.parent == upload_dir and meta_fp.exists():
                    meta_fp.unlink()
            except Exception:
                pass

    # Purge ONLY this user's Telegram binding, pending OTPs, rate-limit buckets, and auth session cache
    tg_purged = await unlink_and_purge_user_telegram(
        phone_hmac, notify_user=True, chat_id_override=(tg_found_chat or saved_chat_id)
    )
    tg_purged = bool(tg_purged or tg_db_purged)
    client_ip = extract_client_ip(request)
    for b_idx in all_phone_blinds:
        _OTP_CHALLENGES.pop(b_idx, None)
        clear_login_failures(f"otp:{client_ip}:{b_idx[:12]}")
    if raw_phone:
        clear_login_failures(f"cit:{client_ip}:{raw_phone}")
    for cid_item in all_cit_ids:
        evict_citizen_cache(cid_item)
    _clear_citizen_cookie(response, request)
    await invalidate_public_stats()

    return {
        "deleted": True,
        "preserved_guest_grievances": len(preserved_gids),
        "deleted_grievances": 0,
        "deleted_drafts": draft_count,
        "telegram_unlinked": tg_purged,
        "re_signin_required": True,
    }


@router.get("/api/v1/citizen/grievances")
async def list_my_citizen_grievances(
    citizen: CitizenUser = Depends(get_current_citizen),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Return grievances & decrypted personal drafts belonging solely to the signed-in citizen."""
    depts = await call_maybe_async(list_departments, session)
    dept_map = {d.department_id: d.department_name for d in depts}

    rows = list(
        (
            await session.exec(
                select(Grievance)
                .where(Grievance.citizen_id == citizen.citizen_id)
                .order_by(Grievance.submission_date.desc())
                .limit(50)
            )
        ).all()
    )
    draft_rows = list(
        (
            await session.exec(
                select(CitizenDraft)
                .where(CitizenDraft.citizen_id == citizen.citizen_id)
                .order_by(CitizenDraft.updated_at.desc())
                .limit(20)
            )
        ).all()
    )
    drafts: List[Dict[str, Any]] = []
    for dr in draft_rows:
        try:
            payload = decrypt_pii(dr.encrypted_draft_b64, dr.nonce_b64)
            drafts.append(
                {
                    "draft_id": dr.draft_id,
                    **payload,
                    "updated_at": dr.updated_at.isoformat() if dr.updated_at else None,
                }
            )
        except Exception:
            continue

    serialized_items = [
        serialize_grievance_public(g, department_name=dept_map.get(g.department_id or ""))
        for g in rows
    ]

    # Batch-sync latest work_status (including shared cluster WorkOrders) & media geo-tags in fast column-only queries
    gids = [str(item["grievance_id"]) for item in serialized_items if item.get("grievance_id")]
    igids = list({str(item["incident_group_id"]) for item in serialized_items if item.get("incident_group_id") and not item.get("pii_protected")})
    if gids:
        wo_cond = WorkOrder.grievance_id.in_(gids)
        if igids:
            wo_cond = wo_cond | WorkOrder.incident_group_id.in_(igids)
        wo_rows = (
            await session.execute(
                select(
                    WorkOrder.grievance_id,
                    WorkOrder.incident_group_id,
                    WorkOrder.work_status,
                    WorkOrder.assigned_worker_id,
                    WorkOrder.assigned_worker_name,
                )
                .where(wo_cond)
                .order_by(WorkOrder.updated_at.desc(), WorkOrder.created_at.desc())
            )
        ).all()
        latest_wo_by_gid: Dict[str, tuple[str, Optional[str], Optional[str]]] = {}
        latest_wo_by_grp: Dict[str, tuple[str, Optional[str], Optional[str]]] = {}
        _hidden_st = {"CLUSTER_PENDING_DISPATCH", "HELD_FRAUD_REVIEW", "HELD_SENSITIVE_REVIEW", "REJECTED_FRAUD"}
        for gid_val, grp_val, wo_st, wid, wname in wo_rows:
            st_upper = str(wo_st or "ASSIGNED").upper()
            info = (str(wo_st or "ASSIGNED"), wid, wname)
            is_act = st_upper not in _hidden_st
            if gid_val:
                prev_g = latest_wo_by_gid.get(str(gid_val))
                if prev_g is None or (is_act and str(prev_g[0]).upper() in _hidden_st):
                    latest_wo_by_gid[str(gid_val)] = info
            if grp_val:
                prev_c = latest_wo_by_grp.get(str(grp_val))
                prev_c_act = bool(prev_c is not None and str(prev_c[0]).upper() not in _hidden_st)
                if (
                    prev_c is None
                    or (is_act and not prev_c_act)
                    or (is_act == prev_c_act and wid and not prev_c[1])
                ):
                    latest_wo_by_grp[str(grp_val)] = info
        cluster_counts_by_grp: Dict[str, int] = {}
        if igids:
            from app.db.models import IncidentGroup

            ig_rows = (
                await session.execute(
                    select(IncidentGroup.incident_group_id, IncidentGroup.linked_ticket_count).where(
                        IncidentGroup.incident_group_id.in_(igids)
                    )
                )
            ).all()
            for cg_id, cnt in ig_rows:
                if cg_id:
                    cluster_counts_by_grp[str(cg_id)] = max(1, int(cnt or 1))
        for item in serialized_items:
            gid_val = str(item.get("grievance_id") or "")
            grp_val = str(item.get("incident_group_id") or "")
            if grp_val and not item.get("pii_protected"):
                tot_c = cluster_counts_by_grp.get(grp_val, 1)
                item["cluster_total_count"] = tot_c
                item["duplicate_count"] = max(0, tot_c - 1)
            picked = (
                latest_wo_by_grp.get(grp_val)
                if (grp_val and not item.get("pii_protected") and grp_val in latest_wo_by_grp)
                else latest_wo_by_gid.get(gid_val)
            )
            if picked:
                st_val, wid_val, wname_val = picked
                item["latest_work_status"] = st_val
                if not item.get("pii_protected"):
                    if wid_val:
                        item["assigned_worker_id"] = wid_val
                    if wname_val:
                        item["assigned_worker_name"] = wname_val
                if isinstance(item.get("structured_draft"), dict):
                    item["structured_draft"]["work_status"] = st_val
                    if not item.get("pii_protected") and wid_val:
                        item["structured_draft"]["assigned_worker_id"] = wid_val
                        item["structured_draft"]["assigned_worker_name"] = wname_val

    all_media_keys: List[str] = []
    seen_keys = set()
    for item in serialized_items:
        for k in item.get("attachment_keys") or []:
            ks = Path(str(k or "")).name
            if ks and ks not in seen_keys:
                seen_keys.add(ks)
                all_media_keys.append(ks)
        for fe in item.get("field_evidence") or []:
            ks = Path(str((fe or {}).get("key") or "")).name if isinstance(fe, dict) else ""
            if ks and ks not in seen_keys:
                seen_keys.add(ks)
                all_media_keys.append(ks)

    media_geo_map: Dict[str, Dict[str, Any]] = {}
    available_media_keys: List[str] = []
    available_set = set()
    if all_media_keys:
        meta_rows = (
            await session.execute(
                select(MediaAsset.attachment_key, MediaAsset.geo_tag_json).where(
                    MediaAsset.attachment_key.in_(all_media_keys)
                )
            )
        ).all()
        upload_dir = settings.UPLOAD_DIR.resolve()
        for m_key, geo_str in meta_rows:
            mk = str(m_key)
            available_set.add(mk)
            if geo_str:
                try:
                    loaded = json.loads(geo_str)
                    if isinstance(loaded, dict):
                        media_geo_map[mk] = loaded
                except Exception:
                    pass
        for ks in all_media_keys:
            disk_file = (upload_dir / ks).resolve()
            if disk_file.parent == upload_dir and disk_file.is_file():
                available_set.add(ks)
            if ks not in media_geo_map:
                meta_path = (upload_dir / f"{ks}.meta.json").resolve()
                if meta_path.parent == upload_dir and meta_path.is_file():
                    try:
                        loaded = json.loads(meta_path.read_text(encoding="utf-8"))
                        if isinstance(loaded, dict):
                            media_geo_map[ks] = loaded
                    except Exception:
                        pass
        available_media_keys = [k for k in all_media_keys if k in available_set]

    return {
        "items": serialized_items,
        "drafts": drafts,
        "media_geo_map": media_geo_map,
        "available_media_keys": available_media_keys,
    }


@router.post("/api/v1/citizen/drafts", status_code=status.HTTP_201_CREATED)
async def save_encrypted_citizen_draft(
    body: CitizenDraftSaveRequest,
    citizen: CitizenUser = Depends(get_current_citizen),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Upsert ONE AES-256-GCM encrypted complaint draft per chat/talk session."""
    enc_b64, nonce_b64 = encrypt_pii(
        {
            "complaint_text": body.complaint_text.strip(),
            "summary": inspect_and_sanitize(body.summary.strip())["sanitized_text"],
            "category_id": body.category_id.strip(),
            "taluka": body.taluka.strip() or "Nanded",
            "locality": inspect_and_sanitize(body.locality.strip())["sanitized_text"],
            "attachment_keys": list(body.attachment_keys or [])[:10],
        }
    )
    req_draft_id = (body.draft_id or "").strip().upper()
    if req_draft_id:
        existing = (
            await session.exec(
                select(CitizenDraft).where(
                    CitizenDraft.draft_id == req_draft_id,
                    CitizenDraft.citizen_id == citizen.citizen_id,
                )
            )
        ).first()
        if existing is not None:
            existing.encrypted_draft_b64 = enc_b64
            existing.nonce_b64 = nonce_b64
            existing.updated_at = utcnow()
            session.add(existing)
            await session.commit()
            return {"draft_id": existing.draft_id, "saved": True, "updated": True}

    draft = CitizenDraft(
        draft_id=f"DRAFT-{uuid.uuid4().hex[:8].upper()}",
        citizen_id=citizen.citizen_id,
        encrypted_draft_b64=enc_b64,
        nonce_b64=nonce_b64,
        updated_at=utcnow(),
    )
    session.add(draft)
    await session.commit()
    return {"draft_id": draft.draft_id, "saved": True, "updated": False}


@router.delete("/api/v1/citizen/drafts/{draft_id}")
async def delete_encrypted_citizen_draft(
    draft_id: str,
    citizen: CitizenUser = Depends(get_current_citizen),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Delete a saved draft once discarded or promoted to a submitted grievance."""
    clean_id = draft_id.strip().upper()
    existing = (
        await session.exec(
            select(CitizenDraft).where(
                CitizenDraft.draft_id == clean_id,
                CitizenDraft.citizen_id == citizen.citizen_id,
            )
        )
    ).first()
    if existing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found.")
    await session.delete(existing)
    await session.commit()
    return {"draft_id": clean_id, "deleted": True}


class TelegramLinkRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)
    chat_id: str = Field(..., min_length=3, max_length=64)


@router.get("/api/v1/telegram/status")
async def get_telegram_integration_status() -> Dict[str, Any]:
    """Return whether strict per-user Telegram Bot OTP and notifications are configured (never exposes token)."""
    from app.telegram_bot import active_bot_username

    uname = active_bot_username()
    return {
        "configured": is_telegram_configured(),
        "bot_username": uname or None,
        "bot_url": bot_deep_link("verify"),
        "strict_per_user_isolation": True,
    }


@router.post("/api/v1/telegram/link")
async def link_citizen_telegram_chat(
    body: TelegramLinkRequest,
    citizen: CitizenUser = Depends(get_current_citizen),
) -> Dict[str, Any]:
    """Bind ONLY the signed-in citizen's own verified Indian mobile to their private Telegram chat."""
    try:
        norm = validate_indian_mobile(body.phone)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not hmac.compare_digest(compute_blind_index(norm), citizen.phone_hmac):
        raise HTTPException(status_code=403, detail="Cannot bind a Telegram chat to another citizen's mobile number.")
    try:
        await link_phone_chat_verified(norm, body.chat_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"linked": True, "masked_phone": f"+91 ******{norm[-4:]}"}


@router.post("/api/v1/telegram/webhook")
async def telegram_bot_webhook(request: Request) -> Dict[str, Any]:
    """Receive Telegram Bot webhook updates (/start or mobile number messages) to link chats automatically."""
    expected_secret = (settings.TELEGRAM_WEBHOOK_SECRET or "").strip()
    if expected_secret:
        got_secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not hmac.compare_digest(got_secret, expected_secret):
            raise HTTPException(status_code=403, detail="Invalid Telegram webhook secret token.")
    try:
        payload = await request.json()
    except Exception:
        return {"ok": False}
    res = await process_telegram_update(payload if isinstance(payload, dict) else {}, send_reply=True)
    return {"ok": True, **res}
