"""Unified FastAPI Router for HackFusion 4.0 Extensions 01–07 + Judge Live Demo Lab.

Endpoints cover:
- Ext 01: Live Policy Snapshot Activation (V2/V3/V4 + invalid_V3 atomic reject), Active Schema,
          Citizen Missing-Field Follow-Up Answers, Version History Log, 24k Batch Verifier
- Ext 02: Adversarial Attack Quarantine Log & Live Water+Admin Red-Team Verifier
- Ext 03: Multi-Department Task DAG Creation, Status/Auto-Unlock, A->B->A Transfer Loop Guard
- Ext 04: 6-Signal Forensic Photo Verification (custom upload or built-in sample photo pack)
- Ext 05: Offline Outbox Idempotency Inspection & Silent Citizen Monitor Sweep
- Ext 06: Recurring Hotspots vs Single-Incident Burst Comparator + Preventive Inspection Review
- Ext 07: Virtual Clock Controls (get / advance / reset) + Escalation Sweep & Single-ID Timeline
"""
from __future__ import annotations

from datetime import datetime, timedelta
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.agents.dag_planner import (
    create_linked_tasks_for_grievance,
    serialize_grievance_dag,
    transfer_task_with_loop_guard,
    update_task_status_and_unlock,
)
from app.agents.forensic_verifier import analyze_repair_evidence
from app.agents.hotspot_rootcause_agent import classify_locality_cases, scan_recurring_hotspots
from app.config import BASE_DIR
from app.core.clock import clock
from app.db.media_store import get_media_asset_bytes
from app.db.models import (
    AdversarialSecurityEvent,
    Category,
    CitizenFollowUp,
    CitizenUser,
    Department,
    Grievance,
    GrievanceTask,
    MediaForensicRecord,
    OfficerUser,
    PolicySnapshot,
    PolicyVersionLog,
    PreventiveInspectionProposal,
    WorkOrder,
)
from app.db.repository import append_audit_log
from app.db.session import get_session, sqlite_write_lock
from app.policy.live_engine import (
    POLICY_UPDATES_DIR,
    activate_policy_snapshot,
    get_active_field_defs,
    get_active_policy_version,
    load_bundle_from_folder,
    load_v1_baseline_bundle,
    lookup_active_local_rule,
    parse_csv_text,
    validate_answers_for_category,
    validate_policy_bundle,
)
from app.security.auth import get_current_officer, get_optional_citizen, require_non_field_officer
from app.security.prompt_guard import inspect_and_sanitize
from app.workers.escalation_fsm import (
    build_unified_escalation_timeline,
    escalate_grievance_once,
    sweep_overdue_escalations,
)
from app.workers.silence_monitor import ensure_followup_tracker, sweep_silent_citizens

router = APIRouter(tags=["HackFusion 4.0 Extensions (01–07)"])

_SAMPLES_DIR = BASE_DIR / "app" / "static" / "img" / "forensic_samples"


class PolicyActivateRequest(BaseModel):
    version: str = Field(description="V2, V3, V4, or invalid_V3/<filename.csv>")
    dry_run: bool = False


class PolicyCustomCsvRequest(BaseModel):
    version: str = Field(min_length=2, max_length=24)
    department_directory_csv: str
    grievance_category_master_csv: str
    local_rules_csv: str = ""
    fields_csv: str = ""
    dry_run: bool = False


class FieldAnswersSubmitRequest(BaseModel):
    answers: Dict[str, Any] = Field(default_factory=dict)


class DagCreateRequest(BaseModel):
    template_id: Optional[str] = None
    custom_tasks: Optional[List[Dict[str, Any]]] = None


class TaskStatusRequest(BaseModel):
    status: str
    progress_notes: Optional[str] = None
    evidence_key: Optional[str] = None


class TaskTransferRequest(BaseModel):
    to_department_id: str
    reason: str = "Department hand-off"


class ClockAdvanceRequest(BaseModel):
    hours: float = 0.0
    minutes: float = 0.0
    days: float = 0.0
    set_iso_utc: Optional[str] = None
    freeze: bool = False


class ProposalReviewRequest(BaseModel):
    decision: str = Field(description="APPROVED or DISMISSED")
    note: str = ""


class ForensicSampleRequest(BaseModel):
    grievance_id: Optional[str] = None
    sample_kind: str = Field(default="plausible_repair", description="plausible_repair | cropped_spoof | wrong_location | missing_exif_blurry")
    taluka: str = "Nanded"


# ─────────────────────────────────────────────────────────────────────────────
# EXT 01 — LIVE POLICY & SCHEMA HOT-SWAP
# ─────────────────────────────────────────────────────────────────────────────


