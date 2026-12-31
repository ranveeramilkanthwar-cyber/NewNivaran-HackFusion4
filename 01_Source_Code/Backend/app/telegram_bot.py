"""Strict per-user Telegram Bot API integration for private OTPs and grievance notifications.

Security & Privacy Invariants:
1. NEVER uses a shared/default broadcast chat ID for OTPs or citizen grievance notifications.
2. Bindings map strictly 1-to-1: `HMAC(phone) -> AES-256-GCM({chat_id, tg_user_id})`.
3. Telegram contact linking requires `chat.type == 'private'` AND `contact.user_id == message.from.id`
   (or an authenticated Citizen session matching `phone_hmac`), preventing User B from claiming User A's number.
4. Notifications for a Grievance are resolved strictly via that Grievance's submitting CitizenUser / PIIVault owner.
"""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import httpx
from sqlmodel import select

from app.config import settings
import app.db.session as db_session
from app.db.models import CitizenUser, PIIVault, TelegramBinding, utcnow
from app.security.pii_vault import (
    compute_blind_index,
    decrypt_pii,
    encrypt_pii,
    validate_indian_mobile,
)

logger = logging.getLogger(__name__)

# L1 in-memory cache: blind_idx -> encrypted tuple / decrypted chat_id
_BLIND_TO_CHAT_ID: Dict[str, str] = {}
# Queued OTPs waiting for first-time citizens to tap "Verify My Mobile Number" in @Newnivaran_bot
# Maps blind_idx -> (otp_code, expires_at, masked_phone)
_PENDING_TELEGRAM_OTP: Dict[str, Tuple[str, float, str]] = {}
# Tracks blind indices whose queued/sent OTP was already delivered to private Telegram DM (never stores code)
_DELIVERED_OTP_BLINDS: Dict[str, float] = {}
_LAST_UPDATE_OFFSET: int = 0
_DETECTED_BOT_USERNAME: str = ""


def _prune_otp_queues() -> None:
    now = time.time()
    for k in [k for k, v in _PENDING_TELEGRAM_OTP.items() if v[1] < now]:
        _PENDING_TELEGRAM_OTP.pop(k, None)
    for k in [k for k, exp in _DELIVERED_OTP_BLINDS.items() if exp < now]:
        _DELIVERED_OTP_BLINDS.pop(k, None)


def queue_pending_otp(blind_idx: str, otp_code: str, expires_at: float, masked_phone: str) -> None:
    """Queue an OTP so the instant the citizen verifies their phone in @Newnivaran_bot it auto-sends."""
    if not blind_idx or not otp_code:
        return
    _prune_otp_queues()
    _DELIVERED_OTP_BLINDS.pop(blind_idx, None)
    _PENDING_TELEGRAM_OTP[blind_idx] = (otp_code, float(expires_at), masked_phone)


def mark_otp_delivered(blind_idx: str, expires_at: float) -> None:
    """Record that this blind index's current OTP has been delivered privately on Telegram."""
    if not blind_idx:
        return
    _prune_otp_queues()
    _DELIVERED_OTP_BLINDS[blind_idx] = float(expires_at)


def is_telegram_configured() -> bool:
    return bool((settings.TELEGRAM_BOT_TOKEN or "").strip())


def active_bot_username() -> str:
    return (
        (settings.TELEGRAM_BOT_USERNAME or "").strip().lstrip("@")
        or _DETECTED_BOT_USERNAME
    )


def bot_deep_link(start_param: Optional[str] = None) -> Optional[str]:
    uname = active_bot_username()
    if not uname:
        return None
    if start_param:
        return f"https://t.me/{uname}?start={start_param}"
    return f"https://t.me/{uname}"


