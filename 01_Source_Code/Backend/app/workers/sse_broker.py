from __future__ import annotations

import asyncio
from collections import OrderedDict, defaultdict, deque
from datetime import datetime, timezone
import json
import logging
from typing import Any, Deque, Dict, List, Optional, Set
import uuid

from fastapi import HTTPException

from app.config import settings

logger = logging.getLogger(__name__)


GLOBAL_WORK_CHANNEL = "__WORK_ORDERS__"


class SSEBroker:
    """Bounded asyncio Queue SSE broker (extensible to Redis Pub/Sub in cluster mode)."""

    def __init__(
        self,
        max_queue_size: int = 100,
        history_maxlen: int = 40,
        max_history_channels: int = 5000,
    ) -> None:
        self._subscribers: Dict[str, Set[asyncio.Queue]] = defaultdict(set)
        self._history: "OrderedDict[str, Deque[Dict[str, Any]]]" = OrderedDict()
        self._history_maxlen = history_maxlen
        self._max_history_channels = max_history_channels
        self._max_queue_size = max_queue_size
        self._total_subscribers = 0
        self._redis_client: Any = None

    async def subscribe(self, grievance_id: str) -> asyncio.Queue:
        """Register a new subscriber queue while enforcing node-wide SSE capacity."""
        if self._total_subscribers >= settings.MAX_SSE_SUBSCRIBERS:
            raise HTTPException(
                status_code=503,
                detail="Live stream capacity reached on this node. Retry shortly.",
                headers={"Retry-After": "5"},
            )
        queue: asyncio.Queue = asyncio.Queue(maxsize=self._max_queue_size)
        self._subscribers[grievance_id].add(queue)
        self._total_subscribers += 1
        return queue

    def unsubscribe(self, grievance_id: str, queue: asyncio.Queue) -> None:
        """Remove subscriber queue cleanly when SSE client disconnects."""
        subscribers = self._subscribers.get(grievance_id)
        if not subscribers:
            return
        if queue in subscribers:
            subscribers.discard(queue)
            self._total_subscribers = max(0, self._total_subscribers - 1)
        if not subscribers:
            self._subscribers.pop(grievance_id, None)

    def get_recent_events(self, grievance_id: str) -> List[Dict[str, Any]]:
        """Return bounded recent events published for this grievance."""
        return list(self._history.get(grievance_id, ()))

    def publish_nowait(
        self,
        grievance_id: str,
        event_type: str,
        data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Synchronously enqueue an SSE event onto all active subscriber queues."""
        envelope = {
            "id": uuid.uuid4().hex[:12],
            "event": event_type,
            "grievance_id": grievance_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": data or {},
        }
        hist = self._history.get(grievance_id)
        if hist is None:
            hist = deque(maxlen=self._history_maxlen)
            self._history[grievance_id] = hist
            while len(self._history) > self._max_history_channels:
                self._history.popitem(last=False)
        else:
            self._history.move_to_end(grievance_id)
        hist.append(envelope)

        subscribers = list(self._subscribers.get(grievance_id, ()))
        for queue in subscribers:
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait(envelope)
            except asyncio.QueueFull:
                logger.warning("Dropping SSE event for %s due to full subscriber queue", grievance_id)

        return envelope

    async def publish(
        self,
        grievance_id: str,
        event_type: str,
        data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Publish an SSE event to in-process subscribers and optional Redis Pub/Sub."""
        envelope = self.publish_nowait(grievance_id=grievance_id, event_type=event_type, data=data)

        if settings.SCALE_MODE == "cluster" and settings.REDIS_URL:
            await self._publish_redis(grievance_id, envelope)

        return envelope

    async def publish_work_order_event(
        self,
        grievance_id: str,
        event_type: str,
        data: Dict[str, Any],
    ) -> None:
        """Broadcast live work-order updates to ticket, Officer Dashboard, and Field Worker Dashboard."""
        if grievance_id:
            await self.publish(grievance_id, event_type, data)
        await self.publish(GLOBAL_WORK_CHANNEL, event_type, data)

    async def _publish_redis(self, grievance_id: str, envelope: Dict[str, Any]) -> None:
        try:
            import redis.asyncio as aioredis  # type: ignore

            if self._redis_client is None:
                self._redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
            await self._redis_client.publish(
                f"newnivaran:sse:{grievance_id}",
                json.dumps(envelope, default=str),
            )
        except Exception as exc:
            logger.debug("Redis SSE publish skipped/failed (%s): %s", settings.REDIS_URL, exc)

    @staticmethod
    def format_sse(
        event_type: str,
        data: Dict[str, Any],
        event_id: Optional[str] = None,
    ) -> str:
        """Encode an SSE frame compliant with text/event-stream specification."""
        lines: List[str] = []
        if event_id:
            lines.append(f"id: {event_id}")
        lines.append(f"event: {event_type}")
        payload = json.dumps(data, default=str, ensure_ascii=False)
        for line in payload.splitlines():
            lines.append(f"data: {line}")
        return "\n".join(lines) + "\n\n"

    def active_subscriber_count(self, grievance_id: Optional[str] = None) -> int:
        if grievance_id is not None:
            return len(self._subscribers.get(grievance_id, ()))
        return sum(len(qset) for qset in self._subscribers.values())


sse_broker = SSEBroker()
