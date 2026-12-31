"""AES-256-GCM PII Vault encryption, regex PII scrubbing, and anonymous reporter tokens."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import settings

# Order matters: scrub 12-digit ID numbers before 10-digit phone numbers.
_ID_12_PATTERN = re.compile(r"(?<!\d)\d{4}[-\s]?\d{4}[-\s]?\d{4}(?!\d)")
_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_INDIAN_PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:(?:\+91|91|0)[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"
)


def encrypt_pii(payload: dict[str, Any]) -> tuple[str, str]:
    """Encrypt a PII dictionary using AES-256-GCM; returns (ciphertext_b64, nonce_b64)."""
    nonce = os.urandom(12)
    plaintext = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ciphertext = AESGCM(settings.resolved_vault_key).encrypt(nonce, plaintext, None)
    return (
        base64.b64encode(ciphertext).decode("ascii"),
        base64.b64encode(nonce).decode("ascii"),
    )


def decrypt_pii(encrypted_b64: str, nonce_b64: str) -> dict[str, Any]:
    """Decrypt an AES-256-GCM encrypted PII payload back into a dictionary."""
    ciphertext = base64.b64decode(encrypted_b64.encode("ascii"))
    nonce = base64.b64decode(nonce_b64.encode("ascii"))
    plaintext = AESGCM(settings.resolved_vault_key).decrypt(nonce, ciphertext, None)
    return json.loads(plaintext.decode("utf-8"))


def scrub_pii_text(text: str) -> tuple[str, dict[str, Any]]:
    """Scrub emails, 12-digit ID numbers, and Indian phone numbers from complaint text."""
    if not text:
        return "", {"phones": [], "emails": [], "id_numbers": [], "pii_detected": False}

    emails: list[str] = []
    id_numbers: list[str] = []
    phones: list[str] = []

    def _replace_email(match: re.Match[str]) -> str:
        emails.append(match.group(0))
        return "[REDACTED_EMAIL]"

    def _replace_id(match: re.Match[str]) -> str:
        id_numbers.append(match.group(0))
        return "[REDACTED_ID]"

    def _replace_phone(match: re.Match[str]) -> str:
        phones.append(match.group(0))
        return "[REDACTED_PHONE]"

    scrubbed = _EMAIL_PATTERN.sub(_replace_email, text)
    scrubbed = _ID_12_PATTERN.sub(_replace_id, scrubbed)
    scrubbed = _INDIAN_PHONE_PATTERN.sub(_replace_phone, scrubbed)

    extracted = {
        "phones": phones,
        "emails": emails,
        "id_numbers": id_numbers,
        "pii_detected": bool(phones or emails or id_numbers),
    }
    return scrubbed, extracted


def generate_reporter_token() -> str:
    """Generate a non-identifying anonymous reporter token such as ANON-9F3A21."""
    return f"ANON-{secrets.token_hex(3).upper()}"


def normalize_phone(phone: str) -> str:
    """Normalize an Indian phone number to its trailing 10 digits."""
    digits = re.sub(r"\D", "", phone or "")
    return digits[-10:] if len(digits) >= 10 else digits


_KNOWN_DUMMY_PHONES = {
    "9876543210",
    "6789012345",
    "7890123456",
    "8901234567",
    "9012345678",
    "9000000001",
    "9876501234",
    "6123456789",
    "7123456789",
    "8123456789",
    "9123456789",
}


def validate_indian_mobile(phone: str) -> str:
    """Strictly validate a genuine 10-digit Indian mobile number (+91 / 6-9 series, non-random)."""
    raw = (phone or "").strip()
    if not raw:
        raise ValueError("Enter your 10-digit Indian mobile number.")

    compact = re.sub(r"[\s().-]", "", raw)
    if compact.startswith("+") and not compact.startswith("+91"):
        raise ValueError("Only Indian (+91) mobile numbers are allowed.")
    if compact.startswith("00") and not compact.startswith("0091"):
        raise ValueError("Only Indian (+91) mobile numbers are allowed.")

    digits = re.sub(r"\D", "", compact)
    if len(digits) == 10:
        cand = digits
    elif len(digits) == 11 and digits.startswith("0"):
        cand = digits[1:]
    elif len(digits) == 12 and digits.startswith("91"):
        cand = digits[2:]
    elif len(digits) == 14 and digits.startswith("0091"):
        cand = digits[4:]
    else:
        raise ValueError("Enter a valid 10-digit Indian mobile number (+91).")

    if not re.fullmatch(r"[6-9]\d{9}", cand):
        raise ValueError("Indian mobile numbers must be 10 digits starting with 6, 7, 8, or 9.")

    if len(set(cand)) <= 2:
        raise ValueError("Random or repeated mobile digits (e.g. 9999999999, 9090909090) are not allowed.")

    if re.search(r"(\d)\1{5,}", cand):
        raise ValueError("Invalid mobile number: too many consecutive identical digits.")

    if cand in _KNOWN_DUMMY_PHONES or cand[:5] == cand[5:]:
        raise ValueError("Invalid or dummy sequential mobile number. Enter your real Indian number.")

    return cand


def compute_blind_index(value: str) -> str:
    """Compute keyed HMAC-SHA256 blind index so phone lookups avoid plaintext storage."""
    normalized = (value or "").strip().lower().encode("utf-8")
    return hmac.new(settings.resolved_vault_key, normalized, hashlib.sha256).hexdigest()