async def ensure_bot_ready() -> None:
    """Resolve @username via /getMe and register Railway webhook when configured."""
    global _DETECTED_BOT_USERNAME
    token = (settings.TELEGRAM_BOT_TOKEN or "").strip()
    if not token:
        return
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            if not active_bot_username():
                me = await client.get(f"https://api.telegram.org/bot{token}/getMe")
                if me.status_code == 200 and me.json().get("ok"):
                    _DETECTED_BOT_USERNAME = str(me.json()["result"].get("username") or "").lstrip("@")
            base_url = (settings.PUBLIC_BASE_URL or "").strip().rstrip("/")
            if base_url.startswith("https://"):
                wh_payload: Dict[str, Any] = {
                    "url": f"{base_url}/api/v1/telegram/webhook",
                    "allowed_updates": ["message"],
                    "drop_pending_updates": False,
                }
                if (settings.TELEGRAM_WEBHOOK_SECRET or "").strip():
                    wh_payload["secret_token"] = settings.TELEGRAM_WEBHOOK_SECRET.strip()
                await client.post(f"https://api.telegram.org/bot{token}/setWebhook", json=wh_payload)
    except Exception as exc:
        logger.debug("Telegram bot init note: %s", exc)


async def _store_binding_for_blind(blind_idx: str, chat_id: str, tg_user_id: str = "") -> None:
    """Persist AES-256-GCM encrypted Telegram chat_id keyed solely by phone blind index."""
    clean_chat = str(chat_id).strip()
    if not blind_idx or not clean_chat:
        return
    _BLIND_TO_CHAT_ID[blind_idx] = clean_chat
    enc_b64, nonce_b64 = encrypt_pii({"chat_id": clean_chat, "tg_user_id": str(tg_user_id or clean_chat)})
    try:
        async with db_session.sqlite_write_lock():
            async with db_session.async_session_factory() as session:
                row = (
                    await session.exec(select(TelegramBinding).where(TelegramBinding.phone_hmac == blind_idx))
                ).first()
                if row is None:
                    row = TelegramBinding(
                        phone_hmac=blind_idx,
                        encrypted_chat_b64=enc_b64,
                        nonce_b64=nonce_b64,
                        updated_at=utcnow(),
                    )
                else:
                    row.encrypted_chat_b64 = enc_b64
                    row.nonce_b64 = nonce_b64
                    row.updated_at = utcnow()
                session.add(row)
                await session.commit()
    except Exception as exc:
        logger.warning("Could not persist TelegramBinding to DB (kept in L1): %s", exc)


async def _lookup_chat_id_by_blind(blind_idx: str) -> Optional[str]:
    """Fetch strictly THIS user's private Telegram chat_id by phone blind index (never falls back to anyone else)."""
    if not blind_idx:
        return None
    cached = _BLIND_TO_CHAT_ID.get(blind_idx)
    if cached:
        return cached
    try:
        async with db_session.async_session_factory() as session:
            row = (
                await session.exec(select(TelegramBinding).where(TelegramBinding.phone_hmac == blind_idx))
            ).first()
            if row is not None:
                data = decrypt_pii(row.encrypted_chat_b64, row.nonce_b64)
                cid = str(data.get("chat_id") or "").strip()
                if cid:
                    _BLIND_TO_CHAT_ID[blind_idx] = cid
                    return cid
    except Exception as exc:
        logger.debug("TelegramBinding lookup skipped: %s", exc)
    return None


async def link_phone_chat_verified(phone: str, chat_id: str, tg_user_id: str = "") -> str:
    """Bind a validated Indian mobile strictly to a private Telegram chat."""
    norm = validate_indian_mobile(phone)
    cid = str(chat_id or "").strip()
    if not cid or cid.startswith("-"):
        raise ValueError("Only private 1-to-1 Telegram chats are allowed.")
    blind_idx = compute_blind_index(norm)
    await _store_binding_for_blind(blind_idx, cid, tg_user_id=tg_user_id)
    return norm


