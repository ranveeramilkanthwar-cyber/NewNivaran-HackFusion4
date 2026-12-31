"""Security layer for NewNivaran (auth, ABAC, PII vault, prompt guard, SSRF, rate limit)."""

from app.security.auth import (
    OFFICER_COOKIE_NAME,
    create_access_token,
    decode_access_token,
    get_current_officer,
    get_optional_officer,
    hash_password,
    require_abac_case_access,
    verify_password,
)
from app.security.pii_vault import (
    decrypt_pii,
    encrypt_pii,
    generate_reporter_token,
    scrub_pii_text,
)
from app.security.prompt_guard import inspect_and_sanitize
from app.security.rate_limit import RateLimiterMiddleware
from app.security.ssrf_guard import sign_webhook_payload, validate_webhook_url

__all__ = [
    "OFFICER_COOKIE_NAME",
    "RateLimiterMiddleware",
    "create_access_token",
    "decode_access_token",
    "decrypt_pii",
    "encrypt_pii",
    "generate_reporter_token",
    "get_current_officer",
    "get_optional_officer",
    "hash_password",
    "inspect_and_sanitize",
    "require_abac_case_access",
    "scrub_pii_text",
    "sign_webhook_payload",
    "validate_webhook_url",
    "verify_password",
]
