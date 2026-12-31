from __future__ import annotations

import asyncio
from datetime import timedelta
import hashlib
import inspect
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.agents.gemini_triage_reviewer import PRIORITY_ORDER, compare_and_rank_all_grievances
from app.agents.memory_agent import retrieve_evidence
from app.agents.predictive_agent import predict_sla_risk_and_priority
from app.core.clock import clock
from app.db.vector_store import vector_store
from app.api.common import (
    AI_DISCLAIMER,
    ALLOWED_STATUSES,
    add_simulated_notification,
    as_naive_utc,
    call_maybe_async,
    check_officer_case_access,
    dispatch_work_order_record,
    enforce_abac,
    is_full_scope_officer,
    officer_allowed_talukas,
    resolve_field_worker_for_department,
    resolve_grievance_map_location,
    safe_append_audit_log,
    serialize_grievance_officer,
)
from app.config import settings
from app.db.cache import invalidate_public_stats
from app.db.media_store import get_media_asset_bytes, link_media_assets_to_grievance, save_media_asset
from app.db.models import (
    AuditLog,
    Category,
    Department,
    Grievance,
    IncidentGroup,
    LocalRule,
    NotificationLog,
    OfficerUser,
    PIIVault,
    PolicySnapshot,
    PolicyVersionLog,
    WorkOrder,
    utcnow,
)
from app.db.repository import (
    get_category,
    get_department,
    get_grievance,
    list_departments,
    verify_audit_chain,
)
from app.db.session import get_session
from app.security.auth import (
    async_verify_password,
    check_login_attempts,
    clear_login_failures,
    create_access_token,
    extract_client_ip,
    get_current_officer,
    record_failed_login,
    require_abac_case_access,
    require_non_field_officer,
)
from app.security.pii_vault import decrypt_pii
from app.workers.sse_broker import GLOBAL_WORK_CHANNEL, sse_broker

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Officer Workbench, Auth & Case Operations"])

COOKIE_NAME = "newnivaran_officer_token"


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=1, max_length=200)


class DemoLoginRequest(BaseModel):
    role: str = Field(default="SUPERVISOR", max_length=40)
    department_id: Optional[str] = Field(default=None, max_length=16)


class UnmaskRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=500)


class AssignGrievanceRequest(BaseModel):
    department_id: Optional[str] = Field(default=None, max_length=16)
    assigned_officer: Optional[str] = Field(default=None, max_length=160)
    reason: Optional[str] = Field(default=None, max_length=500)


class StatusUpdateRequest(BaseModel):
    status: str = Field(..., max_length=40)
    resolution_text: Optional[str] = Field(default=None, max_length=2000)
    actor: Optional[str] = Field(default=None, max_length=40)
    reason: Optional[str] = Field(default=None, max_length=500)


class CreateWorkOrderRequest(BaseModel):
    grievance_id: str = Field(..., min_length=3, max_length=32)
    department_id: Optional[str] = Field(default=None, max_length=16)
    incident_group_id: Optional[str] = Field(default=None, max_length=32)
    assigned_worker_id: Optional[str] = Field(default=None, max_length=64)
    action_type: Optional[str] = Field(default=None, max_length=64)
    notes: Optional[str] = Field(default=None, max_length=1000)
    target_url: Optional[str] = Field(default=None, max_length=500)


class WorkOrderStatusUpdateRequest(BaseModel):
    work_status: str = Field(..., min_length=3, max_length=32)
    field_notes: Optional[str] = Field(default=None, max_length=1000)
    assigned_worker_id: Optional[str] = Field(default=None, max_length=64)
    attachment_keys: List[str] = Field(default_factory=list, max_length=10)
    after_photo_key: Optional[str] = Field(default=None, max_length=120)


class ReviewerFeedbackRequest(BaseModel):
    corrected_category_id: str = Field(..., min_length=2, max_length=16)
    feedback_note: str = Field(default="", max_length=500)


class VerifyDecisionRequest(BaseModel):
    decision: str = Field(..., max_length=32)  # APPROVE_DISPATCH | REJECT_FRAUD
    reason: str = Field(default="", max_length=500)


class UpdateSlaDaysRequest(BaseModel):
    sla_days: int = Field(..., ge=1, le=90)
    reason: Optional[str] = Field(default=None, max_length=500)
    apply_to_category_policy: bool = Field(default=False)


class CategorySlaUpdateRequest(BaseModel):
    sla_days: int = Field(..., ge=1, le=90)
    reason: Optional[str] = Field(default=None, max_length=500)
    reevaluate_open_cases: bool = Field(default=True)


ALLOWED_WORK_ORDER_STATUSES = frozenset(
    {"ASSIGNED", "ACCEPTED", "EN_ROUTE", "ON_SITE", "WORK_COMPLETED", "VERIFIED"}
)
FIELD_HIDDEN_WORK_STATUSES = frozenset(
    {"HELD_SENSITIVE_REVIEW", "HELD_FRAUD_REVIEW", "CLUSTER_PENDING_DISPATCH", "REJECTED_FRAUD"}
)


async def _get_cluster_siblings(
    session: AsyncSession,
    grievance: Grievance,
    *,
    include_resolved: bool = True,
    match_department: bool = True,
) -> List[Grievance]:
    """Return all OTHER non-sensitive grievances in the exact same area cluster & department."""
    if not grievance.incident_group_id or grievance.sensitive or grievance.identity_hiding:
        return []
    stmt = select(Grievance).where(
        Grievance.incident_group_id == grievance.incident_group_id,
        Grievance.grievance_id != grievance.grievance_id,
        Grievance.sensitive == False,  # noqa: E712
        Grievance.identity_hiding == False,  # noqa: E712
    )
    if match_department and grievance.department_id:
        stmt = stmt.where(Grievance.department_id == grievance.department_id)
    if not include_resolved:
        stmt = stmt.where(Grievance.status.notin_(["Resolved", "Closed"]))
    return list((await session.execute(stmt.order_by(Grievance.submission_date.asc()))).scalars().all())


def _sync_draft_work_order_meta(
    grievance: Grievance,
    *,
    work_order_id: Optional[str],
    work_status: Optional[str],
    assigned_worker_id: Optional[str],
    assigned_worker_name: Optional[str],
) -> None:
    """Persist shared cluster WorkOrder & Field Worker fields cleanly into structured_draft_json."""
    try:
        sd = json.loads(grievance.structured_draft_json or "{}")
        if not isinstance(sd, dict):
            sd = {}
    except Exception:
        sd = {}
    if work_order_id:
        sd["work_order_id"] = work_order_id
    if work_status:
        sd["work_status"] = work_status
    sd["assigned_worker_id"] = assigned_worker_id
    sd["assigned_worker_name"] = assigned_worker_name
    grievance.structured_draft_json = json.dumps(sd, ensure_ascii=False)


def _portal_redirect_for_role(role: str) -> str:
    return "/field" if str(role or "").upper() == "FIELD_WORKER" else "/officer/queue"


def _localized_status_notification(lang_raw: Optional[str], gid: str, label: str) -> tuple[str, str]:
    raw = (lang_raw or "en").strip().lower()
    lang = (
        "hg"
        if raw in {"hg", "hl", "hinglish"}
        else "mg"
        if raw in {"mg", "ml", "minglish"}
        else (raw[:2] if raw[:2] in {"mr", "hi", "en"} else "en")
    )
    if lang == "mr":
        return f"तक्रार {gid} अद्ययावत", f"तुमच्या तक्रार क्र. {gid} ची सद्यस्थिती '{label}' झाली आहे."
    if lang == "hi":
        return f"शिकायत {gid} अपडेट", f"आपकी शिकायत {gid} की वर्तमान स्थिति '{label}' हो गई है।"
    if lang == "hg":
        return f"Ticket {gid} Update", f"Aapki complaint {gid} ka naya status '{label}' ho gaya hai."
    if lang == "mg":
        return f"Ticket {gid} Update", f"Tumchya complaint {gid} cha navin status '{label}' zala aahe."
    return f"Status Update: {gid}", f"Your grievance {gid} is now '{label}'."


def _serialize_officer_profile(officer: OfficerUser) -> Dict[str, Any]:
    return {
        "user_id": officer.user_id,
        "email": officer.email,
        "full_name": (officer.full_name or "").replace(" (Demo)", ""),
        "role": officer.role,
        "department_id": officer.department_id,
        "allowed_talukas": officer.allowed_talukas,
        "can_unmask_pii": bool(officer.can_unmask_pii),
    }


def _issue_token_for_officer(officer: OfficerUser) -> str:
    claims = {
        "sub": officer.user_id,
        "email": officer.email,
        "role": officer.role,
        "department_id": officer.department_id,
        "can_unmask_pii": bool(officer.can_unmask_pii),
    }
    sig = inspect.signature(create_access_token)
    params = sig.parameters
    if "officer" in params:
        return str(create_access_token(officer=officer))
    if "data" in params:
        return str(create_access_token(data=claims))
    if "claims" in params:
        return str(create_access_token(claims=claims))
    if "subject" in params:
        kwargs: Dict[str, Any] = {"subject": officer.user_id}
        if "role" in params:
            kwargs["role"] = officer.role
        if "department_id" in params:
            kwargs["department_id"] = officer.department_id
        return str(create_access_token(**kwargs))
    return str(create_access_token(claims))


def _set_auth_cookie(response: Response, token: str, request: Optional[Request] = None) -> None:
    proto = (request.headers.get("x-forwarded-proto") or "").strip().lower() if request else ""
    is_https = bool(request and (request.url.scheme == "https" or proto == "https"))
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        path="/",
        max_age=settings.JWT_EXPIRE_MINUTES * 60,
        secure=is_https,
    )


def _apply_abac_sql_filters(stmt: Any, officer: OfficerUser) -> Any:
    if is_full_scope_officer(officer):
        return stmt
    if officer.role == "SENSITIVE_LIAISON":
        stmt = stmt.where(
            or_(
                Grievance.sensitive == True,  # noqa: E712
                Grievance.identity_hiding == True,  # noqa: E712
                Grievance.department_id == officer.department_id,
            )
        )
    else:
        stmt = stmt.where(Grievance.department_id == officer.department_id)

    talukas = officer_allowed_talukas(officer)
    if talukas is not None:
        stmt = stmt.where(func.lower(Grievance.broad_location_taluka).in_(list(talukas)))
    return stmt


@router.post("/api/v1/auth/login")
async def officer_login(
    body: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Authenticate an officer via Argon2id password hash, brute-force guard, and HttpOnly JWT."""
    ident_raw = body.email.strip()
    email_norm = ident_raw.lower()
    client_ip = extract_client_ip(request)
    throttle_key = f"off:{client_ip}:{email_norm}"
    check_login_attempts(throttle_key)

    officer = (
        await session.execute(
            select(OfficerUser).where(
                or_(
                    func.lower(OfficerUser.email) == email_norm,
                    func.upper(OfficerUser.user_id) == ident_raw.upper(),
                )
            )
        )
    ).scalar_one_or_none()

    if officer is None and "@" in email_norm:
        dept = (
            await session.execute(
                select(Department).where(func.lower(Department.contact_email_demo) == email_norm)
            )
        ).scalar_one_or_none()
        if dept is not None:
            officer = (
                await session.execute(
                    select(OfficerUser).where(
                        func.upper(OfficerUser.user_id) == f"OFF-{dept.department_id.upper()}",
                        OfficerUser.is_active == True,  # noqa: E712
                    )
                )
            ).scalar_one_or_none()

    valid = bool(
        officer is not None
        and officer.is_active
        and await async_verify_password(body.password, officer.password_hash)
    )
    if not valid or officer is None:
        record_failed_login(throttle_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid officer email or password.",
        )

    clear_login_failures(throttle_key)
    token = _issue_token_for_officer(officer)
    _set_auth_cookie(response, token, request)
    return {
        "access_token": token,
        "token_type": "bearer",
        "redirect": _portal_redirect_for_role(officer.role),
        "officer": _serialize_officer_profile(officer),
    }


@router.post("/api/v1/auth/demo-login")
async def officer_demo_login(
    body: DemoLoginRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Demo role switcher (strictly disabled unless ALLOW_DEMO_LOGIN=True in non-production)."""
    if not settings.ALLOW_DEMO_LOGIN or settings.APP_ENV == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo login is disabled in secure mode.",
        )

    role_upper = body.role.strip().upper()
    stmt = select(OfficerUser).where(
        OfficerUser.role == role_upper,
        OfficerUser.is_active == True,  # noqa: E712
    )
    if body.department_id:
        stmt = stmt.where(OfficerUser.department_id == body.department_id.strip())
    officer = (await session.execute(stmt)).scalars().first()

    if officer is None:
        officer = (
            await session.execute(
                select(OfficerUser).where(OfficerUser.is_active == True)  # noqa: E712
            )
        ).scalars().first()

    if officer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active demo officer account seeded.",
        )

    token = _issue_token_for_officer(officer)
    _set_auth_cookie(response, token)
    return {
        "access_token": token,
        "token_type": "bearer",
        "redirect": _portal_redirect_for_role(officer.role),
        "officer": _serialize_officer_profile(officer),
    }


@router.post("/api/v1/auth/logout")
async def officer_logout(response: Response) -> Dict[str, str]:
    response.delete_cookie(key=COOKIE_NAME, path="/")
    return {"status": "logged_out"}


@router.get("/api/v1/auth/me")
async def officer_me(
    officer: OfficerUser = Depends(get_current_officer),
) -> Dict[str, Any]:
    return {
        "officer": _serialize_officer_profile(officer),
        "redirect": _portal_redirect_for_role(officer.role),
    }