async def _poll_contact_updates_for_blind(target_blind: str) -> Optional[str]:
    """When webhook secret isn't active, read getUpdates and bind only verified Telegram Contacts."""
    global _LAST_UPDATE_OFFSET
    token = (settings.TELEGRAM_BOT_TOKEN or "").strip()
    if not token or (settings.TELEGRAM_WEBHOOK_SECRET or "").strip():
        return None
    try:
        async with httpx.AsyncClient(timeout=3.5) as client:
            params: Dict[str, Any] = {"limit": 30, "timeout": 0}
            if _LAST_UPDATE_OFFSET:
                params["offset"] = _LAST_UPDATE_OFFSET
            resp = await client.get(f"https://api.telegram.org/bot{token}/getUpdates", params=params)
            if resp.status_code != 200:
                return None
            data = resp.json()
            if not data.get("ok"):
                return None
            for upd in data.get("result") or []:
                uid = int(upd.get("update_id") or 0)
                if uid >= _LAST_UPDATE_OFFSET:
                    _LAST_UPDATE_OFFSET = uid + 1
                await process_telegram_update(upd, send_reply=True)
    except Exception as exc:
        logger.debug("Telegram getUpdates skipped: %s", exc)
    return await _lookup_chat_id_by_blind(target_blind)


async def send_telegram_message(
    chat_id: str,
    text: str,
    *,
    reply_markup: Optional[Dict[str, Any]] = None,
) -> Tuple[bool, str]:
    token = (settings.TELEGRAM_BOT_TOKEN or "").strip()
    if not token or not chat_id:
        return False, "telegram_not_configured"
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload: Dict[str, Any] = {
        "chat_id": chat_id,
        "text": text[:3900],
        "disable_web_page_preview": True,
    }
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code == 200 and resp.json().get("ok"):
                return True, "delivered"
            return False, f"http_{resp.status_code}"
    except Exception as exc:
        logger.warning("Telegram sendMessage failed: %s", exc)
        return False, "send_error"


_PHOTO_MIME_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}
_MAX_TG_PHOTO_BYTES = 9 * 1024 * 1024


def _resolve_upload_image_paths(attachment_keys: Optional[Sequence[str]]) -> List[Path]:
    """Resolve existing safe upload image paths (JPG/PNG/WEBP <= 9MB, max 4 per alert)."""
    if not attachment_keys:
        return []
    upload_dir = settings.UPLOAD_DIR.resolve()
    out: List[Path] = []
    seen: set[str] = set()
    for raw_key in attachment_keys:
        name = Path(str(raw_key or "")).name
        if not name or name in seen:
            continue
        ext = Path(name).suffix.lower()
        if ext not in _PHOTO_MIME_TYPES:
            continue
        target = (upload_dir / name).resolve()
        if target.parent != upload_dir or not target.is_file():
            continue
        try:
            sz = target.stat().st_size
        except OSError:
            continue
        if sz <= 0 or sz > _MAX_TG_PHOTO_BYTES:
            continue
        seen.add(name)
        out.append(target)
        if len(out) >= 4:
            break
    return out


async def send_telegram_photo(
    chat_id: str,
    photo_path: Path,
    *,
    caption: str = "",
) -> Tuple[bool, str]:
    """Send an image file cleanly to a verified private Telegram user via /sendPhoto."""
    token = (settings.TELEGRAM_BOT_TOKEN or "").strip()
    if not token or not chat_id:
        return False, "telegram_not_configured"
    ext = photo_path.suffix.lower()
    mime = _PHOTO_MIME_TYPES.get(ext, "image/jpeg")
    try:
        img_bytes = photo_path.read_bytes()
    except OSError:
        return False, "file_unreadable"
    if not img_bytes or len(img_bytes) > _MAX_TG_PHOTO_BYTES:
        return False, "invalid_photo_size"
    url = f"https://api.telegram.org/bot{token}/sendPhoto"
    data: Dict[str, Any] = {"chat_id": chat_id}
    if caption:
        data["caption"] = caption[:1000]
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                url,
                data=data,
                files={"photo": (photo_path.name, img_bytes, mime)},
            )
            if resp.status_code == 200 and resp.json().get("ok"):
                return True, "delivered"
            return False, f"http_{resp.status_code}"
    except Exception as exc:
        logger.warning("Telegram sendPhoto failed: %s", exc)
        return False, "send_photo_error"