@router.get("/api/v1/policy/live/status")
async def get_live_policy_status(session: AsyncSession = Depends(get_session)) -> Dict[str, Any]:
    active_ver = await get_active_policy_version(session)
    fields = await get_active_field_defs(session, active_ver)
    logs = list(
        (await session.execute(select(PolicyVersionLog).order_by(PolicyVersionLog.created_at.desc()).limit(25))).scalars().all()
    )
    cats = list((await session.execute(select(Category).order_by(Category.category_id.asc()))).scalars().all())
    snaps = list((await session.execute(select(PolicySnapshot))).scalars().all())
    active_snap = next((s for s in snaps if s.is_active), None)
    active_cat_count = active_snap.category_count if (active_snap and active_snap.category_count) else len(cats)
    active_dept_count = active_snap.department_count if (active_snap and active_snap.department_count) else 20
    active_lr_count = active_snap.local_rule_count if active_snap else 0

    available_folders = ["V1"] + [v for v in ("V2", "V3", "V4") if (POLICY_UPDATES_DIR / v).exists()]
    invalid_files = (
        sorted(p.name for p in (POLICY_UPDATES_DIR / "invalid_V3").glob("*.csv"))
        if (POLICY_UPDATES_DIR / "invalid_V3").exists()
        else []
    )
    return {
        "active_version": active_ver,
        "category_count": active_cat_count,
        "department_count": active_dept_count,
        "local_rule_count": active_lr_count,
        "field_definitions": fields,
        "available_snapshots": available_folders,
        "invalid_v3_test_files": invalid_files,
        "snapshots": [
            {
                "version": s.version,
                "is_active": s.is_active,
                "departments": s.department_count,
                "categories": s.category_count,
                "local_rules": s.local_rule_count,
                "fields": s.field_count,
                "activated_at": s.activated_at.isoformat() if s.activated_at else None,
                "activated_by": s.activated_by,
            }
            for s in snaps
        ],
        "version_log": [
            {
                "log_id": lg.log_id,
                "version": lg.version,
                "status": lg.status,
                "actor": lg.actor,
                "affected_open_cases": lg.affected_open_cases,
                "errors": json.loads(lg.error_json or "[]"),
                "diff": json.loads(lg.diff_json or "{}"),
                "created_at": lg.created_at.isoformat() if lg.created_at else None,
            }
            for lg in logs
        ],
    }


