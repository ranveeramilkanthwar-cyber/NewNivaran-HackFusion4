"""Authentication (Argon2id + JWT) and ABAC case access enforcement."""

from __future__ import annotations

import asyncio
import base64
from collections import OrderedDict, deque
from datetime import datetime, timedelta, timezone
import gc
import hashlib
import hmac
import secrets
import threading
import time
from typing import Any
import weakref

from argon2 import PasswordHasher
from argon2.exceptions import (
    HashingError,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from fastapi import Depends, HTTPException, Request, status
import jwt
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.config import settings
import app.db.session as db_session
from app.db.models import CitizenUser, Grievance, OfficerUser
from app.db.session import get_session

OFFICER_COOKIE_NAME = "newnivaran_officer_token"
CITIZEN_COOKIE_NAME = "newnivaran_citizen_token"
_SENSITIVE_PRIVILEGED_ROLES = frozenset({"SUPERVISOR", "NODAL_ADMIN", "SENSITIVE_LIAISON"})
_FAILED_LOGINS: OrderedDict[str, deque[float]] = OrderedDict()
_MAX_FAILED_LOGIN_KEYS = 50000
_LOGIN_WINDOW_SEC = 300.0
_LOGIN_MAX_FAILURES = 6
# OWASP Argon2id profile (19 MiB), with serialized 4 MiB / 1 MiB fallbacks under tight OS pagefile limits.
_password_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
_fallback_hasher = PasswordHasher(time_cost=3, memory_cost=4096, parallelism=1)
_emergency_hasher = PasswordHasher(time_cost=4, memory_cost=1024, parallelism=1)
_VERIFY_RETRY_LOCK = threading.Lock()
_ARGON2_SEMAPHORES: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = (
    weakref.WeakKeyDictionary()
)


def _get_argon2_semaphore() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    sem = _ARGON2_SEMAPHORES.get(loop)
    if sem is None:
        sem = asyncio.Semaphore(max(1, settings.ARGON2_MAX_CONCURRENT))
        _ARGON2_SEMAPHORES[loop] = sem
    return sem


def extract_client_ip(request: Request | None) -> str:
    """Resolve real client IP behind Cloudflare/reverse-proxy headers cleanly."""
    if request is None:
        return "unknown"
    cf_ip = (request.headers.get("cf-connecting-ip") or "").strip()
    if cf_ip:
        return cf_ip
    xff = (request.headers.get("x-forwarded-for") or "").strip()
    if xff:
        return xff.split(",")[0].strip() or "unknown"
    return request.client.host if request.client and request.client.host else "unknown"


def _pbkdf2_hash(password: str, iterations: int = 310000) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return (
        f"pbkdf2_sha256${iterations}$"
        f"{base64.urlsafe_b64encode(salt).decode('ascii')}$"
        f"{base64.urlsafe_b64encode(dk).decode('ascii')}"
    )


def _pbkdf2_verify(plain: str, hashed: str) -> bool:
    parts = hashed.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iterations = int(parts[1])
        salt = base64.urlsafe_b64decode(parts[2].encode("ascii"))
        expected = base64.urlsafe_b64decode(parts[3].encode("ascii"))
    except Exception:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id with serialized and zero-alloc fallbacks."""
    try:
        return _password_hasher.hash(password)
    except HashingError:
        with _VERIFY_RETRY_LOCK:
            gc.collect()
            time.sleep(0.02)
            try:
                return _fallback_hasher.hash(password)
            except HashingError:
                try:
                    return _emergency_hasher.hash(password)
                except HashingError:
                    return _pbkdf2_hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plaintext password against an Argon2id (or fallback PBKDF2-SHA256) hash."""
    if not plain or not hashed:
        return False
    if hashed.startswith("pbkdf2_sha256$"):
        return _pbkdf2_verify(plain, hashed)
    try:
        return bool(_password_hasher.verify(hashed, plain))
    except (VerifyMismatchError, InvalidHashError):
        return False
    except VerificationError:
        # Retry once serialized if transient OS memory allocation pressure hit concurrent Argon2 calls.
        with _VERIFY_RETRY_LOCK:
            gc.collect()
            time.sleep(0.02)
            try:
                return bool(_password_hasher.verify(hashed, plain))
            except (VerifyMismatchError, VerificationError, InvalidHashError):
                return False


async def async_hash_password(password: str) -> str:
    """Offload memory-bound Argon2id hashing off the event loop under concurrency semaphore."""
    async with _get_argon2_semaphore():
        return await asyncio.to_thread(hash_password, password)


async def async_verify_password(plain: str, hashed: str) -> bool:
    """Offload Argon2id password verification off the event loop cleanly."""
    if not plain or not hashed:
        return False
    async with _get_argon2_semaphore():
        return await asyncio.to_thread(verify_password, plain, hashed)


def check_login_attempts(key: str) -> None:
    """Enforce brute-force lockout after repeated failed login attempts."""
    if not key:
        return
    now = time.monotonic()
    cutoff = now - _LOGIN_WINDOW_SEC
    bucket = _FAILED_LOGINS.get(key)
    if bucket is None:
        return
    while bucket and bucket[0] <= cutoff:
        bucket.popleft()
    if not bucket:
        _FAILED_LOGINS.pop(key, None)
        return
    _FAILED_LOGINS.move_to_end(key)
    if len(bucket) >= _LOGIN_MAX_FAILURES:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed sign-in attempts. Please wait 5 minutes before retrying.",
        )


