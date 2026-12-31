from __future__ import annotations

import asyncio
import inspect
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.agents.action_agent import reopen_on_dispute
from app.api.common import (
    add_simulated_notification,
    call_maybe_async,
    enforce_abac,
    safe_append_audit_log,
    safe_scrub_text,
    serialize_grievance_public,
)
from app.db.cache import invalidate_public_stats
from app.db.models import (
    AuditLog,
    CitizenUser,
    Grievance,
    IncidentGroup,
    NotificationLog,
    OfficerUser,
    WorkOrder,
    utcnow,
)
from app.db.repository import get_department, get_grievance
from app.db.session import get_session
from app.security.auth import get_optional_citizen, get_optional_officer, require_abac_case_access
from app.security.prompt_guard import inspect_and_sanitize
from app.workers.sse_broker import sse_broker

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Citizen Tracking, SSE & Dispute Loop"])


class CitizenConfirmRequest(BaseModel):
    rating: int = Field(default=5, ge=1, le=5)
    feedback: str = Field(default="", max_length=1000)


class CitizenDisputeRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=1500)


def _is_officer_ticket_request(
    request: Request,
    citizen: Optional[CitizenUser],
    officer: Optional[OfficerUser],
) -> bool:
    """True only when an active non-field Officer is calling explicitly via Bearer or without a Citizen cookie."""
    if officer is None or str(officer.role or "").upper() == "FIELD_WORKER":
        return False
    auth_header = request.headers.get("Authorization", "")
    has_bearer = auth_header.lower().startswith("bearer ")
    return has_bearer or citizen is None


async def _enforce_ticket_read_access(
    request: Request,
    grievance: Grievance,
    citizen: Optional[CitizenUser],
    officer: Optional[OfficerUser],
) -> bool:
    """Allow ONLY an ABAC-authorized Officer OR the owning Citizen to view a grievance."""
    if _is_officer_ticket_request(request, citizen, officer):
        await enforce_abac(require_abac_case_access, officer, grievance)
        return True
    if grievance.citizen_id:
        if citizen is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Sign in with the citizen account that filed this grievance, or an authorized officer account, to view it.",
            )
        if citizen.citizen_id != grievance.citizen_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to view another citizen's grievance.",
            )
        return False
    if citizen is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view another citizen's grievance.",
        )
    if officer is not None and str(officer.role or "").upper() == "FIELD_WORKER":
        await enforce_abac(require_abac_case_access, officer, grievance)
    return False