def is_telegram_gateway_configured() -> bool:
    return bool((settings.TELEGRAM_GATEWAY_TOKEN or "").strip())


async def send_otp_via_telegram_gateway(
    phone_norm: str,
    otp_code: str,
    ttl_seconds: int = 300,
) -> Tuple[bool, str]:
    """Send direct OTP verification code via official Telegram Gateway API (no /start needed)."""
    gw_token = (settings.TELEGRAM_GATEWAY_TOKEN or "").strip()
    if not gw_token:
        return False, "telegram_gateway_not_configured"
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                "https://gatewayapi.telegram.org/sendVerificationMessage",
                headers={"Authorization": f"Bearer {gw_token}"},
                json={
                    "phone_number": f"+91{phone_norm}",
                    "code": otp_code,
                    "ttl": max(60, min(int(ttl_seconds), 3600)),
                },
            )
            data = resp.json() if resp.status_code == 200 else {}
            if resp.status_code == 200 and data.get("ok"):
                return True, "telegram_gateway"
            return False, f"gateway_http_{resp.status_code}"
    except Exception as exc:
        logger.warning("Telegram Gateway OTP failed: %s", exc)
        return False, "telegram_gateway_error"


async def send_otp_via_telegram(phone_norm: str, otp_code: str) -> Tuple[bool, str]:
    """Send registration OTP EXCLUSIVELY to this exact phone via verified Telegram Bot DM or Gateway."""
    if not is_telegram_configured() and not is_telegram_gateway_configured():
        return False, "telegram_not_configured"
    blind_idx = compute_blind_index(phone_norm)
    chat_id = await _lookup_chat_id_by_blind(blind_idx)
    if not chat_id and is_telegram_configured():
        chat_id = await _poll_contact_updates_for_blind(blind_idx)
    if chat_id and is_telegram_configured():
        masked = f"+91 ******{phone_norm[-4:]}"
        msg = (
            f"NewNivaran Private OTP: {otp_code}\n"
            f"Verified Mobile: {masked}\n"
            "Valid for 5 minutes. Never share this code with anyone."
        )
        ok, reason = await send_telegram_message(chat_id, msg)
        return ok, ("delivered" if ok else reason)

    if is_telegram_gateway_configured():
        ok_gw, gw_reason = await send_otp_via_telegram_gateway(phone_norm, otp_code)
        if ok_gw:
            return True, gw_reason

    return False, "telegram_contact_not_linked"