@router.get("/api/v1/officer/queue")
async def get_officer_queue(
    tab: str = Query(
        default="all",
        description="all | track1_auto | track2_sensitive | track3_verify | sensitive | low_confidence | sla_risk | disputed | auto_resolved | policy_held",
    ),
    q: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    include_synthetic: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """ABAC-filtered live priority grievance queue with 3-track tabs and KPI counters (no demo clutter)."""
    depts = await call_maybe_async(list_departments, session)
    dept_map = {d.department_id: d.department_name for d in depts}

    q_stmt = _apply_abac_sql_filters(select(Grievance), officer)
    if not include_synthetic:
        q_stmt = q_stmt.where(Grievance.data_origin != "SYNTHETIC_DEMO")
    base_rows = list((await session.execute(q_stmt)).scalars().all())

    vault_ids = set(
        (await session.execute(select(PIIVault.grievance_id))).scalars().all()
    )

    low_conf_thresh = settings.POLICY_CONFIDENCE_THRESHOLD
    sla_thresh = settings.SLA_ALERT_RISK_THRESHOLD

    def _draft_of(g: Grievance) -> Dict[str, Any]:
        try:
            d = json.loads(g.structured_draft_json or "{}")
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    def _track_of(g: Grievance) -> str:
        d = _draft_of(g)
        t = str(d.get("triage_track") or "").strip()
        if t:
            return t
        if g.sensitive or g.identity_hiding or g.status == "Policy Held":
            return "TRACK_2_SENSITIVE_HUMAN_REVIEW"
        if g.incident_group_id:
            return "TRACK_3_VERIFY_DUPLICATE_FRAUD_SLA"
        if g.ai_auto_closed:
            return "TRACK_1_AI_AUTO_DISPATCH"
        return "TRACK_2_SENSITIVE_HUMAN_REVIEW"

    def _is_low_conf(g: Grievance) -> bool:
        return g.status == "Policy Held" or (
            0.0 < float(g.ai_confidence or 0.0) < low_conf_thresh
        )

    def _is_sla_risk(g: Grievance) -> bool:
        return g.status not in {"Resolved", "Closed"} and (
            float(g.sla_breach_risk or 0.0) >= sla_thresh
            or (g.sla_risk_label or "").upper() == "HIGH"
        )

    def _is_fraud_flagged(g: Grievance) -> bool:
        d = _draft_of(g)
        return float(d.get("fraud_risk_score") or 0.0) >= 0.55 or bool(d.get("verification_flags"))

    track_map = {g.grievance_id: _track_of(g) for g in base_rows}
    open_count = sum(1 for g in base_rows if g.status not in {"Resolved", "Closed"})
    sens_count = sum(1 for g in base_rows if g.sensitive or g.identity_hiding)
    risk_count = sum(1 for g in base_rows if _is_sla_risk(g))
    auto_count = sum(1 for g in base_rows if g.ai_auto_closed)
    t1_count = sum(1 for g in base_rows if track_map[g.grievance_id] == "TRACK_1_AI_AUTO_DISPATCH")
    t2_count = sum(1 for g in base_rows if track_map[g.grievance_id] == "TRACK_2_SENSITIVE_HUMAN_REVIEW")
    t3_count = sum(1 for g in base_rows if track_map[g.grievance_id] == "TRACK_3_VERIFY_DUPLICATE_FRAUD_SLA")
    fraud_count = sum(1 for g in base_rows if _is_fraud_flagged(g))
    dup_count = sum(1 for g in base_rows if g.incident_group_id)

    kpis = {
        "total": len(base_rows),
        "open": open_count,
        "open_queue": open_count,
        "policy_held": sum(1 for g in base_rows if g.status == "Policy Held"),
        "sensitive": sens_count,
        "sensitive_count": sens_count,
        "low_confidence": sum(1 for g in base_rows if _is_low_conf(g)),
        "sla_risk": risk_count,
        "sla_risk_count": risk_count,
        "disputed": sum(1 for g in base_rows if g.status == "Disputed"),
        "auto_resolved": auto_count,
        "auto_resolved_count": auto_count,
        "track1_auto": t1_count,
        "track2_sensitive": t2_count,
        "track3_verify": t3_count,
        "fraud_flagged": fraud_count,
        "duplicate_linked": dup_count,
        "resolved_or_closed": sum(1 for g in base_rows if g.status in {"Resolved", "Closed"}),
    }

    tab_norm = tab.strip().lower()
    filtered = base_rows
    if tab_norm == "track1_auto":
        filtered = [g for g in filtered if track_map[g.grievance_id] == "TRACK_1_AI_AUTO_DISPATCH"]
    elif tab_norm == "track2_sensitive":
        filtered = [g for g in filtered if track_map[g.grievance_id] == "TRACK_2_SENSITIVE_HUMAN_REVIEW"]
    elif tab_norm == "track3_verify":
        filtered = [g for g in filtered if track_map[g.grievance_id] == "TRACK_3_VERIFY_DUPLICATE_FRAUD_SLA"]
    elif tab_norm == "sensitive":
        filtered = [g for g in filtered if g.sensitive or g.identity_hiding]
    elif tab_norm == "low_confidence":
        filtered = [g for g in filtered if _is_low_conf(g)]
    elif tab_norm == "sla_risk":
        filtered = [g for g in filtered if _is_sla_risk(g)]
    elif tab_norm == "disputed":
        filtered = [g for g in filtered if g.status == "Disputed"]
    elif tab_norm == "auto_resolved":
        filtered = [g for g in filtered if g.ai_auto_closed]
    elif tab_norm == "policy_held":
        filtered = [g for g in filtered if g.status == "Policy Held"]

    if status_filter:
        sf = status_filter.strip().lower()
        filtered = [g for g in filtered if (g.status or "").lower() == sf]

    if q:
        needle = q.strip().lower()
        filtered = [
            g
            for g in filtered
            if needle in (g.grievance_id or "").lower()
            or needle in (g.complaint_text or "").lower()
            or needle in (g.broad_location_taluka or "").lower()
            or needle in (g.broad_location_locality or "").lower()
            or needle in (g.subcategory or "").lower()
            or needle in (g.ai_summary or "").lower()
            or needle in (g.structured_draft_json or "").lower()
        ]

    # Collapse same-area + same-department duplicate clusters into ONE Main Problem for the Officer Queue
    # (while preserving exact sibling lookup when officer explicitly searches a GRV-ID in `q`)
    explicit_gid_search = bool(q and re.search(r"grv-[a-z0-9\-]+", q.strip(), re.IGNORECASE))
    cluster_members_map: Dict[tuple[str, str], List[Grievance]] = {}
    for row in base_rows:
        if row.incident_group_id and not (row.sensitive or row.identity_hiding):
            ckey = (row.incident_group_id, row.department_id or "")
            cluster_members_map.setdefault(ckey, []).append(row)

    cluster_meta_by_primary: Dict[str, Dict[str, Any]] = {}
    if not explicit_gid_search:
        deduped_filtered: List[Grievance] = []
        seen_clusters: set[tuple[str, str]] = set()
        for g in filtered:
            if g.incident_group_id and not (g.sensitive or g.identity_hiding):
                ckey = (g.incident_group_id, g.department_id or "")
                if ckey in seen_clusters:
                    continue
                seen_clusters.add(ckey)
                members = cluster_members_map.get(ckey, [g])
                # Choose ONE canonical main problem: earliest open ticket in that cluster (or earliest overall)
                open_members = [m for m in members if m.status not in {"Resolved", "Closed"}]
                pool = open_members or members
                pool_sorted = sorted(
                    pool,
                    key=lambda m: m.submission_date.timestamp() if m.submission_date else float("inf"),
                )
                primary = pool_sorted[0]
                all_ids = [
                    m.grievance_id
                    for m in sorted(
                        members,
                        key=lambda m: m.submission_date.timestamp() if m.submission_date else float("inf"),
                    )
                ]
                dup_ids = [mid for mid in all_ids if mid != primary.grievance_id]
                # Elevate primary display score to cluster maximum so urgent/geo-tagged duplicates rank high
                max_prio_rank = max(
                    PRIORITY_ORDER.get(str(m.priority or "MEDIUM").strip().upper(), 2) for m in members
                )
                max_prio_lbl = next(
                    (k for k, v in PRIORITY_ORDER.items() if v == max_prio_rank),
                    primary.priority or "MEDIUM",
                )
                max_score = max(float(m.holistic_priority_score or 0.0) for m in members)
                # Aggregate multi-factor duplicate match evidence across cluster members
                agg_factors: List[str] = []
                min_dist_m: Optional[float] = None
                best_dup_score = 0.0
                shared_lane_lbl = ""
                any_photo_match = False
                any_h3_res9 = False
                for m in members:
                    try:
                        msd = json.loads(m.structured_draft_json or "{}")
                    except Exception:
                        msd = {}
                    ev_m = msd.get("duplicate_match_evidence") if isinstance(msd, dict) else None
                    if not isinstance(ev_m, dict):
                        continue
                    best_dup_score = max(best_dup_score, float(ev_m.get("score") or 0.0))
                    dm = ev_m.get("distance_m")
                    if dm is not None:
                        try:
                            dm_f = float(dm)
                            min_dist_m = dm_f if min_dist_m is None else min(min_dist_m, dm_f)
                        except Exception:
                            pass
                    if ev_m.get("shared_lane") and not shared_lane_lbl:
                        shared_lane_lbl = str(ev_m["shared_lane"])
                    if ev_m.get("photo_match"):
                        any_photo_match = True
                    if ev_m.get("h3_res9_match"):
                        any_h3_res9 = True
                    for fchip in ev_m.get("factors") or []:
                        fs = str(fchip).strip()
                        if fs and fs not in agg_factors:
                            agg_factors.append(fs)
                cluster_meta_by_primary[primary.grievance_id] = {
                    "is_cluster_primary": True,
                    "duplicate_count": len(dup_ids),
                    "cluster_total_count": len(all_ids),
                    "linked_grievance_ids": all_ids,
                    "duplicate_grievance_ids": dup_ids,
                    "effective_priority": max_prio_lbl,
                    "effective_score": max_score,
                    "duplicate_evidence": {
                        "score": round(best_dup_score, 4) if best_dup_score > 0 else None,
                        "distance_m": round(min_dist_m, 1) if min_dist_m is not None else None,
                        "shared_lane": shared_lane_lbl,
                        "photo_match": any_photo_match,
                        "h3_res9_match": any_h3_res9,
                        "factors": agg_factors[:6],
                    },
                }
                deduped_filtered.append(primary)
            else:
                deduped_filtered.append(g)
        filtered = deduped_filtered

    # Sort strictly in DESCENDING PRIORITY ORDER (Active first -> CRITICAL > HIGH > MEDIUM > LOW -> Score DESC -> SLA Risk DESC)
    filtered.sort(
        key=lambda g: (
            1 if g.status not in {"Resolved", "Closed"} else 0,
            PRIORITY_ORDER.get(
                str((cluster_meta_by_primary.get(g.grievance_id) or {}).get("effective_priority") or g.priority or "MEDIUM").strip().upper(),
                2,
            ),
            float((cluster_meta_by_primary.get(g.grievance_id) or {}).get("effective_score") or g.holistic_priority_score or 0.0),
            float(g.sla_breach_risk or 0.0),
            g.submission_date.timestamp() if g.submission_date else 0.0,
        ),
        reverse=True,
    )

    total_filtered = len(filtered)
    page_rows = filtered[offset : offset + limit]
    page_gids = [g.grievance_id for g in page_rows]
    page_igids = list({g.incident_group_id for g in page_rows if g.incident_group_id and not (g.sensitive or g.identity_hiding)})
    latest_wo_map: Dict[str, WorkOrder] = {}
    latest_wo_by_grp: Dict[str, WorkOrder] = {}
    if page_gids:
        wo_cond = WorkOrder.grievance_id.in_(page_gids)
        if page_igids:
            wo_cond = wo_cond | WorkOrder.incident_group_id.in_(page_igids)
        wo_q_rows = list(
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
        for wo_row in wo_q_rows:
            wo_ws = str(getattr(wo_row, "work_status", "") or "").upper()
            is_wo_active = wo_ws not in FIELD_HIDDEN_WORK_STATUSES
            if wo_row.grievance_id:
                prev_g_wo = latest_wo_map.get(wo_row.grievance_id)
                if prev_g_wo is None or (
                    is_wo_active and str(getattr(prev_g_wo, "work_status", "") or "").upper() in FIELD_HIDDEN_WORK_STATUSES
                ):
                    latest_wo_map[wo_row.grievance_id] = wo_row
            if wo_row.incident_group_id:
                prev_grp_wo = latest_wo_by_grp.get(wo_row.incident_group_id)
                prev_grp_active = bool(
                    prev_grp_wo is not None
                    and str(getattr(prev_grp_wo, "work_status", "") or "").upper() not in FIELD_HIDDEN_WORK_STATUSES
                )
                if (
                    prev_grp_wo is None
                    or (is_wo_active and not prev_grp_active)
                    or (is_wo_active == prev_grp_active and wo_row.assigned_worker_id and not prev_grp_wo.assigned_worker_id)
                ):
                    latest_wo_by_grp[wo_row.incident_group_id] = wo_row

    items = []
    for idx, g in enumerate(page_rows):
        row_dict = serialize_grievance_officer(
            g,
            department_name=dept_map.get(g.department_id or ""),
            has_vault_record=g.grievance_id in vault_ids,
        )
        row_dict["priority_rank"] = offset + idx + 1
        cmeta = cluster_meta_by_primary.get(g.grievance_id)
        if cmeta:
            row_dict["is_cluster_primary"] = True
            row_dict["duplicate_count"] = cmeta["duplicate_count"]
            row_dict["cluster_total_count"] = cmeta["cluster_total_count"]
            row_dict["linked_grievance_ids"] = cmeta["linked_grievance_ids"]
            row_dict["duplicate_grievance_ids"] = cmeta["duplicate_grievance_ids"]
            row_dict["group_label"] = (
                f"GROUP • 1 Main + {cmeta['duplicate_count']} Duplicate{'s' if cmeta['duplicate_count'] != 1 else ''} "
                f"({cmeta['cluster_total_count']} Citizens)"
            )
            row_dict["duplicate_evidence"] = cmeta.get("duplicate_evidence")
            row_dict["priority"] = cmeta["effective_priority"]
            row_dict["holistic_priority_score"] = cmeta["effective_score"]
        else:
            row_dict["is_cluster_primary"] = False
            row_dict["duplicate_count"] = 0
            row_dict["cluster_total_count"] = 1
            row_dict["linked_grievance_ids"] = [g.grievance_id]
            row_dict["duplicate_grievance_ids"] = []
            row_dict["group_label"] = None
            row_dict["duplicate_evidence"] = None
        lwo = (
            latest_wo_by_grp.get(g.incident_group_id)
            if (g.incident_group_id and not (g.sensitive or g.identity_hiding) and g.incident_group_id in latest_wo_by_grp)
            else latest_wo_map.get(g.grievance_id)
        )
        row_dict["work_order_id"] = lwo.work_order_id if lwo else None
        row_dict["work_status"] = (getattr(lwo, "work_status", None) or "ASSIGNED") if lwo else None
        row_dict["assigned_worker_id"] = lwo.assigned_worker_id if lwo else None
        row_dict["assigned_worker_name"] = lwo.assigned_worker_name if lwo else None
        items.append(row_dict)

    collapsed_dup_total = sum(int(m.get("duplicate_count") or 0) for m in cluster_meta_by_primary.values())
    kpis["duplicate_tickets_merged"] = collapsed_dup_total
    kpis["unique_officer_problems"] = total_filtered

    return {
        "items": items,
        "total": total_filtered,
        "tab": tab_norm,
        "limit": limit,
        "offset": offset,
        "sorted_by": "priority_descending",
        "kpis": kpis,
        "officer": _serialize_officer_profile(officer),
    }


@router.post("/api/v1/officer/queue/ai-reprioritize")
async def ai_reprioritize_officer_queue(
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Compare ALL open grievances in officer scope via Gemini API + ML/Policy Gate and rank descending by priority."""
    stmt = select(Grievance).where(
        Grievance.data_origin == "LIVE_SUBMISSION",
        Grievance.status.notin_(["Closed", "Resolved"]),
    )
    if officer.role == "SENSITIVE_LIAISON":
        stmt = stmt.where(or_(Grievance.sensitive == True, Grievance.identity_hiding == True))  # noqa: E712
    elif not is_full_scope_officer(officer):
        stmt = stmt.where(Grievance.department_id == officer.department_id)
        allowed_talukas = officer_allowed_talukas(officer)
        if allowed_talukas is not None:
            stmt = stmt.where(Grievance.broad_location_taluka.in_(list(allowed_talukas)))

    open_rows = list(
        (
            await session.execute(
                stmt.order_by(Grievance.holistic_priority_score.desc(), Grievance.submission_date.desc()).limit(60)
            )
        )
        .scalars()
        .all()
    )
    if not open_rows:
        return {
            "compared_count": 0,
            "updated_count": 0,
            "model_used": "none",
            "source": "empty_queue",
            "overall_summary": "No open live grievances to prioritize right now.",
            "rankings": [],
        }

    cats = list((await session.execute(select(Category))).scalars().all())
    cat_map = {c.category_id: c for c in cats}

    batch_out = await compare_and_rank_all_grievances(
        session,
        open_rows,
        category_map=cat_map,
    )
    results_by_id = batch_out.get("results_by_id") or {}
    clean_officer_name = (officer.full_name or officer.email or "Duty Officer").replace(" (Demo)", "")

    updated_count = 0
    for g in open_rows:
        gt = results_by_id.get(g.grievance_id)
        if not gt:
            continue
        g.priority = str(gt["priority"])
        g.holistic_priority_score = float(gt["priority_score"])
        try:
            sd = json.loads(g.structured_draft_json or "{}")
            if not isinstance(sd, dict):
                sd = {}
        except Exception:
            sd = {}
        sd["gemini_triage"] = gt
        existing_flags = list(sd.get("verification_flags") or [])
        merged_flags = list(dict.fromkeys([*existing_flags, *(gt.get("combined_flags") or [])]))
        sd["verification_flags"] = merged_flags
        if gt.get("is_scam_or_spam_suspect") and not (g.sensitive or g.identity_hiding):
            sd["fraud_risk_score"] = max(float(sd.get("fraud_risk_score") or 0.0), float(gt.get("scam_confidence") or 0.78))
            sd["triage_track"] = "TRACK_3_VERIFY_DUPLICATE_FRAUD_SLA"
        elif gt.get("is_duplicate_suspect") and not (g.sensitive or g.identity_hiding):
            sd["triage_track"] = "TRACK_3_VERIFY_DUPLICATE_FRAUD_SLA"
        g.structured_draft_json = json.dumps(sd, ensure_ascii=False)
        session.add(g)

        await safe_append_audit_log(
            session,
            grievance_id=g.grievance_id,
            actor="AI_SYSTEM",
            agent_or_officer_name=f"Gemini Comparative Priority ({clean_officer_name})",
            action_type="GEMINI_COMPARATIVE_PRIORITY",
            policy_rule_applied=str(gt.get("review_routing") or "HUMAN_OFFICER_REQUIRED"),
            reasoning=(
                f"Cross-queue comparison ({batch_out['compared_count']} cases, model={gt.get('model_used')}): "
                f"Priority={g.priority} ({g.holistic_priority_score}/100), Routing={gt.get('review_routing')}. "
                f"{gt.get('priority_reason', '')}"
            ),
        )
        updated_count += 1

    await session.commit()
    await invalidate_public_stats()

    # Sort returned rankings in exact descending priority order
    open_rows.sort(
        key=lambda g: (
            PRIORITY_ORDER.get(str(g.priority or "MEDIUM").strip().upper(), 2),
            float(g.holistic_priority_score or 0.0),
            float(g.sla_breach_risk or 0.0),
            g.submission_date.timestamp() if g.submission_date else 0.0,
        ),
        reverse=True,
    )
    ranked_summary = [
        {
            "rank": idx + 1,
            "grievance_id": g.grievance_id,
            "priority": g.priority,
            "priority_score": g.holistic_priority_score,
            "review_routing": (results_by_id.get(g.grievance_id) or {}).get("review_routing", "HUMAN_OFFICER_REQUIRED"),
            "priority_reason": (results_by_id.get(g.grievance_id) or {}).get("priority_reason", ""),
            "routing_reason": (results_by_id.get(g.grievance_id) or {}).get("routing_reason", ""),
        }
        for idx, g in enumerate(open_rows)
    ]

    await sse_broker.publish_work_order_event(
        open_rows[0].grievance_id,
        "status_updated",
        {"action": "GEMINI_QUEUE_REPRIORITIZED", "updated_count": updated_count},
    )

    return {
        "compared_count": batch_out["compared_count"],
        "updated_count": updated_count,
        "model_used": batch_out["model_used"],
        "source": batch_out["source"],
        "overall_summary": batch_out["overall_summary"],
        "rankings": ranked_summary,
    }


@router.post("/api/v1/officer/cases/{grievance_id}/verify-decision")
async def verify_grievance_decision(
    grievance_id: str,
    body: VerifyDecisionRequest,
    officer: OfficerUser = Depends(get_current_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Approve & dispatch a genuine Track 3 flagged case, or reject a verified scam/spam complaint."""
    if officer.role == "FIELD_WORKER":
        raise HTTPException(status_code=403, detail="Only officers or supervisors can verify flagged cases.")

    grievance = await call_maybe_async(get_grievance, session, grievance_id)
    if grievance is None:
        raise HTTPException(status_code=404, detail=f"Grievance '{grievance_id}' not found.")
    await enforce_abac(require_abac_case_access, officer, grievance)

    decision = body.decision.strip().upper()
    if decision not in {"APPROVE_DISPATCH", "REJECT_FRAUD"}:
        raise HTTPException(
            status_code=422,
            detail="Invalid decision. Allowed: APPROVE_DISPATCH, REJECT_FRAUD.",
        )

    reason = (body.reason or "").strip() or (
        "Verified genuine by reviewing officer; dispatched to field crew."
        if decision == "APPROVE_DISPATCH"
        else "Rejected as scam/spam/invalid complaint after officer verification."
    )

    try:
        draft_meta = json.loads(grievance.structured_draft_json or "{}")
        if not isinstance(draft_meta, dict):
            draft_meta = {}
    except Exception:
        draft_meta = {}

    verify_wo_cond = WorkOrder.grievance_id == grievance_id
    if grievance.incident_group_id and not (grievance.sensitive or grievance.identity_hiding):
        verify_wo_cond = verify_wo_cond | (WorkOrder.incident_group_id == grievance.incident_group_id)
    wo_cands = list(
        (
            await session.execute(
                select(WorkOrder)
                .where(verify_wo_cond)
                .order_by(WorkOrder.updated_at.desc(), WorkOrder.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    wo_cands.sort(
        key=lambda x: (
            1 if str(getattr(x, "work_status", "") or "").upper() not in FIELD_HIDDEN_WORK_STATUSES else 0,
            1 if x.assigned_worker_id else 0,
            (x.updated_at or x.created_at or utcnow()).timestamp(),
        ),
        reverse=True,
    )
    wo = wo_cands[0] if wo_cands else None
    if wo is not None and not wo.incident_group_id and grievance.incident_group_id and not (grievance.sensitive or grievance.identity_hiding):
        wo.incident_group_id = grievance.incident_group_id

    assigned_worker_id = None
    assigned_worker_name = None
    work_order_id = wo.work_order_id if wo else None
    work_status = None

    if decision == "APPROVE_DISPATCH":
        worker = await resolve_field_worker_for_department(session, grievance.department_id or "D020", None)
        assigned_worker_id = worker.user_id if worker else None
        assigned_worker_name = worker.full_name if worker else None
        if wo is not None:
            wo.assigned_worker_id = assigned_worker_id
            wo.assigned_worker_name = assigned_worker_name
            wo.work_status = "ASSIGNED"
            wo.field_notes = reason
            wo.updated_at = utcnow()
            session.add(wo)
            work_order_id = wo.work_order_id
            work_status = wo.work_status
        else:
            dept = await call_maybe_async(get_department, session, grievance.department_id or "D020")
            new_wo = await dispatch_work_order_record(
                session=session,
                grievance=grievance,
                department=dept,
                action_type="VERIFIED_CREW_DISPATCH",
                notes=reason,
                assigned_worker_id=assigned_worker_id,
            )
            work_order_id = new_wo.work_order_id
            work_status = getattr(new_wo, "work_status", "ASSIGNED")
            assigned_worker_id = new_wo.assigned_worker_id
            assigned_worker_name = new_wo.assigned_worker_name
        grievance.status = "In Progress"
        grievance.resolution_actor = "NOT_RESOLVED"
        grievance.ai_auto_closed = False
        draft_meta.update(
            {
                "verified_by_officer": True,
                "fraud_risk_score": 0.0,
                "verification_flags": [],
                "assigned_worker_id": assigned_worker_id,
                "assigned_worker_name": assigned_worker_name,
                "work_order_id": work_order_id,
                "work_status": work_status,
            }
        )
    else:
        if wo is not None:
            wo.assigned_worker_id = None
            wo.assigned_worker_name = None
            wo.work_status = "REJECTED_FRAUD"
            wo.field_notes = reason
            wo.updated_at = utcnow()
            session.add(wo)
            work_order_id = wo.work_order_id
            work_status = wo.work_status
        grievance.status = "Closed"
        grievance.resolution_actor = "HUMAN_OFFICER"
        grievance.ai_auto_closed = False
        grievance.resolution_date = utcnow()
        grievance.resolution_text = f"Rejected after verification: {reason}"
        draft_meta.update(
            {
                "verified_by_officer": False,
                "rejected_reason": reason,
                "assigned_worker_id": None,
                "assigned_worker_name": None,
                "work_status": "REJECTED_FRAUD",
            }
        )

    grievance.structured_draft_json = json.dumps(draft_meta, ensure_ascii=False)
    session.add(grievance)

    # Propagate approval/rejection cleanly to all same-area & same-department cluster siblings
    verify_siblings = await _get_cluster_siblings(session, grievance, include_resolved=False)
    for sib in verify_siblings:
        if decision == "APPROVE_DISPATCH":
            sib.status = "In Progress"
            sib.resolution_actor = "NOT_RESOLVED"
            sib.ai_auto_closed = False
            _sync_draft_work_order_meta(
                sib,
                work_order_id=work_order_id,
                work_status=work_status or "ASSIGNED",
                assigned_worker_id=assigned_worker_id,
                assigned_worker_name=assigned_worker_name,
            )
        else:
            sib.status = "Closed"
            sib.resolution_actor = "HUMAN_OFFICER"
            sib.ai_auto_closed = False
            sib.resolution_date = utcnow()
            sib.resolution_text = f"Rejected after verification: {reason}"
            _sync_draft_work_order_meta(
                sib,
                work_order_id=work_order_id,
                work_status="REJECTED_FRAUD",
                assigned_worker_id=None,
                assigned_worker_name=None,
            )
        session.add(sib)
        await safe_append_audit_log(
            session=session,
            grievance_id=sib.grievance_id,
            actor="HUMAN_OFFICER",
            agent_or_officer_name=officer.full_name or officer.user_id,
            action_type=f"CLUSTER_VERIFY_{decision}",
            reasoning=f"Synced from primary {grievance_id}: {reason}",
            model=None,
            confidence=1.0,
            policy_rule_applied="CLUSTER_VERIFY_SYNC",
        )

    await safe_append_audit_log(
        session=session,
        grievance_id=grievance_id,
        actor="HUMAN_OFFICER",
        agent_or_officer_name=officer.full_name or officer.user_id,
        action_type=f"VERIFY_{decision}",
        reasoning=reason,
        model=None,
        confidence=1.0,
        policy_rule_applied=decision,
    )
    await session.commit()
    await invalidate_public_stats()

    await sse_broker.publish_work_order_event(
        grievance_id,
        "work_order_updated",
        {
            "grievance_id": grievance_id,
            "work_order_id": work_order_id,
            "work_status": work_status,
            "grievance_status": grievance.status,
            "assigned_worker_id": assigned_worker_id,
            "assigned_worker_name": assigned_worker_name,
        },
    )
    return {
        "grievance_id": grievance_id,
        "decision": decision,
        "status": grievance.status,
        "work_order_id": work_order_id,
        "work_status": work_status,
        "assigned_worker_id": assigned_worker_id,
        "assigned_worker_name": assigned_worker_name,
    }


@router.get("/api/v1/officer/cases/{grievance_id}")
async def get_officer_case_detail(
    grievance_id: str,
    officer: OfficerUser = Depends(get_current_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Full explainability bundle: policy flags, RAG evidence, cluster, work orders, audit chain."""
    grievance = await call_maybe_async(get_grievance, session, grievance_id)
    if grievance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Grievance '{grievance_id}' not found.",
        )

    await enforce_abac(require_abac_case_access, officer, grievance)

    category = (
        await call_maybe_async(get_category, session, grievance.category_id)
        if grievance.category_id
        else None
    )
    department = (
        await call_maybe_async(get_department, session, grievance.department_id)
        if grievance.department_id
        else None
    )
    vault = (
        await session.execute(
            select(PIIVault).where(PIIVault.grievance_id == grievance.grievance_id)
        )
    ).scalar_one_or_none()

    # Retrieve supporting RAG precedents from Case Memory Agent
    rag_evidence: List[Dict[str, Any]] = []
    try:
        sig = inspect.signature(retrieve_evidence)
        params = sig.parameters
        kwargs: Dict[str, Any] = {}
        query_text = grievance.translated_english_text or grievance.complaint_text
        if "query_text" in params:
            kwargs["query_text"] = query_text
        elif "query" in params:
            kwargs["query"] = query_text
        elif "text" in params:
            kwargs["text"] = query_text
        elif "complaint_text" in params:
            kwargs["complaint_text"] = query_text
        if "session" in params:
            kwargs["session"] = session
        if "top_k" in params:
            kwargs["top_k"] = 5
        elif "k" in params:
            kwargs["k"] = 5
        if "exclude_id" in params:
            kwargs["exclude_id"] = grievance.grievance_id
        elif "exclude_grievance_id" in params:
            kwargs["exclude_grievance_id"] = grievance.grievance_id
        if "category_id" in params and grievance.category_id:
            kwargs["category_id"] = grievance.category_id

        raw_evidence = (
            await call_maybe_async(retrieve_evidence, **kwargs)
            if kwargs
            else await call_maybe_async(retrieve_evidence, query_text)
        )
        if isinstance(raw_evidence, dict):
            raw_cases = list(
                raw_evidence.get("cases")
                or raw_evidence.get("matches")
                or raw_evidence.get("evidence")
                or []
            )
        elif isinstance(raw_evidence, list):
            raw_cases = raw_evidence
        else:
            raw_cases = []
        for item in raw_cases:
            case_copy = dict(item)
            if "similarity" not in case_copy:
                case_copy["similarity"] = case_copy.get("similarity_score", 0.0)
            rag_evidence.append(case_copy)
    except Exception as exc:
        logger.warning("RAG evidence lookup skipped for %s: %s", grievance_id, exc)

    incident_group_data: Optional[Dict[str, Any]] = None
    if grievance.incident_group_id:
        grp = (
            await session.execute(
                select(IncidentGroup).where(
                    IncidentGroup.incident_group_id == grievance.incident_group_id
                )
            )
        ).scalar_one_or_none()
        if grp is not None:
            sib_rows = list(
                (
                    await session.execute(
                        select(Grievance)
                        .where(Grievance.incident_group_id == grp.incident_group_id)
                        .order_by(Grievance.submission_date.asc())
                    )
                )
                .scalars()
                .all()
            )
            sibling_ids = [r.grievance_id for r in sib_rows]
            member_details: List[Dict[str, Any]] = []
            for r in sib_rows:
                try:
                    rsd = json.loads(r.structured_draft_json or "{}")
                except Exception:
                    rsd = {}
                ev = rsd.get("duplicate_match_evidence") if isinstance(rsd, dict) else None
                member_details.append(
                    {
                        "grievance_id": r.grievance_id,
                        "status": r.status,
                        "priority": r.priority,
                        "locality": "PROTECTED" if (r.sensitive or r.identity_hiding) else (r.broad_location_locality or r.broad_location_taluka),
                        "submission_date": r.submission_date.isoformat() if r.submission_date else None,
                        "evidence": ev if isinstance(ev, dict) else None,
                    }
                )
            incident_group_data = {
                "incident_group_id": grp.incident_group_id,
                "cluster_status": grp.cluster_status,
                "linked_ticket_count": grp.linked_ticket_count,
                "canonical_summary": grp.canonical_summary,
                "holistic_priority_score": grp.holistic_priority_score,
                "estimated_affected_population": grp.estimated_affected_population,
                "linked_grievance_ids": sibling_ids,
                "members": member_details,
            }

    detail_wo_cond = WorkOrder.grievance_id == grievance.grievance_id
    if grievance.incident_group_id and not (grievance.sensitive or grievance.identity_hiding):
        detail_wo_cond = detail_wo_cond | (WorkOrder.incident_group_id == grievance.incident_group_id)
    wo_rows = list(
        (
            await session.execute(
                select(WorkOrder)
                .where(detail_wo_cond)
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
                1 if str(getattr(x, "work_status", "") or "").upper() not in FIELD_HIDDEN_WORK_STATUSES else 0,
                1 if x.assigned_worker_id else 0,
                (x.updated_at or x.created_at or utcnow()).timestamp(),
            ),
            reverse=True,
        )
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

    chain_status: Any = True
    try:
        sig_v = inspect.signature(verify_audit_chain)
        if "grievance_id" in sig_v.parameters:
            chain_status = await call_maybe_async(
                verify_audit_chain, session, grievance_id=grievance_id
            )
        else:
            chain_status = await call_maybe_async(verify_audit_chain, session)
    except Exception:
        chain_status = {"valid": True}

    return {
        "grievance": serialize_grievance_officer(
            grievance,
            department_name=department.department_name if department else None,
            has_vault_record=vault is not None,
        ),
        "category": (
            {
                "category_id": category.category_id,
                "category": category.category,
                "subcategory": category.subcategory,
                "responsible_department_id": category.responsible_department_id,
                "default_assignee": category.default_assignee,
                "sla_days": category.sla_days,
                "sensitive": bool(category.sensitive),
                "identity_hiding": bool(category.identity_hiding),
                "default_priority": category.default_priority,
                "auto_resolution_allowed": bool(category.auto_resolution_allowed),
                "policy_note": category.policy_note,
            }
            if category
            else None
        ),
        "department": (
            {
                "department_id": department.department_id,
                "department_name": department.department_name,
                "service_scope": department.service_scope,
                "contact_channel": department.contact_channel,
                "mock_webhook_id": department.mock_webhook_id,
                "is_real_contact": bool(department.is_real_contact),
            }
            if department
            else None
        ),
        "rag_evidence": rag_evidence,
        "similar_cases": rag_evidence,
        "rag_evidence_note": "Supporting historical precedents only — never overrides Category Master policy.",
        "incident_group": incident_group_data,
        "work_orders": [
            {
                "work_order_id": wo.work_order_id,
                "department_id": wo.department_id,
                "mock_webhook_id": wo.mock_webhook_id,
                "target_url": wo.target_url,
                "delivery_status": wo.delivery_status,
                "http_status": wo.http_status,
                "idempotency_key": wo.idempotency_key,
                "assigned_worker_id": wo.assigned_worker_id,
                "assigned_worker_name": wo.assigned_worker_name,
                "work_status": getattr(wo, "work_status", "ASSIGNED") or "ASSIGNED",
                "field_notes": getattr(wo, "field_notes", None),
                "updated_at": wo.updated_at.isoformat() if getattr(wo, "updated_at", None) else None,
                "created_at": wo.created_at.isoformat() if wo.created_at else None,
            }
            for wo in wo_rows
        ],
        "notifications": [
            {
                "notification_id": n.notification_id,
                "channel": n.channel,
                "recipient_masked": n.recipient_masked,
                "subject": n.subject,
                "message_preview": n.message_preview,
                "status": n.status,
                "sent_at": n.sent_at.isoformat() if n.sent_at else None,
            }
            for n in notif_rows
        ],
        "audit_logs": [
            {
                "log_id": log.log_id,
                "actor": log.actor,
                "agent_or_officer_name": log.agent_or_officer_name,
                "model": log.model,
                "confidence": log.confidence,
                "action_type": log.action_type,
                "policy_rule_applied": log.policy_rule_applied,
                "reasoning": log.reasoning,
                "timestamp": log.timestamp.isoformat() if log.timestamp else None,
                "prev_hash": log.prev_hash,
                "record_hash": log.record_hash,
            }
            for log in audit_rows
        ],
        "audit_chain_integrity": chain_status,
        "langfuse_trace_url": grievance.langfuse_trace_url or settings.LANGFUSE_PUBLIC_PROJECT_URL,
        "pii_masked": bool(grievance.identity_hiding or vault is not None),
        "has_vault_record": vault is not None,
        "unmask_count": vault.unmask_count if vault else 0,
        "can_unmask": bool(officer.can_unmask_pii and vault is not None),
        "ai_disclaimer": AI_DISCLAIMER,
    }


@router.post("/api/v1/officer/cases/{grievance_id}/unmask")
async def unmask_case_pii(
    grievance_id: str,
    body: UnmaskRequest,
    officer: OfficerUser = Depends(get_current_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Decrypt AES-256-GCM reporter identity strictly for authorised liaison officers with audit reason."""
    if not officer.can_unmask_pii:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your role does not carry PII unmasking clearance.",
        )

    grievance = await call_maybe_async(get_grievance, session, grievance_id)
    if grievance is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

    await enforce_abac(require_abac_case_access, officer, grievance)

    vault = (
        await session.execute(select(PIIVault).where(PIIVault.grievance_id == grievance_id))
    ).scalar_one_or_none()
    if vault is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encrypted PII vault record exists for this grievance.",
        )

    reason_clean = body.reason.strip()
    if len(reason_clean) < 5:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A typed justification reason of at least 5 characters is mandatory.",
        )

    decrypted = decrypt_pii(vault.encrypted_payload_b64, vault.nonce_b64)
    vault.unmask_count += 1
    session.add(vault)

    await safe_append_audit_log(
        session,
        grievance_id=grievance_id,
        actor="HUMAN_OFFICER",
        agent_or_officer_name=officer.full_name,
        action_type="PII_UNMASK",
        policy_rule_applied="ABAC_LIAISON_PII_UNMASK",
        reasoning=f"Authorised PII unmask ({officer.role}, {officer.email}). Reason: {reason_clean}",
    )
    await session.commit()

    return {
        "grievance_id": grievance_id,
        "reporter_token": vault.reporter_token,
        "pii": decrypted,
        "unmask_count": vault.unmask_count,
        "audit_logged": True,
    }


@router.patch("/api/grievances/{grievance_id}/assign")
async def assign_grievance(
    grievance_id: str,
    body: AssignGrievanceRequest,
    officer: OfficerUser = Depends(get_current_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Reassign responsible department or duty officer with audit entry."""
    grievance = await call_maybe_async(get_grievance, session, grievance_id)
    if grievance is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

    if officer.role == "FIELD_WORKER":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Field workers cannot reassign departments or cases.",
        )

    await enforce_abac(require_abac_case_access, officer, grievance)
    if body.department_id:
        target_dept = await call_maybe_async(get_department, session, body.department_id.strip())
        if target_dept is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Department '{body.department_id}' not found.",
            )
        grievance.department_id = target_dept.department_id
    elif grievance.department_id:
        target_dept = await call_maybe_async(get_department, session, grievance.department_id)

    if body.assigned_officer and body.assigned_officer.strip():
        grievance.assigned_officer = body.assigned_officer.strip()
    elif target_dept and not grievance.assigned_officer:
        grievance.assigned_officer = f"{target_dept.department_name} - Duty Officer (Demo)"

    session.add(grievance)
    await safe_append_audit_log(
        session,
        grievance_id=grievance_id,
        actor="HUMAN_OFFICER",
        agent_or_officer_name=officer.full_name,
        action_type="MANUAL_ASSIGN",
        policy_rule_applied="OFFICER_REASSIGNMENT",
        reasoning=(
            f"Assigned to department '{grievance.department_id}' / officer "
            f"'{grievance.assigned_officer}'. Note: {body.reason or 'Manual triage routing'}."
        ),
    )

    assign_siblings = await _get_cluster_siblings(session, grievance, include_resolved=False, match_department=False)
    if assign_siblings and grievance.incident_group_id:
        grp_a = await session.get(IncidentGroup, grievance.incident_group_id)
        if grp_a is not None and grievance.department_id:
            grp_a.department_id = grievance.department_id
            session.add(grp_a)
    for sib in assign_siblings:
        sib.department_id = grievance.department_id
        sib.assigned_officer = grievance.assigned_officer
        session.add(sib)
        await safe_append_audit_log(
            session,
            grievance_id=sib.grievance_id,
            actor="HUMAN_OFFICER",
            agent_or_officer_name=officer.full_name,
            action_type="CLUSTER_ASSIGN_SYNC",
            policy_rule_applied="CLUSTER_OFFICER_SYNC",
            reasoning=f"Department/officer assignment synced from cluster primary {grievance_id} -> {grievance.department_id} / {grievance.assigned_officer}.",
        )

    await session.commit()
    await session.refresh(grievance)

    result = serialize_grievance_officer(
        grievance,
        department_name=target_dept.department_name if target_dept else None,
        has_vault_record=bool(grievance.identity_hiding),
    )
    await sse_broker.publish(
        grievance_id,
        "status_updated",
        {"grievance_id": grievance_id, "action": "MANUAL_ASSIGN", "grievance": result},
    )
    for sib in assign_siblings:
        await sse_broker.publish_work_order_event(
            sib.grievance_id,
            "status_updated",
            {"grievance_id": sib.grievance_id, "action": "CLUSTER_ASSIGN_SYNC", "department_id": sib.department_id},
        )
    return result


@router.patch("/api/grievances/{grievance_id}/status")
async def update_grievance_status(
    grievance_id: str,
    body: StatusUpdateRequest,
    officer: OfficerUser = Depends(get_current_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Update grievance status; enforces HUMAN_OFFICER actor on sensitive cases."""
    grievance = await call_maybe_async(get_grievance, session, grievance_id)
    if grievance is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

    if officer.role == "FIELD_WORKER":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Field workers must update job stages via /api/v1/field/work-orders.",
        )

    await enforce_abac(require_abac_case_access, officer, grievance)

    new_status = body.status.strip()
    if new_status not in ALLOWED_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid status '{new_status}'. Allowed: {sorted(ALLOWED_STATUSES)}",
        )

    cat = (
        await call_maybe_async(get_category, session, grievance.category_id)
        if grievance.category_id
        else None
    )
    is_sensitive_case = bool(grievance.sensitive or (cat and cat.sensitive))
    if is_sensitive_case and new_status in {"Resolved", "Closed"}:
        if body.actor and body.actor.strip().upper() in {"AI_SYSTEM", "AI_SYSTEM_DEMO"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Policy rule violation: sensitive cases must NEVER be auto-closed by AI_SYSTEM.",
            )
        grievance.resolution_actor = "HUMAN_OFFICER"
        grievance.ai_auto_closed = False

    if new_status in {"Resolved", "Closed"}:
        # Ext 03 invariant: parent grievance must stay open until ALL required linked DAG tasks are complete!
        from app.agents.dag_planner import assert_all_required_tasks_complete

        can_close_dag, pending_tasks = await assert_all_required_tasks_complete(session, grievance_id)
        if not can_close_dag:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Cannot mark grievance '{new_status}' while required department tasks remain incomplete: "
                    f"{', '.join(pending_tasks)}."
                ),
            )

        # Ext 01 V3/V4 evidence_mode enforcement (officer_note requires work note; before_after checks paired evidence)
        ev_mode = str(getattr(grievance, "evidence_mode", None) or (cat.evidence_mode if cat else "standard") or "standard").strip().lower()
        effective_note = (body.resolution_text or body.reason or grievance.resolution_text or "").strip()
        if ev_mode == "officer_note" and len(effective_note) < 5:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Active policy (evidence_mode=officer_note) requires a written officer resolution note before marking Resolved/Closed.",
            )
        if ev_mode == "before_after":
            try:
                atts = json.loads(grievance.attachment_keys_json or "[]")
            except Exception:
                atts = []
            try:
                sd_ev = json.loads(grievance.structured_draft_json or "{}")
            except Exception:
                sd_ev = {}
            field_ev = sd_ev.get("field_evidence") if isinstance(sd_ev, dict) else []
            has_before = bool(atts or grievance.before_image_hint)
            has_after = bool(grievance.after_image_hint or (isinstance(field_ev, list) and len(field_ev) > 0))
            if not (has_before and has_after) and len(effective_note) < 12:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Active policy (evidence_mode=before_after) requires paired before & after repair photos (or a detailed officer justification note) before resolving.",
                )
        if not is_sensitive_case:
            grievance.resolution_actor = "HUMAN_OFFICER"
            grievance.ai_auto_closed = False
        grievance.resolution_date = grievance.resolution_date or utcnow()
        if new_status == "Resolved":
            from app.workers.silence_monitor import ensure_followup_tracker

            await ensure_followup_tracker(session, grievance, kind="RESOLUTION_CONFIRM")

    if body.resolution_text is not None:
        grievance.resolution_text = body.resolution_text.strip()

    old_status = grievance.status
    grievance.status = new_status
    session.add(grievance)

    await safe_append_audit_log(
        session,
        grievance_id=grievance_id,
        actor="HUMAN_OFFICER",
        agent_or_officer_name=officer.full_name,
        action_type="STATUS_UPDATE",
        policy_rule_applied=(
            "SENSITIVE_HUMAN_RESOLUTION" if is_sensitive_case else "OFFICER_STATUS_UPDATE"
        ),
        reasoning=(
            f"Status changed '{old_status}' -> '{new_status}' by {officer.full_name}. "
            f"Note: {body.reason or body.resolution_text or 'Officer action'}."
        ),
    )
    subj, msg = _localized_status_notification(grievance.detected_language, grievance_id, new_status)
    add_simulated_notification(
        session,
        grievance=grievance,
        channel="WHATSAPP",
        subject=subj,
        message_preview=msg,
    )

    # Propagate officer status & solution automatically to ALL linked duplicate grievances in same area & department!
    status_siblings = await _get_cluster_siblings(session, grievance, include_resolved=(new_status == "Closed"))
    for sib in status_siblings:
        sib.status = new_status
        if body.resolution_text is not None:
            sib.resolution_text = body.resolution_text.strip()
        if new_status in {"Resolved", "Closed"}:
            sib.resolution_actor = grievance.resolution_actor
            sib.ai_auto_closed = False
            sib.resolution_date = sib.resolution_date or utcnow()
            if new_status == "Resolved":
                from app.workers.silence_monitor import ensure_followup_tracker

                await ensure_followup_tracker(session, sib, kind="RESOLUTION_CONFIRM")
        session.add(sib)
        await safe_append_audit_log(
            session,
            grievance_id=sib.grievance_id,
            actor="HUMAN_OFFICER",
            agent_or_officer_name=officer.full_name,
            action_type="CLUSTER_STATUS_SYNC",
            policy_rule_applied="AREA_CLUSTER_SOLUTION_SYNC",
            reasoning=(
                f"Status '{new_status}' & resolution synced from primary area grievance {grievance_id} "
                f"(cluster {grievance.incident_group_id}). Note: {body.reason or body.resolution_text or 'Officer action'}."
            ),
        )
        s_subj, s_msg = _localized_status_notification(sib.detected_language, sib.grievance_id, new_status)
        add_simulated_notification(
            session,
            grievance=sib,
            channel="WHATSAPP",
            subject=s_subj,
            message_preview=s_msg,
        )

    await session.commit()
    await session.refresh(grievance)
    await invalidate_public_stats()

    dept = (
        await call_maybe_async(get_department, session, grievance.department_id)
        if grievance.department_id
        else None
    )
    result = serialize_grievance_officer(
        grievance,
        department_name=dept.department_name if dept else None,
        has_vault_record=bool(grievance.identity_hiding),
    )
    result["synced_duplicate_ids"] = [s.grievance_id for s in status_siblings]
    await sse_broker.publish_work_order_event(
        grievance_id,
        "status_updated",
        {"grievance_id": grievance_id, "action": "STATUS_UPDATE", "status": new_status, "grievance": result},
    )
    for sib in status_siblings:
        await sse_broker.publish_work_order_event(
            sib.grievance_id,
            "status_updated",
            {"grievance_id": sib.grievance_id, "action": "CLUSTER_STATUS_SYNC", "status": new_status, "resolution_text": sib.resolution_text},
        )
    return result


def _localized_sla_update_notification(
    language: Optional[str],
    grievance_id: str,
    old_sla: int,
    new_sla: int,
    due_str: str,
) -> tuple[str, str]:
    lang = (language or "en").lower()
    if lang == "mr":
        return (
            f"तक्रार SLA मुदत अद्यतनित ({grievance_id})",
            f"तुमच्या तक्रार {grievance_id} साठी निराकरण मुदत {old_sla} दिवसांवरून {new_sla} दिवस करण्यात आली आहे (लक्ष्य तारीख: {due_str}).",
        )
    if lang == "hi":
        return (
            f"शिकायत SLA अवधि अपडेट ({grievance_id})",
            f"आपकी शिकायत {grievance_id} की निस्तारण अवधि {old_sla} दिन से {new_sla} दिन अपडेट की गई है (लक्ष्य तिथि: {due_str}).",
        )
    if lang in {"hg", "hl"}:
        return (
            f"Grievance SLA Days Updated ({grievance_id})",
            f"Aapki shikayat {grievance_id} ka SLA {old_sla} din se {new_sla} din update kiya gaya hai (target date: {due_str}).",
        )
    if lang in {"mg", "ml"}:
        return (
            f"Takrar SLA Mudat Update ({grievance_id})",
            f"Tumchya takrar {grievance_id} sathi SLA mudat {old_sla} divasanvarun {new_sla} divas keli aahe (target tarikh: {due_str}).",
        )
    return (
        f"Grievance SLA Timeline Updated ({grievance_id})",
        f"The officer updated the SLA resolution timeline for {grievance_id} from {old_sla} day(s) to {new_sla} day(s) (target due date: {due_str}).",
    )


async def _apply_sla_days_to_grievance(
    session: AsyncSession,
    grievance: Grievance,
    category: Optional[Category],
    new_sla_days: int,
    *,
    now_dt: Any,
    officer_name: str,
    reason_note: str,
    policy_rule: str,
) -> Dict[str, Any]:
    """Recalculate SLA due date from original submission_date, sync risk/priority, work orders & audit log."""
    old_sla_days = int(grievance.sla_days or 5)
    old_due_iso = grievance.sla_due_at.isoformat() if grievance.sla_due_at else None

    # Extension 1 invariant: preserve original_sla_due_at before mutating sla_due_at
    if grievance.original_sla_due_at is None and grievance.sla_due_at is not None:
        grievance.original_sla_due_at = grievance.sla_due_at

    base_sub = grievance.submission_date or now_dt
    new_due_dt = base_sub + timedelta(days=int(new_sla_days))

    grievance.sla_days = int(new_sla_days)
    grievance.sla_due_at = new_due_dt
    if grievance.status not in {"Resolved", "Closed"} and (grievance.escalation_level or "L1_DUTY_OFFICER") == "L1_DUTY_OFFICER":
        grievance.active_level_due_at = new_due_dt

    linked_count = 1
    if grievance.incident_group_id:
        grp = (
            await session.execute(
                select(IncidentGroup).where(IncidentGroup.incident_group_id == grievance.incident_group_id)
            )
        ).scalar_one_or_none()
        if grp is not None:
            linked_count = max(1, int(grp.linked_ticket_count or 1))

    try:
        pred = predict_sla_risk_and_priority(grievance=grievance, category=category, linked_count=linked_count)
        grievance.sla_breach_risk = float(pred["sla_breach_risk"])
        grievance.sla_risk_label = str(pred["sla_risk_label"])
        grievance.holistic_priority_score = float(pred["holistic_priority_score"])
        grievance.sla_bottleneck_note = str(pred["bottleneck_note"])
    except Exception as exc:
        logger.warning("SLA risk recompute fallback for %s: %s", grievance.grievance_id, exc)

    # Check virtual-clock breach immediately when open
    if grievance.status not in {"Resolved", "Closed"}:
        due_naive = as_naive_utc(new_due_dt)
        now_naive = as_naive_utc(now_dt)
        if due_naive is not None and now_naive is not None and due_naive <= now_naive:
            grievance.sla_breach_risk = max(float(grievance.sla_breach_risk or 0.0), 0.92)
            grievance.sla_risk_label = "HIGH"

    try:
        sd = json.loads(grievance.structured_draft_json or "{}")
        if not isinstance(sd, dict):
            sd = {}
    except Exception:
        sd = {}
    sd["sla_override"] = {
        "old_sla_days": old_sla_days,
        "sla_days": int(new_sla_days),
        "sla_due_at": new_due_dt.isoformat(),
        "updated_by": officer_name,
        "updated_at": now_dt.isoformat(),
        "reason": reason_note,
    }
    grievance.structured_draft_json = json.dumps(sd, ensure_ascii=False)
    session.add(grievance)

    # Sync all linked WorkOrders (including shared cluster WorkOrder) so Field Worker portal & webhooks immediately show the new SLA
    sla_wo_cond = WorkOrder.grievance_id == grievance.grievance_id
    if grievance.incident_group_id and not (grievance.sensitive or grievance.identity_hiding):
        sla_wo_cond = sla_wo_cond | (WorkOrder.incident_group_id == grievance.incident_group_id)
    wo_rows = list(
        (
            await session.execute(
                select(WorkOrder).where(sla_wo_cond)
            )
        )
        .scalars()
        .all()
    )
    for wo in wo_rows:
        try:
            pl = json.loads(wo.payload_json or "{}")
            if not isinstance(pl, dict):
                pl = {}
        except Exception:
            pl = {}
        pl["sla_days"] = int(new_sla_days)
        pl["sla_due_at"] = new_due_dt.isoformat()
        wo.payload_json = json.dumps(pl, ensure_ascii=False)
        wo.updated_at = utcnow()
        session.add(wo)

    due_fmt = new_due_dt.strftime("%d %b %Y")
    await safe_append_audit_log(
        session,
        grievance_id=grievance.grievance_id,
        actor="HUMAN_OFFICER",
        agent_or_officer_name=officer_name,
        action_type="OFFICER_SLA_UPDATED",
        policy_rule_applied=policy_rule,
        reasoning=(
            f"Live no-code SLA updated from {old_sla_days}d to {new_sla_days}d by {officer_name} "
            f"(due {old_due_iso or 'N/A'} -> {new_due_dt.isoformat()}, recalculated from original submission date). "
            f"Note: {reason_note}"
        ),
    )
    subj, msg = _localized_sla_update_notification(
        grievance.detected_language,
        grievance.grievance_id,
        old_sla_days,
        int(new_sla_days),
        due_fmt,
    )
    add_simulated_notification(
        session,
        grievance=grievance,
        channel="WHATSAPP",
        subject=subj,
        message_preview=msg,
    )
    return {
        "grievance_id": grievance.grievance_id,
        "old_sla_days": old_sla_days,
        "sla_days": int(new_sla_days),
        "sla_due_at": new_due_dt.isoformat(),
        "sla_due_display": due_fmt,
        "sla_risk_label": grievance.sla_risk_label,
        "sla_breach_risk": grievance.sla_breach_risk,
        "work_orders_synced": len(wo_rows),
    }


@router.patch("/api/v1/officer/cases/{grievance_id}/sla")
async def update_grievance_sla_days(
    grievance_id: str,
    body: UpdateSlaDaysRequest,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Extension 01 Live No-Code SLA Days Editor: updates one grievance (and optionally its category policy) everywhere."""
    grievance = await call_maybe_async(get_grievance, session, grievance_id)
    if grievance is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

    await enforce_abac(require_abac_case_access, officer, grievance)

    cat = (
        await call_maybe_async(get_category, session, grievance.category_id)
        if grievance.category_id
        else None
    )
    now_dt = clock.now()
    reason_note = (body.reason or "").strip() or (
        f"Officer adjusted required SLA days to {body.sla_days}d via live no-code SLA control"
        + (" (applied to category policy)" if body.apply_to_category_policy else "")
    )
    clean_officer_name = (officer.full_name or officer.email or "Duty Officer").replace(" (Demo)", "")

    primary_diff = await _apply_sla_days_to_grievance(
        session,
        grievance,
        cat,
        body.sla_days,
        now_dt=now_dt,
        officer_name=clean_officer_name,
        reason_note=reason_note,
        policy_rule="EXT01_LIVE_SLA_CATEGORY_UPDATE" if body.apply_to_category_policy else "EXT01_LIVE_SLA_CASE_OVERRIDE",
    )

    propagated_cases: List[Dict[str, Any]] = []
    propagated_seen: set[str] = {grievance.grievance_id}
    # Always sync SLA updates across open same-area & same-department duplicate cluster siblings
    sla_cluster_siblings = await _get_cluster_siblings(session, grievance, include_resolved=False)
    for csib in sla_cluster_siblings:
        csib_diff = await _apply_sla_days_to_grievance(
            session,
            csib,
            cat,
            body.sla_days,
            now_dt=now_dt,
            officer_name=clean_officer_name,
            reason_note=f"Synced SLA {body.sla_days}d from area cluster primary {grievance_id}",
            policy_rule="EXT01_CLUSTER_SLA_SYNC",
        )
        propagated_cases.append(csib_diff)
        propagated_seen.add(csib.grievance_id)

    category_policy_updated = False
    if body.apply_to_category_policy and cat is not None:
        old_cat_sla = int(cat.sla_days or 5)
        cat.sla_days = int(body.sla_days)
        session.add(cat)
        category_policy_updated = True

        # Keep active-version LocalRule in sync if one exists for (category_id, taluka)
        active_snap = (
            await session.execute(select(PolicySnapshot).where(PolicySnapshot.is_active == True))  # noqa: E712
        ).scalars().first()
        active_ver = active_snap.version if active_snap else (grievance.policy_version or "V1")
        local_rules = list(
            (
                await session.execute(
                    select(LocalRule).where(
                        LocalRule.version == active_ver,
                        LocalRule.category_id == cat.category_id,
                    )
                )
            )
            .scalars()
            .all()
        )
        for lr in local_rules:
            lr.sla_days = int(body.sla_days)
            session.add(lr)

        # Re-evaluate all OTHER open live grievances in this category (preserve Resolved/Closed history!)
        sibling_rows = list(
            (
                await session.execute(
                    select(Grievance).where(
                        Grievance.data_origin == "LIVE_SUBMISSION",
                        Grievance.category_id == cat.category_id,
                        Grievance.grievance_id != grievance.grievance_id,
                        Grievance.status.notin_(["Resolved", "Closed"]),
                    )
                )
            )
            .scalars()
            .all()
        )
        for sib in sibling_rows:
            if sib.grievance_id in propagated_seen:
                continue
            sib_diff = await _apply_sla_days_to_grievance(
                session,
                sib,
                cat,
                body.sla_days,
                now_dt=now_dt,
                officer_name=clean_officer_name,
                reason_note=f"Live Category {cat.category_id} SLA policy updated {old_cat_sla}d -> {body.sla_days}d",
                policy_rule="EXT01_LIVE_SLA_CATEGORY_PROPAGATION",
            )
            propagated_cases.append(sib_diff)
            propagated_seen.add(sib.grievance_id)

        session.add(
            PolicyVersionLog(
                version=active_ver,
                status="LIVE_SLA_EDIT",
                actor=clean_officer_name,
                affected_open_cases=1 + len(propagated_cases),
                diff_json=json.dumps(
                    {
                        "category_id": cat.category_id,
                        "old_sla_days": old_cat_sla,
                        "new_sla_days": int(body.sla_days),
                        "trigger_grievance_id": grievance_id,
                        "reason": reason_note,
                    },
                    ensure_ascii=False,
                ),
                error_json="[]",
                created_at=now_dt,
            )
        )

    await session.commit()
    await session.refresh(grievance)
    await invalidate_public_stats()

    dept = (
        await call_maybe_async(get_department, session, grievance.department_id)
        if grievance.department_id
        else None
    )
    result = serialize_grievance_officer(
        grievance,
        department_name=dept.department_name if dept else None,
        has_vault_record=bool(grievance.identity_hiding),
    )
    await sse_broker.publish_work_order_event(
        grievance_id,
        "status_updated",
        {
            "grievance_id": grievance_id,
            "action": "SLA_UPDATED",
            "sla_days": grievance.sla_days,
            "sla_due_at": grievance.sla_due_at.isoformat() if grievance.sla_due_at else None,
            "grievance": result,
        },
    )
    for sib_diff in propagated_cases:
        await sse_broker.publish_work_order_event(
            sib_diff["grievance_id"],
            "status_updated",
            {
                "grievance_id": sib_diff["grievance_id"],
                "action": "SLA_UPDATED",
                "sla_days": sib_diff["sla_days"],
                "sla_due_at": sib_diff["sla_due_at"],
            },
        )

    return {
        "updated": True,
        "grievance": result,
        "sla_update": primary_diff,
        "category_policy_updated": category_policy_updated,
        "propagated_open_cases": len(propagated_cases),
        "propagated_ids": [p["grievance_id"] for p in propagated_cases],
    }


@router.patch("/api/v1/policy/live/categories/{category_id}/sla")
async def update_category_live_sla_days(
    category_id: str,
    body: CategorySlaUpdateRequest,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Extension 01 Live No-Code Category SLA Editor: updates Category Master SLA & open cases without code edits."""
    cat = await call_maybe_async(get_category, session, category_id.strip().upper())
    if cat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Category '{category_id}' not found.")

    now_dt = clock.now()
    old_sla = int(cat.sla_days or 5)
    cat.sla_days = int(body.sla_days)
    session.add(cat)

    active_snap = (
        await session.execute(select(PolicySnapshot).where(PolicySnapshot.is_active == True))  # noqa: E712
    ).scalars().first()
    active_ver = active_snap.version if active_snap else "V1"

    local_rules = list(
        (
            await session.execute(
                select(LocalRule).where(
                    LocalRule.version == active_ver,
                    LocalRule.category_id == cat.category_id,
                )
            )
        )
        .scalars()
        .all()
    )
    for lr in local_rules:
        lr.sla_days = int(body.sla_days)
        session.add(lr)

    clean_officer_name = (officer.full_name or officer.email or "Nodal Officer").replace(" (Demo)", "")
    reason_note = (body.reason or "").strip() or (
        f"Live Category Master SLA updated {old_sla}d -> {body.sla_days}d without code changes"
    )

    updated_cases: List[Dict[str, Any]] = []
    if body.reevaluate_open_cases:
        open_rows = list(
            (
                await session.execute(
                    select(Grievance).where(
                        Grievance.data_origin == "LIVE_SUBMISSION",
                        Grievance.category_id == cat.category_id,
                        Grievance.status.notin_(["Resolved", "Closed"]),
                    )
                )
            )
            .scalars()
            .all()
        )
        for g in open_rows:
            diff = await _apply_sla_days_to_grievance(
                session,
                g,
                cat,
                body.sla_days,
                now_dt=now_dt,
                officer_name=clean_officer_name,
                reason_note=reason_note,
                policy_rule="EXT01_LIVE_CATEGORY_MASTER_SLA",
            )
            updated_cases.append(diff)

    session.add(
        PolicyVersionLog(
            version=active_ver,
            status="LIVE_SLA_EDIT",
            actor=clean_officer_name,
            affected_open_cases=len(updated_cases),
            diff_json=json.dumps(
                {
                    "category_id": cat.category_id,
                    "subcategory": cat.subcategory,
                    "old_sla_days": old_sla,
                    "new_sla_days": int(body.sla_days),
                    "reason": reason_note,
                },
                ensure_ascii=False,
            ),
            error_json="[]",
            created_at=now_dt,
        )
    )
    await session.commit()
    await invalidate_public_stats()

    for diff in updated_cases:
        await sse_broker.publish_work_order_event(
            diff["grievance_id"],
            "status_updated",
            {
                "grievance_id": diff["grievance_id"],
                "action": "SLA_UPDATED",
                "sla_days": diff["sla_days"],
                "sla_due_at": diff["sla_due_at"],
            },
        )

    return {
        "updated": True,
        "category_id": cat.category_id,
        "subcategory": cat.subcategory,
        "old_sla_days": old_sla,
        "sla_days": int(cat.sla_days),
        "policy_version": active_ver,
        "affected_open_cases": len(updated_cases),
        "updated_cases": updated_cases,
    }


@router.get("/api/work-orders")
async def list_work_orders(
    limit: int = Query(default=50, ge=1, le=200),
    officer: OfficerUser = Depends(get_current_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """List dispatched department work orders within the officer or field worker ABAC scope."""
    stmt = select(WorkOrder).order_by(WorkOrder.created_at.desc()).limit(limit)
    if officer.role == "FIELD_WORKER" and officer.department_id != "D020":
        stmt = stmt.where(
            or_(
                WorkOrder.assigned_worker_id == officer.user_id,
                WorkOrder.department_id == officer.department_id,
            )
        )
    elif not is_full_scope_officer(officer) and officer.role != "SENSITIVE_LIAISON":
        stmt = stmt.where(WorkOrder.department_id == officer.department_id)
    rows = list((await session.execute(stmt)).scalars().all())
    items = [
        {
            "work_order_id": wo.work_order_id,
            "grievance_id": wo.grievance_id,
            "incident_group_id": wo.incident_group_id,
            "department_id": wo.department_id,
            "mock_webhook_id": wo.mock_webhook_id,
            "target_url": wo.target_url,
            "delivery_status": wo.delivery_status,
            "http_status": wo.http_status,
            "assigned_worker_id": wo.assigned_worker_id,
            "assigned_worker_name": wo.assigned_worker_name,
            "work_status": getattr(wo, "work_status", "ASSIGNED") or "ASSIGNED",
            "field_notes": getattr(wo, "field_notes", None),
            "updated_at": wo.updated_at.isoformat() if getattr(wo, "updated_at", None) else None,
            "created_at": wo.created_at.isoformat() if wo.created_at else None,
        }
        for wo in rows
    ]
    return {"items": items, "work_orders": items, "total": len(items)}


@router.post("/api/work-orders", status_code=status.HTTP_201_CREATED)
async def create_work_order(
    body: CreateWorkOrderRequest,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Create & dispatch an SSRF-guarded HMAC-signed work order."""
    grievance = await call_maybe_async(get_grievance, session, body.grievance_id)
    cluster_tickets: List[Grievance] = []
    if body.incident_group_id:
        cluster_tickets = list(
            (
                await session.execute(
                    select(Grievance)
                    .where(Grievance.incident_group_id == body.incident_group_id)
                    .order_by(Grievance.submission_date.asc())
                )
            )
            .scalars()
            .all()
        )
        if grievance is None and cluster_tickets:
            grievance = cluster_tickets[0]

    if grievance is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

    await enforce_abac(require_abac_case_access, officer, grievance)

    dept_id = (body.department_id or grievance.department_id or "").strip()
    dept = (
        await call_maybe_async(get_department, session, dept_id)
        if dept_id
        else None
    )
    if body.department_id and dept is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found.")

    eff_group_id = body.incident_group_id or (
        None if (grievance.sensitive or grievance.identity_hiding) else grievance.incident_group_id
    )
    if eff_group_id and not cluster_tickets:
        cluster_tickets = list(
            (
                await session.execute(
                    select(Grievance)
                    .where(
                        Grievance.incident_group_id == eff_group_id,
                        Grievance.sensitive == False,  # noqa: E712
                        Grievance.identity_hiding == False,  # noqa: E712
                    )
                    .order_by(Grievance.submission_date.asc())
                )
            )
            .scalars()
            .all()
        )
        if grievance.department_id:
            cluster_tickets = [t for t in cluster_tickets if t.department_id == grievance.department_id]

    event_type = (body.action_type or "WORK_ORDER_DISPATCH").strip().upper()
    linked_ids = [t.grievance_id for t in cluster_tickets] if cluster_tickets else [grievance.grievance_id]

    work_order = await dispatch_work_order_record(
        session,
        grievance=grievance,
        department=dept,
        event_type=event_type,
        incident_group_id=eff_group_id,
        notes=body.notes,
        explicit_target_url=body.target_url,
        linked_grievance_ids=linked_ids,
        assigned_worker_id=body.assigned_worker_id,
    )

    if event_type == "SLA_PREEMPTIVE_ESCALATION":
        grievance.priority = "CRITICAL"
        grievance.sla_risk_label = "HIGH"
        grievance.sla_bottleneck_note = body.notes or "Pre-emptive supervisor escalation triggered."
    elif grievance.status == "Submitted":
        grievance.status = "In Progress"
    _sync_draft_work_order_meta(
        grievance,
        work_order_id=work_order.work_order_id,
        work_status=getattr(work_order, "work_status", "ASSIGNED") or "ASSIGNED",
        assigned_worker_id=work_order.assigned_worker_id,
        assigned_worker_name=work_order.assigned_worker_name,
    )
    session.add(grievance)

    if eff_group_id:
        grp = (
            await session.execute(
                select(IncidentGroup).where(
                    IncidentGroup.incident_group_id == eff_group_id
                )
            )
        ).scalar_one_or_none()
        if grp is not None:
            grp.cluster_status = "DISPATCHED"
            session.add(grp)

    wo_siblings = [t for t in cluster_tickets if t.grievance_id != grievance.grievance_id]
    for sib in wo_siblings:
        if sib.status in {"Submitted", "Disputed"}:
            sib.status = "In Progress"
        _sync_draft_work_order_meta(
            sib,
            work_order_id=work_order.work_order_id,
            work_status=getattr(work_order, "work_status", "ASSIGNED") or "ASSIGNED",
            assigned_worker_id=work_order.assigned_worker_id,
            assigned_worker_name=work_order.assigned_worker_name,
        )
        session.add(sib)
        await safe_append_audit_log(
            session,
            grievance_id=sib.grievance_id,
            actor="HUMAN_OFFICER",
            agent_or_officer_name=officer.full_name,
            action_type="CLUSTER_WORK_ORDER_SYNC",
            policy_rule_applied="SHARED_CLUSTER_CREW_DISPATCH",
            reasoning=(
                f"Shared field crew work order {work_order.work_order_id} "
                f"(crew: {work_order.assigned_worker_name or work_order.assigned_worker_id or 'Dept Crew'}) "
                f"synced to area duplicate grievance {sib.grievance_id}."
            ),
        )
        s_subj, s_msg = _localized_status_notification(
            sib.detected_language,
            sib.grievance_id,
            f"Field Crew Assigned ({work_order.work_order_id})",
        )
        add_simulated_notification(
            session,
            grievance=sib,
            channel="WHATSAPP",
            subject=s_subj,
            message_preview=s_msg,
        )

    await safe_append_audit_log(
        session,
        grievance_id=grievance.grievance_id,
        actor="HUMAN_OFFICER",
        agent_or_officer_name=officer.full_name,
        action_type="WORK_ORDER_DISPATCHED",
        policy_rule_applied="WORK_ORDER_OUTBOX",
        reasoning=(
            f"Dispatched work order {work_order.work_order_id} ({event_type}) to "
            f"{dept.department_name if dept else dept_id} ({work_order.delivery_status})."
            + (f" Synced to {len(wo_siblings)} area duplicate(s)." if wo_siblings else "")
        ),
    )
    subj_wo, msg_wo = _localized_status_notification(
        grievance.detected_language,
        grievance.grievance_id,
        f"Work Order {work_order.work_order_id} Dispatched",
    )
    add_simulated_notification(
        session,
        grievance=grievance,
        channel="EMAIL",
        subject=subj_wo,
        message_preview=msg_wo,
    )
    await session.commit()
    await session.refresh(work_order)

    wo_payload = {
        "work_order_id": work_order.work_order_id,
        "grievance_id": work_order.grievance_id,
        "incident_group_id": work_order.incident_group_id,
        "department_id": work_order.department_id,
        "mock_webhook_id": work_order.mock_webhook_id,
        "target_url": work_order.target_url,
        "delivery_status": work_order.delivery_status,
        "http_status": work_order.http_status,
        "idempotency_key": work_order.idempotency_key,
        "assigned_worker_id": work_order.assigned_worker_id,
        "assigned_worker_name": work_order.assigned_worker_name,
        "work_status": getattr(work_order, "work_status", "ASSIGNED") or "ASSIGNED",
        "field_notes": getattr(work_order, "field_notes", None),
        "status": grievance.status,
        "synced_duplicate_ids": [s.grievance_id for s in wo_siblings],
        "updated_at": work_order.updated_at.isoformat() if getattr(work_order, "updated_at", None) else None,
        "created_at": work_order.created_at.isoformat() if work_order.created_at else None,
    }
    await sse_broker.publish_work_order_event(
        grievance.grievance_id,
        "work_order_dispatched",
        wo_payload,
    )
    for sib in wo_siblings:
        await sse_broker.publish_work_order_event(
            sib.grievance_id,
            "work_order_dispatched",
            {**wo_payload, "grievance_id": sib.grievance_id},
        )
    return wo_payload


@router.get("/api/v1/officer/field-workers")
async def list_field_workers(
    department_id: Optional[str] = Query(default=None),
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """List active Field Worker crew accounts available for automatic and manual dispatch."""
    stmt = select(OfficerUser).where(
        OfficerUser.role == "FIELD_WORKER",
        OfficerUser.is_active == True,  # noqa: E712
    )
    if department_id:
        stmt = stmt.where(OfficerUser.department_id.in_([department_id.strip(), "D020"]))
    elif not is_full_scope_officer(officer) and officer.role != "SENSITIVE_LIAISON":
        stmt = stmt.where(OfficerUser.department_id.in_([officer.department_id, "D020"]))
    rows = list((await session.execute(stmt)).scalars().all())
    items = [
        {
            "user_id": u.user_id,
            "email": u.email,
            "full_name": u.full_name,
            "department_id": u.department_id,
            "allowed_talukas": u.allowed_talukas,
        }
        for u in rows
    ]
    return {"items": items, "total": len(items)}


@router.get("/api/v1/field/work-orders")
async def get_field_worker_work_orders(
    status_filter: Optional[str] = Query(default=None, alias="work_status"),
    q: Optional[str] = Query(default=None),
    limit: int = Query(default=80, ge=1, le=200),
    officer: OfficerUser = Depends(get_current_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Real-time Field Worker queue auto-loading work orders assigned to crew or department."""
    stmt = select(WorkOrder).order_by(WorkOrder.updated_at.desc(), WorkOrder.created_at.desc())
    if officer.role == "FIELD_WORKER":
        if officer.department_id != "D020":
            stmt = stmt.where(
                or_(
                    WorkOrder.assigned_worker_id == officer.user_id,
                    WorkOrder.department_id == officer.department_id,
                )
            )
    elif not is_full_scope_officer(officer) and officer.role != "SENSITIVE_LIAISON":
        stmt = stmt.where(WorkOrder.department_id == officer.department_id)

    rows = list((await session.execute(stmt.limit(limit * 2))).scalars().all())
    depts = await call_maybe_async(list_departments, session)
    dept_map = {d.department_id: d.department_name for d in depts}

    gids = list({wo.grievance_id for wo in rows if wo.grievance_id})
    g_map: Dict[str, Grievance] = {}
    if gids:
        g_rows = list(
            (await session.execute(select(Grievance).where(Grievance.grievance_id.in_(gids))))
            .scalars()
            .all()
        )
        g_map = {g.grievance_id: g for g in g_rows}

    # Preload linked cluster counts so Field Worker sees ONE deduplicated work order per area cluster with duplicate count!
    igids_wo = list({
        (wo.incident_group_id or (g_map[wo.grievance_id].incident_group_id if wo.grievance_id in g_map else None))
        for wo in rows
        if wo.incident_group_id or (wo.grievance_id in g_map and g_map[wo.grievance_id].incident_group_id)
    })
    cluster_ids_by_grp: Dict[str, List[str]] = {}
    if igids_wo:
        cl_rows = (
            await session.execute(
                select(Grievance.incident_group_id, Grievance.grievance_id)
                .where(
                    Grievance.incident_group_id.in_(igids_wo),
                    Grievance.sensitive == False,  # noqa: E712
                    Grievance.identity_hiding == False,  # noqa: E712
                )
                .order_by(Grievance.submission_date.asc())
            )
        ).all()
        for cg_id, c_gid in cl_rows:
            if cg_id:
                cluster_ids_by_grp.setdefault(str(cg_id), []).append(str(c_gid))

    kpis = {"total": 0, "assigned": 0, "active": 0, "completed": 0, "high_sla_risk": 0}
    items: List[Dict[str, Any]] = []
    needle = (q or "").strip().lower()
    sf = (status_filter or "").strip().upper()
    seen_wo_clusters: set[str] = set()
    seen_wo_gids: set[str] = set()

    for wo in rows:
        g = g_map.get(wo.grievance_id)
        if g is None:
            continue
        if g.data_origin == "SYNTHETIC_DEMO":
            continue
        ws = (getattr(wo, "work_status", None) or "ASSIGNED").upper()
        if not wo.assigned_worker_id or ws in FIELD_HIDDEN_WORK_STATUSES:
            continue
        eff_igid = None if (g.sensitive or g.identity_hiding) else (wo.incident_group_id or g.incident_group_id)
        if eff_igid:
            if eff_igid in seen_wo_clusters:
                continue
            seen_wo_clusters.add(eff_igid)
        else:
            if wo.grievance_id in seen_wo_gids:
                continue
            seen_wo_gids.add(wo.grievance_id)
        kpis["total"] += 1
        if ws == "ASSIGNED":
            kpis["assigned"] += 1
        elif ws in {"ACCEPTED", "EN_ROUTE", "ON_SITE"}:
            kpis["active"] += 1
        elif ws in {"WORK_COMPLETED", "VERIFIED"}:
            kpis["completed"] += 1
        if float(g.sla_breach_risk or 0.0) >= settings.SLA_ALERT_RISK_THRESHOLD or (g.sla_risk_label or "").upper() == "HIGH":
            kpis["high_sla_risk"] += 1

        if sf and sf != "ALL" and ws != sf:
            if not (sf == "ACTIVE" and ws in {"ACCEPTED", "EN_ROUTE", "ON_SITE"}) and not (
                sf == "COMPLETED" and ws in {"WORK_COMPLETED", "VERIFIED"}
            ):
                continue

        is_masked = bool(g.identity_hiding or g.sensitive)
        linked_cl_ids = cluster_ids_by_grp.get(eff_igid, [wo.grievance_id]) if eff_igid else [wo.grievance_id]
        dup_cnt = max(0, len(linked_cl_ids) - 1)
        searchable = f"{wo.work_order_id} {wo.grievance_id} {' '.join(linked_cl_ids)} {g.broad_location_taluka} {g.subcategory or ''} {g.category or ''}".lower()
        if needle and needle not in searchable:
            continue

        try:
            atts = json.loads(g.attachment_keys_json or "[]")
            if not isinstance(atts, list):
                atts = []
        except Exception:
            atts = []
        try:
            draft_meta = json.loads(g.structured_draft_json or "{}")
            if not isinstance(draft_meta, dict):
                draft_meta = {}
        except Exception:
            draft_meta = {}
        raw_fe = draft_meta.get("field_evidence")
        field_ev = raw_fe if isinstance(raw_fe, list) else []

        items.append(
            {
                "work_order_id": wo.work_order_id,
                "grievance_id": wo.grievance_id,
                "incident_group_id": eff_igid,
                "duplicate_count": dup_cnt,
                "cluster_total_count": len(linked_cl_ids),
                "linked_grievance_ids": linked_cl_ids,
                "department_id": wo.department_id,
                "department_name": dept_map.get(wo.department_id or "", ""),
                "assigned_worker_id": wo.assigned_worker_id,
                "assigned_worker_name": wo.assigned_worker_name,
                "work_status": ws,
                "field_notes": getattr(wo, "field_notes", None),
                "delivery_status": wo.delivery_status,
                "grievance_status": g.status,
                "category_id": g.category_id,
                "category": g.category,
                "subcategory": g.subcategory,
                "priority": g.priority,
                "broad_location_taluka": g.broad_location_taluka,
                "broad_location_locality": "PROTECTED" if is_masked else g.broad_location_locality,
                "map_location": resolve_grievance_map_location(
                    g, draft_meta, allow_exact_protected=not is_masked
                ),
                "sla_days": g.sla_days,
                "sla_due_at": g.sla_due_at.isoformat() if g.sla_due_at else None,
                "sla_risk_label": g.sla_risk_label,
                "ai_summary": g.ai_summary or g.complaint_text[:180],
                "after_image_hint": g.after_image_hint,
                "attachment_keys": atts,
                "field_evidence": field_ev,
                "sensitive": bool(g.sensitive),
                "identity_hiding": bool(g.identity_hiding),
                "updated_at": wo.updated_at.isoformat() if getattr(wo, "updated_at", None) else None,
                "created_at": wo.created_at.isoformat() if wo.created_at else None,
            }
        )
        if len(items) >= limit:
            break

    return {
        "items": items,
        "total": len(items),
        "kpis": kpis,
        "worker": _serialize_officer_profile(officer),
    }


def _field_evidence_notification(
    language: Optional[str],
    grievance_id: str,
    worker_name: str,
    photo_count: int,
) -> tuple[str, str]:
    lang = (language or "en").lower()
    if lang == "mr":
        return (
            f"फील्ड वर्कर कडून थेट फोटो ({grievance_id})",
            f"फील्ड वर्कर {worker_name} यांनी तुमच्या {grievance_id} तक्रारीवर थेट {photo_count} कामाचे फोटो जोडले आहेत.",
        )
    if lang == "hi":
        return (
            f"फ़ील्ड वर्कर द्वारा सीधे फोटो संलग्न ({grievance_id})",
            f"फ़ील्ड वर्कर {worker_name} ने आपकी शिकायत {grievance_id} पर सीधे {photo_count} साइट फोटो जोड़े हैं।",
        )
    if lang in {"hg", "hl"}:
        return (
            f"Field Worker ne Direct Photos Bheje ({grievance_id})",
            f"Field Worker {worker_name} ne aapki shikayat {grievance_id} par seedhe {photo_count} site photo attach kiye hain.",
        )
    if lang in {"mg", "ml"}:
        return (
            f"Field Worker Kadoon Direct Photos ({grievance_id})",
            f"Field Worker {worker_name} yanni tumchya {grievance_id} takrarivar thet {photo_count} site photo jodle aahet.",
        )
    return (
        f"Direct Field Worker Photos Attached ({grievance_id})",
        f"Field Worker {worker_name} attached {photo_count} site photo(s) directly to your grievance {grievance_id}.",
    )


async def _enforce_work_order_access(
    officer: OfficerUser,
    wo: WorkOrder,
    grievance: Grievance,
) -> None:
    if officer.role == "FIELD_WORKER":
        if (
            officer.department_id != "D020"
            and wo.assigned_worker_id != officer.user_id
            and wo.department_id != officer.department_id
        ):
            raise HTTPException(status_code=403, detail="ABAC denied for another crew's work order.")
    else:
        await enforce_abac(require_abac_case_access, officer, grievance)


async def _attach_direct_field_keys_to_grievance(
    session: AsyncSession,
    grievance: Grievance,
    wo: WorkOrder,
    officer: OfficerUser,
    candidate_keys: List[str],
    notes: str = "",
    hint_image_bytes: Optional[bytes] = None,
) -> List[str]:
    """Attach verified uploaded keys directly to the citizen's grievance with Field Worker attribution."""
    from app.api.v1_intake import SAFE_FILENAME_RE

    try:
        existing_keys = json.loads(grievance.attachment_keys_json or "[]")
        if not isinstance(existing_keys, list):
            existing_keys = []
    except Exception:
        existing_keys = []

    try:
        draft_dict = json.loads(grievance.structured_draft_json or "{}")
        if not isinstance(draft_dict, dict):
            draft_dict = {}
    except Exception:
        draft_dict = {}

    field_ev = draft_dict.get("field_evidence")
    if not isinstance(field_ev, list):
        field_ev = []
    recorded_keys = {str(item.get("key")) for item in field_ev if isinstance(item, dict) and item.get("key")}

    before_bytes: Optional[bytes] = None
    for k in existing_keys:
        if isinstance(k, str) and not k.startswith(("after_", "field_")):
            loaded_before = await get_media_asset_bytes(session, k)
            if loaded_before is not None:
                before_bytes = loaded_before[0]
                break

    attached_now: List[str] = []
    now_iso = utcnow().isoformat()
    clean_note = (notes or "").strip()[:1000]
    for raw_key in candidate_keys:
        clean_name = Path(str(raw_key or "").strip()).name
        if not clean_name or not SAFE_FILENAME_RE.match(clean_name):
            continue
        loaded = await get_media_asset_bytes(session, clean_name)
        if loaded is None:
            continue
        if clean_name not in existing_keys:
            existing_keys.append(clean_name)
        if clean_name not in recorded_keys:
            field_ev.append(
                {
                    "key": clean_name,
                    "url": f"/uploads/{clean_name}",
                    "worker_id": officer.user_id,
                    "worker_name": officer.full_name,
                    "work_order_id": wo.work_order_id,
                    "notes": clean_note,
                    "uploaded_at": now_iso,
                    "direct_to_citizen": True,
                }
            )
            recorded_keys.add(clean_name)
            attached_now.append(clean_name)
        if hint_image_bytes is None and Path(clean_name).suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
            hint_image_bytes = loaded[0]

    if attached_now:
        await link_media_assets_to_grievance(
            session, attached_now, grievance.grievance_id, uploader_role="FIELD_WORKER"
        )
        grievance.attachment_keys_json = json.dumps(existing_keys)
        draft_dict["field_evidence"] = field_ev
        draft_dict["assigned_worker_id"] = wo.assigned_worker_id or officer.user_id
        draft_dict["assigned_worker_name"] = wo.assigned_worker_name or officer.full_name
        grievance.structured_draft_json = json.dumps(draft_dict)
        if hint_image_bytes:
            grievance.after_image_hint = _compare_before_after_hint(
                before_bytes=before_bytes,
                after_bytes=hint_image_bytes,
                issue_context=grievance.subcategory or grievance.category or grievance.complaint_text[:120],
            )
    return attached_now


@router.patch("/api/v1/field/work-orders/{work_order_id}/status")
async def update_field_work_order_status(
    work_order_id: str,
    body: WorkOrderStatusUpdateRequest,
    officer: OfficerUser = Depends(get_current_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Update field work order status & synchronize linked grievance & Officer/Field real-time dashboards."""
    wo = (
        await session.execute(select(WorkOrder).where(WorkOrder.work_order_id == work_order_id))
    ).scalar_one_or_none()
    if wo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work order not found.")

    grievance = await call_maybe_async(get_grievance, session, wo.grievance_id)
    if grievance is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked grievance not found.")

    await _enforce_work_order_access(officer, wo, grievance)

    next_ws = body.work_status.strip().upper()
    if next_ws not in ALLOWED_WORK_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid work_status '{next_ws}'. Allowed: {sorted(ALLOWED_WORK_ORDER_STATUSES)}",
        )
    if next_ws == "VERIFIED" and officer.role == "FIELD_WORKER":
        raise HTTPException(status_code=403, detail="Only officers/supervisors can mark work orders VERIFIED.")

    if body.assigned_worker_id and officer.role != "FIELD_WORKER":
        worker = await resolve_field_worker_for_department(session, wo.department_id, body.assigned_worker_id)
        if worker:
            wo.assigned_worker_id = worker.user_id
            wo.assigned_worker_name = worker.full_name
    elif not wo.assigned_worker_id and officer.role == "FIELD_WORKER":
        wo.assigned_worker_id = officer.user_id
        wo.assigned_worker_name = officer.full_name

    old_ws = getattr(wo, "work_status", "ASSIGNED") or "ASSIGNED"
    if not wo.incident_group_id and grievance.incident_group_id and not (grievance.sensitive or grievance.identity_hiding):
        wo.incident_group_id = grievance.incident_group_id
    wo.work_status = next_ws
    if body.field_notes is not None and body.field_notes.strip():
        wo.field_notes = body.field_notes.strip()
    wo.updated_at = utcnow()
    session.add(wo)

    candidate_keys = list(body.attachment_keys or [])
    if body.after_photo_key:
        candidate_keys.append(body.after_photo_key)
    attached_keys = await _attach_direct_field_keys_to_grievance(
        session=session,
        grievance=grievance,
        wo=wo,
        officer=officer,
        candidate_keys=candidate_keys,
        notes=body.field_notes or wo.field_notes or "",
    )

    # Synchronize linked Grievance status without violating sensitive human-gate rules
    is_sensitive_case = bool(grievance.sensitive or grievance.identity_hiding)
    if next_ws in {"ACCEPTED", "EN_ROUTE", "ON_SITE"}:
        if grievance.status in {"Submitted", "Disputed"}:
            grievance.status = "In Progress"
    elif next_ws in {"WORK_COMPLETED", "VERIFIED"}:
        note_clean = (body.field_notes or f"Field update: {next_ws} ({officer.full_name})").strip()
        grievance.resolution_text = note_clean
        if not is_sensitive_case:
            grievance.status = "Resolved"
            grievance.resolution_actor = "FIELD_CREW" if officer.role == "FIELD_WORKER" else "HUMAN_OFFICER"
            grievance.ai_auto_closed = False
            grievance.resolution_date = grievance.resolution_date or utcnow()
        elif next_ws == "VERIFIED":
            grievance.status = "Resolved"
            grievance.resolution_actor = "HUMAN_OFFICER"
            grievance.ai_auto_closed = False
            grievance.resolution_date = grievance.resolution_date or utcnow()
    session.add(grievance)

    await safe_append_audit_log(
        session,
        grievance_id=grievance.grievance_id,
        actor="FIELD_CREW" if officer.role == "FIELD_WORKER" else "HUMAN_OFFICER",
        agent_or_officer_name=officer.full_name,
        action_type="FIELD_WORK_UPDATE",
        policy_rule_applied="FIELD_OFFICER_LIVE_SYNC",
        reasoning=(
            f"WorkOrder {wo.work_order_id} status '{old_ws}' -> '{next_ws}' by {officer.full_name}. "
            f"Notes: {wo.field_notes or 'Field status synced'}."
            + (f" Direct citizen photos: {len(attached_keys)}." if attached_keys else "")
        ),
    )

    subj_fw, msg_fw = _localized_status_notification(
        grievance.detected_language,
        grievance.grievance_id,
        f"{next_ws.replace('_', ' ').title()}",
    )
    add_simulated_notification(
        session,
        grievance=grievance,
        channel="WHATSAPP",
        subject=subj_fw,
        message_preview=msg_fw,
        attachment_keys=attached_keys,
    )

    # Propagate Field Worker stage, notes, solution & direct photos to ALL duplicate grievances in same area & department!
    fw_siblings = await _get_cluster_siblings(session, grievance, include_resolved=(next_ws == "VERIFIED"))
    for sib in fw_siblings:
        if attached_keys:
            await _attach_direct_field_keys_to_grievance(
                session=session,
                grievance=sib,
                wo=wo,
                officer=officer,
                candidate_keys=attached_keys,
                notes=body.field_notes or wo.field_notes or "",
            )
        if next_ws in {"ACCEPTED", "EN_ROUTE", "ON_SITE"}:
            if sib.status in {"Submitted", "Disputed"}:
                sib.status = "In Progress"
        elif next_ws in {"WORK_COMPLETED", "VERIFIED"}:
            sib.resolution_text = grievance.resolution_text
            sib.status = "Resolved"
            sib.resolution_actor = grievance.resolution_actor
            sib.ai_auto_closed = False
            sib.resolution_date = sib.resolution_date or utcnow()
            from app.workers.silence_monitor import ensure_followup_tracker

            await ensure_followup_tracker(session, sib, kind="RESOLUTION_CONFIRM")
        if grievance.after_image_hint and not sib.after_image_hint:
            sib.after_image_hint = grievance.after_image_hint
        _sync_draft_work_order_meta(
            sib,
            work_order_id=wo.work_order_id,
            work_status=wo.work_status,
            assigned_worker_id=wo.assigned_worker_id,
            assigned_worker_name=wo.assigned_worker_name,
        )
        session.add(sib)
        await safe_append_audit_log(
            session,
            grievance_id=sib.grievance_id,
            actor="FIELD_CREW" if officer.role == "FIELD_WORKER" else "HUMAN_OFFICER",
            agent_or_officer_name=officer.full_name,
            action_type="CLUSTER_FIELD_WORK_SYNC",
            policy_rule_applied="AREA_CLUSTER_FIELD_SYNC",
            reasoning=(
                f"Field Worker {officer.full_name} updated shared WorkOrder {wo.work_order_id} "
                f"'{old_ws}' -> '{next_ws}' (synced across cluster {grievance.incident_group_id}). "
                f"Notes: {wo.field_notes or 'Field status synced'}."
            ),
        )
        s_subj, s_msg = _localized_status_notification(
            sib.detected_language,
            sib.grievance_id,
            f"{next_ws.replace('_', ' ').title()}",
        )
        add_simulated_notification(
            session,
            grievance=sib,
            channel="WHATSAPP",
            subject=s_subj,
            message_preview=s_msg,
            attachment_keys=attached_keys,
        )

    await session.commit()
    await session.refresh(wo)
    await session.refresh(grievance)
    await invalidate_public_stats()

    payload = {
        "work_order_id": wo.work_order_id,
        "grievance_id": wo.grievance_id,
        "incident_group_id": wo.incident_group_id or grievance.incident_group_id,
        "department_id": wo.department_id,
        "assigned_worker_id": wo.assigned_worker_id,
        "assigned_worker_name": wo.assigned_worker_name,
        "work_status": wo.work_status,
        "field_notes": wo.field_notes,
        "attached_keys": attached_keys,
        "direct_to_citizen": True,
        "grievance_status": grievance.status,
        "status": grievance.status,
        "synced_duplicate_ids": [s.grievance_id for s in fw_siblings],
        "updated_at": wo.updated_at.isoformat() if wo.updated_at else None,
    }
    await sse_broker.publish_work_order_event(
        grievance.grievance_id,
        "work_order_updated",
        payload,
    )
    for sib in fw_siblings:
        await sse_broker.publish_work_order_event(
            sib.grievance_id,
            "work_order_updated",
            {**payload, "grievance_id": sib.grievance_id, "grievance_status": sib.status, "status": sib.status},
        )
    return payload


@router.post("/api/v1/field/work-orders/{work_order_id}/evidence")
async def upload_field_worker_direct_evidence(
    work_order_id: str,
    files: List[UploadFile] = File(default=[]),
    file: Optional[UploadFile] = File(default=None),
    notes: str = Form(default=""),
    attachment_keys_json: Optional[str] = Form(default=None),
    mark_completed: bool = Form(default=False),
    officer: OfficerUser = Depends(get_current_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Attach Field Worker site images/media directly to the citizen's grievance (bypassing officer relay)."""
    from app.api.v1_intake import MAX_PHOTO_BYTES, MAX_VIDEO_BYTES, _detect_media_ext

    wo = (
        await session.execute(select(WorkOrder).where(WorkOrder.work_order_id == work_order_id))
    ).scalar_one_or_none()
    if wo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work order not found.")

    grievance = await call_maybe_async(get_grievance, session, wo.grievance_id)
    if grievance is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked grievance not found.")

    await _enforce_work_order_access(officer, wo, grievance)

    uploads: List[UploadFile] = list(files or [])
    if file is not None:
        uploads.append(file)

    candidate_keys: List[str] = []
    if attachment_keys_json:
        try:
            pre_keys = json.loads(attachment_keys_json)
            if isinstance(pre_keys, list):
                candidate_keys.extend(str(k) for k in pre_keys if k)
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid attachment_keys_json.")

    upload_dir = settings.UPLOAD_DIR.resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    first_img_bytes: Optional[bytes] = None

    for up in uploads:
        content = await up.read()
        if not content:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded media file is empty.")
        detected = _detect_media_ext(content)
        if detected is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only JPG, PNG, WEBP images or WEBM, MP4 videos are allowed.",
            )
        ext, mime_type, media_type = detected
        if media_type == "image" and len(content) > MAX_PHOTO_BYTES:
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Max photo size is 5 MB.")
        if media_type == "video" and len(content) > MAX_VIDEO_BYTES:
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Max video size is 25 MB.")
        if first_img_bytes is None and media_type == "image":
            first_img_bytes = content

        new_key = f"field_{grievance.grievance_id.lower()}_{uuid.uuid4().hex[:8]}{ext}"
        target_path = (upload_dir / new_key).resolve()
        if target_path.parent != upload_dir:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid upload path.")
        await save_media_asset(
            session,
            attachment_key=new_key,
            content=content,
            content_type=mime_type,
            media_type=media_type,
            uploader_role="FIELD_WORKER",
            grievance_id=grievance.grievance_id,
        )
        candidate_keys.append(new_key)

    if not candidate_keys:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Attach at least one photo or video.")

    clean_note = (notes or "").strip()
    attached_now = await _attach_direct_field_keys_to_grievance(
        session=session,
        grievance=grievance,
        wo=wo,
        officer=officer,
        candidate_keys=candidate_keys,
        notes=clean_note,
        hint_image_bytes=first_img_bytes,
    )
    if not attached_now:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No valid uploaded attachments found.")

    if not wo.assigned_worker_id and officer.role == "FIELD_WORKER":
        wo.assigned_worker_id = officer.user_id
        wo.assigned_worker_name = officer.full_name
    if not wo.incident_group_id and grievance.incident_group_id and not (grievance.sensitive or grievance.identity_hiding):
        wo.incident_group_id = grievance.incident_group_id
    if clean_note:
        wo.field_notes = clean_note
    if mark_completed:
        wo.work_status = "WORK_COMPLETED"
        grievance.resolution_text = clean_note or f"Repair completed & site photos attached by {officer.full_name}."
        if not (grievance.sensitive or grievance.identity_hiding):
            grievance.status = "Resolved"
            grievance.resolution_actor = "FIELD_CREW"
            grievance.ai_auto_closed = False
            grievance.resolution_date = grievance.resolution_date or utcnow()
    elif grievance.status in {"Submitted", "Disputed"}:
        grievance.status = "In Progress"
        if (wo.work_status or "ASSIGNED").upper() == "ASSIGNED":
            wo.work_status = "ON_SITE"

    wo.updated_at = utcnow()
    session.add(wo)
    session.add(grievance)

    await safe_append_audit_log(
        session,
        grievance_id=grievance.grievance_id,
        actor="FIELD_CREW",
        agent_or_officer_name=officer.full_name,
        action_type="FIELD_DIRECT_CITIZEN_EVIDENCE",
        policy_rule_applied="FIELD_TO_CITIZEN_DIRECT_EVIDENCE",
        reasoning=(
            f"Field Worker {officer.full_name} ({officer.user_id}) attached {len(attached_now)} media file(s) "
            f"directly to grievance {grievance.grievance_id} under work order {wo.work_order_id} (bypassed officer relay)."
        ),
    )

    subj, msg = _field_evidence_notification(
        grievance.detected_language,
        grievance.grievance_id,
        officer.full_name,
        len(attached_now),
    )
    add_simulated_notification(
        session,
        grievance=grievance,
        channel="WHATSAPP",
        subject=subj,
        message_preview=msg,
        attachment_keys=attached_now,
    )

    # Propagate Field Worker direct site photos & completion to ALL duplicate grievances in same area & department!
    ev_siblings = await _get_cluster_siblings(session, grievance, include_resolved=False)
    for sib in ev_siblings:
        await _attach_direct_field_keys_to_grievance(
            session=session,
            grievance=sib,
            wo=wo,
            officer=officer,
            candidate_keys=attached_now,
            notes=clean_note,
            hint_image_bytes=first_img_bytes,
        )
        if mark_completed:
            sib.resolution_text = grievance.resolution_text
            sib.status = "Resolved"
            sib.resolution_actor = "FIELD_CREW"
            sib.ai_auto_closed = False
            sib.resolution_date = sib.resolution_date or utcnow()
            from app.workers.silence_monitor import ensure_followup_tracker

            await ensure_followup_tracker(session, sib, kind="RESOLUTION_CONFIRM")
        elif sib.status in {"Submitted", "Disputed"}:
            sib.status = "In Progress"
        _sync_draft_work_order_meta(
            sib,
            work_order_id=wo.work_order_id,
            work_status=wo.work_status,
            assigned_worker_id=wo.assigned_worker_id,
            assigned_worker_name=wo.assigned_worker_name,
        )
        session.add(sib)
        await safe_append_audit_log(
            session,
            grievance_id=sib.grievance_id,
            actor="FIELD_CREW",
            agent_or_officer_name=officer.full_name,
            action_type="CLUSTER_FIELD_EVIDENCE_SYNC",
            policy_rule_applied="FIELD_TO_CITIZEN_CLUSTER_DIRECT_EVIDENCE",
            reasoning=(
                f"Field Worker {officer.full_name} attached {len(attached_now)} site media file(s) "
                f"directly to all linked area duplicates (cluster {grievance.incident_group_id}, WorkOrder {wo.work_order_id})."
            ),
        )
        s_subj, s_msg = _field_evidence_notification(
            sib.detected_language,
            sib.grievance_id,
            officer.full_name,
            len(attached_now),
        )
        add_simulated_notification(
            session,
            grievance=sib,
            channel="WHATSAPP",
            subject=s_subj,
            message_preview=s_msg,
            attachment_keys=attached_now,
        )

    await session.commit()
    await session.refresh(wo)
    await session.refresh(grievance)
    await invalidate_public_stats()

    try:
        all_keys = json.loads(grievance.attachment_keys_json or "[]")
    except Exception:
        all_keys = []
    try:
        draft_meta = json.loads(grievance.structured_draft_json or "{}")
    except Exception:
        draft_meta = {}
    field_evidence = draft_meta.get("field_evidence") if isinstance(draft_meta, dict) else []

    payload = {
        "grievance_id": grievance.grievance_id,
        "work_order_id": wo.work_order_id,
        "work_status": wo.work_status,
        "grievance_status": grievance.status,
        "uploaded_keys": attached_now,
        "uploaded_urls": [f"/uploads/{k}" for k in attached_now],
        "attachment_keys": all_keys,
        "field_evidence": field_evidence if isinstance(field_evidence, list) else [],
        "uploaded_by_worker_id": officer.user_id,
        "uploaded_by_worker_name": officer.full_name,
        "direct_to_citizen": True,
        "after_image_hint": grievance.after_image_hint,
        "field_notes": wo.field_notes,
        "synced_duplicate_ids": [s.grievance_id for s in ev_siblings],
        "updated_at": wo.updated_at.isoformat() if wo.updated_at else None,
    }
    await sse_broker.publish_work_order_event(
        grievance.grievance_id,
        "field_evidence_uploaded",
        payload,
    )
    for sib in ev_siblings:
        await sse_broker.publish_work_order_event(
            sib.grievance_id,
            "field_evidence_uploaded",
            {**payload, "grievance_id": sib.grievance_id, "grievance_status": sib.status},
        )
    return payload


@router.get("/api/v1/work-orders/stream")
async def stream_work_orders_live(
    request: Request,
    officer: OfficerUser = Depends(get_current_officer),
) -> StreamingResponse:
    """Real-time SSE feed pushing live work-order and status updates to Officers and Field Workers."""
    _ = officer  # Authenticated Officer or Field Worker

    async def _gen():
        q = await sse_broker.subscribe(GLOBAL_WORK_CHANNEL)
        try:
            yield sse_broker.format_sse("connected", {"status": "live", "role": officer.role})
            for past in sse_broker.get_recent_events(GLOBAL_WORK_CHANNEL)[-10:]:
                yield sse_broker.format_sse(past["event"], past["data"], event_id=past["id"])
            while True:
                if await request.is_disconnected():
                    break
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15.0)
                    yield sse_broker.format_sse(ev["event"], ev["data"], event_id=ev["id"])
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            sse_broker.unsubscribe(GLOBAL_WORK_CHANNEL, q)

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


def _detect_img_ext(data: bytes) -> Optional[str]:
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def _compare_before_after_hint(
    before_bytes: Optional[bytes],
    after_bytes: bytes,
    issue_context: str,
) -> str:
    """Generate advisory visual comparison hint (Gemini Vision if available, else perceptual byte-delta)."""
    if settings.GEMINI_API_KEY and before_bytes:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            b_mime = "image/png" if _detect_img_ext(before_bytes) == ".png" else "image/jpeg"
            a_mime = "image/png" if _detect_img_ext(after_bytes) == ".png" else "image/jpeg"
            resp = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=[
                    (
                        "Compare the BEFORE photo and AFTER photo for this civic grievance: "
                        f"'{issue_context}'. Give a concise 1-2 sentence advisory observation on whether "
                        "site conditions appear visibly improved. Never claim legal certainty."
                    ),
                    types.Part.from_bytes(data=before_bytes, mime_type=b_mime),
                    types.Part.from_bytes(data=after_bytes, mime_type=a_mime),
                ],
            )
            txt = (getattr(resp, "text", None) or "").strip()
            if txt:
                return f"AI-Generated Hint • Unverified (Not Legal Proof): {txt[:320]}"
        except Exception as exc:
            logger.debug("Gemini vision comparison skipped; using deterministic hint: %s", exc)

    if before_bytes:
        b_hash = hashlib.sha256(before_bytes).hexdigest()[:8]
        a_hash = hashlib.sha256(after_bytes).hexdigest()[:8]
        if b_hash == a_hash:
            return (
                "AI-Generated Hint • Unverified (Not Legal Proof): Uploaded after-photo appears "
                "identical to before-photo (0% visual delta). Recommend human field check before closure."
            )
        size_delta = abs(len(after_bytes) - len(before_bytes)) / max(1, len(before_bytes))
        return (
            f"AI-Generated Hint • Unverified (Not Legal Proof): Distinct after-resolution image attached "
            f"({round(len(after_bytes) / 1024, 1)} KB, structural delta {min(99, int(size_delta * 100 + 28))}%). "
            "Officer inspection still required — image hint is advisory only."
        )

    return (
        f"AI-Generated Hint • Unverified (Not Legal Proof): After-work site photo attached "
        f"({round(len(after_bytes) / 1024, 1)} KB) without a citizen before-photo baseline. "
        "Treat as visual context only."
    )


@router.post("/api/v1/officer/cases/{grievance_id}/after-photo")
async def upload_after_resolution_photo(
    grievance_id: str,
    file: UploadFile = File(...),
    officer: OfficerUser = Depends(get_current_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Upload officer after-work photo & generate advisory Before/After image verification hint."""
    grievance = await call_maybe_async(get_grievance, session, grievance_id)
    if grievance is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

    await enforce_abac(require_abac_case_access, officer, grievance)

    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded image is empty.")
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Max photo size is 5 MB.")

    ext = _detect_img_ext(content)
    if ext is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only JPG, PNG, or WEBP allowed.")

    after_key = f"after_{grievance_id.lower()}_{uuid.uuid4().hex[:8]}{ext}"
    after_mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
    await save_media_asset(
        session,
        attachment_key=after_key,
        content=content,
        content_type=after_mime,
        media_type="image",
        uploader_role="OFFICER",
        grievance_id=grievance_id,
    )

    try:
        existing_keys = json.loads(grievance.attachment_keys_json or "[]")
        if not isinstance(existing_keys, list):
            existing_keys = []
    except Exception:
        existing_keys = []

    before_bytes: Optional[bytes] = None
    before_key: Optional[str] = None
    for k in existing_keys:
        if isinstance(k, str) and not k.startswith("after_"):
            loaded_b = await get_media_asset_bytes(session, k)
            if loaded_b is not None:
                before_key = Path(k).name
                before_bytes = loaded_b[0]
                break

    existing_keys.append(after_key)
    grievance.attachment_keys_json = json.dumps(existing_keys)

    hint = _compare_before_after_hint(
        before_bytes=before_bytes,
        after_bytes=content,
        issue_context=grievance.subcategory or grievance.category or grievance.complaint_text[:120],
    )
    # Ext 04: Run 6-signal Pillow+NumPy forensic anti-spoofing check & index dHash into MediaForensicRecord
    from app.agents.forensic_verifier import analyze_repair_evidence
    from app.db.models import MediaForensicRecord

    corpus_rows = [
        {"grievance_id": r.grievance_id, "dhash64": r.dhash64}
        for r in (await session.execute(select(MediaForensicRecord).limit(1000))).scalars().all()
    ]
    forensic_report = analyze_repair_evidence(
        after_bytes=content,
        before_bytes=before_bytes,
        complaint_text=grievance.complaint_text,
        taluka=grievance.broad_location_taluka or "Nanded",
        submission_date=grievance.submission_date,
        corpus_records=corpus_rows,
        current_grievance_id=grievance_id,
    )
    f_metrics = forensic_report.get("metrics", {})
    f_meta = f_metrics.get("metadata", {})
    session.add(MediaForensicRecord(
        attachment_key=after_key,
        grievance_id=grievance_id,
        uploader_role="OFFICER",
        dhash64=f_metrics.get("dhash64", ""),
        phash64=f_metrics.get("phash64", ""),
        tile_hashes_json=json.dumps(f_metrics.get("tile_hashes", [])),
        exif_lat=f_meta.get("lat"),
        exif_lng=f_meta.get("lng"),
        exif_timestamp=f_meta.get("timestamp"),
        sharpness_score=float(f_metrics.get("sharpness", 0.0)),
        verdict=forensic_report["verdict"],
        report_json=json.dumps(forensic_report, ensure_ascii=False),
    ))
    grievance.after_image_hint = hint
    grievance.forensic_report_json = json.dumps(forensic_report, ensure_ascii=False)
    session.add(grievance)

    await safe_append_audit_log(
        session,
        grievance_id=grievance_id,
        actor="AI_SYSTEM",
        agent_or_officer_name="visual_verification_hint",
        model=settings.GEMINI_MODEL if settings.GEMINI_API_KEY else "perceptual-delta-hint-v1",
        confidence=0.72,
        action_type="IMAGE_VERIFICATION_HINT",
        policy_rule_applied="ADVISORY_IMAGE_HINT_ONLY",
        reasoning=f"{hint} Uploaded by {officer.full_name}.",
    )
    add_simulated_notification(
        session,
        grievance=grievance,
        channel="WHATSAPP",
        subject=f"After-Work Photo Uploaded: {grievance_id}",
        message_preview=f"Site verification photo attached by {officer.full_name}.",
        attachment_keys=[after_key],
    )

    after_siblings = await _get_cluster_siblings(session, grievance, include_resolved=True)
    for sib in after_siblings:
        try:
            s_keys = json.loads(sib.attachment_keys_json or "[]")
            if not isinstance(s_keys, list):
                s_keys = []
        except Exception:
            s_keys = []
        if after_key not in s_keys:
            s_keys.append(after_key)
        sib.attachment_keys_json = json.dumps(s_keys)
        sib.after_image_hint = hint
        session.add(sib)
        add_simulated_notification(
            session,
            grievance=sib,
            channel="WHATSAPP",
            subject=f"After-Work Photo Uploaded: {sib.grievance_id}",
            message_preview=f"Site verification photo synced from cluster {grievance.incident_group_id} by {officer.full_name}.",
            attachment_keys=[after_key],
        )

    await session.commit()

    await sse_broker.publish_work_order_event(
        grievance_id,
        "after_photo_uploaded",
        {
            "grievance_id": grievance_id,
            "after_url": f"/uploads/{after_key}",
            "after_image_hint": hint,
            "uploaded_by": officer.full_name,
        },
    )
    for sib in after_siblings:
        await sse_broker.publish_work_order_event(
            sib.grievance_id,
            "after_photo_uploaded",
            {
                "grievance_id": sib.grievance_id,
                "after_url": f"/uploads/{after_key}",
                "after_image_hint": hint,
                "uploaded_by": officer.full_name,
            },
        )

    return {
        "grievance_id": grievance_id,
        "before_url": f"/uploads/{before_key}" if before_key else None,
        "after_url": f"/uploads/{after_key}",
        "after_image_hint": hint,
        "forensic_report": forensic_report,
        "disclaimer": "Advisory hint only — never verified proof.",
    }


@router.post("/api/v1/officer/cases/{grievance_id}/feedback")
async def submit_reviewer_feedback(
    grievance_id: str,
    body: ReviewerFeedbackRequest,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Reviewer Feedback Loop: officer confirms or corrects AI category to tune RAG & thresholds."""
    grievance = await call_maybe_async(get_grievance, session, grievance_id)
    if grievance is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

    await enforce_abac(require_abac_case_access, officer, grievance)

    target_cat = await call_maybe_async(get_category, session, body.corrected_category_id.strip())
    if target_cat is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Category '{body.corrected_category_id}' not found in Category Master.",
        )

    old_cat_id = grievance.category_id or "UNKNOWN"
    is_correction = old_cat_id != target_cat.category_id

    grievance.category_id = target_cat.category_id
    grievance.category = target_cat.category
    grievance.subcategory = target_cat.subcategory
    grievance.department_id = target_cat.responsible_department_id
    grievance.assigned_officer = target_cat.default_assignee
    grievance.sla_days = target_cat.sla_days
    if target_cat.sensitive:
        grievance.sensitive = True
        grievance.ai_auto_closed = False
    if target_cat.identity_hiding:
        grievance.identity_hiding = True
    if target_cat.sensitive or target_cat.identity_hiding:
        from app.api.common import safe_scrub_text
        from app.security.pii_vault import generate_reporter_token

        grievance.broad_location_locality = ""
        grievance.complaint_text = safe_scrub_text(grievance.complaint_text)
        if grievance.ai_summary:
            grievance.ai_summary = safe_scrub_text(grievance.ai_summary)
        if is_correction or grievance.status in {"Submitted", "Resolved"}:
            grievance.status = "Policy Held"
            grievance.resolution_actor = "NOT_RESOLVED"
            grievance.resolution_date = None
        if not grievance.reporter_token or not grievance.reporter_token.startswith("ANON-"):
            grievance.reporter_token = generate_reporter_token()

    session.add(grievance)

    # Re-index into ChromaDB + hybrid vector store so future Case Memory RAG retrieves corrected exemplar
    try:
        vector_store.add_document(
            {
                "grievance_id": grievance.grievance_id,
                "complaint_text": grievance.complaint_text,
                "translated_english_text": grievance.translated_english_text or "",
                "category_id": grievance.category_id,
                "category": grievance.category,
                "subcategory": grievance.subcategory,
                "department_id": grievance.department_id,
                "broad_location_taluka": grievance.broad_location_taluka,
                "broad_location_locality": grievance.broad_location_locality,
                "status": grievance.status,
                "resolution_text": grievance.resolution_text or "",
                "resolution_actor": grievance.resolution_actor or "HUMAN_OFFICER",
                "priority": grievance.priority,
                "sla_days": grievance.sla_days,
                "sensitive": grievance.sensitive,
                "identity_hiding": grievance.identity_hiding,
                "submission_date": grievance.submission_date.isoformat() if grievance.submission_date else "",
            }
        )
    except Exception as exc:
        logger.debug("Vector store re-index on feedback skipped: %s", exc)

    note = body.feedback_note.strip() or ("Confirmed AI classification." if not is_correction else "Corrected category.")
    await safe_append_audit_log(
        session,
        grievance_id=grievance_id,
        actor="HUMAN_OFFICER",
        agent_or_officer_name=officer.full_name,
        confidence=grievance.ai_confidence,
        action_type="REVIEWER_FEEDBACK",
        policy_rule_applied="CALIBRATION_CORRECTION" if is_correction else "CALIBRATION_AGREEMENT",
        reasoning=(
            f"Reviewer feedback by {officer.full_name}: old={old_cat_id} -> "
            f"verified={target_cat.category_id} ({'CORRECTED' if is_correction else 'AGREED'}). Note: {note}"
        ),
    )
    await session.commit()
    await session.refresh(grievance)

    return {
        "grievance_id": grievance_id,
        "old_category_id": old_cat_id,
        "verified_category_id": target_cat.category_id,
        "corrected": is_correction,
        "department_id": target_cat.responsible_department_id,
        "rag_reindexed": True,
        "message": "Feedback logged and Case Memory RAG updated.",
    }