def record_failed_login(key: str) -> None:
    if not key:
        return
    bucket = _FAILED_LOGINS.get(key)
    if bucket is None:
        bucket = deque()
        _FAILED_LOGINS[key] = bucket
    bucket.append(time.monotonic())
    _FAILED_LOGINS.move_to_end(key)
    while len(_FAILED_LOGINS) > _MAX_FAILED_LOGIN_KEYS:
        _FAILED_LOGINS.popitem(last=False)


def clear_login_failures(key: str) -> None:
    if key:
        _FAILED_LOGINS.pop(key, None)


def create_access_token(
    data: dict[str, Any],
    expires_minutes: int | None = None,
    *,
    token_type: str = "officer",
) -> str:
    """Create a signed JWT access token bound cleanly to token_type ('officer' | 'citizen')."""
    payload = dict(data)
    now = datetime.now(timezone.utc)
    ttl = expires_minutes if expires_minutes is not None else settings.JWT_EXPIRE_MINUTES
    payload.setdefault("token_type", token_type)
    payload.setdefault("iat", now)
    payload["exp"] = now + timedelta(minutes=ttl)
    return jwt.encode(payload, settings.APP_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str, expected_type: str | None = "officer") -> dict[str, Any]:
    """Decode and validate a JWT access token; enforces role token_type separation."""
    try:
        payload = jwt.decode(
            token,
            settings.APP_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        if not isinstance(payload, dict):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
                headers={"WWW-Authenticate": "Bearer"},
            )
        actual_type = payload.get("token_type", "officer")
        if expected_type and actual_type != expected_type:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token type mismatch for requested route",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return payload
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def _extract_bearer_or_cookie_token(request: Request) -> str | None:
    """Extract JWT from Authorization Bearer header or officer session cookie."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            return token
    cookie_token = request.cookies.get(OFFICER_COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip()
    return None


async def _resolve_officer_from_token(token: str, session: AsyncSession) -> OfficerUser:
    """Decode token and fetch active OfficerUser from database."""
    payload = decode_access_token(token)
    subject = payload.get("sub") or payload.get("user_id") or payload.get("email")
    if not subject:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject claim",
            headers={"WWW-Authenticate": "Bearer"},
        )

    stmt = select(OfficerUser).where(
        (OfficerUser.user_id == str(subject)) | (OfficerUser.email == str(subject))
    )
    result = await session.exec(stmt)
    officer = result.first()
    if officer is None or not officer.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Officer account not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return officer


async def get_current_officer(
    request: Request,
) -> OfficerUser:
    """FastAPI dependency requiring an authenticated officer via Bearer or cookie."""
    token = _extract_bearer_or_cookie_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Officer authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    async with db_session.async_session_factory() as session:
        return await _resolve_officer_from_token(token, session)


async def get_optional_officer(
    request: Request,
) -> OfficerUser | None:
    """FastAPI dependency returning the authenticated officer, or None without hitting DB for anon traffic."""
    token = _extract_bearer_or_cookie_token(request)
    if not token:
        return None
    try:
        async with db_session.async_session_factory() as session:
            return await _resolve_officer_from_token(token, session)
    except HTTPException:
        return None


def _extract_citizen_token(request: Request) -> str | None:
    cookie_token = request.cookies.get(CITIZEN_COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip()
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip() or None
    return None


_CITIZEN_AUTH_CACHE: dict[str, tuple[float, CitizenUser]] = {}
_CITIZEN_AUTH_CACHE_MAX = 20000
_CITIZEN_AUTH_TTL_SEC = 30.0


def evict_citizen_cache(citizen_id: str) -> None:
    """Remove all cached CitizenUser session entries for a deleted or modified citizen_id."""
    if not citizen_id:
        return
    suffix = f":{citizen_id}"
    for k in [key for key in list(_CITIZEN_AUTH_CACHE.keys()) if key.endswith(suffix)]:
        _CITIZEN_AUTH_CACHE.pop(k, None)


async def get_optional_citizen(
    request: Request,
) -> CitizenUser | None:
    """Return signed-in CitizenUser if a valid citizen token is present, without DB overhead for guests."""
    token = _extract_citizen_token(request)
    if not token:
        return None
    try:
        payload = decode_access_token(token, expected_type="citizen")
        sub = payload.get("sub")
        if not sub:
            return None
        cache_key = f"{settings.DATABASE_URL}:{sub}"
        now = time.monotonic()
        cached = _CITIZEN_AUTH_CACHE.get(cache_key)
        if cached is not None and cached[0] > now:
            return cached[1]
        async with db_session.async_session_factory() as session:
            citizen = await session.get(CitizenUser, str(sub))
            if citizen is None or not citizen.is_active:
                _CITIZEN_AUTH_CACHE.pop(cache_key, None)
                return None
            if len(_CITIZEN_AUTH_CACHE) >= _CITIZEN_AUTH_CACHE_MAX:
                _CITIZEN_AUTH_CACHE.pop(next(iter(_CITIZEN_AUTH_CACHE)), None)
            _CITIZEN_AUTH_CACHE[cache_key] = (now + _CITIZEN_AUTH_TTL_SEC, citizen)
            return citizen
    except HTTPException:
        return None


async def get_current_citizen(
    citizen: CitizenUser | None = Depends(get_optional_citizen),
) -> CitizenUser:
    if citizen is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Citizen authentication required",
        )
    return citizen


async def require_non_field_officer(
    officer: OfficerUser = Depends(get_current_officer),
) -> OfficerUser:
    """Block FIELD_WORKER accounts from officer/supervisor-only APIs."""
    if str(officer.role or "").upper() == "FIELD_WORKER":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Officer or supervisor privileges required.",
        )
    return officer


def require_abac_case_access(officer: OfficerUser, grievance: Grievance) -> None:
    """Enforce Attribute-Based Access Control (ABAC) for department, field crew & sensitive cases."""
    # Department officers and field workers cannot view cases outside their department (D020 has district rapid scope).
    if (
        officer.role in {"DEPT_OFFICER", "FIELD_WORKER"}
        and officer.department_id != "D020"
        and grievance.department_id
        and officer.department_id != grievance.department_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ABAC denied: access restricted to your assigned department.",
        )

    # Sensitive / identity-protected cases require either owning dept or privileged liaison/supervisor role.
    if grievance.sensitive:
        in_owning_dept = bool(
            grievance.department_id and officer.department_id == grievance.department_id
        )
        if not in_owning_dept and officer.role not in _SENSITIVE_PRIVILEGED_ROLES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="ABAC denied: sensitive case restricted to owning department or authorized liaison/supervisor.",
            )

    # Enforce taluka scoping when officer is restricted to specific talukas.
    allowed_raw = (officer.allowed_talukas or "ALL").strip()
    if allowed_raw and allowed_raw.upper() != "ALL" and grievance.broad_location_taluka:
        allowed_set = {t.strip().lower() for t in allowed_raw.split(",") if t.strip()}
        if grievance.broad_location_taluka.strip().lower() not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="ABAC denied: grievance taluka is outside your assigned jurisdiction.",
            )