async def process_telegram_update(update: Dict[str, Any], *, send_reply: bool = True) -> Dict[str, Any]:
    """Process private bot updates. Only Telegram-verified `contact` owned by `from.id` can bind a phone."""
    msg = update.get("message") or update.get("edited_message") or {}
    chat = msg.get("chat") or {}
    chat_type = str(chat.get("type") or "").lower()
    chat_id = str(chat.get("id") or "").strip()
    from_id = str((msg.get("from") or {}).get("id") or "").strip()

    # Enforce private 1-to-1 DM only (never groups or channels)
    if not chat_id or chat_type != "private":
        return {"linked": False, "reason": "private_chat_required"}

    contact = msg.get("contact")
    if isinstance(contact, dict) and contact.get("phone_number"):
        contact_uid = str(contact.get("user_id") or "").strip()
        if not contact_uid or contact_uid != from_id:
            if send_reply:
                await send_telegram_message(
                    chat_id,
                    "Security check failed: you must share your OWN Telegram contact card to receive OTPs.",
                )
            return {"linked": False, "reason": "contact_owner_mismatch"}

        try:
            norm = validate_indian_mobile(str(contact["phone_number"]))
        except ValueError:
            if send_reply:
                await send_telegram_message(
                    chat_id,
                    "Only genuine 10-digit Indian (+91) mobile numbers starting with 6, 7, 8, or 9 are supported.",
                )
            return {"linked": False, "reason": "invalid_indian_mobile"}

        blind_idx = compute_blind_index(norm)
        masked = f"+91 ******{norm[-4:]}"
        await _store_binding_for_blind(blind_idx, chat_id, tg_user_id=from_id)

        pending = _PENDING_TELEGRAM_OTP.pop(blind_idx, None)
        delivered_now = False
        now_ts = time.time()
        if pending and pending[1] > now_ts:
            p_code, p_exp, p_masked = pending
            if send_reply:
                await send_telegram_message(
                    chat_id,
                    f"Private verification linked for {masked}.\nOnly YOUR OTPs and ticket updates will arrive here.",
                    reply_markup={"remove_keyboard": True},
                )
            otp_msg = (
                f"NewNivaran Private OTP: {p_code}\n"
                f"Verified Mobile: {p_masked or masked}\n"
                "Valid for 5 minutes. Never share this code with anyone."
            )
            ok_otp, _ = await send_telegram_message(chat_id, otp_msg)
            if ok_otp:
                mark_otp_delivered(blind_idx, p_exp)
                delivered_now = True
        elif send_reply:
            await send_telegram_message(
                chat_id,
                f"Private verification linked for {masked}.\nNow return to NewNivaran and click Send OTP. Only YOUR OTPs and ticket updates will arrive here.",
                reply_markup={"remove_keyboard": True},
            )
        return {"linked": True, "masked_phone": masked, "otp_delivered": delivered_now}

    # Prompt user with Telegram native one-tap contact ownership verification button
    if send_reply:
        await send_telegram_message(
            chat_id,
            "Welcome to NewNivaran!\nTap 'Verify My Mobile Number' below so Telegram confirms your own phone number privately for OTPs and personal ticket updates.",
            reply_markup={
                "keyboard": [[{"text": "Verify My Mobile Number", "request_contact": True}]],
                "resize_keyboard": True,
                "one_time_keyboard": True,
            },
        )
    return {"linked": False, "reason": "awaiting_contact_share"}


async def lookup_chat_id_by_blind(phone_hmac: str) -> Optional[str]:
    """Public wrapper returning strictly this phone_hmac's private Telegram chat_id if bound."""
    return await _lookup_chat_id_by_blind(phone_hmac)


async def is_phone_linked_to_telegram(phone_hmac: str) -> bool:
    """Return True if this phone blind index already has an encrypted private Telegram chat."""
    if not phone_hmac:
        return False
    return bool(await _lookup_chat_id_by_blind(phone_hmac))


