from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, Set
from weakref import WeakKeyDictionary

from app.config import settings
from app.workers.tasks import process_grievance_task

logger = logging.getLogger(__name__)


class EventBus:
    """Dual-mode event bus: bounded in-process asyncio task queue or Redis Streams (cluster)."""

    def __init__(self) -> None:
        self._tasks: Set[asyncio.Task] = set()
        self._semaphores: "WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore]" = (
            WeakKeyDictionary()
        )
        self._redis_client: Any = None

    def _get_semaphore(self) -> asyncio.Semaphore:
        loop = asyncio.get_running_loop()
        sem = self._semaphores.get(loop)
        if sem is None:
            sem = asyncio.Semaphore(max(1, int(settings.MAX_CONCURRENT_PIPELINES)))
            self._semaphores[loop] = sem
        return sem

    async def _run_bounded(self, grievance_id: str) -> None:
        async with self._get_semaphore():
            await process_grievance_task(grievance_id)

    async def publish_grievance_submitted(self, grievance_id: str) -> Dict[str, Any]:
        """Dispatch newly submitted grievance for background agent orchestration."""
        if settings.SCALE_MODE == "cluster" and settings.REDIS_URL:
            dispatched = await self._publish_redis_stream(grievance_id)
            if dispatched:
                return {"mode": "cluster_redis_stream", "grievance_id": grievance_id}

        task = asyncio.create_task(
            self._run_bounded(grievance_id),
            name=f"newnivaran-pipeline-{grievance_id}",
        )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return {"mode": "demo_asyncio", "grievance_id": grievance_id}

    async def _publish_redis_stream(self, grievance_id: str) -> bool:
        try:
            import redis.asyncio as aioredis  # type: ignore

            if self._redis_client is None:
                self._redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
            await self._redis_client.xadd(
                "newnivaran:grievances:submitted",
                {"payload": json.dumps({"grievance_id": grievance_id})},
            )
            return True
        except Exception as exc:
            logger.warning(
                "Redis Streams unavailable (%s); falling back to local asyncio task: %s",
                exc,
                grievance_id,
            )
            return False

    async def shutdown(self, timeout_seconds: float = 5.0) -> None:
        """Gracefully wait for or cancel background tasks on application shutdown."""
        if not self._tasks:
            return
        pending = list(self._tasks)
        done, still_pending = await asyncio.wait(pending, timeout=timeout_seconds)
        for task in still_pending:
            task.cancel()
        if still_pending:
            await asyncio.gather(*still_pending, return_exceptions=True)

        if self._redis_client is not None:
            try:
                await self._redis_client.aclose()
            except Exception:
                pass


event_bus = EventBus()
