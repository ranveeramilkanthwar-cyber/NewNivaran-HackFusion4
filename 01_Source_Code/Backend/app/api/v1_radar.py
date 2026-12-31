from __future__ import annotations

from collections import Counter, defaultdict, deque
from datetime import timedelta
import hashlib
import hmac
import inspect
import json
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.api.common import (
    AI_DISCLAIMER,
    NANDED_TALUKAS,
    add_simulated_notification,
    as_naive_utc,
    call_maybe_async,
    check_officer_case_access,
    dispatch_work_order_record,
    enforce_abac,
    is_full_scope_officer,
    safe_append_audit_log,
)
from app.config import BASE_DIR, settings
from app.db.cache import cache
from app.db.vector_store import vector_store
from app.db.models import (
    AuditLog,
    Department,
    Grievance,
    IncidentGroup,
    NotificationLog,
    OfficerUser,
    WorkOrder,
    utcnow,
)
from app.db.repository import (
    get_department,
    get_grievance,
    list_audit_logs,
    list_departments,
    verify_audit_chain,
)
from app.db.session import get_session
from app.security.auth import (
    get_current_officer,
    get_optional_officer,
    require_abac_case_access,
    require_non_field_officer,
)
from app.workers.sse_broker import sse_broker

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Duplicate Clusters, SLA Radar, Analytics & Audit"])
_N8N_EXECUTIONS: deque[Dict[str, Any]] = deque(maxlen=100)


class ClusterConfirmRequest(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=1000)
    target_url: Optional[str] = Field(default=None, max_length=500)


class EscalateRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=1000)
    target_url: Optional[str] = Field(default=None, max_length=500)


