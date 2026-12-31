"""Pure ASGI proxy-aware, memory-bounded sliding-window rate limiter (Cluster Redis ready)."""

from __future__ import annotations

import asyncio
from collections import OrderedDict, deque
import json
import time
from typing import Any
import weakref

from app.config import settings

try:
    import redis.asyncio as aioredis
except ImportError:  # pragma: no cover
    aioredis = None  # type: ignore[assignment]

_BYPASS_PREFIXES = ("/static/", "/stitch-assets/", "/api/v1/map/tiles/")
_BYPASS_EXACT = frozenset({"/health", "/healthz", "/favicon.ico"})
_AUTH_PATHS = frozenset({"/api/v1/auth/login", "/api/v1/citizen/login", "/api/v1/citizen/register"})
_UPLOAD_PATHS = frozenset({"/api/v1/uploads/photo", "/api/v1/uploads/media", "/api/v1/intake/voice"})


def _extract_client_ip(headers: list[tuple[bytes, bytes]], client: Any) -> str:
    for name, val in headers:
        if name == b"cf-connecting-ip":
            v = val.decode("latin-1").strip()
            if v:
                return v
    for name, val in headers:
        if name == b"x-forwarded-for":
            first = val.decode("latin-1").split(",")[0].strip()
            if first:
                return first
    if client and isinstance(client, (tuple, list)) and client[0]:
        return str(client[0])
    return "unknown"


class RateLimiterMiddleware:
    """Zero-buffering pure ASGI rate limiter safe for SSE streams and 10M+ edge IPs."""

    def __init__(self, app: Any, max_requests_per_minute: int | None = None) -> None:
        self.app = app
        self.limit = (
            max_requests_per_minute
            if max_requests_per_minute is not None
            else settings.RATE_LIMIT_PER_MINUTE
        )
        self.window_seconds = 60.0
        self.max_buckets = max(1000, settings.RATE_LIMIT_MAX_BUCKETS)
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()
        self._loop_locks: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = (
            weakref.WeakKeyDictionary()
        )
        self._redis = (
            aioredis.from_url(settings.REDIS_URL.strip(), decode_responses=True)
            if settings.SCALE_MODE == "cluster" and settings.REDIS_URL.strip() and aioredis is not None
            else None
        )

    def _get_lock(self) -> asyncio.Lock:
        loop = asyncio.get_running_loop()
        lock = self._loop_locks.get(loop)
        if lock is None:
            lock = asyncio.Lock()
            self._loop_locks[loop] = lock
        return lock

    async def _check_limit(self, bucket_key: str, limit_override: int | None = None) -> tuple[bool, int]:
        eff_limit = limit_override if limit_override is not None else self.limit
        if self._redis is not None:
            try:
                bucket_min = int(time.time() // 60)
                rkey = f"rl:{bucket_key}:{bucket_min}"
                count = int(await self._redis.incr(rkey))
                if count == 1:
                    await self._redis.expire(rkey, 65)
                if count > eff_limit:
                    return False, 0
                return True, max(0, eff_limit - count)
            except Exception:
                pass

        now = time.monotonic()
        cutoff = now - self.window_seconds
        async with self._get_lock():
            bucket = self._buckets.get(bucket_key)
            if bucket is None:
                bucket = deque()
                self._buckets[bucket_key] = bucket
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= eff_limit:
                self._buckets.move_to_end(bucket_key)
                return False, 0
            bucket.append(now)
            self._buckets.move_to_end(bucket_key)
            remaining = max(0, eff_limit - len(bucket))

            # Strictly cap RAM under 10M+ distinct IP traffic
            if len(self._buckets) > self.max_buckets:
                for old_ip in list(self._buckets.keys())[:256]:
                    q = self._buckets[old_ip]
                    if not q or q[-1] <= cutoff:
                        self._buckets.pop(old_ip, None)
                while len(self._buckets) > self.max_buckets:
                    self._buckets.popitem(last=False)
            return True, remaining

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path in _BYPASS_EXACT or path.startswith(_BYPASS_PREFIXES) or not path.startswith("/api/"):
            await self.app(scope, receive, send)
            return

        client_ip = _extract_client_ip(scope.get("headers") or [], scope.get("client"))
        if settings.APP_ENV == "production" and path in _AUTH_PATHS:
            bucket_key, eff_limit = f"auth:{client_ip}", 30
        elif settings.APP_ENV == "production" and path in _UPLOAD_PATHS:
            bucket_key, eff_limit = f"upload:{client_ip}", 30
        else:
            bucket_key, eff_limit = client_ip, self.limit
        allowed, remaining = await self._check_limit(bucket_key, limit_override=eff_limit)
        if not allowed:
            body = json.dumps({"detail": "Rate limit exceeded. Please try again later."}).encode("utf-8")
            await send(
                {
                    "type": "http.response.start",
                    "status": 429,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("ascii")),
                        (b"x-ratelimit-remaining", b"0"),
                        (b"retry-after", b"60"),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        async def send_with_rl(message: dict[str, Any]) -> None:
            if message.get("type") == "http.response.start":
                headers = list(message.get("headers") or [])
                headers.append((b"x-ratelimit-remaining", str(remaining).encode("ascii")))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_rl)
