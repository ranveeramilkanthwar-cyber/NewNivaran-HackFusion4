"""Hybrid bounded LRU+TTL in-memory + optional async Redis cache and H3 duplicate index."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from datetime import datetime, timezone
import hashlib
import json
import time
from typing import Any, Awaitable, Callable
import weakref

from app.config import settings

try:
    import redis.asyncio as aioredis
except ImportError:  # pragma: no cover - optional in local demo
    aioredis = None  # type: ignore[assignment]


class HybridCache:
    """Two-tier bounded cache with stampede protection for high-concurrency deployments."""

    def __init__(self, redis_url: str | None = None, max_items: int | None = None) -> None:
        url = (redis_url if redis_url is not None else settings.REDIS_URL).strip()
        self._redis = (
            aioredis.from_url(url, decode_responses=True)
            if url and aioredis is not None
            else None
        )
        self._max_items = max(16, max_items if max_items is not None else settings.CACHE_MAX_ITEMS)
        self._kv: OrderedDict[str, tuple[Any, float]] = OrderedDict()
        self._h3_index: OrderedDict[str, dict[str, float]] = OrderedDict()
        self._loop_locks: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = (
            weakref.WeakKeyDictionary()
        )
        self._inflight: weakref.WeakKeyDictionary[
            asyncio.AbstractEventLoop, dict[str, asyncio.Lock]
        ] = weakref.WeakKeyDictionary()

    def _get_lock(self) -> asyncio.Lock:
        loop = asyncio.get_running_loop()
        lock = self._loop_locks.get(loop)
        if lock is None:
            lock = asyncio.Lock()
            self._loop_locks[loop] = lock
        return lock

    def _get_inflight_lock(self, key: str) -> asyncio.Lock:
        loop = asyncio.get_running_loop()
        bucket = self._inflight.get(loop)
        if bucket is None:
            bucket = {}
            self._inflight[loop] = bucket
        lock = bucket.get(key)
        if lock is None:
            if len(bucket) > 4096:
                bucket.clear()
            lock = asyncio.Lock()
            bucket[key] = lock
        return lock

    async def get(self, key: str) -> Any | None:
        """Retrieve a cached value by key, returning None on miss or expiration."""
        if self._redis is not None:
            try:
                raw = await self._redis.get(key)
                if raw is not None:
                    return json.loads(raw)
            except Exception:
                pass

        async with self._get_lock():
            item = self._kv.get(key)
            if item is None:
                return None
            value, expires_at = item
            if expires_at <= time.time():
                self._kv.pop(key, None)
                return None
            self._kv.move_to_end(key)
            return value

    async def set(self, key: str, value: Any, ttl_seconds: int = 300) -> None:
        """Store a value under key with bounded LRU eviction and TTL in seconds."""
        expires_at = time.time() + ttl_seconds if ttl_seconds > 0 else float("inf")
        async with self._get_lock():
            self._kv[key] = (value, expires_at)
            self._kv.move_to_end(key)
            if len(self._kv) > self._max_items:
                now = time.time()
                expired_keys = [k for k, (_, exp) in list(self._kv.items())[:256] if exp <= now]
                for ek in expired_keys:
                    self._kv.pop(ek, None)
                while len(self._kv) > self._max_items:
                    self._kv.popitem(last=False)

        if self._redis is not None:
            try:
                serialized = json.dumps(value, default=str)
                if ttl_seconds > 0:
                    await self._redis.set(key, serialized, ex=ttl_seconds)
                else:
                    await self._redis.set(key, serialized)
            except Exception:
                pass

    async def get_or_set(
        self,
        key: str,
        factory: Callable[[], Awaitable[Any]],
        ttl_seconds: int = 30,
    ) -> Any:
        """Fetch from cache or execute factory once under per-key single-flight lock."""
        hit = await self.get(key)
        if hit is not None:
            return hit
        lock = self._get_inflight_lock(key)
        async with lock:
            hit = await self.get(key)
            if hit is not None:
                return hit
            val = await factory()
            await self.set(key, val, ttl_seconds=ttl_seconds)
            return val

    async def delete(self, key: str) -> None:
        """Delete a key from both local memory and Redis if configured."""
        async with self._get_lock():
            self._kv.pop(key, None)
        if self._redis is not None:
            try:
                await self._redis.delete(key)
            except Exception:
                pass

    @staticmethod
    def _to_epoch_seconds(ts: float | int | datetime | None) -> float:
        if ts is None:
            return time.time()
        if isinstance(ts, datetime):
            dt = ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)
            return dt.timestamp()
        return float(ts)

    @staticmethod
    def _h3_bucket_key(cell: str, category_id: str) -> str:
        return f"h3:{cell}:{category_id}"

    async def h3_add_ticket(
        self,
        cell: str,
        category_id: str,
        grievance_id: str,
        ts: float | int | datetime | None = None,
    ) -> None:
        """Index a grievance ticket into an H3 cell + category sorted temporal bucket."""
        if not cell or not category_id or not grievance_id:
            return
        score = self._to_epoch_seconds(ts)
        bucket_key = self._h3_bucket_key(cell, category_id)

        async with self._get_lock():
            bucket = self._h3_index.get(bucket_key)
            if bucket is None:
                bucket = {}
                self._h3_index[bucket_key] = bucket
            bucket[grievance_id] = score
            self._h3_index.move_to_end(bucket_key)
            while len(self._h3_index) > self._max_items:
                self._h3_index.popitem(last=False)

        if self._redis is not None:
            try:
                await self._redis.zadd(bucket_key, {grievance_id: score})
                ttl = max(3600, settings.DUPLICATE_WINDOW_HOURS * 3600)
                await self._redis.expire(bucket_key, ttl)
            except Exception:
                pass

    async def h3_recent_tickets(
        self,
        cell: str,
        category_id: str,
        window_hours: int = 72,
        now_ts: float | None = None,
    ) -> list[str]:
        """Return recent grievance IDs for an H3 cell + category within window_hours."""
        if not cell or not category_id:
            return []
        ref_ts = now_ts if now_ts is not None else time.time()
        cutoff = ref_ts - (max(0, window_hours) * 3600.0)
        bucket_key = self._h3_bucket_key(cell, category_id)

        if self._redis is not None:
            try:
                members = await self._redis.zrevrangebyscore(
                    bucket_key, max="+inf", min=cutoff
                )
                if members:
                    return list(members)
            except Exception:
                pass

        async with self._get_lock():
            bucket = self._h3_index.get(bucket_key)
            if not bucket:
                return []
            expired = [gid for gid, score in bucket.items() if score < cutoff]
            for gid in expired:
                bucket.pop(gid, None)
            if not bucket:
                self._h3_index.pop(bucket_key, None)
                return []
            self._h3_index.move_to_end(bucket_key)
            ordered = sorted(bucket.items(), key=lambda item: item[1], reverse=True)
            return [gid for gid, _ in ordered]


cache = HybridCache()


async def invalidate_public_stats(db_url: str | None = None) -> None:
    """Evict cached public/analytics/policy summaries immediately when live grievances or policies mutate."""
    target_url = db_url if db_url is not None else settings.DATABASE_URL
    scope_key = hashlib.md5(target_url.encode("utf-8")).hexdigest()[:8]
    for prefix in ("pub:stats:", "pub:arch:", "pub:categories:", "pub:departments:", "radar:heatmap:"):
        await cache.delete(f"{prefix}{scope_key}")
    for lim in (10, 15, 20, 25, 30, 40, 50, 100):
        await cache.delete(f"pub:traces:{lim}:{scope_key}")