async def _build_public_ticket_bundle(
    session: AsyncSession,
    grievance: Grievance,
    *,
    include_sibling_ids: bool = False,
) -> Dict[str, Any]:
    dept = (
        await call_maybe_async(get_department, session, grievance.department_id)
        if grievance.department_id
        else None
    )
    payload = serialize_grievance_public(
        grievance,
        department_name=dept.department_name if dept else None,
    )

    incident_group_data: Optional[Dict[str, Any]] = None
    if grievance.incident_group_id:
        grp = (
            await session.execute(
                select(IncidentGroup).where(
                    IncidentGroup.incident_group_id == grievance.incident_group_id
                )
            )
        ).scalar_one_or_none()
        if grp is not None and not (grievance.sensitive or grievance.identity_hiding):
            sibling_ids = list(
                (
                    await session.execute(
                        select(Grievance.grievance_id).where(
                            Grievance.incident_group_id == grp.incident_group_id,
                            Grievance.sensitive == False,  # noqa: E712
                            Grievance.identity_hiding == False,  # noqa: E712
                        )
                    )
                )
                .scalars()
                .all()
            )
            incident_group_data = {
                "incident_group_id": grp.incident_group_id,
                "cluster_status": grp.cluster_status,
                "linked_ticket_count": grp.linked_ticket_count,
                "canonical_summary": safe_scrub_text(grp.canonical_summary),
                "holistic_priority_score": grp.holistic_priority_score,
                "broad_location_taluka": grp.broad_location_taluka,
                **({"linked_grievance_ids": sibling_ids} if include_sibling_ids else {}),
            }

    notif_rows = list(
        (
            await session.execute(
                select(NotificationLog)
                .where(NotificationLog.grievance_id == grievance.grievance_id)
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
                if (grievance.sensitive or grievance.identity_hiding or str(n.recipient_masked or "").startswith("ANON-"))
                else n.recipient_masked
            ),
            "subject": n.subject,
            "message_preview": n.message_preview,
            "status": n.status,
            "sent_at": n.sent_at.isoformat() if n.sent_at else None,
        }
        for n in notif_rows
    ]

    audit_rows = list(
        (
            await session.execute(
                select(AuditLog)
                .where(AuditLog.grievance_id == grievance.grievance_id)
                .order_by(AuditLog.timestamp.asc())
            )
        )
        .scalars()
        .all()
    )
    # Never expose internal PII unmask reasoning or staff personal names on public citizen view
    timeline: List[Dict[str, Any]] = []
    for log in audit_rows:
        if log.action_type == "PII_UNMASK":
            reasoning = "Authorised liaison officer accessed protected identity vault (audited)."
        elif grievance.sensitive or grievance.identity_hiding:
            reasoning = safe_scrub_text(log.reasoning)
        else:
            reasoning = log.reasoning
        actor_label = (
            "Assigned Officer"
            if log.actor == "HUMAN_OFFICER"
            else "Dept Field Crew"
            if log.actor == "FIELD_CREW"
            else log.agent_or_officer_name
        )
        timeline.append(
            {
                "log_id": log.log_id,
                "actor": log.actor,
                "agent_or_officer_name": actor_label,
                "model": log.model,
                "confidence": log.confidence,
                "action_type": log.action_type,
                "policy_rule_applied": log.policy_rule_applied,
                "reasoning": reasoning,
                "timestamp": log.timestamp.isoformat() if log.timestamp else None,
            }
        )

    wo_cond = WorkOrder.grievance_id == grievance.grievance_id
    if grievance.incident_group_id and not (grievance.sensitive or grievance.identity_hiding):
        wo_cond = (WorkOrder.grievance_id == grievance.grievance_id) | (
            WorkOrder.incident_group_id == grievance.incident_group_id
        )
    wo_rows = list(
        (
            await session.execute(
                select(WorkOrder)
                .where(wo_cond)
                .order_by(WorkOrder.updated_at.desc(), WorkOrder.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    if len(wo_rows) > 1:
        active_wos = [
            x for x in wo_rows
            if str(getattr(x, "work_status", "") or "").upper() != "CLUSTER_PENDING_DISPATCH"
        ]
        if active_wos:
            wo_rows = active_wos
        wo_rows.sort(
            key=lambda x: (
                1 if str(getattr(x, "work_status", "") or "").upper() not in {"CLUSTER_PENDING_DISPATCH", "HELD_FRAUD_REVIEW", "HELD_SENSITIVE_REVIEW", "REJECTED_FRAUD"} else 0,
                1 if x.assigned_worker_id else 0,
                (x.updated_at or x.created_at or utcnow()).timestamp(),
            ),
            reverse=True,
        )
    work_orders = [
        {
            "work_order_id": wo.work_order_id,
            "department_id": wo.department_id,
            "mock_webhook_id": wo.mock_webhook_id,
            "delivery_status": wo.delivery_status,
            "work_status": getattr(wo, "work_status", "ASSIGNED") or "ASSIGNED",
            "assigned_worker_name": wo.assigned_worker_name,
            "field_notes": getattr(wo, "field_notes", None),
            "updated_at": wo.updated_at.isoformat() if getattr(wo, "updated_at", None) else None,
            "created_at": wo.created_at.isoformat() if wo.created_at else None,
        }
        for wo in wo_rows
    ]

    payload["incident_group"] = incident_group_data
    payload["notifications"] = notifications
    payload["timeline"] = timeline
    payload["work_orders"] = work_orders
    return payload


@router.get("/api/grievances/{grievance_id}")
async def get_public_grievance(
    grievance_id: str,
    request: Request,
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Return grievance details strictly to the owning citizen or an ABAC-authorized officer."""
    grievance = await call_maybe_async(get_grievance, session, grievance_id)
    if grievance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Grievance '{grievance_id}' not found.",
        )
    as_officer = await _enforce_ticket_read_access(request, grievance, citizen, officer)
    return await _build_public_ticket_bundle(
        session, grievance, include_sibling_ids=as_officer
    )


@router.get("/api/grievances/{grievance_id}/stream")
async def stream_grievance_updates(
    grievance_id: str,
    request: Request,
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    session: AsyncSession = Depends(get_session),
) -> StreamingResponse:
    """SSE endpoint streaming ticket updates strictly to owning citizen or authorized officer."""
    grievance = await call_maybe_async(get_grievance, session, grievance_id)
    if grievance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Grievance '{grievance_id}' not found.",
        )
    as_officer = await _enforce_ticket_read_access(request, grievance, citizen, officer)

    queue = await sse_broker.subscribe(grievance_id)
    initial_bundle = await _build_public_ticket_bundle(
        session, grievance, include_sibling_ids=as_officer
    )
    recent_events = sse_broker.get_recent_events(grievance_id)

    async def event_generator():
        try:
            yield sse_broker.format_sse(
                "update",
                {"grievance": initial_bundle, "recent_events": recent_events},
                event_id=f"snap-{grievance_id}",
            )

            already_processed = (
                initial_bundle.get("status") != "Submitted"
                or float(initial_bundle.get("ai_confidence") or 0.0) > 0.0
            )
            if already_processed:
                yield sse_broker.format_sse(
                    "completed",
                    {
                        "step": "action",
                        "state": "done",
                        "message": "Agent verification & routing pipeline synced.",
                        "grievance": initial_bundle,
                        "done": True,
                        "completed": True,
                    },
                    event_id=f"done-{grievance_id}",
                )

            while True:
                if await request.is_disconnected():
                    break
                try:
                    envelope = await asyncio.wait_for(queue.get(), timeout=15.0)
                    raw_event = str(envelope.get("event") or "update")
                    inner = dict(envelope.get("data") or {})

                    if raw_event == "pipeline_completed":
                        inner["done"] = True
                        inner["completed"] = True
                        yield sse_broker.format_sse(
                            "completed", inner, event_id=envelope.get("id")
                        )
                    elif raw_event in {
                        "status_updated",
                        "dispute_reopened",
                        "cluster_dispatched",
                        "sla_escalated",
                        "work_order_dispatched",
                        "work_order_updated",
                        "after_photo_uploaded",
                        "field_evidence_uploaded",
                    }:
                        yield sse_broker.format_sse(
                            "update", inner, event_id=envelope.get("id")
                        )
                    else:
                        milestone_payload = {
                            k: v
                            for k, v in inner.items()
                            if k != "grievance_id" or "grievance" in inner
                        }
                        milestone_payload.setdefault("step", raw_event)
                        if milestone_payload.get("decision") == "HUMAN_QUEUE":
                            milestone_payload["state"] = "held"
                        else:
                            milestone_payload.setdefault(
                                "state",
                                "active" if "started" in raw_event else "done",
                            )
                        yield sse_broker.format_sse(
                            "milestone", milestone_payload, event_id=envelope.get("id")
                        )
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            sse_broker.unsubscribe(grievance_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/api/v1/grievances/{grievance_id}/confirm")
async def confirm_grievance_resolution(
    grievance_id: str,
    body: CitizenConfirmRequest,
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Citizen confirms satisfactory resolution, closing the ticket with audit log."""
    grievance = await call_maybe_async(get_grievance, session, grievance_id)
    if grievance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Grievance '{grievance_id}' not found.",
        )
    if grievance.citizen_id:
        if citizen is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Sign in with the citizen account that filed this grievance to submit feedback.",
            )
        if citizen.citizen_id != grievance.citizen_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to modify another citizen's grievance.",
            )
    elif citizen is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to modify another citizen's grievance.",
        )
    if grievance.status == "Policy Held" or (
        (grievance.sensitive or grievance.identity_hiding)
        and grievance.status not in {"Resolved", "Closed"}
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Sensitive or policy-held grievances require officer resolution before citizen confirmation.",
        )

    safe_feedback = inspect_and_sanitize(body.feedback.strip())["sanitized_text"] if body.feedback.strip() else ""
    grievance.status = "Closed"
    grievance.citizen_rating = body.rating
    grievance.citizen_feedback = safe_feedback or "Confirmed satisfied by citizen"
    if grievance.resolution_date is None:
        grievance.resolution_date = utcnow()
    session.add(grievance)

    await safe_append_audit_log(
        session,
        grievance_id=grievance_id,
        actor="CITIZEN",
        agent_or_officer_name="Citizen Portal Confirmation",
        action_type="CITIZEN_CONFIRM",
        policy_rule_applied="CITIZEN_SATISFACTION_CLOSURE",
        reasoning=f"Citizen confirmed closure with rating {body.rating}/5. Feedback: {grievance.citizen_feedback}",
    )
    raw_lang = (grievance.detected_language or "en").strip().lower()
    c_lang = (
        "hg"
        if raw_lang in {"hg", "hl", "hinglish"}
        else "mg"
        if raw_lang in {"mg", "ml", "minglish"}
        else (raw_lang[:2] if raw_lang[:2] in {"mr", "hi", "en"} else "en")
    )
    c_subj = (
        f"तक्रार {grievance_id} बंद"
        if c_lang == "mr"
        else f"शिकायत {grievance_id} बंद"
        if c_lang == "hi"
        else f"Ticket {grievance_id} Closed Ho Gayi"
        if c_lang == "hg"
        else f"Ticket {grievance_id} Close Zali Aahe"
        if c_lang == "mg"
        else f"Ticket {grievance_id} Closed"
    )
    c_msg = (
        f"तक्रार {grievance_id} बंद करण्याची पुष्टी केल्याबद्दल धन्यवाद ({body.rating}/5)."
        if c_lang == "mr"
        else f"शिकायत {grievance_id} बंद करने की पुष्टि के लिए धन्यवाद ({body.rating}/5)।"
        if c_lang == "hi"
        else f"Ticket {grievance_id} confirm karke close karne ke liye shukriya ({body.rating}/5)."
        if c_lang == "hg"
        else f"Ticket {grievance_id} confirm karun close kelyabaddal dhanyavaad ({body.rating}/5)."
        if c_lang == "mg"
        else f"Thank you for confirming closure of {grievance_id} ({body.rating}/5)."
    )
    add_simulated_notification(
        session,
        grievance=grievance,
        channel="WHATSAPP",
        subject=c_subj,
        message_preview=c_msg,
    )
    await session.commit()
    await session.refresh(grievance)
    await invalidate_public_stats()

    bundle = await _build_public_ticket_bundle(session, grievance)
    await sse_broker.publish_work_order_event(
        grievance_id,
        "status_updated",
        {
            "grievance_id": grievance_id,
            "status": grievance.status,
            "action": "CITIZEN_CONFIRM",
            "grievance": bundle,
        },
    )
    return bundle


@router.post("/api/v1/grievances/{grievance_id}/dispute")
async def dispute_grievance_resolution(
    grievance_id: str,
    body: CitizenDisputeRequest,
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Citizen disputes resolution — automatically reopens ticket to Human Officer Queue."""
    grievance = await call_maybe_async(get_grievance, session, grievance_id)
    if grievance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Grievance '{grievance_id}' not found.",
        )
    if grievance.citizen_id:
        if citizen is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Sign in with the citizen account that filed this grievance to dispute it.",
            )
        if citizen.citizen_id != grievance.citizen_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to modify another citizen's grievance.",
            )
    elif citizen is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to modify another citizen's grievance.",
        )
    if grievance.status == "Policy Held":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Policy-held sensitive grievances are already retained in human officer review.",
        )

    reason_clean = inspect_and_sanitize(body.reason.strip())["sanitized_text"] or "Disputed by citizen"
    sig = inspect.signature(reopen_on_dispute)
    params = sig.parameters
    kwargs: Dict[str, Any] = {}
    if "session" in params:
        kwargs["session"] = session
    elif "db" in params:
        kwargs["db"] = session
    if "grievance_id" in params:
        kwargs["grievance_id"] = grievance_id
    if "reason" in params:
        kwargs["reason"] = reason_clean
    elif "dispute_reason" in params:
        kwargs["dispute_reason"] = reason_clean

    if kwargs:
        await call_maybe_async(reopen_on_dispute, **kwargs)
    else:
        await call_maybe_async(reopen_on_dispute, session, grievance_id, reason_clean)

    await session.commit()
    await session.refresh(grievance)
    if grievance.status != "Disputed":
        grievance.status = "Disputed"
        grievance.ai_auto_closed = False
        grievance.resolution_actor = "NOT_RESOLVED"
        grievance.citizen_feedback = f"Disputed: {reason_clean}"
        session.add(grievance)
        await safe_append_audit_log(
            session,
            grievance_id=grievance_id,
            actor="CITIZEN",
            agent_or_officer_name="Citizen Dispute Loop",
            action_type="CITIZEN_DISPUTE_REOPEN",
            policy_rule_applied="DISPUTE_HUMAN_ESCALATION",
            reasoning=f"Citizen disputed resolution and reopened for human review: {reason_clean}",
        )
        await session.commit()
        await session.refresh(grievance)

    # Ext 07: Advance escalation ladder ONE level (L1 -> L2 Supervisor) under the SAME grievance_id!
    from app.workers.escalation_fsm import escalate_grievance_once

    esc_result = await escalate_grievance_once(
        session,
        grievance,
        trigger_type="DISPUTE",
        reason=reason_clean,
        trigger_nonce=f"dispute-{grievance.escalation_level}",
    )
    await session.commit()
    await session.refresh(grievance)
    await invalidate_public_stats()

    bundle = await _build_public_ticket_bundle(session, grievance)
    bundle["escalation"] = esc_result
    await sse_broker.publish_work_order_event(
        grievance_id,
        "dispute_reopened",
        {
            "grievance_id": grievance_id,
            "status": grievance.status,
            "action": "CITIZEN_DISPUTE_REOPEN",
            "reason": reason_clean,
            "grievance": bundle,
        },
    )
    return bundle
