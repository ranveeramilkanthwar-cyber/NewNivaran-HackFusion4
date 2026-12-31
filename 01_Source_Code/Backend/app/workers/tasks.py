from __future__ import annotations

import inspect
import logging
from typing import Any, Dict, Optional

from app.agents.orchestrator import run_grievance_pipeline
from app.api.common import call_maybe_async, serialize_grievance_public
from app.db.cache import invalidate_public_stats
from app.db.models import NotificationLog
from app.db.repository import get_department, get_grievance
from app.db.session import async_session_factory, sqlite_write_lock
from app.workers.sse_broker import sse_broker
from sqlmodel import select

logger = logging.getLogger(__name__)


async def _invoke_orchestrator(session: Any, grievance_id: str, progress_callback: Any) -> Any:
    """Call run_grievance_pipeline cleanly while adapting to parameter ordering."""
    sig = inspect.signature(run_grievance_pipeline)
    params = sig.parameters
    kwargs: Dict[str, Any] = {}

    if "session" in params:
        kwargs["session"] = session
    if "db" in params and "session" not in kwargs:
        kwargs["db"] = session
    if "grievance_id" in params:
        kwargs["grievance_id"] = grievance_id
    if "progress_callback" in params:
        kwargs["progress_callback"] = progress_callback
    elif "callback" in params:
        kwargs["callback"] = progress_callback
    elif "on_progress" in params:
        kwargs["on_progress"] = progress_callback

    if kwargs and ("grievance_id" in kwargs or len(params) == len(kwargs)):
        result = run_grievance_pipeline(**kwargs)
    else:
        result = run_grievance_pipeline(session, grievance_id, progress_callback)

    if inspect.isawaitable(result):
        return await result
    return result


async def process_grievance_task(grievance_id: str) -> Optional[Dict[str, Any]]:
    """Run the 6-agent orchestrator pipeline in a fresh DB session and stream SSE events."""
    await sse_broker.publish(
        grievance_id,
        "pipeline_started",
        {
            "grievance_id": grievance_id,
            "step": "intake",
            "state": "active",
            "message": "Ticket accepted. Starting multi-agent verification pipeline.",
        },
    )

    async def _progress_callback(
        event_or_step: Any,
        payload: Optional[Dict[str, Any]] = None,
        **extra: Any,
    ) -> None:
        if isinstance(event_or_step, dict):
            data = dict(event_or_step)
            event_type = str(data.pop("event_type", data.get("step", "pipeline_step")))
        else:
            event_type = str(event_or_step or "pipeline_step")
            data = dict(payload or {})
        if extra:
            data.update(extra)
        data.setdefault("grievance_id", grievance_id)
        await sse_broker.publish(grievance_id, event_type, data)

    try:
        async with sqlite_write_lock():
            async with async_session_factory() as session:
                result = await _invoke_orchestrator(
                    session=session,
                    grievance_id=grievance_id,
                    progress_callback=_progress_callback,
                )
                grievance = await get_grievance(session, grievance_id)
                dept = (
                    await call_maybe_async(get_department, session, grievance.department_id)
                    if grievance and grievance.department_id
                    else None
                )
                snapshot = (
                    serialize_grievance_public(
                        grievance,
                        department_name=dept.department_name if dept else None,
                    )
                    if grievance
                    else {}
                )
                notif_rows = list(
                    (
                        await session.execute(
                            select(NotificationLog)
                            .where(NotificationLog.grievance_id == grievance_id)
                            .order_by(NotificationLog.sent_at.desc())
                        )
                    )
                    .scalars()
                    .all()
                )
                notifications = [
                    {
                        "notification_id": n.notification_id,
                        "channel": n.channel,
                        "recipient_masked": (
                            "Protected Contact"
                            if str(n.recipient_masked or "").startswith("ANON-")
                            else n.recipient_masked
                        ),
                        "subject": n.subject,
                        "message_preview": n.message_preview,
                        "status": n.status,
                        "sent_at": n.sent_at.isoformat() if n.sent_at else None,
                    }
                    for n in notif_rows
                ]
                if isinstance(result, dict):
                    for key in (
                        "incident_group_id",
                        "policy_gate_reason",
                        "langfuse_trace_url",
                        "sla_risk_label",
                    ):
                        if key in result and key not in snapshot:
                            snapshot[key] = result[key]

        await invalidate_public_stats()
        await sse_broker.publish_work_order_event(
            grievance_id,
            "pipeline_completed",
            {
                "grievance_id": grievance_id,
                "step": "ACTION_DISPATCH",
                "state": "done",
                "message": "All 5 verification & routing steps completed.",
                "work_order_id": result.get("work_order_id") if isinstance(result, dict) else None,
                "grievance": snapshot,
                "notifications": notifications,
            },
        )
        return result if isinstance(result, dict) else {"grievance": snapshot}
    except Exception as exc:
        logger.exception("Pipeline failed for %s: %s", grievance_id, exc)
        await sse_broker.publish(
            grievance_id,
            "pipeline_error",
            {
                "grievance_id": grievance_id,
                "step": "ERROR",
                "message": "Automated processing encountered an issue; queued for human officer review.",
            },
        )
        return None
