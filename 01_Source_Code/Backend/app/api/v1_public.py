from __future__ import annotations

from collections import Counter, OrderedDict, defaultdict
import hashlib
import inspect
import json
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import HTMLResponse
import httpx
from sqlalchemy import and_, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.agents.orchestrator import get_langgraph_topology
from app.api.common import NANDED_TALUKAS, call_maybe_async, serialize_grievance_public
from app.config import settings
from app.db.cache import cache
from app.db.models import AuditLog, Category, Department, Grievance, IncidentGroup
from app.db.repository import list_categories, list_departments, list_grievances
import app.db.session as db_session
from app.db.session import get_session

router = APIRouter(tags=["Public & Dataset APIs"])


def _db_cache_scope() -> str:
    return hashlib.md5(settings.DATABASE_URL.encode("utf-8")).hexdigest()[:8]


@router.get("/api/categories")
async def get_categories(
    response: Response,
    sensitive: Optional[bool] = Query(default=None),
    department_id: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    """Category Master source of truth and active live policy flags (V1–V4)."""

    async def _load_all() -> List[Dict[str, Any]]:
        from app.db.models import PolicySnapshot
        from sqlmodel import select

        async with db_session.async_session_factory() as session:
            rows: List[Category] = list(await call_maybe_async(list_categories, session))
            snap = (
                await session.execute(select(PolicySnapshot).where(PolicySnapshot.is_active == True))  # noqa: E712
            ).scalars().first()
            active_ver = snap.version if snap else "V1"
            active_cat_ids: Optional[set[str]] = None
            if snap and snap.snapshot_json:
                try:
                    sp = json.loads(snap.snapshot_json)
                    if isinstance(sp.get("category_ids"), list) and sp["category_ids"]:
                        active_cat_ids = set(sp["category_ids"])
                except Exception:
                    active_cat_ids = None
        if active_cat_ids is not None:
            rows = [c for c in rows if c.category_id in active_cat_ids]
        return [
            {
                "category_id": c.category_id,
                "category": c.category,
                "subcategory": c.subcategory,
                "responsible_department_id": c.responsible_department_id,
                "responsible_department": c.responsible_department,
                "default_assignee": c.default_assignee,
                "sla_days": c.sla_days,
                "sensitive": bool(c.sensitive),
                "identity_hiding": bool(c.identity_hiding),
                "default_priority": c.default_priority,
                "auto_resolution_allowed": bool(c.auto_resolution_allowed),
                "policy_note": c.policy_note,
                "required_fields": getattr(c, "required_fields", "") or "",
                "evidence_mode": getattr(c, "evidence_mode", "standard") or "standard",
                "escalation_hours": getattr(c, "escalation_hours", "24|12") or "24|12",
                "policy_version": active_ver,
            }
            for c in rows
        ]

    items = list(
        await cache.get_or_set(f"pub:categories:{_db_cache_scope()}", _load_all, ttl_seconds=120)
    )
    if sensitive is not None:
        items = [c for c in items if bool(c["sensitive"]) is sensitive]
    if department_id:
        items = [c for c in items if c["responsible_department_id"] == department_id]

    response.headers["Cache-Control"] = "no-cache"
    return {"items": items, "total": len(items)}


@router.get("/api/departments")
async def get_departments(
    response: Response,
) -> Dict[str, Any]:
    """Active department routing directory (V1: 20 depts, V2–V4: 28 depts with specialist cells)."""

    async def _load_depts() -> Dict[str, Any]:
        from app.db.models import PolicySnapshot
        from sqlmodel import select

        async with db_session.async_session_factory() as session:
            rows: List[Department] = list(await call_maybe_async(list_departments, session))
            snap = (
                await session.execute(select(PolicySnapshot).where(PolicySnapshot.is_active == True))  # noqa: E712
            ).scalars().first()
            active_dept_ids: Optional[set[str]] = None
            if snap and snap.snapshot_json:
                try:
                    sp = json.loads(snap.snapshot_json)
                    if isinstance(sp.get("department_ids"), list) and sp["department_ids"]:
                        active_dept_ids = set(sp["department_ids"])
                except Exception:
                    active_dept_ids = None
        if active_dept_ids is not None:
            rows = [d for d in rows if d.department_id in active_dept_ids]
        items = [
            {
                "department_id": d.department_id,
                "department_name": d.department_name,
                "service_scope": d.service_scope,
                "jurisdiction_type": d.jurisdiction_type,
                "jurisdiction_mapping": d.jurisdiction_mapping,
                "contact_email_demo": d.contact_email_demo,
                "contact_channel": d.contact_channel,
                "mock_webhook_id": d.mock_webhook_id,
                "is_real_contact": bool(d.is_real_contact),
                "notes": d.notes,
                "banner_url": f"/static/img/departments/{d.department_id}.webp",
            }
            for d in rows
        ]
        return {"items": items, "total": len(items)}

    response.headers["Cache-Control"] = "no-cache"
    return await cache.get_or_set(f"pub:departments:{_db_cache_scope()}", _load_depts, ttl_seconds=120)


@router.get("/api/grievances/history")
async def get_grievance_history(
    taluka: Optional[str] = Query(default=None),
    category_id: Optional[str] = Query(default=None),
    department_id: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None, description="Keyword search on text, ID, or locality"),
    limit: int = Query(default=50, ge=1, le=800),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Searchable historical & non-PII grievance archive."""
    depts = await call_maybe_async(list_departments, session)
    dept_map = {d.department_id: d.department_name for d in depts}

    sig = inspect.signature(list_grievances)
    repo_params = sig.parameters
    use_repo = (
        offset == 0
        and not department_id
        and all(name in repo_params for name in ("taluka", "category_id", "status", "limit"))
        and ("q" in repo_params or "search" in repo_params or not q)
    )

    if use_repo:
        kwargs: Dict[str, Any] = {
            "taluka": taluka,
            "category_id": category_id,
            "status": status,
            "limit": limit,
        }
        if "q" in repo_params:
            kwargs["q"] = q
        elif "search" in repo_params and q:
            kwargs["search"] = q
        rows = [
            g for g in list(await call_maybe_async(list_grievances, session, **kwargs))
            if not (g.data_origin == "LIVE_SUBMISSION" and (g.sensitive or g.identity_hiding))
        ]
        total = len(rows)
    else:
        stmt = select(Grievance).where(
            or_(
                Grievance.data_origin != "LIVE_SUBMISSION",
                and_(Grievance.sensitive == False, Grievance.identity_hiding == False),  # noqa: E712
            )
        )
        count_stmt = select(func.count()).select_from(Grievance).where(
            or_(
                Grievance.data_origin != "LIVE_SUBMISSION",
                and_(Grievance.sensitive == False, Grievance.identity_hiding == False),  # noqa: E712
            )
        )
        filters = []
        if taluka:
            filters.append(func.lower(Grievance.broad_location_taluka) == taluka.strip().lower())
        if category_id:
            filters.append(Grievance.category_id == category_id.strip())
        if department_id:
            filters.append(Grievance.department_id == department_id.strip())
        if status:
            filters.append(func.lower(Grievance.status) == status.strip().lower())
        if q:
            like = f"%{q.strip()}%"
            filters.append(
                or_(
                    Grievance.grievance_id.ilike(like),
                    Grievance.complaint_text.ilike(like),
                    Grievance.broad_location_locality.ilike(like),
                    Grievance.subcategory.ilike(like),
                )
            )
        for f in filters:
            stmt = stmt.where(f)
            count_stmt = count_stmt.where(f)

        total = int((await session.execute(count_stmt)).scalar() or 0)
        stmt = stmt.order_by(Grievance.submission_date.desc()).offset(offset).limit(limit)
        rows = list((await session.execute(stmt)).scalars().all())

    items = [
        serialize_grievance_public(g, department_name=dept_map.get(g.department_id or ""))
        for g in rows
    ]
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/api/v1/public/stats")
async def get_public_stats(
    response: Response,
) -> Dict[str, Any]:
    """Non-PII civic KPI summary + broad taluka/department aggregates (projection + single-flight cached)."""

    async def _compute_stats() -> Dict[str, Any]:
        async with db_session.async_session_factory() as session:
            total_departments = int(
                (await session.execute(select(func.count()).select_from(Department))).scalar() or 0
            )
            total_categories = int(
                (await session.execute(select(func.count()).select_from(Category))).scalar() or 0
            )
            avg_sla = (await session.execute(select(func.avg(Category.sla_days)))).scalar()
            audit_count = int(
                (await session.execute(select(func.count()).select_from(AuditLog))).scalar() or 0
            )

            # Scalar column projection avoids hydrating large complaint_text / draft JSON blobs
            rows = (
                await session.execute(
                    select(
                        Grievance.data_origin,
                        Grievance.status,
                        Grievance.sensitive,
                        Grievance.identity_hiding,
                        Grievance.ai_auto_closed,
                        Grievance.broad_location_taluka,
                        Grievance.department_id,
                        Grievance.category,
                        Grievance.resolution_actor,
                        Grievance.citizen_feedback,
                        Grievance.priority,
                    )
                )
            ).all()

        total_grievances = len(rows)
        total_history = 0
        history_resolved_count = 0
        resolved_count = 0
        sensitive_protected_count = 0
        auto_resolved_count = 0

        live_total_count = 0
        live_resolved_count = 0
        live_sensitive_protected_count = 0
        live_auto_resolved_count = 0

        taluka_buckets: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
        dept_buckets: Dict[str, List[str]] = defaultdict(list)
        live_taluka_buckets: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
        live_dept_buckets: Dict[str, List[str]] = defaultdict(list)
        actor_counts: Counter[str] = Counter()
        feedback_counts: Counter[str] = Counter()
        priority_counts: Counter[str] = Counter()

        for data_origin, st, sens, id_hide, ai_closed, taluka, dept_id, cat, res_actor, fb, prio in rows:
            is_synth = data_origin == "SYNTHETIC_DEMO"
            is_res = st in {"Resolved", "Closed"}
            is_sens = bool(sens or id_hide)
            t_name = (taluka or "Nanded").strip() or "Nanded"

            if is_synth:
                total_history += 1
                if is_res:
                    history_resolved_count += 1
                actor_counts[res_actor or "NOT_RESOLVED"] += 1
                feedback_counts[fb or "Not yet provided"] += 1
                priority_counts[(prio or "MEDIUM").upper()] += 1
            else:
                live_total_count += 1
                if is_res:
                    live_resolved_count += 1
                if is_sens:
                    live_sensitive_protected_count += 1
                if ai_closed:
                    live_auto_resolved_count += 1
                live_taluka_buckets[t_name].append((st or "", cat or "General"))
                if dept_id:
                    live_dept_buckets[dept_id].append(st or "")

            if is_res:
                resolved_count += 1
            if is_sens:
                sensitive_protected_count += 1
            if ai_closed:
                auto_resolved_count += 1
            taluka_buckets[t_name].append((st or "", cat or "General"))
            if dept_id:
                dept_buckets[dept_id].append(st or "")

        open_count = max(0, total_grievances - resolved_count)
        live_open_count = max(0, live_total_count - live_resolved_count)

        def _build_taluka_map(src: Dict[str, List[Tuple[str, str]]]) -> Dict[str, Dict[str, Any]]:
            out: Dict[str, Dict[str, Any]] = {}
            for t_name in NANDED_TALUKAS:
                items = src.get(t_name, [])
                t_resolved = sum(1 for st, _ in items if st in {"Resolved", "Closed"})
                cat_counts = Counter(cat for _, cat in items)
                out[t_name] = {
                    "total": len(items),
                    "open": len(items) - t_resolved,
                    "resolved": t_resolved,
                    "top_categories": [
                        {"category": cat, "count": cnt}
                        for cat, cnt in cat_counts.most_common(3)
                    ],
                }
            return out

        def _build_dept_map(src: Dict[str, List[str]]) -> Dict[str, Dict[str, Any]]:
            out: Dict[str, Dict[str, Any]] = {}
            for dept_id, statuses in src.items():
                d_resolved = sum(1 for st in statuses if st in {"Resolved", "Closed"})
                out[dept_id] = {
                    "total": len(statuses),
                    "open": len(statuses) - d_resolved,
                    "resolved": d_resolved,
                }
            return out

        taluka_breakdown = _build_taluka_map(taluka_buckets)
        department_breakdown = _build_dept_map(dept_buckets)
        live_taluka_breakdown = _build_taluka_map(live_taluka_buckets)
        live_department_breakdown = _build_dept_map(live_dept_buckets)

        return {
            "total_departments": total_departments,
            "total_categories": total_categories,
            "total_history": total_history or total_grievances,
            "total_grievances": total_grievances,
            "live_submissions_count": live_total_count,
            "live_total_count": live_total_count,
            "live_resolved_count": live_resolved_count,
            "live_open_count": live_open_count,
            "live_sensitive_protected_count": live_sensitive_protected_count,
            "live_auto_resolved_count": live_auto_resolved_count,
            "resolved_count": resolved_count,
            "resolved_grievances": resolved_count,
            "open_count": open_count,
            "active_grievances": open_count,
            "sensitive_protected_count": sensitive_protected_count,
            "sensitive_count": sensitive_protected_count,
            "auto_resolved_count": auto_resolved_count,
            "active_talukas": 16,
            "avg_sla_days": round(float(avg_sla or 4.5), 1),
            "audit_log_entries": audit_count,
            "taluka_breakdown": taluka_breakdown,
            "department_breakdown": department_breakdown,
            "live_taluka_breakdown": live_taluka_breakdown,
            "live_department_breakdown": live_department_breakdown,
            "dataset_summary": {
                "synthetic_history_records": total_history,
                "synthetic_resolved_records": history_resolved_count,
                "synthetic_open_records": max(0, total_history - history_resolved_count),
                "resolution_actors": dict(actor_counts),
                "citizen_feedback": dict(feedback_counts),
                "priorities": dict(priority_counts),
            },
            "dataset_notice": "Nanded District Grievance Dataset Pack: 800 synthetic historical grievances, 30 Category Master rules, 20 mock departments across 16 Nanded talukas.",
        }

    response.headers["Cache-Control"] = "public, max-age=0, s-maxage=3, stale-while-revalidate=5"
    return await cache.get_or_set(f"pub:stats:{_db_cache_scope()}", _compute_stats, ttl_seconds=5)


@router.get("/api/v1/public/architecture")
async def get_public_architecture_telemetry(
    response: Response,
) -> Dict[str, Any]:
    """Return LangGraph StateGraph topology, GPU/XGBoost model registry & civic savings impact."""

    async def _compute_arch() -> Dict[str, Any]:
        reg_path = settings.MODEL_ARTIFACT_DIR / "model_registry.json"
        model_registry: Dict[str, Any] = {}
        if reg_path.exists():
            try:
                model_registry = json.loads(reg_path.read_text(encoding="utf-8"))
            except Exception:
                model_registry = {}

        fd_path = settings.MODEL_ARTIFACT_DIR / "fraud_duplicate_metrics.json"
        fraud_duplicate_models: Dict[str, Any] = {}
        if fd_path.exists():
            try:
                fraud_duplicate_models = json.loads(fd_path.read_text(encoding="utf-8"))
            except Exception:
                fraud_duplicate_models = {}

        async with db_session.async_session_factory() as session:
            ticket_counts = list(
                (await session.execute(select(IncidentGroup.linked_ticket_count))).scalars().all()
            )
        multi_groups = [cnt for cnt in ticket_counts if int(cnt or 1) > 1]
        trips_saved = sum(max(0, int(cnt or 1) - 1) for cnt in multi_groups)
        hours_saved = round(trips_saved * 3.5, 1)
        rupees_saved = int(trips_saved * 1850)

        return {
            "langgraph": get_langgraph_topology(),
            "model_registry": model_registry,
            "fraud_duplicate_models": fraud_duplicate_models,
            "civic_savings": {
                "total_incident_groups": len(ticket_counts),
                "consolidated_clusters": len(multi_groups),
                "crew_trips_saved": trips_saved,
                "estimated_field_hours_saved": hours_saved,
                "estimated_rupees_saved": rupees_saved,
            },
            "security_controls": [
                "AES-256-GCM PII Vault & Citizen Profile Encryption",
                "HMAC-SHA256 Keyed Phone Blind Indexing",
                "Argon2id Passwords + Separate Officer/Citizen JWT Token Types",
                "Deterministic Category Master Policy Gate (sensitive never auto-closes)",
                "Prompt-Injection & XSS Sanitizer + SSRF HMAC-SHA256 Webhooks",
                "SHA-256 Hash-Chained AI_SYSTEM Audit Ledger",
            ],
        }

    response.headers["Cache-Control"] = "public, max-age=15, stale-while-revalidate=30"
    return await cache.get_or_set(f"pub:arch:{_db_cache_scope()}", _compute_arch, ttl_seconds=15)


@router.get("/api/v1/public/traces")
async def get_public_trace_explorer_data(
    gid: Optional[str] = Query(default=None),
    scenario: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    summary_only: bool = Query(default=False),
) -> Dict[str, Any]:
    """Public observability & architecture feed: connections, RAG, Langfuse, DB counts & optional spans.

    When `summary_only=true`, zero grievance records or IDs are included in the response.
    Strictly redacts personal data (PII) and omits any private model chain-of-thought.
    """
    from app.db.repository import verify_audit_chain

    async def _build_traces() -> Dict[str, Any]:
        async with db_session.async_session_factory() as session:
            rows: List[Grievance] = []
            audit_by_gid: Dict[str, List[AuditLog]] = defaultdict(list)
            if not summary_only:
                stmt = (
                    select(Grievance)
                    .where(Grievance.data_origin == "LIVE_SUBMISSION")
                    .order_by(Grievance.submission_date.desc())
                    .limit(limit * 2)
                )
                if gid:
                    stmt = (
                        select(Grievance)
                        .where(Grievance.grievance_id == gid.strip())
                        .limit(1)
                    )
                rows = list((await session.execute(stmt)).scalars().all())
                gids = [g.grievance_id for g in rows]

                if gids:
                    a_rows = list(
                        (
                            await session.execute(
                                select(AuditLog)
                                .where(AuditLog.grievance_id.in_(gids))
                                .order_by(AuditLog.timestamp.asc())
                            )
                        )
                        .scalars()
                        .all()
                    )
                    for a in a_rows:
                        if a.action_type in {"PII_UNMASK", "SEED_CLUSTER_TRIAGE"}:
                            continue
                        audit_by_gid[a.grievance_id].append(a)

            chain_info: Dict[str, Any] = {"valid": True, "checked": 0}
            try:
                ci = await call_maybe_async(verify_audit_chain, session)
                if isinstance(ci, dict):
                    chain_info = ci
            except Exception:
                pass

            from app.db.models import WorkOrder
            from app.db.vector_store import vector_store

            live_total = int(
                (
                    await session.execute(
                        select(func.count()).select_from(Grievance).where(Grievance.data_origin == "LIVE_SUBMISSION")
                    )
                ).scalar()
                or 0
            )
            hist_total = int(
                (
                    await session.execute(
                        select(func.count()).select_from(Grievance).where(Grievance.data_origin != "LIVE_SUBMISSION")
                    )
                ).scalar()
                or 0
            )
            group_total = int(
                (
                    await session.execute(
                        select(func.count()).select_from(IncidentGroup).where(~IncidentGroup.incident_group_id.like("INC-DEMO-%"))
                    )
                ).scalar()
                or 0
            )
            wo_total = int((await session.execute(select(func.count()).select_from(WorkOrder))).scalar() or 0)
            audit_total = int((await session.execute(select(func.count()).select_from(AuditLog))).scalar() or 0)
            cat_total = int((await session.execute(select(func.count()).select_from(Category))).scalar() or 0)
            dept_total = int((await session.execute(select(func.count()).select_from(Department))).scalar() or 0)
            rag_indexed = len(getattr(vector_store, "doc_ids", []) or []) or (hist_total + live_total)

        scenario_counts = {
            "routine_automated": 0,
            "sensitive_human_review": 0,
            "duplicate_or_sla_alert": 0,
        }
        scenario_samples: Dict[str, List[str]] = {
            "routine_automated": [],
            "sensitive_human_review": [],
            "duplicate_or_sla_alert": [],
        }
        traces: List[Dict[str, Any]] = []

        for g in rows:
            is_protected = bool(g.sensitive or g.identity_hiding)
            try:
                draft = json.loads(g.structured_draft_json or "{}")
                if not isinstance(draft, dict):
                    draft = {}
            except Exception:
                draft = {}

            triage_track = str(draft.get("triage_track") or "").strip()
            if not triage_track:
                if is_protected or g.status == "Policy Held":
                    triage_track = "TRACK_2_SENSITIVE_HUMAN_REVIEW"
                elif g.incident_group_id or float(g.sla_breach_risk or 0.0) >= settings.SLA_ALERT_RISK_THRESHOLD:
                    triage_track = "TRACK_3_VERIFY_DUPLICATE_FRAUD_SLA"
                else:
                    triage_track = "TRACK_1_AI_AUTO_DISPATCH"

            if triage_track == "TRACK_1_AI_AUTO_DISPATCH":
                bucket = "routine_automated"
            elif triage_track == "TRACK_2_SENSITIVE_HUMAN_REVIEW":
                bucket = "sensitive_human_review"
            else:
                bucket = "duplicate_or_sla_alert"

            scenario_counts[bucket] += 1
            if len(scenario_samples[bucket]) < 5:
                scenario_samples[bucket].append(g.grievance_id)

            if scenario and scenario.strip() not in ("", "all", bucket):
                continue

            stored_spans = draft.get("trace_spans") if isinstance(draft.get("trace_spans"), list) else []
            a_list = audit_by_gid.get(g.grievance_id, [])

            clean_spans: List[Dict[str, Any]] = []
            if stored_spans:
                for idx, sp in enumerate(stored_spans):
                    if not isinstance(sp, dict):
                        continue
                    linked_audit = a_list[idx] if idx < len(a_list) else None
                    out_obj = dict(sp.get("structured_output") or {})
                    if is_protected:
                        out_obj.pop("complaint_text", None)
                        out_obj.pop("locality", None)
                        out_obj.pop("assigned_worker_name", None)
                    clean_spans.append(
                        {
                            "step_index": int(sp.get("step_index") or (idx + 1)),
                            "agent": str(sp.get("agent") or "Agent"),
                            "handoff": str(sp.get("handoff") or ""),
                            "tool_calls": list(sp.get("tool_calls") or []),
                            "retrieved_case_ids": list(sp.get("retrieved_case_ids") or []),
                            "structured_output": out_obj,
                            "confidence": sp.get("confidence"),
                            "policy_gate_outcome": str(sp.get("policy_gate_outcome") or ""),
                            "policy_rule": str(sp.get("policy_rule") or ""),
                            "explanation": (
                                "Protected record redacted — policy gate retained this case for authorised human review."
                                if is_protected and idx in (0, 1)
                                else str(sp.get("explanation") or "")
                            ),
                            "timestamp": str(sp.get("timestamp") or (linked_audit.timestamp.isoformat() if linked_audit and linked_audit.timestamp else "")),
                            "action_result": str(sp.get("action_result") or ""),
                            "span_id": (linked_audit.langfuse_span_id if linked_audit else None) or f"span-{idx+1}",
                            "record_hash": (linked_audit.record_hash[:16] if linked_audit and linked_audit.record_hash else None),
                        }
                    )
            else:
                for idx, a in enumerate(a_list):
                    clean_spans.append(
                        {
                            "step_index": idx + 1,
                            "agent": str(a.agent_or_officer_name or a.actor),
                            "handoff": str(a.action_type or ""),
                            "tool_calls": [str(a.model or a.action_type)],
                            "retrieved_case_ids": [],
                            "structured_output": {"actor": a.actor, "action_type": a.action_type},
                            "confidence": a.confidence,
                            "policy_gate_outcome": str(a.policy_rule_applied or ""),
                            "policy_rule": str(a.policy_rule_applied or ""),
                            "explanation": (
                                "Redacted sensitive audit entry (human review enforced)."
                                if is_protected
                                else str(a.reasoning or "")
                            ),
                            "timestamp": a.timestamp.isoformat() if a.timestamp else "",
                            "action_result": str(a.action_type or ""),
                            "span_id": a.langfuse_span_id or f"ledger-{idx+1}",
                            "record_hash": a.record_hash[:16] if a.record_hash else None,
                        }
                    )

            traces.append(
                {
                    "grievance_id": g.grievance_id,
                    "triage_track": triage_track,
                    "scenario_bucket": bucket,
                    "scenario_type": str(draft.get("scenario_type") or bucket),
                    "category_id": g.category_id,
                    "department_id": g.department_id,
                    "taluka": g.broad_location_taluka,
                    "status": g.status,
                    "sensitive_redacted": is_protected,
                    "ai_auto_closed": bool(g.ai_auto_closed),
                    "incident_group_id": None if is_protected else g.incident_group_id,
                    "sla_risk_label": g.sla_risk_label,
                    "sla_breach_risk": round(float(g.sla_breach_risk or 0.0), 3),
                    "fraud_risk_score": round(float(draft.get("fraud_risk_score") or 0.0), 3),
                    "verification_flags": list(draft.get("verification_flags") or []),
                    "work_order_id": None if is_protected else draft.get("work_order_id"),
                    "assigned_worker_id": None if is_protected else draft.get("assigned_worker_id"),
                    "submission_date": g.submission_date.isoformat() if g.submission_date else None,
                    "langfuse_trace_url": g.langfuse_trace_url or f"/traces?gid={g.grievance_id}",
                    "external_trace_url": (
                        g.langfuse_trace_url
                        if (
                            g.langfuse_trace_url
                            and ("langfuse.com" in g.langfuse_trace_url or "smith.langchain.com" in g.langfuse_trace_url)
                            and g.langfuse_trace_url.rstrip("/") != "https://cloud.langfuse.com"
                        )
                        else ""
                    ),
                    "spans": clean_spans,
                }
            )
            if len(traces) >= limit:
                break

        import os
        db_url_low = str(settings.DATABASE_URL or "").lower()
        db_engine = "PostgreSQL (Railway Cloud)" if ("postgres" in db_url_low) else "SQLite (Async Local)"
        gemini_ready = bool((getattr(settings, "GEMINI_API_KEY", "") or os.getenv("GEMINI_API_KEY", "")).strip())
        tg_ready = bool((getattr(settings, "TELEGRAM_BOT_TOKEN", "") or os.getenv("TELEGRAM_BOT_TOKEN", "")).strip())
        from app.whatsapp_client import is_whatsapp_configured, whatsapp_mode
        wa_ready = is_whatsapp_configured()
        wa_mode = whatsapp_mode()
        return {
            "observability_platform": {
                "langfuse_configured": bool(settings.LANGFUSE_PUBLIC_KEY.strip() and settings.LANGFUSE_SECRET_KEY.strip()),
                "langsmith_configured": bool(
                    getattr(settings, "LANGSMITH_API_KEY", "").strip()
                    or os.getenv("LANGSMITH_API_KEY", "").strip()
                    or os.getenv("LANGCHAIN_API_KEY", "").strip()
                ),
                "langsmith_project": getattr(settings, "LANGSMITH_PROJECT", "newnivaran-observability"),
                "langfuse_host": settings.LANGFUSE_HOST,
                "langfuse_project_url": settings.LANGFUSE_PUBLIC_PROJECT_URL,
                "langsmith_project_url": getattr(settings, "LANGSMITH_PUBLIC_PROJECT_URL", ""),
                "public_trace_explorer_url": "/traces",
            },
            "system_connections": {
                "rag": {
                    "status": "ACTIVE",
                    "engine": "ChromaDB (384-d Embeddings) + Hybrid TF-IDF Cosine Search",
                    "indexed_documents": rag_indexed,
                    "purpose": "Finds similar past Nanded grievances as evidence (Retrieved Case IDs inside every trace). Evidence-only — never overrides the Policy Gate.",
                    "connected_to": ["LangGraph Agent 3 (Case Memory)", "Officer Case Detail Explainability", "NIVA 5-Language Assistant"],
                },
                "apis": {
                    "status": "ACTIVE",
                    "gateway": "FastAPI REST + Server-Sent Events (SSE) Real-Time Push",
                    "gemini_connected": gemini_ready,
                    "gemini_role": "Gemini 3.5 Flash-Lite: 70% Photo-vs-Complaint Verification + Descending Officer Queue Priority Ranking",
                    "telegram_connected": tg_ready,
                    "telegram_role": "Private Per-Citizen OTP Login + Live Status & Site-Photo Alerts",
                    "whatsapp_connected": wa_ready,
                    "whatsapp_mode": wa_mode,
                    "whatsapp_role": "Twilio WhatsApp 2-Way Intake, OTP & Live Status + Signed Photo Alerts",
                    "key_endpoints": [
                        {"group": "Citizen & Tracking", "routes": ["POST /api/grievances", "GET /api/grievances/{id}", "GET /api/grievances/{id}/stream (SSE)"]},
                        {"group": "Officer & Live SLA", "routes": ["GET /api/v1/officer/queue", "POST /api/v1/officer/queue/ai-reprioritize", "PATCH /api/v1/officer/cases/{id}/sla"]},
                        {"group": "Groups & Field Crew", "routes": ["POST /api/v1/clusters/reconcile", "GET /api/v1/field/work-orders", "POST /api/v1/field/work-orders/{id}/evidence"]},
                        {"group": "Observability", "routes": ["GET /traces", "GET /api/v1/public/traces", "POST /api/v1/policy/live/update"]},
                    ],
                },
                "database": {
                    "status": "ACTIVE",
                    "engine": db_engine,
                    "orm": "SQLModel + SQLAlchemy Async",
                    "counts": {
                        "live_grievances": live_total,
                        "historical_corpus": hist_total,
                        "incident_groups": group_total,
                        "work_orders": wo_total,
                        "audit_entries": audit_total,
                        "categories": cat_total,
                        "departments": dept_total,
                    },
                    "tables": [
                        {"name": "grievances", "role": "Every ticket, SLA, priority, cluster link & live status"},
                        {"name": "incident_groups", "role": "Same-area & same-department duplicate groups"},
                        {"name": "work_orders", "role": "Shared Field Worker jobs synced to all linked citizens"},
                        {"name": "audit_logs", "role": "Tamper-evident SHA-256 hash-chained AI & officer ledger"},
                        {"name": "pii_vault", "role": "AES-256-GCM encrypted citizen identity (never in public traces)"},
                        {"name": "media_assets", "role": "Persistent Citizen & Field Worker geo-tagged photos/videos"},
                    ],
                },
                "pipeline_steps": [
                    {"step": 1, "name": "Intake & PII Guard", "detail": "Sanitizes prompt injection, masks phone/Aadhaar into AES-256 Vault, checks Gemini Vision photo match."},
                    {"step": 2, "name": "Category Router (ML)", "detail": "CUDA XGBoost + Calibrated LinearSVC maps 5 languages to Nanded Category Master & Department."},
                    {"step": 3, "name": "Case Memory (RAG)", "detail": "ChromaDB + TF-IDF retrieves similar solved Nanded cases to guide routing & SLA."},
                    {"step": 4, "name": "Area Duplicate Grouping", "detail": "H3 Res-7 + Ward/Area matcher groups same-area duplicates into 1 Main Officer Problem & 1 Field Work Order."},
                    {"step": 5, "name": "SLA Risk & Gemini Priority", "detail": "ML SLA Predictor + Gemini 3.5 Flash-Lite ranks cases High -> Low & flags scam/urgent risks."},
                    {"step": 6, "name": "Policy Gate & Live Sync", "detail": "Enforces zero auto-close on sensitive cases, dispatches Field Crew, logs SHA-256 + Langfuse & pushes SSE + Telegram."},
                ],
            },
            "chain_integrity": chain_info,
            "scenario_coverage": scenario_counts,
            "scenario_samples": scenario_samples,
            "traces": traces,
            "total_traces": len(traces),
            "privacy_notice": "Personal data (PII) and private model reasoning are never exposed in public traces.",
        }

    if gid is None and (not scenario or scenario.strip() in ("", "all")):
        return await cache.get_or_set(
            f"pub:traces:{limit}:{int(summary_only)}:{_db_cache_scope()}",
            _build_traces,
            ttl_seconds=5,
        )
    return await _build_traces()


@router.get("/traces", response_class=HTMLResponse, include_in_schema=False)
async def public_agentic_traces_dashboard() -> HTMLResponse:
    """Minimalistic diagrammatic architecture view: connections, RAG, Langfuse & tracking flow (no grievances shown)."""
    html = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NewNivaran — System Connections &amp; Tracking Architecture</title>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600&family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=swap" rel="stylesheet"/>
  <link rel="icon" type="image/svg+xml" href="/static/icons/magnifier_case_hand.svg?v=20261227n">
  <link rel="stylesheet" href="/static/css/modern_themes.css?v=20261230c">
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    body { font-family: 'Inter', system-ui, -apple-system, sans-serif; }
    code, .font-mono { font-family: 'JetBrains Mono', ui-monospace, monospace; }
    .arch-card {
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 16px;
      box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    .diag-wrap svg text { font-family: 'Inter', system-ui, sans-serif; }
    .diag-wrap svg text.mono { font-family: 'JetBrains Mono', ui-monospace, monospace; }
  </style>
</head>
<body class="bg-slate-50 text-slate-900 min-h-screen antialiased">
  <div class="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8 space-y-6">

    <!-- Minimal Header -->
    <header class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-5 border-b border-slate-200">
      <div class="flex items-center gap-3.5">
        <img src="/static/icons/magnifier_case_hand.svg?v=20261227n" alt="NewNivaran" class="w-12 h-12 rounded-xl bg-white p-1.5 border border-slate-200 shadow-sm shrink-0"/>
        <div>
          <p class="text-[11px] font-semibold uppercase tracking-[0.14em] text-teal-700">NewNivaran • Architecture &amp; Observability</p>
          <h1 class="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 mt-0.5">System Connections, RAG &amp; Langfuse Tracking</h1>
        </div>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <button type="button" onclick="window.history.back()" class="px-3 py-1.5 rounded-lg bg-white hover:bg-slate-100 border border-slate-200 text-xs font-medium text-slate-700 inline-flex items-center gap-1 transition">
          <span class="material-symbols-outlined text-[15px]">arrow_back</span><span>Back</span>
        </button>
        <button id="refresh-btn" type="button" class="px-3 py-1.5 rounded-lg bg-white hover:bg-slate-100 border border-slate-200 text-xs font-medium text-slate-700 inline-flex items-center gap-1 transition">
          <span class="material-symbols-outlined text-[15px]">refresh</span><span>Refresh</span>
        </button>
        <a id="langfuse-cloud-link" href="#" target="_blank" rel="noopener noreferrer" class="hidden px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-xs font-medium text-white inline-flex items-center gap-1 transition">
          <span>Open Langfuse ↗</span>
        </a>
        <button id="copy-judge-link-btn" type="button" class="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-xs font-medium text-white transition">Copy Link</button>
        <a href="/home" class="px-3 py-1.5 rounded-lg bg-white hover:bg-slate-100 border border-slate-200 text-xs font-medium text-slate-700 inline-flex items-center gap-1 transition">
          <span class="material-symbols-outlined text-[15px]">home</span><span>Home</span>
        </a>
      </div>
    </header>

    <!-- Live Status Pills (Zero Grievances) -->
    <section class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
      <div class="arch-card p-3">
        <div class="text-[10px] font-semibold uppercase tracking-wider text-slate-500">SHA-256 Chain</div>
        <div id="chain-badge" class="text-sm font-bold text-slate-700 mt-1">Checking...</div>
      </div>
      <div class="arch-card p-3">
        <div class="text-[10px] font-semibold uppercase tracking-wider text-slate-500">RAG Memory</div>
        <div id="rag-status-pill" class="text-sm font-bold text-sky-700 mt-1">Loading...</div>
      </div>
      <div class="arch-card p-3">
        <div class="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Langfuse Trace</div>
        <div id="obs-badge" class="text-sm font-bold text-indigo-700 mt-1">Loading...</div>
      </div>
      <div class="arch-card p-3">
        <div class="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Database</div>
        <div id="db-status-pill" class="text-sm font-bold text-emerald-700 mt-1">Loading...</div>
      </div>
      <div class="arch-card p-3">
        <div class="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Gemini API</div>
        <div id="gemini-status-pill" class="text-sm font-bold text-amber-700 mt-1">Checking...</div>
      </div>
      <div class="arch-card p-3">
        <div class="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Telegram Bot</div>
        <div id="tg-status-pill" class="text-sm font-bold text-teal-700 mt-1">Checking...</div>
      </div>
      <div class="arch-card p-3">
        <div class="text-[10px] font-semibold uppercase tracking-wider text-slate-500">WhatsApp (Twilio)</div>
        <div id="wa-status-pill" class="text-sm font-bold text-emerald-700 mt-1">Checking...</div>
      </div>
    </section>

    <!-- Diagram 1: All System Connections (Minimalistic) -->
    <section class="arch-card p-5 sm:p-6 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div>
          <span class="text-[11px] font-semibold uppercase tracking-[0.12em] text-teal-700">Diagram 01</span>
          <h2 class="text-base sm:text-lg font-bold text-slate-900">Full System Connections</h2>
        </div>
        <span class="text-[11px] text-slate-500">Live runtime topology • Zero grievances shown</span>
      </div>
      <div class="diag-wrap bg-slate-50/70 border border-slate-200/80 rounded-xl p-3 sm:p-4 overflow-x-auto">
        <svg viewBox="0 0 1000 300" class="w-full min-w-[740px] h-auto" role="img" aria-label="Full System Connections Diagram">
          <defs>
            <marker id="ar-slate" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#64748b"/></marker>
            <marker id="ar-teal" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#0d9488"/></marker>
            <marker id="ar-sky" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#0284c7"/></marker>
            <marker id="ar-indigo" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#4f46e5"/></marker>
            <marker id="ar-amber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#d97706"/></marker>
            <marker id="ar-emerald" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#059669"/></marker>
          </defs>

          <!-- Top Row: Core Request Path -->
          <rect x="20" y="34" width="180" height="82" rx="14" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.5"/>
          <rect x="20" y="34" width="180" height="6" rx="3" fill="#0ea5e9"/>
          <text x="110" y="64" text-anchor="middle" fill="#0f172a" font-size="12.5" font-weight="700">User Portals</text>
          <text x="110" y="83" text-anchor="middle" fill="#475569" font-size="10.5">Citizen • Officer • Field</text>
          <text x="110" y="100" text-anchor="middle" fill="#94a3b8" font-size="9.5">5 Languages • Geo-Camera</text>

          <line x1="200" y1="75" x2="255" y2="75" stroke="#0d9488" stroke-width="1.8" marker-end="url(#ar-teal)"/>
          <text x="228" y="66" text-anchor="middle" fill="#0f766e" font-size="9" font-weight="600">HTTPS</text>

          <rect x="258" y="34" width="196" height="82" rx="14" fill="#ffffff" stroke="#99f6e4" stroke-width="1.6"/>
          <rect x="258" y="34" width="196" height="6" rx="3" fill="#0d9488"/>
          <text x="356" y="64" text-anchor="middle" fill="#0f172a" font-size="12.5" font-weight="700">FastAPI Gateway</text>
          <text x="356" y="83" text-anchor="middle" fill="#475569" font-size="10.5">REST API + Live SSE</text>
          <text x="356" y="100" text-anchor="middle" fill="#94a3b8" font-size="9.5">JWT • ABAC • Rate Guard</text>

          <line x1="454" y1="75" x2="509" y2="75" stroke="#4f46e5" stroke-width="1.8" marker-end="url(#ar-indigo)"/>
          <text x="482" y="66" text-anchor="middle" fill="#4338ca" font-size="9" font-weight="600">async</text>

          <rect x="512" y="28" width="218" height="94" rx="14" fill="#ffffff" stroke="#c7d2fe" stroke-width="1.8"/>
          <rect x="512" y="28" width="218" height="6" rx="3" fill="#4f46e5"/>
          <text x="621" y="59" text-anchor="middle" fill="#0f172a" font-size="12.5" font-weight="700">LangGraph Orchestrator</text>
          <text x="621" y="78" text-anchor="middle" fill="#475569" font-size="10.5">6 Agents + Policy Gate</text>
          <text x="621" y="96" text-anchor="middle" fill="#64748b" font-size="9.5" class="mono">app/agents/orchestrator.py</text>
          <text x="621" y="111" text-anchor="middle" fill="#4f46e5" font-size="9" font-weight="600">No Auto-Close on Sensitive</text>

          <line x1="730" y1="75" x2="785" y2="75" stroke="#059669" stroke-width="1.8" marker-end="url(#ar-emerald)"/>
          <text x="758" y="66" text-anchor="middle" fill="#047857" font-size="9" font-weight="600">ORM</text>

          <rect x="788" y="28" width="192" height="94" rx="14" fill="#ffffff" stroke="#a7f3d0" stroke-width="1.8"/>
          <rect x="788" y="28" width="192" height="6" rx="3" fill="#059669"/>
          <text x="884" y="59" text-anchor="middle" fill="#0f172a" font-size="12.5" font-weight="700">PostgreSQL DB</text>
          <text x="884" y="78" text-anchor="middle" fill="#475569" font-size="10.5">SQLModel Async + Media</text>
          <text x="884" y="96" text-anchor="middle" fill="#047857" font-size="9.5" font-weight="600">AES-256-GCM PII Vault</text>
          <text x="884" y="111" text-anchor="middle" fill="#94a3b8" font-size="9" class="mono">SHA-256 Audit Ledger</text>

          <!-- Vertical Connectors (Clean Orthogonal) -->
          <path d="M 356 116 L 356 154 L 122 154 L 122 184" fill="none" stroke="#0d9488" stroke-width="1.5" stroke-dasharray="4 3" marker-end="url(#ar-teal)"/>
          <text x="200" y="148" text-anchor="middle" fill="#0f766e" font-size="9" font-weight="600">OTP &amp; alerts</text>

          <path d="M 560 122 L 560 154 L 368 154 L 368 184" fill="none" stroke="#0284c7" stroke-width="1.6" marker-start="url(#ar-sky)" marker-end="url(#ar-sky)"/>
          <text x="462" y="148" text-anchor="middle" fill="#0369a1" font-size="9" font-weight="600">Top-K evidence</text>

          <path d="M 621 122 L 621 184" fill="none" stroke="#d97706" stroke-width="1.6" marker-start="url(#ar-amber)" marker-end="url(#ar-amber)"/>
          <text x="646" y="160" text-anchor="start" fill="#b45309" font-size="9" font-weight="600">score &amp; scan</text>

          <path d="M 686 122 L 686 154 L 870 154 L 870 184" fill="none" stroke="#4f46e5" stroke-width="1.6" marker-end="url(#ar-indigo)"/>
          <text x="790" y="148" text-anchor="middle" fill="#4338ca" font-size="9" font-weight="600">OTel spans</text>

          <!-- Dashed Return: Langfuse / Audit Ledger -> Portals -->
          <path d="M 884 122 L 884 140 L 968 140 L 968 12 L 110 12 L 110 31" fill="none" stroke="#94a3b8" stroke-width="1.2" stroke-dasharray="4 4" marker-end="url(#ar-slate)"/>
          <text x="540" y="9" text-anchor="middle" fill="#64748b" font-size="9" font-weight="500">Live status via SSE (no page reload needed)</text>

          <!-- Bottom Row: Connected Subsystems -->
          <rect x="20" y="188" width="204" height="86" rx="14" fill="#ffffff" stroke="#99f6e4" stroke-width="1.5"/>
          <text x="122" y="216" text-anchor="middle" fill="#0f766e" font-size="11.5" font-weight="700">Telegram Bot API</text>
          <text x="122" y="235" text-anchor="middle" fill="#475569" font-size="10">@Newnivaran_bot</text>
          <text x="122" y="253" text-anchor="middle" fill="#94a3b8" font-size="9.5">Private OTP • Status • Photos</text>

          <rect x="256" y="188" width="224" height="86" rx="14" fill="#ffffff" stroke="#bae6fd" stroke-width="1.6"/>
          <text x="368" y="216" text-anchor="middle" fill="#0369a1" font-size="11.5" font-weight="700">RAG Case Memory</text>
          <text x="368" y="235" text-anchor="middle" fill="#475569" font-size="10">ChromaDB 384-d + TF-IDF</text>
          <text id="svg-rag-count" x="368" y="253" text-anchor="middle" fill="#0284c7" font-size="9.5" font-weight="600">800+ Nanded Cases Indexed</text>

          <rect x="512" y="188" width="218" height="86" rx="14" fill="#ffffff" stroke="#fde68a" stroke-width="1.6"/>
          <text x="621" y="216" text-anchor="middle" fill="#b45309" font-size="11.5" font-weight="700">AI API + Local ML</text>
          <text x="621" y="235" text-anchor="middle" fill="#475569" font-size="10">Gemini 3.5 Flash-Lite</text>
          <text x="621" y="253" text-anchor="middle" fill="#94a3b8" font-size="9.5">XGBoost • LinearSVC • H3 Res-7</text>

          <rect x="762" y="188" width="218" height="86" rx="14" fill="#ffffff" stroke="#c7d2fe" stroke-width="1.6"/>
          <text x="871" y="216" text-anchor="middle" fill="#4338ca" font-size="11.5" font-weight="700">Langfuse + Tracking</text>
          <text x="871" y="235" text-anchor="middle" fill="#475569" font-size="10">Langfuse v5 OTel Spans</text>
          <text x="871" y="253" text-anchor="middle" fill="#94a3b8" font-size="9.5">_SafeLangfuseSession + SHA-256</text>
        </svg>
      </div>
    </section>

    <!-- Diagram 2: How Langfuse & SHA-256 Tracking Works -->
    <section class="arch-card p-5 sm:p-6 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div>
          <span class="text-[11px] font-semibold uppercase tracking-[0.12em] text-indigo-700">Diagram 02</span>
          <h2 class="text-base sm:text-lg font-bold text-slate-900">How Tracking Works (Langfuse + SHA-256 Ledger)</h2>
        </div>
        <span id="track-mode-pill" class="px-2.5 py-0.5 rounded-full bg-indigo-50 border border-indigo-200 text-indigo-700 text-[11px] font-semibold">Dual Observability Active</span>
      </div>
      <div class="diag-wrap bg-slate-50/70 border border-slate-200/80 rounded-xl p-3 sm:p-4 overflow-x-auto">
        <svg viewBox="0 0 1000 132" class="w-full min-w-[740px] h-auto" role="img" aria-label="How Langfuse and SHA-256 Tracking Works">
          <defs>
            <marker id="tr-ar" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#4f46e5"/></marker>
          </defs>
          <!-- 6 clean steps -->
          <rect x="12" y="22" width="144" height="72" rx="12" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.4"/>
          <circle cx="32" cy="40" r="10" fill="#eef2ff"/><text x="32" y="44" text-anchor="middle" fill="#4338ca" font-size="10" font-weight="700">1</text>
          <text x="48" y="44" fill="#0f172a" font-size="11" font-weight="700">Trace ID</text>
          <text x="84" y="64" text-anchor="middle" fill="#475569" font-size="9.5">Deterministic seed</text>
          <text x="84" y="79" text-anchor="middle" fill="#94a3b8" font-size="9" class="mono">trace_id created</text>

          <line x1="156" y1="58" x2="177" y2="58" stroke="#4f46e5" stroke-width="1.6" marker-end="url(#tr-ar)"/>

          <rect x="180" y="22" width="144" height="72" rx="12" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.4"/>
          <circle cx="200" cy="40" r="10" fill="#eef2ff"/><text x="200" y="44" text-anchor="middle" fill="#4338ca" font-size="10" font-weight="700">2</text>
          <text x="216" y="44" fill="#0f172a" font-size="11" font-weight="700">Agent Spans</text>
          <text x="252" y="64" text-anchor="middle" fill="#475569" font-size="9.5">Tool, rule, confidence</text>
          <text x="252" y="79" text-anchor="middle" fill="#94a3b8" font-size="9" class="mono">start_observation()</text>

          <line x1="324" y1="58" x2="345" y2="58" stroke="#4f46e5" stroke-width="1.6" marker-end="url(#tr-ar)"/>

          <rect x="348" y="22" width="144" height="72" rx="12" fill="#ffffff" stroke="#fecdd3" stroke-width="1.5"/>
          <circle cx="368" cy="40" r="10" fill="#fff1f2"/><text x="368" y="44" text-anchor="middle" fill="#be123c" font-size="10" font-weight="700">3</text>
          <text x="384" y="44" fill="#0f172a" font-size="11" font-weight="700">PII Scrub</text>
          <text x="420" y="64" text-anchor="middle" fill="#475569" font-size="9.5">Phone/name stripped</text>
          <text x="420" y="79" text-anchor="middle" fill="#be123c" font-size="9" font-weight="600">Zero private CoT</text>

          <line x1="492" y1="58" x2="513" y2="58" stroke="#4f46e5" stroke-width="1.6" marker-end="url(#tr-ar)"/>

          <rect x="516" y="22" width="144" height="72" rx="12" fill="#ffffff" stroke="#c7d2fe" stroke-width="1.5"/>
          <circle cx="536" cy="40" r="10" fill="#eef2ff"/><text x="536" y="44" text-anchor="middle" fill="#4338ca" font-size="10" font-weight="700">4</text>
          <text x="552" y="44" fill="#0f172a" font-size="11" font-weight="700">Langfuse v5</text>
          <text x="588" y="64" text-anchor="middle" fill="#475569" font-size="9.5">OTel spans exported</text>
          <text x="588" y="79" text-anchor="middle" fill="#94a3b8" font-size="9">cloud + safe fallback</text>

          <line x1="660" y1="58" x2="681" y2="58" stroke="#4f46e5" stroke-width="1.6" marker-end="url(#tr-ar)"/>

          <rect x="684" y="22" width="144" height="72" rx="12" fill="#ffffff" stroke="#a7f3d0" stroke-width="1.5"/>
          <circle cx="704" cy="40" r="10" fill="#ecfdf5"/><text x="704" y="44" text-anchor="middle" fill="#047857" font-size="10" font-weight="700">5</text>
          <text x="720" y="44" fill="#0f172a" font-size="11" font-weight="700">SHA-256</text>
          <text x="756" y="64" text-anchor="middle" fill="#475569" font-size="9.5">Tamper-proof chain</text>
          <text x="756" y="79" text-anchor="middle" fill="#047857" font-size="9" class="mono">prev → record_hash</text>

          <line x1="828" y1="58" x2="849" y2="58" stroke="#4f46e5" stroke-width="1.6" marker-end="url(#tr-ar)"/>

          <rect x="852" y="22" width="136" height="72" rx="12" fill="#ffffff" stroke="#99f6e4" stroke-width="1.5"/>
          <circle cx="872" cy="40" r="10" fill="#f0fdfa"/><text x="872" y="44" text-anchor="middle" fill="#0f766e" font-size="10" font-weight="700">6</text>
          <text x="888" y="44" fill="#0f172a" font-size="11" font-weight="700">Live Sync</text>
          <text x="920" y="64" text-anchor="middle" fill="#475569" font-size="9.5">Real-time updates</text>
          <text x="920" y="79" text-anchor="middle" fill="#0f766e" font-size="9" class="mono">SSE + Telegram</text>

          <text x="500" y="118" text-anchor="middle" fill="#64748b" font-size="10">Logged per step: agent name • tool called • retrieved case IDs • confidence • policy outcome • timestamp • SHA-256 hash</text>
        </svg>
      </div>
    </section>

    <!-- Diagram 3: How RAG Connects (Evidence-Only) -->
    <section class="arch-card p-5 sm:p-6 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div>
          <span class="text-[11px] font-semibold uppercase tracking-[0.12em] text-sky-700">Diagram 03</span>
          <h2 class="text-base sm:text-lg font-bold text-slate-900">How RAG Case Memory Connects (Evidence-Only)</h2>
        </div>
        <span id="rag-indexed-badge" class="px-2.5 py-0.5 rounded-full bg-sky-50 border border-sky-200 text-sky-700 text-[11px] font-mono font-semibold">Loading...</span>
      </div>
      <div class="diag-wrap bg-slate-50/70 border border-slate-200/80 rounded-xl p-3 sm:p-4 overflow-x-auto">
        <svg viewBox="0 0 1000 128" class="w-full min-w-[740px] h-auto" role="img" aria-label="RAG Vector Memory Flow Diagram">
          <defs>
            <marker id="rg-ar" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#0284c7"/></marker>
          </defs>
          <rect x="18" y="20" width="172" height="68" rx="12" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.4"/>
          <text x="104" y="47" text-anchor="middle" fill="#0f172a" font-size="11.5" font-weight="700">Normalized Query</text>
          <text x="104" y="66" text-anchor="middle" fill="#64748b" font-size="9.5">5 Languages → English</text>

          <line x1="190" y1="54" x2="215" y2="54" stroke="#0284c7" stroke-width="1.6" marker-end="url(#rg-ar)"/>

          <rect x="218" y="20" width="172" height="68" rx="12" fill="#ffffff" stroke="#bae6fd" stroke-width="1.5"/>
          <text x="304" y="47" text-anchor="middle" fill="#0369a1" font-size="11.5" font-weight="700">Hybrid Vectors</text>
          <text x="304" y="66" text-anchor="middle" fill="#64748b" font-size="9.5">384-d Embed + TF-IDF</text>

          <line x1="390" y1="54" x2="415" y2="54" stroke="#0284c7" stroke-width="1.6" marker-end="url(#rg-ar)"/>

          <rect x="418" y="20" width="172" height="68" rx="12" fill="#ffffff" stroke="#7dd3fc" stroke-width="1.6"/>
          <text x="504" y="47" text-anchor="middle" fill="#0369a1" font-size="11.5" font-weight="700">ChromaDB Store</text>
          <text x="504" y="66" text-anchor="middle" fill="#64748b" font-size="9.5">800+ Historical Cases</text>

          <line x1="590" y1="54" x2="615" y2="54" stroke="#0284c7" stroke-width="1.6" marker-end="url(#rg-ar)"/>

          <rect x="618" y="20" width="172" height="68" rx="12" fill="#ffffff" stroke="#bae6fd" stroke-width="1.5"/>
          <text x="704" y="47" text-anchor="middle" fill="#0369a1" font-size="11.5" font-weight="700">Top-K Precedents</text>
          <text x="704" y="66" text-anchor="middle" fill="#64748b" font-size="9.5">Similarity + Resolution</text>

          <line x1="790" y1="54" x2="815" y2="54" stroke="#0284c7" stroke-width="1.6" marker-end="url(#rg-ar)"/>

          <rect x="818" y="20" width="164" height="68" rx="12" fill="#f0fdfa" stroke="#5eead4" stroke-width="1.6"/>
          <text x="900" y="47" text-anchor="middle" fill="#0f766e" font-size="11.5" font-weight="700">Policy Gate</text>
          <text x="900" y="66" text-anchor="middle" fill="#0d9488" font-size="9.5" font-weight="600">Evidence-Only Input</text>

          <text x="500" y="114" text-anchor="middle" fill="#0369a1" font-size="10" font-weight="500">RAG informs routing &amp; officer explanations — it can NEVER override deterministic Category Master policy rules.</text>
        </svg>
      </div>
    </section>

    <!-- Diagram 04: Langfuse 6-Agent Span Tree & Connections (Exact Runtime Spans) -->
    <section class="arch-card p-5 sm:p-6 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div>
          <span class="text-[11px] font-semibold uppercase tracking-[0.12em] text-violet-700">Diagram 04</span>
          <h2 class="text-base sm:text-lg font-bold text-slate-900">Langfuse Trace Tree — All 6 AI Agents, RAG &amp; Sub-Guards</h2>
        </div>
        <span id="lf-span-mode-badge" class="px-2.5 py-0.5 rounded-full bg-violet-50 border border-violet-200 text-violet-700 text-[11px] font-mono font-semibold">Root: newnivaran_langgraph_pipeline</span>
      </div>
      <div class="diag-wrap bg-slate-50/70 border border-slate-200/80 rounded-xl p-3 sm:p-4 overflow-x-auto">
        <svg viewBox="0 0 1000 356" class="w-full min-w-[760px] h-auto" role="img" aria-label="Langfuse 6-Agent Span Tree and Connections">
          <defs>
            <marker id="lf-ar" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#6366f1"/></marker>
            <marker id="lf-ar-sky" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#0284c7"/></marker>
            <marker id="lf-ar-amb" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#d97706"/></marker>
            <marker id="lf-ar-em" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#059669"/></marker>
          </defs>

          <!-- Root Langfuse Agent Node -->
          <rect x="20" y="14" width="380" height="44" rx="12" fill="#eef2ff" stroke="#818cf8" stroke-width="1.6"/>
          <text x="36" y="34" fill="#312e81" font-size="11.5" font-weight="700" class="mono">newnivaran_langgraph_pipeline</text>
          <text x="36" y="49" fill="#4f46e5" font-size="9.5">as_type=&quot;agent&quot;  •  _SafeLangfuseSession (Langfuse v5 + SHA-256)</text>

          <!-- Right Legend Target Column Header -->
          <rect x="440" y="14" width="250" height="44" rx="12" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.2"/>
          <text x="565" y="34" text-anchor="middle" fill="#0f172a" font-size="10.5" font-weight="700">Connected AI / RAG / Tool</text>
          <text x="565" y="49" text-anchor="middle" fill="#64748b" font-size="9">Exact model or subsystem called</text>

          <rect x="716" y="14" width="264" height="44" rx="12" fill="#ffffff" stroke="#e2e8f0" stroke-width="1.2"/>
          <text x="848" y="34" text-anchor="middle" fill="#0f172a" font-size="10.5" font-weight="700">Database / External Sink</text>
          <text x="848" y="49" text-anchor="middle" fill="#64748b" font-size="9">Persisted state &amp; live alert output</text>

          <!-- Main Vertical Trunk Line -->
          <line x1="42" y1="58" x2="42" y2="334" stroke="#818cf8" stroke-width="1.8"/>

          <!-- Row 1: Agent 1 -->
          <line x1="42" y1="84" x2="70" y2="84" stroke="#818cf8" stroke-width="1.6" marker-end="url(#lf-ar)"/>
          <rect x="74" y="66" width="326" height="36" rx="9" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.3"/>
          <text x="86" y="81" fill="#0f172a" font-size="10.5" font-weight="700">Agent 1 • Intake &amp; PII Guard</text>
          <text x="86" y="95" fill="#6366f1" font-size="8.8" class="mono">agent_1_intake_verification  [span]</text>
          <line x1="400" y1="84" x2="436" y2="84" stroke="#6366f1" stroke-width="1.3" marker-end="url(#lf-ar)"/>
          <rect x="440" y="66" width="250" height="36" rx="9" fill="#ffffff" stroke="#e2e8f0"/>
          <text x="565" y="82" text-anchor="middle" fill="#334155" font-size="9.5" font-weight="600">Prompt Guard + Category Router ML</text>
          <text x="565" y="95" text-anchor="middle" fill="#64748b" font-size="8.5">XGBoost + LinearSVC (5 langs)</text>
          <line x1="690" y1="84" x2="712" y2="84" stroke="#059669" stroke-width="1.3" marker-end="url(#lf-ar-em)"/>
          <rect x="716" y="66" width="264" height="36" rx="9" fill="#ecfdf5" stroke="#a7f3d0"/>
          <text x="848" y="82" text-anchor="middle" fill="#065f46" font-size="9.5" font-weight="600">pii_vault (AES-256-GCM) + audit_logs</text>
          <text x="848" y="95" text-anchor="middle" fill="#047857" font-size="8.5">+ Agent 1B: Gemini Vision 70% Check [guardrail]</text>

          <!-- Row 2: Agent 2 (RAG) -->
          <line x1="42" y1="132" x2="70" y2="132" stroke="#0284c7" stroke-width="1.6" marker-end="url(#lf-ar-sky)"/>
          <rect x="74" y="114" width="326" height="36" rx="9" fill="#f0f9ff" stroke="#7dd3fc" stroke-width="1.4"/>
          <text x="86" y="129" fill="#0c4a6e" font-size="10.5" font-weight="700">Agent 2 • Case Memory RAG</text>
          <text x="86" y="143" fill="#0284c7" font-size="8.8" class="mono">agent_2_case_memory_rag  [retriever]</text>
          <line x1="400" y1="132" x2="436" y2="132" stroke="#0284c7" stroke-width="1.3" marker-end="url(#lf-ar-sky)"/>
          <rect x="440" y="114" width="250" height="36" rx="9" fill="#f0f9ff" stroke="#bae6fd"/>
          <text x="565" y="130" text-anchor="middle" fill="#0369a1" font-size="9.5" font-weight="600">ChromaDB 384-d + TF-IDF Cosine</text>
          <text x="565" y="143" text-anchor="middle" fill="#0284c7" font-size="8.5">Top-4 historical precedents (evidence-only)</text>
          <line x1="690" y1="132" x2="712" y2="132" stroke="#0284c7" stroke-width="1.3" marker-end="url(#lf-ar-sky)"/>
          <rect x="716" y="114" width="264" height="36" rx="9" fill="#ffffff" stroke="#bae6fd"/>
          <text x="848" y="130" text-anchor="middle" fill="#0c4a6e" font-size="9.5" font-weight="600">RAG Vector Store (800+ Nanded Cases)</text>
          <text x="848" y="143" text-anchor="middle" fill="#64748b" font-size="8.5">Retrieved IDs logged into Langfuse span</text>

          <!-- Row 3: Agent 3 (Policy Gate) -->
          <line x1="42" y1="180" x2="70" y2="180" stroke="#818cf8" stroke-width="1.6" marker-end="url(#lf-ar)"/>
          <rect x="74" y="162" width="326" height="36" rx="9" fill="#ffffff" stroke="#fda4af" stroke-width="1.4"/>
          <text x="86" y="177" fill="#881337" font-size="10.5" font-weight="700">Agent 3 • Deterministic Policy Gate</text>
          <text x="86" y="191" fill="#be123c" font-size="8.8" class="mono">agent_3_policy_master_gate  [guardrail]</text>
          <line x1="400" y1="180" x2="436" y2="180" stroke="#6366f1" stroke-width="1.3" marker-end="url(#lf-ar)"/>
          <rect x="440" y="162" width="250" height="36" rx="9" fill="#fff1f2" stroke="#fecdd3"/>
          <text x="565" y="178" text-anchor="middle" fill="#9f1239" font-size="9.5" font-weight="600">Live Category Master (V1–V4 Rules)</text>
          <text x="565" y="191" text-anchor="middle" fill="#be123c" font-size="8.5">Sensitive cases NEVER auto-close</text>
          <line x1="690" y1="180" x2="712" y2="180" stroke="#059669" stroke-width="1.3" marker-end="url(#lf-ar-em)"/>
          <rect x="716" y="162" width="264" height="36" rx="9" fill="#ecfdf5" stroke="#a7f3d0"/>
          <text x="848" y="178" text-anchor="middle" fill="#065f46" font-size="9.5" font-weight="600">categories + policy_snapshots + audit_logs</text>
          <text x="848" y="191" text-anchor="middle" fill="#047857" font-size="8.5">Hot-reloaded live rules (no restart)</text>

          <!-- Row 4: Agent 4 (Duplicate + Geo + 4B Fraud) -->
          <line x1="42" y1="228" x2="70" y2="228" stroke="#818cf8" stroke-width="1.6" marker-end="url(#lf-ar)"/>
          <rect x="74" y="210" width="326" height="36" rx="9" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.3"/>
          <text x="86" y="225" fill="#0f172a" font-size="10.5" font-weight="700">Agent 4 • Duplicate &amp; Ward Geo</text>
          <text x="86" y="239" fill="#6366f1" font-size="8.8" class="mono">agent_4_duplicate_geo_clustering  [tool]</text>
          <line x1="400" y1="228" x2="436" y2="228" stroke="#6366f1" stroke-width="1.3" marker-end="url(#lf-ar)"/>
          <rect x="440" y="210" width="250" height="36" rx="9" fill="#ffffff" stroke="#e2e8f0"/>
          <text x="565" y="226" text-anchor="middle" fill="#334155" font-size="9.5" font-weight="600">H3 Res-7 + Exact Ward/Area + XGBoost</text>
          <text x="565" y="239" text-anchor="middle" fill="#64748b" font-size="8.5">+ Agent 4B: Fraud &amp; 3-Track [guardrail]</text>
          <line x1="690" y1="228" x2="712" y2="228" stroke="#059669" stroke-width="1.3" marker-end="url(#lf-ar-em)"/>
          <rect x="716" y="210" width="264" height="36" rx="9" fill="#ecfdf5" stroke="#a7f3d0"/>
          <text x="848" y="226" text-anchor="middle" fill="#065f46" font-size="9.5" font-weight="600">incident_groups (1 Main + N Duplicates)</text>
          <text x="848" y="239" text-anchor="middle" fill="#047857" font-size="8.5">Zero silent drops — all IDs preserved</text>

          <!-- Row 5: Agent 5 (Predictive SLA + 5B Gemini Priority) -->
          <line x1="42" y1="276" x2="70" y2="276" stroke="#d97706" stroke-width="1.6" marker-end="url(#lf-ar-amb)"/>
          <rect x="74" y="258" width="326" height="36" rx="9" fill="#fffbeb" stroke="#fcd34d" stroke-width="1.4"/>
          <text x="86" y="273" fill="#78350f" font-size="10.5" font-weight="700">Agent 5 • Predictive SLA &amp; Priority</text>
          <text x="86" y="287" fill="#b45309" font-size="8.8" class="mono">agent_5_predictive_sla_priority  [evaluator]</text>
          <line x1="400" y1="276" x2="436" y2="276" stroke="#d97706" stroke-width="1.3" marker-end="url(#lf-ar-amb)"/>
          <rect x="440" y="258" width="250" height="36" rx="9" fill="#fffbeb" stroke="#fde68a"/>
          <text x="565" y="274" text-anchor="middle" fill="#92400e" font-size="9.5" font-weight="600">CUDA XGBoost + Gemini 3.5 Flash-Lite</text>
          <text x="565" y="287" text-anchor="middle" fill="#b45309" font-size="8.5">+ Agent 5B: Cross-Queue Rank [evaluator]</text>
          <line x1="690" y1="276" x2="712" y2="276" stroke="#059669" stroke-width="1.3" marker-end="url(#lf-ar-em)"/>
          <rect x="716" y="258" width="264" height="36" rx="9" fill="#ecfdf5" stroke="#a7f3d0"/>
          <text x="848" y="274" text-anchor="middle" fill="#065f46" font-size="9.5" font-weight="600">grievances (sla_due_at, priority, risk)</text>
          <text x="848" y="287" text-anchor="middle" fill="#047857" font-size="8.5">Sorted High → Low in Officer Queue</text>

          <!-- Row 6: Agent 6 (Action Dispatch) -->
          <line x1="42" y1="324" x2="70" y2="324" stroke="#818cf8" stroke-width="1.6" marker-end="url(#lf-ar)"/>
          <rect x="74" y="306" width="326" height="36" rx="9" fill="#ffffff" stroke="#99f6e4" stroke-width="1.5"/>
          <text x="86" y="321" fill="#0f172a" font-size="10.5" font-weight="700">Agent 6 • Real-World Action Dispatch</text>
          <text x="86" y="335" fill="#0d9488" font-size="8.8" class="mono">agent_6_action_dispatch  [tool]</text>
          <line x1="400" y1="324" x2="436" y2="324" stroke="#6366f1" stroke-width="1.3" marker-end="url(#lf-ar)"/>
          <rect x="440" y="306" width="250" height="36" rx="9" fill="#f0fdfa" stroke="#99f6e4"/>
          <text x="565" y="322" text-anchor="middle" fill="#0f766e" font-size="9.5" font-weight="600">Shared Crew WorkOrder + HMAC Webhook</text>
          <text x="565" y="335" text-anchor="middle" fill="#0d9488" font-size="8.5">Synced to every duplicate in area group</text>
          <line x1="690" y1="324" x2="712" y2="324" stroke="#059669" stroke-width="1.3" marker-end="url(#lf-ar-em)"/>
          <rect x="716" y="306" width="264" height="36" rx="9" fill="#f0fdfa" stroke="#5eead4"/>
          <text x="848" y="322" text-anchor="middle" fill="#115e59" font-size="9.5" font-weight="600">work_orders + SSE Stream + Telegram Bot</text>
          <text x="848" y="335" text-anchor="middle" fill="#0f766e" font-size="8.5">media_assets (geo-photos) + Langfuse flush</text>
        </svg>
      </div>
    </section>

    <!-- Minimal 3-Column Reference Strip (Aggregate Counts & Endpoints Only) -->
    <section class="grid grid-cols-1 md:grid-cols-3 gap-4">
      <div class="arch-card p-4 space-y-2.5">
        <div class="flex items-center justify-between">
          <h3 class="text-xs font-bold uppercase tracking-wider text-emerald-700">Database Tables</h3>
          <span id="conn-db-engine" class="text-[10px] font-mono text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded-full">Checking...</span>
        </div>
        <div id="conn-db-counts" class="grid grid-cols-3 gap-1.5 text-center"></div>
        <div id="conn-db-tables" class="space-y-1 text-[11px] text-slate-600 pt-1"></div>
      </div>

      <div class="arch-card p-4 space-y-2.5">
        <h3 class="text-xs font-bold uppercase tracking-wider text-teal-700">API Connection Groups</h3>
        <div id="conn-api-list" class="space-y-2 text-[11px]"></div>
      </div>

      <div class="arch-card p-4 space-y-2.5">
        <h3 class="text-xs font-bold uppercase tracking-wider text-indigo-700">Security &amp; Tracking Guarantees</h3>
        <div id="conn-guarantees" class="space-y-2 text-xs text-slate-700">
          <div class="p-2.5 rounded-lg bg-slate-50 border border-slate-200/80"><span class="font-semibold text-slate-900">No Grievances Exposed:</span> Public architecture page displays topology, health &amp; aggregate counters only.</div>
          <div class="p-2.5 rounded-lg bg-slate-50 border border-slate-200/80"><span class="font-semibold text-slate-900">AES-256-GCM Vault:</span> Identity details are encrypted separately and never enter traces or RAG vectors.</div>
          <div class="p-2.5 rounded-lg bg-slate-50 border border-slate-200/80"><span class="font-semibold text-slate-900">SHA-256 Audit Chain:</span> Every pipeline step is hash-chained (`prev_hash → record_hash`) for tamper detection.</div>
          <div class="p-2.5 rounded-lg bg-slate-50 border border-slate-200/80"><span class="font-semibold text-slate-900">Langfuse v5 + Fallback:</span> Exports OpenTelemetry spans to Langfuse when keys are set, with built-in ledger fallback.</div>
        </div>
      </div>
    </section>

    <footer class="text-[11px] text-slate-500 text-center pt-1 pb-4">
      NewNivaran Civic Observability • Minimal Architecture View • Zero personal data, zero individual grievances, zero private model reasoning exposed.
    </footer>
  </div>

  <script>
    (function () {
      const esc = (v) => String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

      async function loadArchitecture() {
        try {
          const res = await fetch("/api/v1/public/traces?summary_only=true&limit=1", { credentials: "same-origin" });
          const data = await res.json();
          const obs = data.observability_platform || {};
          const sc = data.system_connections || {};
          const ci = data.chain_integrity || {};

          const chainEl = document.getElementById("chain-badge");
          if (chainEl) {
            if (ci.valid) {
              chainEl.textContent = "VERIFIED ✓";
              chainEl.className = "text-sm font-bold text-emerald-700 mt-1";
            } else {
              chainEl.textContent = "CHECK";
              chainEl.className = "text-sm font-bold text-rose-700 mt-1";
            }
          }

          const ragDocs = Number(sc.rag?.indexed_documents || 0);
          const ragPill = document.getElementById("rag-status-pill");
          if (ragPill) ragPill.textContent = "ACTIVE • " + ragDocs;
          const ragBadge = document.getElementById("rag-indexed-badge");
          if (ragBadge) ragBadge.textContent = ragDocs + " Indexed Cases";
          const svgRag = document.getElementById("svg-rag-count");
          if (svgRag) svgRag.textContent = ragDocs + " Cases Indexed";

          const obsEl = document.getElementById("obs-badge");
          const trackPill = document.getElementById("track-mode-pill");
          const lfSpanBadge = document.getElementById("lf-span-mode-badge");
          const lfCloudLink = document.getElementById("langfuse-cloud-link");
          if (obs.langfuse_configured) {
            if (obsEl) obsEl.textContent = "LIVE ✓";
            if (trackPill) trackPill.textContent = "Langfuse v5 Cloud + SHA-256 Ledger";
            if (lfCloudLink && obs.langfuse_project_url) {
              lfCloudLink.href = obs.langfuse_project_url;
              lfCloudLink.classList.remove("hidden");
            }
            if (lfSpanBadge) {
              lfSpanBadge.textContent = "LIVE • Exporting to " + (obs.langfuse_host || "Langfuse Cloud");
              lfSpanBadge.className = "px-2.5 py-0.5 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-700 text-[11px] font-mono font-semibold";
            }
          } else if (obs.langsmith_configured) {
            if (obsEl) obsEl.textContent = "LangSmith";
            if (trackPill) trackPill.textContent = "LangSmith + SHA-256 Ledger";
          } else {
            if (obsEl) obsEl.textContent = "Built-in ✓";
            if (trackPill) trackPill.textContent = "Built-in Ledger (Keys Not Set)";
            if (lfSpanBadge) {
              lfSpanBadge.textContent = "Root: newnivaran_langgraph_pipeline (Add pk-lf/sk-lf for Cloud)";
            }
          }

          const dbEng = String(sc.database?.engine || "SQLModel");
          const dbPill = document.getElementById("db-status-pill");
          if (dbPill) dbPill.textContent = dbEng.toLowerCase().includes("postgres") ? "Postgres ✓" : "SQLite ✓";
          const dbBadge = document.getElementById("conn-db-engine");
          if (dbBadge) dbBadge.textContent = dbEng;

          const gemEl = document.getElementById("gemini-status-pill");
          if (gemEl) {
            gemEl.textContent = sc.apis?.gemini_connected ? "LIVE ✓" : "Fallback";
            gemEl.className = "text-sm font-bold mt-1 " + (sc.apis?.gemini_connected ? "text-amber-700" : "text-slate-500");
          }
          const tgEl = document.getElementById("tg-status-pill");
          if (tgEl) {
            tgEl.textContent = sc.apis?.telegram_connected ? "LIVE ✓" : "Off";
            tgEl.className = "text-sm font-bold mt-1 " + (sc.apis?.telegram_connected ? "text-teal-700" : "text-slate-500");
          }
          const waEl = document.getElementById("wa-status-pill");
          if (waEl) {
            const waModeLabel = (sc.apis?.whatsapp_mode || "sandbox").toUpperCase();
            waEl.textContent = sc.apis?.whatsapp_connected ? ("LIVE (" + waModeLabel + ") ✓") : "Ready";
            waEl.className = "text-sm font-bold mt-1 " + (sc.apis?.whatsapp_connected ? "text-emerald-700" : "text-slate-500");
          }

          const dc = document.getElementById("conn-db-counts");
          const cnt = sc.database?.counts || {};
          if (dc) {
            const metrics = [
              ["Live", cnt.live_grievances ?? 0],
              ["Groups", cnt.incident_groups ?? 0],
              ["Work Orders", cnt.work_orders ?? 0],
              ["Dataset", cnt.historical_corpus ?? 0],
              ["Audit Logs", cnt.audit_entries ?? 0],
              ["Depts/Cats", (cnt.departments ?? 0) + "/" + (cnt.categories ?? 0)],
            ];
            dc.innerHTML = metrics.map(([lbl, val]) =>
              '<div class="p-1.5 rounded-lg bg-slate-50 border border-slate-200/80"><div class="text-xs font-bold text-slate-900 font-mono">' + esc(val) + '</div><div class="text-[9.5px] text-slate-500">' + esc(lbl) + '</div></div>'
            ).join("");
          }

          const dt = document.getElementById("conn-db-tables");
          if (dt) {
            dt.innerHTML = (sc.database?.tables || []).map((t) =>
              '<div class="flex items-start gap-1.5"><code class="text-emerald-700 font-mono font-semibold shrink-0">' + esc(t.name) + '</code><span>— ' + esc(t.role) + '</span></div>'
            ).join("");
          }

          const al = document.getElementById("conn-api-list");
          if (al) {
            al.innerHTML = (sc.apis?.key_endpoints || []).map((grp) =>
              '<div class="p-2 rounded-lg bg-slate-50 border border-slate-200/80">'
              + '<div class="text-[10px] uppercase tracking-wider text-teal-700 font-bold">' + esc(grp.group) + '</div>'
              + '<div class="flex flex-wrap gap-1 mt-1">' + (grp.routes || []).map((r) => '<code class="px-1.5 py-0.5 rounded bg-white border border-slate-200 text-slate-700 text-[9.5px]">' + esc(r) + '</code>').join("") + '</div>'
              + '</div>'
            ).join("");
          }
        } catch (err) {
          console.error("Architecture load failed", err);
        }
      }

      document.getElementById("refresh-btn").addEventListener("click", loadArchitecture);
      document.getElementById("copy-judge-link-btn").addEventListener("click", async (e) => {
        const btn = e.currentTarget;
        try {
          await navigator.clipboard.writeText(location.href);
          btn.textContent = "Copied ✓";
          setTimeout(() => { btn.textContent = "Copy Link"; }, 1600);
        } catch {
          prompt("Copy architecture link:", location.href);
        }
      });
      loadArchitecture();
    })();
  </script>
</body>
</html>"""
    return HTMLResponse(content=html, headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------------------
# Same-Origin Cached Street & Satellite Map Tile Proxy + Street Geocoder
# Guarantees crisp OpenStreetMap / CARTO / Esri street & road tiles everywhere
# without CSP, Referrer-Policy, adblocker, or firewall tile failures.
# ---------------------------------------------------------------------------
_MAP_TILE_LRU: "OrderedDict[Tuple[str, int, int, int], Tuple[bytes, str]]" = OrderedDict()
_MAP_TILE_LRU_MAX = 1500
_MAP_GEOCODE_LRU: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
_MAP_GEOCODE_LRU_MAX = 300
_MAP_HTTP_CLIENT: Optional[httpx.AsyncClient] = None

_TILE_STYLE_TEMPLATES: Dict[str, List[str]] = {
    "streets": [
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        "https://a.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png",
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
    ],
    "voyager": [
        "https://a.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png",
        "https://b.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png",
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    ],
    "satellite": [
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    ],
    "labels": [
        "https://a.basemaps.cartocdn.com/rastertiles/voyager_only_labels/{z}/{x}/{y}.png",
        "https://b.basemaps.cartocdn.com/rastertiles/voyager_only_labels/{z}/{x}/{y}.png",
    ],
}


def _get_map_http_client() -> httpx.AsyncClient:
    global _MAP_HTTP_CLIENT
    if _MAP_HTTP_CLIENT is None or _MAP_HTTP_CLIENT.is_closed:
        _MAP_HTTP_CLIENT = httpx.AsyncClient(
            timeout=httpx.Timeout(6.0, connect=3.0),
            follow_redirects=True,
            limits=httpx.Limits(max_connections=40, max_keepalive_connections=20),
            headers={
                "User-Agent": "NewNivaranCivicPortal/3.0 (+https://newnivaran-web-production.up.railway.app)",
                "Referer": "https://newnivaran-web-production.up.railway.app/",
                "Accept": "image/avif,image/webp,image/png,image/*;q=0.8,*/*;q=0.5",
            },
        )
    return _MAP_HTTP_CLIENT


@router.get("/api/v1/map/tiles/{style}/{z}/{x}/{y}.png", include_in_schema=False)
async def proxy_leaflet_street_tile(style: str, z: int, x: int, y: int) -> Response:
    """Serve cached street/road/satellite map tiles cleanly over same-origin HTTPS."""
    clean_style = style.strip().lower()
    templates = _TILE_STYLE_TEMPLATES.get(clean_style)
    if templates is None or z < 0 or z > 19:
        raise HTTPException(status_code=404, detail="Tile out of bounds.")
    max_coord = 1 << z
    if x < 0 or y < 0 or x >= max_coord or y >= max_coord:
        raise HTTPException(status_code=404, detail="Tile coordinates invalid.")

    cache_key = (clean_style, z, x, y)
    cached = _MAP_TILE_LRU.get(cache_key)
    if cached is not None:
        _MAP_TILE_LRU.move_to_end(cache_key)
        raw_bytes, ctype = cached
        return Response(
            content=raw_bytes,
            media_type=ctype,
            headers={"Cache-Control": "public, max-age=86400, stale-while-revalidate=604800"},
        )

    client = _get_map_http_client()
    for tmpl in templates:
        url = tmpl.format(z=z, x=x, y=y)
        try:
            resp = await client.get(url)
            if resp.status_code == 200 and resp.content and len(resp.content) > 60:
                ctype = (resp.headers.get("content-type") or "image/png").split(";")[0].strip()
                if not ctype.startswith("image/"):
                    continue
                _MAP_TILE_LRU[cache_key] = (resp.content, ctype)
                _MAP_TILE_LRU.move_to_end(cache_key)
                while len(_MAP_TILE_LRU) > _MAP_TILE_LRU_MAX:
                    _MAP_TILE_LRU.popitem(last=False)
                return Response(
                    content=resp.content,
                    media_type=ctype,
                    headers={"Cache-Control": "public, max-age=86400, stale-while-revalidate=604800"},
                )
        except Exception:
            continue

    raise HTTPException(status_code=502, detail="Upstream map tile temporarily unavailable.")


@router.get("/api/v1/map/geocode")
async def geocode_nanded_street_location(
    q: str = Query(..., min_length=2, max_length=160),
) -> Dict[str, Any]:
    """Resolve any street, road, chowk, colony, or landmark in Nanded/Maharashtra to exact coordinates."""
    raw_q = q.strip()
    norm_key = raw_q.lower()
    cached = _MAP_GEOCODE_LRU.get(norm_key)
    if cached is not None:
        _MAP_GEOCODE_LRU.move_to_end(norm_key)
        return cached

    search_q = raw_q if ("nanded" in norm_key or "maharashtra" in norm_key) else f"{raw_q}, Nanded, Maharashtra, India"
    client = _get_map_http_client()
    results: List[Dict[str, Any]] = []
    try:
        resp = await client.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": search_q,
                "format": "jsonv2",
                "limit": 5,
                "addressdetails": 1,
                "countrycodes": "in",
            },
            timeout=3.5,
        )
        if resp.status_code == 200:
            rows = resp.json()
            if isinstance(rows, list):
                for r in rows[:5]:
                    try:
                        results.append(
                            {
                                "lat": round(float(r["lat"]), 6),
                                "lng": round(float(r["lon"]), 6),
                                "display_name": str(r.get("display_name") or raw_q)[:180],
                                "type": str(r.get("type") or "place"),
                            }
                        )
                    except Exception:
                        continue
    except Exception:
        pass

    payload = {"query": raw_q, "items": results, "found": len(results) > 0}
    _MAP_GEOCODE_LRU[norm_key] = payload
    _MAP_GEOCODE_LRU.move_to_end(norm_key)
    while len(_MAP_GEOCODE_LRU) > _MAP_GEOCODE_LRU_MAX:
        _MAP_GEOCODE_LRU.popitem(last=False)
    return payload