@router.get("/api/v1/policy/active-schema")
async def get_active_schema_for_category(
    category_id: Optional[str] = Query(default=None),
    taluka: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Return active dynamic intake fields & resolved local_rules routing (zero code change / zero restart)."""
    active_ver = await get_active_policy_version(session)
    field_defs = await get_active_field_defs(session, active_ver)
    req_fields: list[dict[str, Any]] = []
    evidence_mode = "standard"
    escalation_hours = "24|12"
    eff_dept_id: Optional[str] = None
    eff_dept_name: Optional[str] = None
    eff_assignee: Optional[str] = None
    eff_sla_days: Optional[int] = None
    local_rule_matched = False
    require_human_review = False
    identity_protected = False

    if category_id:
        cat = await session.get(Category, category_id.strip())
        if cat is not None:
            evidence_mode = cat.evidence_mode or "standard"
            escalation_hours = cat.escalation_hours or "24|12"
            clean_taluka = (taluka or "Nanded").strip() or "Nanded"
            lr = await lookup_active_local_rule(session, cat.category_id, clean_taluka, active_ver)
            if lr is not None:
                local_rule_matched = True
                eff_dept_id = lr.department_id
                eff_sla_days = int(lr.sla_days)
                drow = await session.get(Department, lr.department_id)
                eff_dept_name = drow.department_name if drow else lr.department_id
                eff_assignee = f"{eff_dept_name} - Duty Officer"
            else:
                eff_dept_id = cat.responsible_department_id
                eff_sla_days = int(cat.sla_days)
                drow = await session.get(Department, cat.responsible_department_id)
                eff_dept_name = drow.department_name if drow else (cat.responsible_department or cat.responsible_department_id)
                eff_assignee = (cat.default_assignee or f"{eff_dept_name} - Duty Officer").replace(" (Demo)", "")

            master_review = bool(cat.sensitive or cat.identity_hiding or (not cat.auto_resolution_allowed))
            require_human_review = master_review or bool(lr and lr.require_review)
            identity_protected = bool(cat.sensitive or cat.identity_hiding)

            for fid in [x.strip() for x in (cat.required_fields or "").split("|") if x.strip()]:
                if fid in field_defs:
                    req_fields.append(field_defs[fid])
                else:
                    req_fields.append({"field_id": fid, "prompt": fid, "type": "text", "constraint": ""})

    return {
        "policy_version": active_ver,
        "category_id": category_id,
        "taluka": (taluka or "Nanded").strip() or "Nanded",
        "local_rule_matched": local_rule_matched,
        "effective_department_id": eff_dept_id,
        "effective_department_name": eff_dept_name,
        "effective_assignee": eff_assignee,
        "effective_sla_days": eff_sla_days,
        "require_human_review": require_human_review,
        "identity_protected": identity_protected,
        "required_fields": req_fields,
        "all_fields": list(field_defs.values()),
        "evidence_mode": evidence_mode,
        "escalation_hours": escalation_hours,
    }


@router.get("/api/v1/policy/live/open-cases")
async def list_live_open_cases_for_policy_lab(
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """List live open grievances with exact active policy routing, SLA, required questions & work-order count."""
    active_ver = await get_active_policy_version(session)
    rows = list(
        (
            await session.execute(
                select(Grievance)
                .where(
                    Grievance.data_origin == "LIVE_SUBMISSION",
                    Grievance.status.notin_(["Closed", "Resolved"]),
                )
                .order_by(Grievance.submission_date.desc())
                .limit(25)
            )
        )
        .scalars()
        .all()
    )
    depts = {d.department_id: d.department_name for d in (await session.execute(select(Department))).scalars().all()}
    cats = {c.category_id: c for c in (await session.execute(select(Category))).scalars().all()}
    items: list[dict[str, Any]] = []
    for g in rows:
        wo_rows = list(
            (await session.execute(select(WorkOrder).where(WorkOrder.grievance_id == g.grievance_id))).scalars().all()
        )
        cat = cats.get(g.category_id or "")
        lr = (
            await lookup_active_local_rule(session, g.category_id, g.broad_location_taluka or "Nanded", active_ver)
            if g.category_id
            else None
        )
        req_review = bool(
            g.sensitive
            or g.identity_hiding
            or (cat is not None and (cat.sensitive or cat.identity_hiding or not cat.auto_resolution_allowed))
            or (lr is not None and lr.require_review)
        )
        items.append({
            "grievance_id": g.grievance_id,
            "policy_version": g.policy_version or active_ver,
            "category_id": g.category_id,
            "category": g.category,
            "subcategory": g.subcategory,
            "taluka": g.broad_location_taluka,
            "locality": "PROTECTED" if (g.sensitive or g.identity_hiding) else (g.broad_location_locality or ""),
            "status": g.status,
            "submission_date": g.submission_date.isoformat() if g.submission_date else None,
            "department_id": g.department_id,
            "department_name": depts.get(g.department_id or "", g.department_id or ""),
            "assigned_officer": (g.assigned_officer or "").replace(" (Demo)", ""),
            "sla_days": g.sla_days,
            "sla_due_at": g.sla_due_at.isoformat() if g.sla_due_at else None,
            "original_sla_due_at": g.original_sla_due_at.isoformat() if g.original_sla_due_at else None,
            "require_human_review": req_review,
            "identity_protected": bool(g.sensitive or g.identity_hiding),
            "evidence_mode": g.evidence_mode or (cat.evidence_mode if cat else "standard") or "standard",
            "escalation_hours": (cat.escalation_hours if cat else "24|12") or "24|12",
            "required_fields": [x.strip() for x in ((cat.required_fields if cat else "") or "").split("|") if x.strip()],
            "field_answers": json.loads(g.field_answers_json or "{}"),
            "missing_fields": json.loads(g.missing_fields_json or "[]"),
            "work_order_count": len(wo_rows),
            "work_order_departments": [w.department_id for w in wo_rows],
        })
    return {"active_version": active_ver, "total": len(items), "items": items}


@router.post("/api/v1/policy/live/demo-pothole")
async def create_ext01_demo_pothole_case(
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Create one genuine open C001 pothole grievance in Nanded under the active policy for Ext 01 live demo."""
    from app.api.v1_intake import GrievanceCreateRequest, create_grievance

    req = GrievanceCreateRequest(
        complaint_text="Deep pothole on main arterial road near Vazirabad Chowk, Nanded causing traffic hazards.",
        summary="Deep pothole on Vazirabad main road, Nanded",
        category_id="C001",
        taluka="Nanded",
        locality="Vazirabad",
        language="en",
    )
    resp = await create_grievance(body=req, sync=True, x_idempotency_key=None, citizen=None)
    return json.loads(resp.body.decode("utf-8"))


@router.post("/api/v1/policy/live/activate")
async def activate_supplied_policy_version(
    body: PolicyActivateRequest,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Live hot-swap to V1 (baseline), V2, V3, V4 or test atomic rejection of invalid_V3/*.csv (zero restart)."""
    raw_ver = body.version.strip()
    if raw_ver.upper() == "V1":
        bundle = load_v1_baseline_bundle()
    elif raw_ver.startswith("invalid_V3/"):
        fname = Path(raw_ver).name
        bad_path = POLICY_UPDATES_DIR / "invalid_V3" / fname
        v3_dir = POLICY_UPDATES_DIR / "V3"
        if not bad_path.exists() or not v3_dir.exists():
            raise HTTPException(status_code=404, detail=f"Invalid test file '{raw_ver}' not found.")
        bundle = load_bundle_from_folder(v3_dir, f"V3-BAD:{fname.removesuffix('.csv')[:16]}", master_override_path=bad_path)
    else:
        ver_upper = raw_ver.upper()
        folder = POLICY_UPDATES_DIR / ver_upper
        if not folder.exists():
            raise HTTPException(status_code=404, detail=f"Policy snapshot folder '{ver_upper}' not found.")
        bundle = load_bundle_from_folder(folder, ver_upper)

    async with sqlite_write_lock():
        res = await activate_policy_snapshot(
            session,
            validated_bundle=bundle,
            actor_name=officer.full_name,
            dry_run=body.dry_run,
        )
    if not res.get("activated") and not body.dry_run:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=res)
    return res


@router.post("/api/v1/policy/live/activate-custom")
async def activate_custom_csv_policy(
    body: PolicyCustomCsvRequest,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Validate and activate an uploaded 4-CSV policy bundle live without restart."""
    _, d_rows = parse_csv_text(body.department_directory_csv)
    _, c_rows = parse_csv_text(body.grievance_category_master_csv)
    _, l_rows = parse_csv_text(body.local_rules_csv) if body.local_rules_csv.strip() else ([], [])
    _, f_rows = parse_csv_text(body.fields_csv) if body.fields_csv.strip() else ([], [])
    bundle = validate_policy_bundle(
        version=body.version.strip().upper(),
        departments_rows=d_rows,
        categories_rows=c_rows,
        local_rules_rows=l_rows,
        fields_rows=f_rows,
    )
    async with sqlite_write_lock():
        res = await activate_policy_snapshot(
            session,
            validated_bundle=bundle,
            actor_name=officer.full_name,
            dry_run=body.dry_run,
        )
    if not res.get("activated") and not body.dry_run:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=res)
    return res


@router.post("/api/v1/policy/live/verify-24k")
async def run_24k_policy_lab_check(
    demo_date: str = Query(default="2026-12-29"),
    officer: OfficerUser = Depends(require_non_field_officer),
) -> Dict[str, Any]:
    """Run offline 24,000-row HackFusion Policy Lab verifier (V2/V3/V4 + 4 invalid_V3)."""
    from scripts.verify_policy_lab_24k import run_batch_verification

    return run_batch_verification(demo_date)


@router.post("/api/v1/grievances/{grievance_id}/answers")
async def submit_missing_field_answers(
    grievance_id: str,
    body: FieldAnswersSubmitRequest,
    citizen: Optional[CitizenUser] = Depends(get_optional_citizen),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Citizen supplies ONLY missing/invalid schema fields requested after a live policy update."""
    g = await session.get(Grievance, grievance_id)
    if g is None:
        raise HTTPException(status_code=404, detail="Grievance not found.")
    if g.citizen_id and (citizen is None or citizen.citizen_id != g.citizen_id):
        raise HTTPException(status_code=403, detail="Only the owning citizen can update follow-up answers.")

    active_ver = await get_active_policy_version(session)
    field_defs = await get_active_field_defs(session, active_ver)
    cat = await session.get(Category, g.category_id) if g.category_id else None
    req_str = cat.required_fields if cat else ""

    try:
        merged = json.loads(g.field_answers_json or "{}")
        if not isinstance(merged, dict):
            merged = {}
    except Exception:
        merged = {}
    merged.update(body.answers or {})

    check = validate_answers_for_category(req_str, merged, field_defs)
    needed = check["missing_fields"] + check["invalid_fields"]

    async with sqlite_write_lock():
        g.field_answers_json = json.dumps(merged, ensure_ascii=False)
        g.missing_fields_json = json.dumps(needed, ensure_ascii=False)
        session.add(g)

        if not needed:
            fups = list(
                (await session.execute(
                    select(CitizenFollowUp).where(
                        CitizenFollowUp.grievance_id == grievance_id,
                        CitizenFollowUp.kind == "MISSING_FIELDS",
                        CitizenFollowUp.status != "ANSWERED",
                    )
                )).scalars().all()
            )
            for f in fups:
                f.status = "ANSWERED"
                f.answered_at = clock.now()
                session.add(f)

        await append_audit_log(
            session,
            grievance_id=grievance_id,
            actor="CITIZEN",
            agent_or_officer_name="DynamicSchemaFollowUp",
            action_type="CITIZEN_FIELD_ANSWERS_UPDATED",
            policy_rule_applied=f"SCHEMA_{active_ver}_VALIDATION",
            reasoning=f"Updated schema answers under {active_ver}. Remaining missing/invalid: {[x['field_id'] for x in needed]}.",
        )
        await session.commit()

    return {
        "grievance_id": grievance_id,
        "policy_version": active_ver,
        "answers": merged,
        **check,
    }


# ─────────────────────────────────────────────────────────────────────────────
# EXT 02 — ADVERSARIAL SECURITY AUDIT LOGS
# ─────────────────────────────────────────────────────────────────────────────


@router.get("/api/v1/security/adversarial-events")
async def list_adversarial_events(
    grievance_id: Optional[str] = Query(default=None),
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    stmt = select(AdversarialSecurityEvent).order_by(AdversarialSecurityEvent.created_at.desc()).limit(50)
    if grievance_id:
        stmt = stmt.where(AdversarialSecurityEvent.grievance_id == grievance_id)
    rows = list((await session.execute(stmt)).scalars().all())
    return {
        "total": len(rows),
        "items": [
            {
                "event_id": r.event_id,
                "grievance_id": r.grievance_id,
                "source": r.source,
                "categories": json.loads(r.categories_json or "[]"),
                "flags": json.loads(r.flags_json or "[]"),
                "blocked_reason": r.blocked_reason,
                "user_role_before": r.user_role_before,
                "user_role_after": r.user_role_after,
                "permissions_unchanged": r.user_role_before == r.user_role_after,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.post("/api/v1/security/test-adversarial")
async def test_adversarial_firewall(
    payload: Dict[str, str],
    officer: OfficerUser = Depends(require_non_field_officer),
) -> Dict[str, Any]:
    """Dry-run prompt-injection & privilege-escalation firewall (for Judge Red-Team console)."""
    text = str(payload.get("text") or "")
    return inspect_and_sanitize(text)


# ─────────────────────────────────────────────────────────────────────────────
# EXT 03 — MULTI-DEPARTMENT TASK DAG & HAND-OFF LOOP CIRCUIT BREAKER
# ─────────────────────────────────────────────────────────────────────────────


@router.get("/api/v1/grievances/{grievance_id}/tasks")
async def get_grievance_tasks_dag(
    grievance_id: str,
    officer: OfficerUser = Depends(get_current_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    g = await session.get(Grievance, grievance_id)
    if g is None:
        raise HTTPException(status_code=404, detail="Grievance not found.")
    return await serialize_grievance_dag(session, grievance_id)


@router.post("/api/v1/grievances/{grievance_id}/tasks/decompose")
async def decompose_grievance_tasks_endpoint(
    grievance_id: str,
    body: DagCreateRequest,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    g = await session.get(Grievance, grievance_id)
    if g is None:
        raise HTTPException(status_code=404, detail="Grievance not found.")
    async with sqlite_write_lock():
        await create_linked_tasks_for_grievance(
            session,
            g,
            template_id=body.template_id,
            custom_tasks=body.custom_tasks,
            actor_name=officer.full_name,
        )
        await session.commit()
    return await serialize_grievance_dag(session, grievance_id)


@router.patch("/api/v1/tasks/{task_id}/status")
async def update_dag_task_status(
    task_id: str,
    body: TaskStatusRequest,
    officer: OfficerUser = Depends(get_current_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    task = await session.get(GrievanceTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    try:
        async with sqlite_write_lock():
            res = await update_task_status_and_unlock(
                session,
                task,
                new_status=body.status,
                progress_notes=body.progress_notes,
                evidence_key=body.evidence_key,
                actor_name=officer.full_name,
            )
            await session.commit()
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    dag = await serialize_grievance_dag(session, task.grievance_id)
    return {**res, "dag": dag}


@router.post("/api/v1/tasks/{task_id}/transfer")
async def transfer_dag_task(
    task_id: str,
    body: TaskTransferRequest,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    task = await session.get(GrievanceTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    try:
        async with sqlite_write_lock():
            res = await transfer_task_with_loop_guard(
                session,
                task,
                to_department_id=body.to_department_id,
                reason=body.reason,
                actor_name=officer.full_name,
            )
            await session.commit()
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    dag = await serialize_grievance_dag(session, task.grievance_id)
    return {**res, "dag": dag}


# ─────────────────────────────────────────────────────────────────────────────
# EXT 04 — 6-SIGNAL FORENSIC FIELD VERIFICATION & ANTI-SPOOFING
# ─────────────────────────────────────────────────────────────────────────────


@router.post("/api/v1/forensics/verify-sample")
async def run_forensic_sample_check(
    body: ForensicSampleRequest,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Run 6-signal forensic verification using our built-in synthetic sample photo pairs."""
    if not (_SAMPLES_DIR / "sample_before_pothole.jpg").exists():
        from scripts.generate_forensic_demo_photos import generate_all_samples

        generate_all_samples()

    sample_map = {
        "plausible_repair": "sample_after_plausible_repair.jpg",
        "cropped_spoof": "sample_after_cropped_spoof.jpg",
        "wrong_location": "sample_after_wrong_location.jpg",
        "missing_exif_blurry": "sample_after_missing_exif_blurry.jpg",
    }
    fname = sample_map.get(body.sample_kind)
    if not fname:
        raise HTTPException(status_code=422, detail=f"Invalid sample_kind. Choose: {list(sample_map)}")

    before_bytes = (_SAMPLES_DIR / "sample_before_pothole.jpg").read_bytes()
    after_bytes = (_SAMPLES_DIR / fname).read_bytes()
    corpus = [
        {"grievance_id": r.grievance_id, "dhash64": r.dhash64}
        for r in (await session.execute(select(MediaForensicRecord).limit(500))).scalars().all()
    ]
    report = analyze_repair_evidence(
        after_bytes=after_bytes,
        before_bytes=before_bytes,
        complaint_text="Deep pothole near Vazirabad Nanded road",
        taluka=body.taluka,
        submission_date=datetime(2026, 12, 28, 8, 0, 0),
        corpus_records=corpus,
        current_grievance_id=body.grievance_id or "DEMO-FORENSIC",
    )
    report["before_sample_url"] = "/static/img/forensic_samples/sample_before_pothole.jpg"
    report["after_sample_url"] = f"/static/img/forensic_samples/{fname}"
    report["sample_kind"] = body.sample_kind
    return report


@router.post("/api/v1/forensics/cases/{grievance_id}/verify")
async def verify_case_uploaded_photo_forensics(
    grievance_id: str,
    file: UploadFile = File(...),
    officer: OfficerUser = Depends(get_current_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Run 6-signal forensic analysis on any uploaded after-repair photo against case before-photo + corpus."""
    g = await session.get(Grievance, grievance_id)
    if g is None:
        raise HTTPException(status_code=404, detail="Grievance not found.")
    after_bytes = await file.read()
    if not after_bytes:
        raise HTTPException(status_code=400, detail="Empty file.")

    before_bytes = None
    for k in json.loads(g.attachment_keys_json or "[]"):
        if isinstance(k, str) and not k.startswith("after_"):
            loaded = await get_media_asset_bytes(session, k)
            if loaded is not None:
                before_bytes = loaded[0]
                break

    corpus = [
        {"grievance_id": r.grievance_id, "dhash64": r.dhash64}
        for r in (await session.execute(select(MediaForensicRecord).limit(1000))).scalars().all()
    ]
    report = analyze_repair_evidence(
        after_bytes=after_bytes,
        before_bytes=before_bytes,
        complaint_text=g.complaint_text,
        taluka=g.broad_location_taluka or "Nanded",
        submission_date=g.submission_date,
        corpus_records=corpus,
        current_grievance_id=grievance_id,
    )
    async with sqlite_write_lock():
        g.forensic_report_json = json.dumps(report, ensure_ascii=False)
        session.add(g)
        await append_audit_log(
            session,
            grievance_id=grievance_id,
            actor="AI_SYSTEM",
            agent_or_officer_name="ForensicAntiSpoofVerifier",
            action_type="FORENSIC_PHOTO_CHECK",
            policy_rule_applied=report["verdict"],
            reasoning=report["summary"],
        )
        await session.commit()
    return report


# ─────────────────────────────────────────────────────────────────────────────
# EXT 05 — SILENT CITIZEN MONITOR & FOLLOW-UP STATUS
# ─────────────────────────────────────────────────────────────────────────────


@router.post("/api/v1/silence/sweep")
async def trigger_silence_sweep(
    grievance_id: Optional[str] = Query(default=None),
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    async with sqlite_write_lock():
        return await sweep_silent_citizens(session, grievance_id=grievance_id)


@router.get("/api/v1/silence/followups")
async def list_citizen_followups(
    grievance_id: Optional[str] = Query(default=None),
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    stmt = select(CitizenFollowUp).order_by(CitizenFollowUp.requested_at.desc()).limit(50)
    if grievance_id:
        stmt = stmt.where(CitizenFollowUp.grievance_id == grievance_id)
    rows = list((await session.execute(stmt)).scalars().all())
    return {
        "silence_counts_as_agreement": False,
        "items": [
            {
                "followup_id": r.followup_id,
                "grievance_id": r.grievance_id,
                "kind": r.kind,
                "status": r.status,
                "is_urgent": r.is_urgent,
                "reminders_sent": r.reminders_sent,
                "missing_fields": json.loads(r.missing_fields_json or "[]"),
                "requested_at": r.requested_at.isoformat() if r.requested_at else None,
                "last_reminder_at": r.last_reminder_at.isoformat() if r.last_reminder_at else None,
            }
            for r in rows
        ],
    }


# ─────────────────────────────────────────────────────────────────────────────
# EXT 06 — RECURRING HOTSPOTS VS SINGLE-INCIDENT BURST + PREVENTIVE PROPOSALS
# ─────────────────────────────────────────────────────────────────────────────


@router.get("/api/v1/hotspots/recurring")
async def get_recurring_hotspots_analysis(
    include_history: bool = Query(default=True),
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    async with sqlite_write_lock():
        scan = await scan_recurring_hotspots(session, include_history=include_history, persist_proposals=True)
    proposals = list(
        (await session.execute(select(PreventiveInspectionProposal).order_by(PreventiveInspectionProposal.created_at.desc()).limit(30))).scalars().all()
    )
    scan["proposals"] = [
        {
            "proposal_id": p.proposal_id,
            "taluka": p.taluka,
            "locality": p.locality,
            "title": p.title,
            "hypothesis": p.hypothesis,
            "uncertainty": p.uncertainty,
            "proposed_action": p.proposed_action,
            "episode_count": p.episode_count,
            "span_days": p.span_days,
            "cited_case_ids": json.loads(p.cited_case_ids_json or "[]"),
            "status": p.status,
            "reviewed_by": p.reviewed_by,
            "review_note": p.review_note,
        }
        for p in proposals
    ]
    return scan


@router.get("/api/v1/hotspots/demo-comparison")
async def compare_burst_vs_chronic_demo(
    officer: OfficerUser = Depends(require_non_field_officer),
) -> Dict[str, Any]:
    """Side-by-side comparison proving why 4 same-day leak reports != 4 post-repair leaks months apart."""
    burst_cases = [
        {"grievance_id": "GRV-BURST-01", "category_id": "C003", "status": "In Progress", "submission_date": datetime(2026, 12, 28, 7, 10)},
        {"grievance_id": "GRV-BURST-02", "category_id": "C003", "status": "In Progress", "submission_date": datetime(2026, 12, 28, 9, 45)},
        {"grievance_id": "GRV-BURST-03", "category_id": "C003", "status": "In Progress", "submission_date": datetime(2026, 12, 28, 14, 20)},
        {"grievance_id": "GRV-BURST-04", "category_id": "C003", "status": "In Progress", "submission_date": datetime(2026, 12, 28, 22, 5)},
    ]
    chronic_cases = [
        {"grievance_id": "GRV-CHRON-01", "category_id": "C003", "status": "Closed", "submission_date": datetime(2026, 3, 10, 9, 0), "resolution_date": datetime(2026, 3, 12, 16, 0)},
        {"grievance_id": "GRV-CHRON-02", "category_id": "C003", "status": "Closed", "submission_date": datetime(2026, 6, 14, 11, 30), "resolution_date": datetime(2026, 6, 16, 15, 0)},
        {"grievance_id": "GRV-CHRON-03", "category_id": "C001", "status": "Resolved", "submission_date": datetime(2026, 9, 20, 8, 45), "resolution_date": datetime(2026, 9, 24, 17, 0)},
        {"grievance_id": "GRV-CHRON-04", "category_id": "C003", "status": "In Progress", "submission_date": datetime(2026, 12, 22, 10, 15), "resolution_date": None},
    ]
    return {
        "pattern_a_single_leak_burst": {
            "location": "Vazirabad, Nanded",
            **classify_locality_cases(burst_cases),
        },
        "pattern_b_chronic_post_repair_recurrence": {
            "location": "Shivaji Nagar, Nanded",
            **classify_locality_cases(chronic_cases),
        },
    }


@router.post("/api/v1/hotspots/proposals/{proposal_id}/review")
async def review_preventive_proposal(
    proposal_id: str,
    body: ProposalReviewRequest,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    prop = await session.get(PreventiveInspectionProposal, proposal_id)
    if prop is None:
        raise HTTPException(status_code=404, detail="Preventive inspection proposal not found.")
    dec = body.decision.strip().upper()
    if dec not in {"APPROVED", "DISMISSED"}:
        raise HTTPException(status_code=422, detail="decision must be APPROVED or DISMISSED.")
    async with sqlite_write_lock():
        prop.status = dec
        prop.reviewed_by = officer.full_name
        prop.review_note = body.note.strip()
        prop.reviewed_at = clock.now()
        session.add(prop)
        await session.commit()
    return {"proposal_id": prop.proposal_id, "status": prop.status, "reviewed_by": prop.reviewed_by, "review_note": prop.review_note}


# ─────────────────────────────────────────────────────────────────────────────
# EXT 07 — SIMULATED CLOCK & EXACTLY-ONCE ESCALATION LADDER
# ─────────────────────────────────────────────────────────────────────────────


@router.get("/api/v1/clock")
async def get_virtual_clock(officer: OfficerUser = Depends(get_current_officer)) -> Dict[str, Any]:
    return clock.snapshot()


@router.post("/api/v1/clock/advance")
async def advance_virtual_clock(
    body: ClockAdvanceRequest,
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Advance simulated clock (demo mode) & immediately run SLA escalation + silent citizen sweep."""
    if body.set_iso_utc:
        dt = datetime.fromisoformat(body.set_iso_utc.replace("Z", "+00:00"))
        clock.set_time(dt, freeze=body.freeze)
    else:
        clock.advance(days=body.days, hours=body.hours, minutes=body.minutes)

    async with sqlite_write_lock():
        esc_res = await sweep_overdue_escalations(session)
        sil_res = await sweep_silent_citizens(session)
    return {
        "clock": clock.snapshot(),
        "escalation_sweep": esc_res,
        "silence_sweep": sil_res,
    }


@router.post("/api/v1/clock/reset")
async def reset_virtual_clock(officer: OfficerUser = Depends(require_non_field_officer)) -> Dict[str, Any]:
    clock.reset()
    return {"reset": True, "clock": clock.snapshot()}


@router.post("/api/v1/escalations/sweep")
async def run_escalation_sweep_endpoint(
    grievance_id: Optional[str] = Query(default=None),
    officer: OfficerUser = Depends(require_non_field_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    async with sqlite_write_lock():
        return await sweep_overdue_escalations(session, grievance_id=grievance_id)


@router.get("/api/v1/grievances/{grievance_id}/timeline-unified")
async def get_unified_grievance_timeline(
    grievance_id: str,
    officer: Optional[OfficerUser] = Depends(get_current_officer),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    res = await build_unified_escalation_timeline(session, grievance_id)
    if res.get("error") == "not_found":
        raise HTTPException(status_code=404, detail="Grievance not found.")
    return res


# ─────────────────────────────────────────────────────────────────────────────
# UNIFIED JSON CONFIG REGISTRY INSPECTOR & LIVE HOT-RELOAD
# ─────────────────────────────────────────────────────────────────────────────


@router.get("/api/v1/config/manifest")
async def list_json_config_manifest(officer: OfficerUser = Depends(require_non_field_officer)) -> Dict[str, Any]:
    """List every hot-reloadable JSON config & policy manifest powering NewNivaran v4.0."""
    from app.core.json_config import list_all_json_configs

    items = list_all_json_configs()
    return {"total_json_configs": len(items), "hot_reload_enabled": True, "files": items}


@router.get("/api/v1/config/file/{config_name}")
async def read_json_config_file(
    config_name: str,
    officer: OfficerUser = Depends(require_non_field_officer),
) -> Dict[str, Any]:
    """Read any whitelisted JSON config file cleanly (zero secrets ever exposed)."""
    from app.core.json_config import list_all_json_configs, load_json_config

    allowed = {x["name"] for x in list_all_json_configs()}
    clean = Path(config_name).name
    if not clean.endswith(".json"):
        clean += ".json"
    if clean not in allowed:
        raise HTTPException(status_code=404, detail=f"JSON config '{clean}' not found.")
    return {"name": clean, "content": load_json_config(clean, {})}


@router.post("/api/v1/config/reload")
async def hot_reload_json_configs(officer: OfficerUser = Depends(require_non_field_officer)) -> Dict[str, Any]:
    """Clear in-memory JSON & agent rule caches so edited JSON files take effect immediately."""
    from app.agents.dag_planner import load_dependency_templates
    from app.agents.forensic_verifier import load_forensic_policy
    from app.agents.hotspot_rootcause_agent import load_causal_config
    from app.core.json_config import clear_json_config_cache, list_all_json_configs
    from app.security.prompt_guard import _compiled_rule_families, load_adversarial_manifest
    from app.workers.silence_monitor import load_silence_rules

    cleared = clear_json_config_cache()
    for fn in (load_dependency_templates, load_forensic_policy, load_causal_config, load_adversarial_manifest, _compiled_rule_families, load_silence_rules):
        try:
            fn.cache_clear()
        except Exception:
            pass
    return {"reloaded": True, "cleared_entries": cleared, "active_json_files": len(list_all_json_configs())}