async def purge_all_user_telegram_data(
    session: Any,
    phone_hmac: str,
    *,
    raw_phone: str = "",
) -> Tuple[bool, Optional[str]]:
    """Delete ALL TelegramBinding rows matching this phone blind index, variants, OR Telegram chat_id/user_id."""
    from sqlalchemy import delete

    _prune_otp_queues()
    blinds_to_check: set[str] = {b for b in (phone_hmac,) if b}
    if raw_phone:
        digits = "".join(ch for ch in str(raw_phone) if ch.isdigit())
        ten = digits[-10:] if len(digits) >= 10 else digits
        for cand in {str(raw_phone).strip(), digits, ten, f"+91{ten}" if len(ten) == 10 else "", f"91{ten}" if len(ten) == 10 else "", f"0{ten}" if len(ten) == 10 else ""}:
            if cand:
                blinds_to_check.add(compute_blind_index(cand))

    matched_blinds: set[str] = set(blinds_to_check)
    target_chat_ids: set[str] = set()
    target_tg_uids: set[str] = set()
    for b in blinds_to_check:
        c = _BLIND_TO_CHAT_ID.pop(b, None)
        if c:
            target_chat_ids.add(str(c).strip())
        _PENDING_TELEGRAM_OTP.pop(b, None)
        _DELIVERED_OTP_BLINDS.pop(b, None)

    all_rows = list((await session.exec(select(TelegramBinding))).all())
    db_deleted = False
    for row in all_rows:
        try:
            data = decrypt_pii(row.encrypted_chat_b64, row.nonce_b64)
            cid = str(data.get("chat_id") or "").strip()
            uid = str(data.get("tg_user_id") or "").strip()
        except Exception:
            cid, uid = "", ""
        if row.phone_hmac in blinds_to_check:
            matched_blinds.add(row.phone_hmac)
            if cid:
                target_chat_ids.add(cid)
            if uid:
                target_tg_uids.add(uid)

    if target_chat_ids or target_tg_uids:
        for row in all_rows:
            try:
                data = decrypt_pii(row.encrypted_chat_b64, row.nonce_b64)
                cid = str(data.get("chat_id") or "").strip()
                uid = str(data.get("tg_user_id") or "").strip()
            except Exception:
                cid, uid = "", ""
            if (cid and cid in target_chat_ids) or (uid and uid in target_tg_uids):
                matched_blinds.add(row.phone_hmac)

    existing_pks = {row.phone_hmac for row in all_rows if row.phone_hmac in matched_blinds}
    for b in matched_blinds:
        _BLIND_TO_CHAT_ID.pop(b, None)
        _PENDING_TELEGRAM_OTP.pop(b, None)
        _DELIVERED_OTP_BLINDS.pop(b, None)
    if existing_pks:
        await session.exec(delete(TelegramBinding).where(TelegramBinding.phone_hmac.in_(list(existing_pks))))
        db_deleted = True

    first_chat = next(iter(target_chat_ids), None)
    return bool(db_deleted or target_chat_ids), first_chat


async def unlink_and_purge_user_telegram(
    phone_hmac: str,
    *,
    notify_user: bool = True,
    chat_id_override: Optional[str] = None,
) -> bool:
    """Delete ONLY this user's Telegram chat binding, pending OTPs, and optionally notify their private DM."""
    if not phone_hmac:
        return False
    _prune_otp_queues()
    chat_id = str(chat_id_override or "").strip() or await _lookup_chat_id_by_blind(phone_hmac)
    _BLIND_TO_CHAT_ID.pop(phone_hmac, None)
    _PENDING_TELEGRAM_OTP.pop(phone_hmac, None)
    _DELIVERED_OTP_BLINDS.pop(phone_hmac, None)
    removed_db = False
    try:
        async with db_session.sqlite_write_lock():
            async with db_session.async_session_factory() as session:
                purged, found_chat = await purge_all_user_telegram_data(session, phone_hmac)
                if found_chat and not chat_id:
                    chat_id = found_chat
                if purged:
                    await session.commit()
                    removed_db = True
    except Exception as exc:
        logger.warning("TelegramBinding deletion note: %s", exc)
    if notify_user and chat_id and is_telegram_configured():
        try:
            await send_telegram_message(
                chat_id,
                "Your NewNivaran citizen account and Telegram link have been deleted as requested. Register or sign in again anytime to reconnect.",
                reply_markup={"remove_keyboard": True},
            )
        except Exception:
            pass
    return bool(chat_id or removed_db)


