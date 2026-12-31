"""SSRF URL validation and HMAC-SHA256 webhook payload signing."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import socket
from urllib.parse import urlparse

from app.config import settings

_BLOCKED_METADATA_HOSTS = frozenset(
    {
        "169.254.169.254",
        "metadata.google.internal",
        "metadata.goog",
        "metadata.aws.internal",
    }
)


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def _is_host_allowlisted(hostname: str, allowed_hosts: list[str]) -> bool:
    for allowed in allowed_hosts:
        if hostname == allowed:
            return True
        if not _is_ip_literal(allowed) and hostname.endswith(f".{allowed}"):
            return True
    return False


def validate_webhook_url(url: str) -> bool:
    """Validate outbound webhook URL against SSRF, private IPs, and host allowlist."""
    if not url or not isinstance(url, str):
        return False

    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return False

    if parsed.scheme.lower() not in ("http", "https"):
        return False

    if not parsed.hostname:
        return False

    hostname = parsed.hostname.lower().strip(".")
    if not hostname or hostname in _BLOCKED_METADATA_HOSTS:
        return False

    # Allow explicitly configured hosts (e.g. localhost / 127.0.0.1 for local n8n demo),
    # while blocking external hostnames whose DNS resolves to private/internal IP ranges.
    allowed_hosts = settings.allowed_webhook_hosts_list
    if _is_host_allowlisted(hostname, allowed_hosts):
        if hostname in {"localhost", "127.0.0.1"}:
            if settings.APP_ENV != "production":
                return True
            return parsed.path.rstrip("/") == "/api/v1/webhooks/n8n-receiver"
        try:
            for info in socket.getaddrinfo(hostname, None):
                resolved_ip = ipaddress.ip_address(info[4][0])
                if (
                    resolved_ip.is_private
                    or resolved_ip.is_loopback
                    or resolved_ip.is_link_local
                    or resolved_ip.is_multicast
                    or resolved_ip.is_reserved
                    or resolved_ip.is_unspecified
                ):
                    return False
        except OSError:
            pass
        return True

    # Block private, loopback, link-local, multicast, reserved, or unspecified IP literals.
    try:
        ip_obj = ipaddress.ip_address(hostname)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            return False
    except ValueError:
        # Block localhost-style hostnames if not allowlisted.
        if hostname == "localhost" or hostname.endswith(".local"):
            return False

    # If an allowlist is configured, deny hosts outside the allowlist.
    if allowed_hosts:
        return False

    return True


def sign_webhook_payload(payload_bytes: bytes) -> str:
    """Compute hex-encoded HMAC-SHA256 signature for an outbound webhook payload."""
    data = payload_bytes.encode("utf-8") if isinstance(payload_bytes, str) else payload_bytes
    return hmac.new(
        settings.WEBHOOK_HMAC_SECRET.encode("utf-8"),
        data,
        hashlib.sha256,
    ).hexdigest()