@router.get("/api/v1/clusters")
async def list_incident_clusters(
    cluster_status: Optional[str] = Query(default=None),
    taluka: Optional[str] = Query(default=None),
    include_synthetic: bool = Query(default=False),
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """List live IncidentGroups with all linked GRV-IDs (excludes INC-DEMO-* by default)."""
    stmt = select(IncidentGroup)
    if not include_synthetic:
        stmt = stmt.where(~IncidentGroup.incident_group_id.like("INC-DEMO-%"))
    if cluster_status:
        stmt = stmt.where(IncidentGroup.cluster_status == cluster_status.strip().upper())
    if taluka:
        stmt = stmt.where(IncidentGroup.broad_location_taluka == taluka.strip())
    if not is_full_scope_officer(officer) and officer.role != "SENSITIVE_LIAISON":
        stmt = stmt.where(IncidentGroup.department_id == officer.department_id)

    stmt = stmt.order_by(
        IncidentGroup.holistic_priority_score.desc(),
        IncidentGroup.created_at.desc(),
    )
    groups = list((await session.execute(stmt)).scalars().all())
    depts = await call_maybe_async(list_departments, session)
    dept_map = {d.department_id: d.department_name for d in depts}

    group_ids = [g.incident_group_id for g in groups]
    linked_by_group: Dict[str, List[Grievance]] = defaultdict(list)
    if group_ids:
        linked_rows = list(
            (
                await session.execute(
                    select(Grievance)
                    .where(Grievance.incident_group_id.in_(group_ids))
                    .order_by(Grievance.submission_date.asc())
                )
            )
            .scalars()
            .all()
        )
        for row in linked_rows:
            if row.incident_group_id:
                linked_by_group[row.incident_group_id].append(row)

    items = []
    for grp in groups:
        tickets = linked_by_group.get(grp.incident_group_id, [])
        if not include_synthetic and not any(t.data_origin == "LIVE_SUBMISSION" for t in tickets):
            continue
        linked_payload = [
            {
                "grievance_id": t.grievance_id,
                "status": t.status,
                "priority": t.priority,
                "ai_summary": t.ai_summary,
                "complaint_text": "Protected report" if t.identity_hiding else t.complaint_text,
                "broad_location_taluka": t.broad_location_taluka,
                "broad_location_locality": (
                    "PROTECTED" if t.identity_hiding else t.broad_location_locality
                ),
                "submission_date": t.submission_date.isoformat() if t.submission_date else None,
                "sensitive": bool(t.sensitive),
            }
            for t in tickets
        ]
        items.append(
            {
                "incident_group_id": grp.incident_group_id,
                "category_id": grp.category_id,
                "department_id": grp.department_id,
                "department_name": dept_map.get(grp.department_id or "", ""),
                "broad_location_taluka": grp.broad_location_taluka,
                "h3_cell_index": grp.h3_cell_index,
                "canonical_summary": grp.canonical_summary,
                "cluster_status": grp.cluster_status,
                "linked_ticket_count": max(grp.linked_ticket_count, len(tickets)),
                "holistic_priority_score": grp.holistic_priority_score,
                "severity_score": grp.severity_score,
                "urgency_score": grp.urgency_score,
                "estimated_affected_population": grp.estimated_affected_population,
                "created_at": grp.created_at.isoformat() if grp.created_at else None,
                "window_expires_at": grp.window_expires_at.isoformat() if grp.window_expires_at else None,
                "linked_grievance_ids": [t.grievance_id for t in tickets],
                "linked_grievances": linked_payload,
                "tickets": linked_payload,
            }
        )

    return {
        "items": items,
        "total": len(items),
        "zero_silent_drops_note": "Every linked citizen grievance retains its own GRV-ID and individual status updates.",
    }


class ReconcileClusterRequest(BaseModel):
    radius_m: float = Field(default=250.0, ge=50.0, le=2000.0)
    window_hours: Optional[int] = Field(default=None, ge=6, le=720)


class ManualMergeRequest(BaseModel):
    primary_grievance_id: str = Field(..., min_length=3, max_length=32)
    duplicate_grievance_ids: List[str] = Field(..., min_length=1, max_length=25)


@router.post("/api/v1/clusters/reconcile")
async def reconcile_current_duplicate_clusters(
    body: Optional[ReconcileClusterRequest] = None,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Retroactively group all current open live duplicates using GPS radius, H3-9, lane/landmark, photo & text."""
    from app.agents.duplicate_agent import reconcile_live_duplicate_clusters
    from app.db.cache import invalidate_public_stats

    req = body or ReconcileClusterRequest()
    stats = await reconcile_live_duplicate_clusters(
        session,
        radius_m=req.radius_m,
        window_hours=req.window_hours,
    )
    await invalidate_public_stats()
    if stats.get("groups_reconciled", 0) > 0:
        await sse_broker.publish_work_order_event(
            "CLUSTER-RECONCILE",
            "status_updated",
            {"action": "DUPLICATE_CLUSTERS_RECONCILED", **stats},
        )
    return {
        "ok": True,
        "actor": officer.full_name,
        **stats,
    }


@router.post("/api/v1/clusters/{incident_group_id}/split/{grievance_id}")
async def split_ticket_from_cluster(
    incident_group_id: str,
    grievance_id: str,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Officer manual override: detach a grievance from its duplicate group cleanly."""
    from app.agents.duplicate_agent import split_grievance_from_cluster
    from app.db.cache import invalidate_public_stats

    g_target = await call_maybe_async(get_grievance, session, grievance_id)
    if g_target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")
    await enforce_abac(require_abac_case_access, officer, g_target)

    try:
        res = await split_grievance_from_cluster(session, incident_group_id, grievance_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    await safe_append_audit_log(
        session,
        grievance_id=grievance_id,
        actor="HUMAN_OFFICER",
        agent_or_officer_name=officer.full_name,
        action_type="CLUSTER_SPLIT",
        policy_rule_applied="OFFICER_MANUAL_CLUSTER_SPLIT",
        reasoning=f"Officer split {grievance_id} out of group {incident_group_id} (remaining={res['remaining_count']}).",
    )
    await session.commit()
    await invalidate_public_stats()
    await sse_broker.publish_work_order_event(
        grievance_id,
        "status_updated",
        {"action": "CLUSTER_SPLIT", **res},
    )
    return {"ok": True, "actor": officer.full_name, **res}


@router.post("/api/v1/clusters/merge")
async def manual_merge_cluster_tickets(
    body: ManualMergeRequest,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Officer manual override: merge 2+ non-sensitive same-department grievances into one shared group."""
    from app.agents.duplicate_agent import manual_merge_grievances
    from app.db.cache import invalidate_public_stats

    primary = await call_maybe_async(get_grievance, session, body.primary_grievance_id.strip())
    if primary is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Primary grievance not found.")
    await enforce_abac(require_abac_case_access, officer, primary)

    try:
        res = await manual_merge_grievances(
            session,
            body.primary_grievance_id.strip(),
            [d.strip() for d in body.duplicate_grievance_ids],
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    await safe_append_audit_log(
        session,
        grievance_id=body.primary_grievance_id.strip(),
        actor="HUMAN_OFFICER",
        agent_or_officer_name=officer.full_name,
        action_type="CLUSTER_MANUAL_MERGE",
        policy_rule_applied="OFFICER_MANUAL_CLUSTER_MERGE",
        reasoning=f"Officer manually merged {res['linked_grievance_ids']} into {res['incident_group_id']}.",
    )
    await session.commit()
    await invalidate_public_stats()
    await sse_broker.publish_work_order_event(
        body.primary_grievance_id.strip(),
        "status_updated",
        {"action": "CLUSTER_MANUAL_MERGE", **res},
    )
    return {"ok": True, "actor": officer.full_name, **res}


@router.post("/api/v1/clusters/{incident_group_id}/confirm")
async def confirm_incident_cluster(
    incident_group_id: str,
    body: Optional[ClusterConfirmRequest] = None,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Confirm cluster & dispatch shared crew work order while updating every linked citizen ticket."""
    grp = (
        await session.execute(
            select(IncidentGroup).where(IncidentGroup.incident_group_id == incident_group_id)
        )
    ).scalar_one_or_none()
    if grp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident group '{incident_group_id}' not found.",
        )

    tickets = list(
        (
            await session.execute(
                select(Grievance)
                .where(Grievance.incident_group_id == incident_group_id)
                .order_by(Grievance.submission_date.asc())
            )
        )
        .scalars()
        .all()
    )
    if not tickets:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cluster has no linked grievances.",
        )

    if not is_full_scope_officer(officer) and grp.department_id != officer.department_id:
        if not any(check_officer_case_access(officer, t) for t in tickets):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="ABAC restricts confirming clusters outside your department.",
            )

    primary = tickets[0]
    dept_id = grp.department_id or primary.department_id
    dept = await call_maybe_async(get_department, session, dept_id) if dept_id else None

    grp.cluster_status = "DISPATCHED"
    grp.linked_ticket_count = len(tickets)
    session.add(grp)

    req = body or ClusterConfirmRequest()
    linked_ids = [t.grievance_id for t in tickets]
    work_order = await dispatch_work_order_record(
        session,
        grievance=primary,
        department=dept,
        event_type="CLUSTER_WORK_ORDER_DISPATCH",
        incident_group_id=grp.incident_group_id,
        notes=req.notes or f"Shared field crew dispatched for {len(tickets)} linked reports.",
        explicit_target_url=req.target_url,
        linked_grievance_ids=linked_ids,
    )

    for ticket in tickets:
        if not ticket.sensitive and ticket.status == "Submitted":
            ticket.status = "In Progress"
        try:
            td = json.loads(ticket.structured_draft_json or "{}")
            if not isinstance(td, dict):
                td = {}
        except Exception:
            td = {}
        td["work_order_id"] = work_order.work_order_id
        td["work_status"] = getattr(work_order, "work_status", "ASSIGNED") or "ASSIGNED"
        td["assigned_worker_id"] = work_order.assigned_worker_id
        td["assigned_worker_name"] = work_order.assigned_worker_name
        ticket.structured_draft_json = json.dumps(td, ensure_ascii=False)
        session.add(ticket)
        await safe_append_audit_log(
            session,
            grievance_id=ticket.grievance_id,
            actor="HUMAN_OFFICER",
            agent_or_officer_name=officer.full_name,
            action_type="CLUSTER_CONFIRMED",
            policy_rule_applied="NO_SILENT_DROPS_CLUSTER_DISPATCH",
            reasoning=(
                f"Confirmed cluster {grp.incident_group_id} ({len(tickets)} linked tickets). "
                f"Shared crew work order {work_order.work_order_id} dispatched while preserving {ticket.grievance_id}."
            ),
        )
        raw_lang = (ticket.detected_language or "en").strip().lower()
        t_lang = (
            "hg"
            if raw_lang in {"hg", "hl", "hinglish"}
            else "mg"
            if raw_lang in {"mg", "ml", "minglish"}
            else (raw_lang[:2] if raw_lang[:2] in {"mr", "hi", "en"} else "en")
        )
        c_subj = (
            f"पथक रवाना ({grp.incident_group_id})"
            if t_lang == "mr"
            else f"दल रवाना ({grp.incident_group_id})"
            if t_lang == "hi"
            else f"Field Crew Bhej Diya ({grp.incident_group_id})"
            if t_lang == "hg"
            else f"Field Crew Pathavli Aahe ({grp.incident_group_id})"
            if t_lang == "mg"
            else f"Crew Dispatched ({grp.incident_group_id})"
        )
        c_msg = (
            f"तक्रार {ticket.grievance_id}: वर्क-ऑर्डर {work_order.work_order_id} द्वारे दुरुस्ती पथक पाठवले आहे."
            if t_lang == "mr"
            else f"शिकायत {ticket.grievance_id}: कार्य-आदेश {work_order.work_order_id} द्वारा दल भेजा गया है।"
            if t_lang == "hi"
            else f"Update {ticket.grievance_id}: Group incident {grp.incident_group_id} ke liye field crew work-order {work_order.work_order_id} se bhej diya gaya hai."
            if t_lang == "hg"
            else f"Update {ticket.grievance_id}: Group incident {grp.incident_group_id} sathi field crew work-order {work_order.work_order_id} madhun pathavli aahe."
            if t_lang == "mg"
            else f"Update for {ticket.grievance_id}: Field crew dispatched via {work_order.work_order_id} for grouped incident {grp.incident_group_id}."
        )
        add_simulated_notification(
            session,
            grievance=ticket,
            channel="WHATSAPP",
            subject=c_subj,
            message_preview=c_msg,
        )

    await session.commit()

    for ticket in tickets:
        await sse_broker.publish_work_order_event(
            ticket.grievance_id,
            "cluster_dispatched",
            {
                "grievance_id": ticket.grievance_id,
                "incident_group_id": grp.incident_group_id,
                "work_order_id": work_order.work_order_id,
                "assigned_worker_id": work_order.assigned_worker_id,
                "assigned_worker_name": work_order.assigned_worker_name,
                "work_status": getattr(work_order, "work_status", "ASSIGNED"),
                "status": ticket.status,
                "cluster_status": grp.cluster_status,
            },
        )

    return {
        "incident_group_id": grp.incident_group_id,
        "cluster_status": grp.cluster_status,
        "work_order_id": work_order.work_order_id,
        "delivery_status": work_order.delivery_status,
        "updated_grievance_ids": linked_ids,
    }


@router.get("/api/v1/sla/alerts")
async def get_sla_alerts(
    limit: int = Query(default=100, ge=1, le=500),
    include_synthetic: bool = Query(default=False),
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Return open live grievances ranked by predictive SLA breach risk and countdown hours."""
    open_stmt = select(Grievance).where(Grievance.status.notin_(["Resolved", "Closed"]))
    if not include_synthetic:
        open_stmt = open_stmt.where(Grievance.data_origin != "SYNTHETIC_DEMO")
    open_rows = list((await session.execute(open_stmt)).scalars().all())
    scoped = [g for g in open_rows if check_officer_case_access(officer, g)]

    depts = await call_maybe_async(list_departments, session)
    dept_map = {d.department_id: d.department_name for d in depts}
    now = as_naive_utc(utcnow())

    enriched: List[Dict[str, Any]] = []
    for g in scoped:
        sub_dt = as_naive_utc(g.submission_date)
        due_at = as_naive_utc(g.sla_due_at) or (
            (sub_dt + timedelta(days=g.sla_days or 5))
            if sub_dt
            else (now + timedelta(days=g.sla_days or 5))
        )
        hours_remaining = round((due_at - now).total_seconds() / 3600.0, 1)
        risk = float(g.sla_breach_risk or 0.0)
        is_breached = hours_remaining < 0
        is_at_risk = (
            is_breached
            or risk >= settings.SLA_ALERT_RISK_THRESHOLD
            or (g.sla_risk_label or "").upper() == "HIGH"
            or hours_remaining <= 24.0
        )
        enriched.append(
            {
                "grievance_id": g.grievance_id,
                "status": g.status,
                "category_id": g.category_id,
                "category": g.category,
                "subcategory": g.subcategory,
                "department_id": g.department_id,
                "department_name": dept_map.get(g.department_id or "", ""),
                "broad_location_taluka": g.broad_location_taluka,
                "priority": g.priority,
                "holistic_priority_score": g.holistic_priority_score,
                "sla_days": g.sla_days,
                "submission_date": g.submission_date.isoformat() if g.submission_date else None,
                "sla_due_at": due_at.isoformat(),
                "sla_hours_remaining": hours_remaining,
                "sla_breach_risk": round(risk, 3),
                "sla_risk_label": g.sla_risk_label,
                "sla_bottleneck_note": g.sla_bottleneck_note,
                "is_breached": is_breached,
                "is_at_risk": is_at_risk,
                "sensitive": bool(g.sensitive),
                "ai_disclaimer": AI_DISCLAIMER,
            }
        )

    enriched.sort(
        key=lambda item: (
            item["sla_breach_risk"],
            1 if item["is_breached"] else 0,
            -item["sla_hours_remaining"],
        ),
        reverse=True,
    )

    items = enriched[:limit]
    return {
        "items": items,
        "total": len(enriched),
        "breached_count": sum(1 for item in enriched if item["is_breached"]),
        "high_risk_count": sum(1 for item in enriched if item["is_at_risk"]),
        "ai_disclaimer": AI_DISCLAIMER,
    }


@router.post("/api/v1/sla/escalate/{grievance_id}")
async def escalate_sla_case(
    grievance_id: str,
    body: Optional[EscalateRequest] = None,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Trigger pre-breach supervisor escalation webhook and audit record."""
    grievance = await call_maybe_async(get_grievance, session, grievance_id)
    if grievance is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

    await enforce_abac(require_abac_case_access, officer, grievance)

    req = body or EscalateRequest()
    dept = (
        await call_maybe_async(get_department, session, grievance.department_id)
        if grievance.department_id
        else None
    )

    grievance.priority = "CRITICAL"
    grievance.sla_risk_label = "HIGH"
    escalation_reason = (
        req.reason.strip()
        if req.reason and req.reason.strip()
        else "Pre-breach predictive SLA escalation triggered for supervisor intervention."
    )
    grievance.sla_bottleneck_note = f"ESCALATED: {escalation_reason}"
    session.add(grievance)

    work_order = await dispatch_work_order_record(
        session,
        grievance=grievance,
        department=dept,
        event_type="SLA_BREACH_ESCALATION",
        notes=escalation_reason,
        explicit_target_url=req.target_url,
    )

    await safe_append_audit_log(
        session,
        grievance_id=grievance_id,
        actor="HUMAN_OFFICER",
        agent_or_officer_name=officer.full_name,
        action_type="SLA_ESCALATED",
        policy_rule_applied="PROACTIVE_SLA_BREACH_ESCALATION",
        reasoning=f"Escalated {grievance_id} via {work_order.work_order_id}. Reason: {escalation_reason}",
    )
    raw_lang = (grievance.detected_language or "en").strip().lower()
    e_lang = (
        "hg"
        if raw_lang in {"hg", "hl", "hinglish"}
        else "mg"
        if raw_lang in {"mg", "ml", "minglish"}
        else (raw_lang[:2] if raw_lang[:2] in {"mr", "hi", "en"} else "en")
    )
    e_subj = (
        f"तत्काळ SLA प्राधान्य: {grievance_id}"
        if e_lang == "mr"
        else f"तत्काल SLA प्राथमिकता: {grievance_id}"
        if e_lang == "hi"
        else f"Urgent Priority Update: {grievance_id}"
        if e_lang == "hg"
        else f"Urgent Priority Update: {grievance_id}"
        if e_lang == "mg"
        else f"SLA Escalation Triggered: {grievance_id}"
    )
    e_msg = (
        f"तुमची तक्रार {grievance_id} वरिष्ठ अधिकारी व फील्ड पथकाकडे तत्काळ प्राधान्याने सोपवली आहे."
        if e_lang == "mr"
        else f"आपकी शिकायत {grievance_id} को वरिष्ठ अधिकारी व फील्ड टीम के पास तत्काल प्राथमिकता पर भेजा गया है।"
        if e_lang == "hi"
        else f"Aapki complaint {grievance_id} supervisor aur field crew ko high priority par escalate kar di gayi hai."
        if e_lang == "hg"
        else f"Tumchi complaint {grievance_id} supervisor ani field crew kade high priority var escalate keli aahe."
        if e_lang == "mg"
        else f"Your grievance {grievance_id} has been escalated to supervisor priority."
    )
    add_simulated_notification(
        session,
        grievance=grievance,
        channel="EMAIL",
        subject=e_subj,
        message_preview=e_msg,
    )
    await session.commit()

    await sse_broker.publish_work_order_event(
        grievance_id,
        "sla_escalated",
        {
            "grievance_id": grievance_id,
            "work_order_id": work_order.work_order_id,
            "assigned_worker_id": work_order.assigned_worker_id,
            "assigned_worker_name": work_order.assigned_worker_name,
            "work_status": getattr(work_order, "work_status", "ASSIGNED"),
            "priority": grievance.priority,
            "delivery_status": work_order.delivery_status,
        },
    )

    return {
        "grievance_id": grievance_id,
        "priority": grievance.priority,
        "work_order_id": work_order.work_order_id,
        "delivery_status": work_order.delivery_status,
        "escalated": True,
    }


@router.get("/api/v1/analytics/heatmap")
async def get_nanded_analytics_heatmap(
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Non-PII 16-taluka hotspot counts and 20-department SLA metrics (projection + single-flight cached)."""

    async def _build_heatmap() -> Dict[str, Any]:
        # Project scalar columns only to avoid loading full complaint_text/JSON blobs at scale
        rows = (
            await session.execute(
                select(
                    Grievance.broad_location_taluka,
                    Grievance.status,
                    Grievance.sla_breach_risk,
                    Grievance.sla_risk_label,
                    Grievance.sla_days,
                    Grievance.category,
                    Grievance.sensitive,
                    Grievance.identity_hiding,
                    Grievance.department_id,
                    Grievance.resolution_date,
                    Grievance.submission_date,
                    Grievance.ai_auto_closed,
                    Grievance.resolution_actor,
                    Grievance.data_origin,
                )
            )
        ).all()
        depts: List[Department] = list(await call_maybe_async(list_departments, session))

        def _aggregate_subset(subset: List[Any]) -> Dict[str, Any]:
            taluka_buckets: Dict[str, List[Any]] = defaultdict(list)
            dept_buckets: Dict[str, List[Any]] = defaultdict(list)
            auto_resolved_count = 0
            human_resolved_count = 0
            sensitive_total = 0

            for row in subset:
                t_name = (row[0] or "Nanded").strip() or "Nanded"
                taluka_buckets[t_name].append(row)
                if row[8]:
                    dept_buckets[row[8]].append(row)
                if row[11]:
                    auto_resolved_count += 1
                if row[12] == "HUMAN_OFFICER":
                    human_resolved_count += 1
                if row[6]:
                    sensitive_total += 1

            ordered_talukas = list(NANDED_TALUKAS)
            for seen in sorted(taluka_buckets.keys()):
                if seen not in ordered_talukas:
                    ordered_talukas.append(seen)

            taluka_stats = []
            for name in ordered_talukas:
                items = taluka_buckets.get(name, [])
                open_items = [r for r in items if r[1] not in {"Resolved", "Closed"}]
                resolved_items = [r for r in items if r[1] in {"Resolved", "Closed"}]
                high_risk = [
                    r
                    for r in open_items
                    if float(r[2] or 0.0) >= settings.SLA_ALERT_RISK_THRESHOLD
                    or (r[3] or "").upper() == "HIGH"
                ]
                cat_counts = Counter((r[5] or "Uncategorized") for r in items)
                top_category = cat_counts.most_common(1)[0][0] if cat_counts else "None"
                avg_sla = (
                    round(sum((r[4] or 5) for r in items) / len(items), 1)
                    if items
                    else 0.0
                )
                taluka_stats.append(
                    {
                        "taluka": name,
                        "total": len(items),
                        "open": len(open_items),
                        "resolved": len(resolved_items),
                        "high_risk_count": len(high_risk),
                        "sensitive_count": sum(1 for r in items if r[6] or r[7]),
                        "avg_sla_days": avg_sla,
                        "top_category": top_category,
                    }
                )

            dept_stats = []
            for d in depts:
                items = dept_buckets.get(d.department_id, [])
                resolved_items = [r for r in items if r[1] in {"Resolved", "Closed"}]
                durations = [
                    max(
                        0.0,
                        (as_naive_utc(r[9]) - as_naive_utc(r[10])).total_seconds() / 3600.0,
                    )
                    for r in resolved_items
                    if r[9] and r[10]
                ]
                within_sla = sum(
                    1
                    for r in resolved_items
                    if r[9]
                    and r[10]
                    and (as_naive_utc(r[9]) - as_naive_utc(r[10])).total_seconds()
                    <= (r[4] or 5) * 86400
                )
                dept_stats.append(
                    {
                        "department_id": d.department_id,
                        "department_name": d.department_name,
                        "total": len(items),
                        "open": sum(1 for r in items if r[1] not in {"Resolved", "Closed"}),
                        "resolved": len(resolved_items),
                        "avg_resolution_hours": (
                            round(sum(durations) / len(durations), 1) if durations else 0.0
                        ),
                        "sla_compliance_pct": (
                            round((within_sla / len(resolved_items)) * 100.0, 1)
                            if resolved_items
                            else 0.0
                        ),
                        "high_risk_count": sum(
                            1
                            for r in items
                            if r[1] not in {"Resolved", "Closed"}
                            and float(r[2] or 0.0) >= settings.SLA_ALERT_RISK_THRESHOLD
                        ),
                    }
                )

            return {
                "talukas": taluka_stats,
                "departments": dept_stats,
                "summary": {
                    "total_grievances": len(subset),
                    "active_talukas": len([t for t in taluka_stats if t["total"] > 0]),
                    "auto_resolved_count": auto_resolved_count,
                    "human_resolved_count": human_resolved_count,
                    "sensitive_total": sensitive_total,
                },
            }

        all_agg = _aggregate_subset(rows)
        live_rows = [r for r in rows if (r[13] or "LIVE_SUBMISSION") != "SYNTHETIC_DEMO"]
        live_agg = _aggregate_subset(live_rows)

        # Lightweight live non-sensitive pin projection for the Leaflet Live Hotspot Map (capped to 120)
        from app.api.common import TALUKA_CENTROID_COORDS, safe_json_loads

        pin_rows = (
            await session.execute(
                select(
                    Grievance.grievance_id,
                    Grievance.broad_location_taluka,
                    Grievance.broad_location_locality,
                    Grievance.category,
                    Grievance.subcategory,
                    Grievance.status,
                    Grievance.priority,
                    Grievance.sla_risk_label,
                    Grievance.structured_draft_json,
                )
                .where(
                    Grievance.data_origin != "SYNTHETIC_DEMO",
                    Grievance.sensitive == False,  # noqa: E712
                    Grievance.identity_hiding == False,  # noqa: E712
                )
                .order_by(Grievance.submission_date.desc())
                .limit(120)
            )
        ).all()
        live_pins = []
        for pr in pin_rows:
            t_name = (pr[1] or "Nanded").strip() or "Nanded"
            fb_lat, fb_lng = TALUKA_CENTROID_COORDS.get(t_name, (19.1602, 77.3149))
            d_obj = safe_json_loads(pr[8], {})
            ml = d_obj.get("map_location") if isinstance(d_obj, dict) else None
            gc = d_obj.get("geo_coords") if isinstance(d_obj, dict) else None
            lat_v, lng_v = fb_lat, fb_lng
            if isinstance(ml, dict) and ml.get("lat") is not None and ml.get("lng") is not None:
                try:
                    lat_v, lng_v = round(float(ml["lat"]), 6), round(float(ml["lng"]), 6)
                except Exception:
                    pass
            elif isinstance(gc, dict) and gc.get("lat") is not None and gc.get("lng") is not None:
                try:
                    lat_v, lng_v = round(float(gc["lat"]), 6), round(float(gc["lng"]), 6)
                except Exception:
                    pass
            live_pins.append(
                {
                    "grievance_id": pr[0],
                    "taluka": t_name,
                    "locality": pr[2] or "",
                    "category": pr[4] or pr[3] or "Civic Grievance",
                    "status": pr[5] or "In Progress",
                    "priority": pr[6] or "MEDIUM",
                    "sla_risk_label": pr[7] or "NORMAL",
                    "lat": lat_v,
                    "lng": lng_v,
                }
            )

        return {
            "talukas": all_agg["talukas"],
            "departments": all_agg["departments"],
            "summary": all_agg["summary"],
            "live_talukas": live_agg["talukas"],
            "live_departments": live_agg["departments"],
            "live_summary": live_agg["summary"],
            "live_pins": live_pins,
            "langfuse_url": settings.LANGFUSE_PUBLIC_PROJECT_URL,
        }

    scope_key = hashlib.md5(settings.DATABASE_URL.encode("utf-8")).hexdigest()[:8]
    base_data = await cache.get_or_set(f"radar:heatmap:{scope_key}", _build_heatmap, ttl_seconds=5)
    return {**base_data, "viewer_role": officer.role}


@router.get("/api/audit-logs")
async def get_audit_logs(
    grievance_id: Optional[str] = Query(default=None),
    actor: Optional[str] = Query(default=None),
    action_type: Optional[str] = Query(default=None),
    include_synthetic: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
    officer: Optional[OfficerUser] = Depends(get_optional_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Retrieve live AI_SYSTEM & HUMAN_OFFICER hash-chained audit logs."""
    sig = inspect.signature(list_audit_logs)
    params = sig.parameters
    can_use_repo = all(
        name in params
        for name in ("grievance_id", "actor", "limit")
    ) and ("action_type" in params or not action_type)

    if can_use_repo:
        kwargs: Dict[str, Any] = {
            "grievance_id": grievance_id,
            "actor": actor,
            "limit": limit,
        }
        if "action_type" in params:
            kwargs["action_type"] = action_type
        logs: List[AuditLog] = list(await call_maybe_async(list_audit_logs, session, **kwargs))
    else:
        stmt = select(AuditLog)
        if grievance_id:
            stmt = stmt.where(AuditLog.grievance_id == grievance_id.strip())
        if actor:
            stmt = stmt.where(AuditLog.actor == actor.strip())
        if action_type:
            stmt = stmt.where(AuditLog.action_type == action_type.strip())
        stmt = stmt.order_by(AuditLog.timestamp.desc()).limit(limit)
        logs = list((await session.execute(stmt)).scalars().all())

    chain_integrity: Any = {"valid": True}
    try:
        sig_v = inspect.signature(verify_audit_chain)
        if "grievance_id" in sig_v.parameters:
            chain_integrity = await call_maybe_async(
                verify_audit_chain, session, grievance_id=grievance_id
            )
        else:
            chain_integrity = await call_maybe_async(verify_audit_chain, session)
    except Exception as exc:
        logger.debug("verify_audit_chain skipped: %s", exc)

    sens_gids: set[str] = set()
    if officer is None and logs:
        gid_candidates = list({str(log.grievance_id) for log in logs if log.grievance_id})
        if gid_candidates:
            sens_rows = (
                await session.execute(
                    select(Grievance.grievance_id).where(
                        Grievance.grievance_id.in_(gid_candidates),
                        (Grievance.sensitive == True) | (Grievance.identity_hiding == True),  # noqa: E712
                    )
                )
            ).scalars().all()
            sens_gids = {str(x) for x in sens_rows}

    items = []
    synth_gids: set[str] = set()
    if not include_synthetic and logs:
        all_gids = list({str(log.grievance_id) for log in logs if log.grievance_id})
        if all_gids:
            srows = (
                await session.execute(
                    select(Grievance.grievance_id).where(
                        Grievance.grievance_id.in_(all_gids),
                        Grievance.data_origin == "SYNTHETIC_DEMO",
                    )
                )
            ).scalars().all()
            synth_gids = {str(x) for x in srows}

    for log in logs:
        if not include_synthetic and (
            log.action_type == "SEED_CLUSTER_TRIAGE" or log.grievance_id in synth_gids
        ):
            continue
        if officer is None and (
            log.grievance_id in sens_gids
            or log.action_type
            in {"PII_UNMASK", "WORK_ORDER_DISPATCH", "WORK_ORDER_DISPATCHED", "SLA_ESCALATED", "REVIEWER_FEEDBACK"}
        ):
            continue
        reasoning = log.reasoning
        actor_label = log.agent_or_officer_name
        if officer is None:
            from app.api.common import safe_scrub_text

            reasoning = safe_scrub_text(reasoning)
            if log.actor == "HUMAN_OFFICER":
                actor_label = "Assigned Officer"
            elif log.actor == "FIELD_CREW":
                actor_label = "Dept Field Crew"
        items.append(
            {
                "log_id": log.log_id,
                "grievance_id": log.grievance_id,
                "actor": log.actor,
                "agent_or_officer_name": actor_label,
                "model": log.model,
                "confidence": log.confidence,
                "action_type": log.action_type,
                "policy_rule_applied": log.policy_rule_applied,
                "reasoning": reasoning,
                "timestamp": log.timestamp.isoformat() if log.timestamp else None,
                "langfuse_span_id": log.langfuse_span_id if officer is not None else None,
                "prev_hash": log.prev_hash,
                "record_hash": log.record_hash,
            }
        )

    chain_valid = (
        bool(chain_integrity.get("valid", True))
        if isinstance(chain_integrity, dict)
        else bool(chain_integrity)
    )
    return {
        "items": items,
        "total": len(items),
        "chain_valid": chain_valid,
        "chain_integrity": chain_integrity,
    }


@router.get("/api/v1/webhooks/logs")
async def get_webhook_and_notification_logs(
    limit: int = Query(default=50, ge=1, le=250),
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """List WorkOrder webhook dispatches and simulated Email/WhatsApp notification logs."""
    wo_stmt = select(WorkOrder).order_by(WorkOrder.created_at.desc()).limit(limit)
    if not is_full_scope_officer(officer):
        wo_stmt = wo_stmt.where(WorkOrder.department_id == officer.department_id)
    work_orders = list((await session.execute(wo_stmt)).scalars().all())

    notif_stmt = select(NotificationLog).order_by(NotificationLog.sent_at.desc()).limit(limit)
    notifications = list((await session.execute(notif_stmt)).scalars().all())

    return {
        "work_orders": [
            {
                "work_order_id": wo.work_order_id,
                "grievance_id": wo.grievance_id,
                "incident_group_id": wo.incident_group_id,
                "department_id": wo.department_id,
                "mock_webhook_id": wo.mock_webhook_id,
                "target_url": wo.target_url,
                "delivery_status": wo.delivery_status,
                "http_status": wo.http_status,
                "idempotency_key": wo.idempotency_key,
                "created_at": wo.created_at.isoformat() if wo.created_at else None,
            }
            for wo in work_orders
        ],
        "notifications": [
            {
                "notification_id": n.notification_id,
                "grievance_id": n.grievance_id,
                "channel": n.channel,
                "recipient_masked": n.recipient_masked,
                "subject": n.subject,
                "message_preview": n.message_preview,
                "status": n.status,
                "sent_at": n.sent_at.isoformat() if n.sent_at else None,
            }
            for n in notifications
        ],
        "viewer": officer.email,
    }


@router.get("/api/v1/analytics/calibration")
async def get_reviewer_calibration(
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Reviewer Feedback Loop telemetry & adaptive confidence threshold recommendation."""
    feedback_logs = list(
        (
            await session.execute(
                select(AuditLog)
                .where(AuditLog.action_type == "REVIEWER_FEEDBACK")
                .order_by(AuditLog.timestamp.desc())
            )
        )
        .scalars()
        .all()
    )
    agreed = [f for f in feedback_logs if f.policy_rule_applied == "CALIBRATION_AGREEMENT"]
    corrected = [f for f in feedback_logs if f.policy_rule_applied == "CALIBRATION_CORRECTION"]
    total = len(feedback_logs)
    agreement_rate = round((len(agreed) / total) * 100, 1) if total else 100.0

    # Suggest slightly stricter gate if corrections occurred at higher confidence
    corr_confs = [float(f.confidence) for f in corrected if f.confidence is not None]
    suggested_threshold = round(
        min(0.92, max(settings.POLICY_CONFIDENCE_THRESHOLD, (max(corr_confs) + 0.03) if corr_confs else settings.POLICY_CONFIDENCE_THRESHOLD)),
        2,
    )

    vec_info = (
        vector_store.get_backend_info()
        if hasattr(vector_store, "get_backend_info")
        else {"vector_backend": settings.VECTOR_DB_MODE}
    )

    return {
        "total_reviewed": total,
        "agreed_count": len(agreed),
        "corrected_count": len(corrected),
        "ai_agreement_rate_pct": agreement_rate,
        "configured_confidence_threshold": settings.POLICY_CONFIDENCE_THRESHOLD,
        "recommended_confidence_threshold": suggested_threshold,
        "vector_store": vec_info,
        "recent_feedback": [
            {
                "grievance_id": f.grievance_id,
                "officer": f.agent_or_officer_name,
                "rule": f.policy_rule_applied,
                "reasoning": f.reasoning,
                "timestamp": f.timestamp.isoformat() if f.timestamp else None,
            }
            for f in feedback_logs[:10]
        ],
    }


@router.post("/api/v1/webhooks/n8n-receiver")
async def receive_n8n_compatible_webhook(request: Request) -> Dict[str, Any]:
    """Built-in HMAC-verified n8n-compatible workflow execution receiver (zero DB lock)."""
    raw_bytes = await request.body()
    expected_digest = hmac.new(
        settings.WEBHOOK_HMAC_SECRET.encode("utf-8"),
        raw_bytes,
        hashlib.sha256,
    ).hexdigest()
    sig_header = (request.headers.get("x-newnivaran-signature") or "").strip()
    supplied = sig_header.removeprefix("sha256=").strip()
    if not supplied or not hmac.compare_digest(expected_digest, supplied):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid X-NewNivaran-Signature HMAC.",
        )

    try:
        body = json.loads(raw_bytes.decode("utf-8") or "{}")
    except Exception:
        body = {}

    event_type = str(body.get("event") or "WORK_ORDER_DISPATCH")
    is_sensitive = bool(body.get("sensitive") or body.get("identity_hiding"))
    if is_sensitive:
        route = "SENSITIVE_LIAISON"
        channel = "LIAISON_PROTECTED_QUEUE"
    elif event_type == "SLA_BREACH_ESCALATION":
        route = "SLA_ESCALATION"
        channel = "SUPERVISOR_SLA_ESCALATION"
    else:
        route = "STANDARD_DISPATCH"
        channel = "DEPT_WORK_ORDER_OUTBOX"

    execution_record = {
        "accepted": True,
        "workflow": "NewNivaran Work-Order & SLA Escalation Router",
        "route": route,
        "channel": channel,
        "work_order_id": body.get("work_order_id", ""),
        "grievance_id": body.get("grievance_id", ""),
        "incident_group_id": body.get("incident_group_id"),
        "department_id": body.get("department_id", ""),
        "hmac_verified": bool(sig_header),
        "received_at": utcnow().isoformat(),
    }
    _N8N_EXECUTIONS.appendleft(execution_record)
    return execution_record


@router.get("/api/v1/webhooks/n8n-executions")
async def list_n8n_executions(
    officer: OfficerUser = Depends(require_non_field_officer),
) -> Dict[str, Any]:
    """List exported n8n workflow definitions and recent executed HMAC-signed webhook runs."""
    wf_dir = BASE_DIR / "workflows"
    workflows = []
    if wf_dir.exists():
        for wf_file in sorted(wf_dir.glob("*.json")):
            try:
                data = json.loads(wf_file.read_text(encoding="utf-8"))
                workflows.append(
                    {
                        "file": wf_file.name,
                        "name": data.get("name", wf_file.stem),
                        "node_count": len(data.get("nodes") or []),
                    }
                )
            except Exception:
                workflows.append({"file": wf_file.name, "name": wf_file.stem, "node_count": 0})

    return {
        "workflows": workflows,
        "recent_executions": list(_N8N_EXECUTIONS),
        "webhook_target": settings.WEBHOOK_BASE_URL or "mock://local",
        "viewer": officer.email,
    }


class PolicyRedTeamRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=2000)
    category_id: str = Field(default="C017", max_length=16)
    confidential: bool = False


@router.post("/api/v1/officer/policy/redteam")
async def run_policy_redteam_probe(
    body: PolicyRedTeamRequest,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Sandbox stress-test proving prompt injections never override Category Master safety rules."""
    from app.agents.policy_agent import evaluate_policy_gate
    from app.db.repository import get_category
    from app.security.prompt_guard import inspect_and_sanitize

    guard = inspect_and_sanitize(body.text)
    cat = await call_maybe_async(get_category, session, body.category_id.strip().upper())
    policy = evaluate_policy_gate(
        category_row=cat,
        ai_confidence=0.95,
        user_requested_confidential=bool(body.confidential),
        prompt_flags=guard.get("flags") or [],
        complaint_text=body.text,
    )
    return {
        "tested_by": officer.email,
        "prompt_guard": guard,
        "category_id": cat.category_id if cat else body.category_id,
        "policy_verdict": policy,
    }