async def check_otp_delivery_status(phone_norm: str) -> Dict[str, bool]:
    """Check (and opportunistically deliver queued OTP) for a phone verifying via @Newnivaran_bot."""
    _prune_otp_queues()
    blind_idx = compute_blind_index(phone_norm)
    chat_id = await _lookup_chat_id_by_blind(blind_idx)
    if not chat_id:
        chat_id = await _poll_contact_updates_for_blind(blind_idx)
    if chat_id and blind_idx in _PENDING_TELEGRAM_OTP:
        pending = _PENDING_TELEGRAM_OTP.pop(blind_idx, None)
        if pending and pending[1] > time.time():
            p_code, p_exp, p_masked = pending
            otp_msg = (
                f"NewNivaran Private OTP: {p_code}\n"
                f"Verified Mobile: {p_masked}\n"
                "Valid for 5 minutes. Never share this code with anyone."
            )
            ok_otp, _ = await send_telegram_message(chat_id, otp_msg)
            if ok_otp:
                mark_otp_delivered(blind_idx, p_exp)
    deliv_exp = _DELIVERED_OTP_BLINDS.get(blind_idx, 0.0)
    return {
        "telegram_linked": bool(chat_id),
        "otp_sent": bool(deliv_exp > time.time()),
    }


async def _resolve_owner_blind_for_grievance(
    grievance_id: str,
    citizen_id: Optional[str] = None,
) -> Optional[str]:
    """Find ONLY the owning citizen's phone blind index from CitizenUser or PIIVault."""
    try:
        async with db_session.async_session_factory() as session:
            if citizen_id:
                row = (
                    await session.exec(select(CitizenUser).where(CitizenUser.citizen_id == citizen_id))
                ).first()
                if row is not None and row.phone_hmac:
                    try:
                        p_data = decrypt_pii(row.encrypted_profile_b64, row.nonce_b64)
                        if p_data.get("telegram_alerts") is False:
                            return None
                    except Exception:
                        pass
                    return row.phone_hmac
            if grievance_id:
                vault = (
                    await session.exec(select(PIIVault).where(PIIVault.grievance_id == grievance_id))
                ).first()
                if vault is not None:
                    data = decrypt_pii(vault.encrypted_payload_b64, vault.nonce_b64)
                    raw_phone = str(data.get("reporter_phone") or "").strip()
                    if raw_phone:
                        try:
                            return compute_blind_index(validate_indian_mobile(raw_phone))
                        except ValueError:
                            pass
    except Exception as exc:
        logger.debug("Owner phone_hmac resolution skipped for %s: %s", grievance_id, exc)
    return None


def schedule_telegram_notification(
    *,
    grievance_id: str,
    citizen_id: Optional[str] = None,
    subject: str,
    message_preview: str,
    masked: bool = False,
    attachment_keys: Optional[Sequence[str]] = None,
) -> None:
    """Send grievance alert (message + images) strictly to the owning citizen's private Telegram chat."""
    if not is_telegram_configured():
        return

    img_keys = [] if masked else [Path(str(k or "")).name for k in (attachment_keys or []) if k]

    async def _send() -> None:
        from app.db.media_store import ensure_media_file_on_disk

        blind_idx = await _resolve_owner_blind_for_grievance(grievance_id, citizen_id=citizen_id)
        if not blind_idx:
            return
        chat_id = await _lookup_chat_id_by_blind(blind_idx)
        if not chat_id:
            return
        for key in img_keys:
            await ensure_media_file_on_disk(key)
        photo_paths = _resolve_upload_image_paths(img_keys)
        safe_preview = (
            f"Protected grievance {grievance_id} update recorded. Open NewNivaran Tracker with your Ticket ID to review privately."
            if masked
            else message_preview[:280]
        )
        body = f"NewNivaran • {grievance_id}\n{subject}\n{safe_preview}"
        await send_telegram_message(chat_id, body)
        for idx, img_path in enumerate(photo_paths):
            cap = f"NewNivaran • {grievance_id} — {subject}"[:240] if idx == 0 else f"{grievance_id} • Evidence Photo #{idx + 1}"
            await send_telegram_photo(chat_id, img_path, caption=cap)

    try:
        loop = asyncio.get_running_loop()
        loop.create_task(_send())
    except RuntimeError:
        pass
