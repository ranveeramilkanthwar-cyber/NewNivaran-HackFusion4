"""Ext 03 — Multi-Department Dependency DAG Planner & Hand-Off Ping-Pong Circuit Breaker.

Implements:
- Compound grievance decomposition from app/policy/dependency_rules.json (parallel + blocked tasks)
- Automatic BLOCKED -> READY promotion when prerequisite tasks reach COMPLETED
- Cryptographic SHA-256 progress-fingerprint detection of unchanged A -> B -> A (or any cycle)
  department transfers, stopping the loop and escalating ownership to Senior Officer
- Hard parent grievance closure guard: grievance MUST remain open until all required tasks complete
"""
from __future__ import annotations

from datetime import timedelta
from functools import lru_cache
import hashlib
import json
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.config import BASE_DIR
from app.core.clock import clock
from app.db.models import Department, Grievance, GrievanceTask, OfficerUser, TaskTransferLog
from app.db.repository import append_audit_log

_DEP_RULES_PATH = BASE_DIR / "app" / "policy" / "dependency_rules.json"


@lru_cache(maxsize=1)
def load_dependency_templates() -> list[dict[str, Any]]:
    try:
        return list(json.loads(_DEP_RULES_PATH.read_text(encoding="utf-8")).get("templates", []))
    except Exception:
        return []


def compute_progress_fingerprint(task: GrievanceTask) -> str:
    """Canonical SHA-256 hash of real field progress on a task (ignores department ownership changes)."""
    payload = {
        "status": task.status if task.status != "LOOP_ESCALATED" else "READY",
        "progress_notes": (task.progress_notes or "").strip(),
        "evidence_keys": sorted(json.loads(task.evidence_keys_json or "[]")),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:24]


def detect_compound_template(text: str) -> dict[str, Any] | None:
    low = (text or "").lower()
    best: tuple[int, dict[str, Any]] | None = None
    for tmpl in load_dependency_templates():
        groups = tmpl.get("match_groups", [])
        hits = sum(1 for g in groups if any(kw in low for kw in g))
        if hits >= int(tmpl.get("min_groups_matched", 2)):
            if best is None or hits > best[0]:
                best = (hits, tmpl)
    return best[1] if best else None


async def _pick_existing_dept(session: AsyncSession, preferred: list[str], fallback: str = "D001") -> Department | None:
    for did in preferred:
        d = await session.get(Department, did)
        if d is not None:
            return d
    return await session.get(Department, fallback)


async def _find_senior_officer(session: AsyncSession) -> OfficerUser | None:
    for role in ("NODAL_ADMIN", "SUPERVISOR"):
        row = (await session.execute(select(OfficerUser).where(OfficerUser.role == role, OfficerUser.is_active == True))).scalars().first()  # noqa: E712
        if row is not None:
            return row
    return (await session.execute(select(OfficerUser))).scalars().first()


async def create_linked_tasks_for_grievance(
    session: AsyncSession,
    grievance: Grievance,
    *,
    template_id: str | None = None,
    custom_tasks: list[dict[str, Any]] | None = None,
    actor_name: str = "MultiDeptDAGPlanner",
) -> list[GrievanceTask]:
    """Create linked parallel & dependent tasks under one grievance_id."""
    existing = list(
        (await session.execute(select(GrievanceTask).where(GrievanceTask.grievance_id == grievance.grievance_id))).scalars().all()
    )
    if existing and not custom_tasks:
        return existing

    specs: list[dict[str, Any]] = []
    if custom_tasks:
        specs = custom_tasks
    else:
        tmpl = None
        if template_id:
            tmpl = next((t for t in load_dependency_templates() if t.get("template_id") == template_id), None)
        if tmpl is None:
            tmpl = detect_compound_template(grievance.complaint_text)
        if tmpl is None:
            tmpl = load_dependency_templates()[0] if load_dependency_templates() else None
        if tmpl:
            specs = list(tmpl.get("tasks", []))

    now = clock.now()
    created: list[GrievanceTask] = []
    code_to_id: dict[str, str] = {}

    # Pass 1: allocate tasks and map T1/T2/T3 codes -> concrete task_ids
    for idx, spec in enumerate(specs, start=1):
        code = str(spec.get("code") or f"T{idx}").upper()
        pref = spec.get("preferred_departments") or ([spec["department_id"]] if spec.get("department_id") else [grievance.department_id or "D001"])
        dept = await _pick_existing_dept(session, list(pref), fallback=grievance.department_id or "D001")
        did = dept.department_id if dept else (grievance.department_id or "D001")
        dname = dept.department_name if dept else did
        sla_days = max(1, int(spec.get("sla_days", 2)))

        t = GrievanceTask(
            grievance_id=grievance.grievance_id,
            task_code=code,
            department_id=did,
            owner_role="DEPT_OFFICER",
            assigned_officer_id=f"OFF-{did}",
            assigned_officer_name=f"{dname} - Duty Officer (Demo)",
            title=str(spec.get("title") or f"Department task {code}"),
            status="READY",
            depends_on_json="[]",
            deadline_at=now + timedelta(days=sla_days),
            required=bool(spec.get("required", True)),
            created_at=now,
            updated_at=now,
        )
        t.progress_fingerprint = compute_progress_fingerprint(t)
        code_to_id[code] = t.task_id
        created.append(t)

    # Pass 2: resolve dependency codes to concrete task_ids and mark dependent tasks BLOCKED
    for t, spec in zip(created, specs):
        raw_deps = spec.get("depends_on") or []
        dep_ids = [code_to_id.get(str(d).upper(), str(d)) for d in raw_deps]
        t.depends_on_json = json.dumps(dep_ids)
        t.status = "BLOCKED" if dep_ids else "READY"
        t.progress_fingerprint = compute_progress_fingerprint(t)
        session.add(t)

    await session.flush()
    await append_audit_log(
        session,
        grievance_id=grievance.grievance_id,
        actor="AI_SYSTEM",
        agent_or_officer_name=actor_name,
        action_type="DAG_TASKS_CREATED",
        policy_rule_applied="MULTI_DEPT_DEPENDENCY_DAG",
        reasoning=(
            f"Created {len(created)} linked task(s): "
            + ", ".join(f"{t.task_code}[{t.department_id}:{t.status}]" for t in created)
        ),
    )
    return created


async def serialize_grievance_dag(session: AsyncSession, grievance_id: str) -> dict[str, Any]:
    tasks = list(
        (await session.execute(select(GrievanceTask).where(GrievanceTask.grievance_id == grievance_id).order_by(GrievanceTask.task_code.asc()))).scalars().all()
    )
    transfers = list(
        (await session.execute(select(TaskTransferLog).where(TaskTransferLog.grievance_id == grievance_id).order_by(TaskTransferLog.created_at.asc()))).scalars().all()
    )
    depts = {d.department_id: d.department_name for d in (await session.execute(select(Department))).scalars().all()}
    id_to_code = {t.task_id: t.task_code for t in tasks}

    items = []
    for t in tasks:
        deps = json.loads(t.depends_on_json or "[]")
        items.append({
            "task_id": t.task_id,
            "task_code": t.task_code,
            "grievance_id": t.grievance_id,
            "department_id": t.department_id,
            "department_name": depts.get(t.department_id, t.department_id),
            "owner_role": t.owner_role,
            "assigned_officer_id": t.assigned_officer_id,
            "assigned_officer_name": t.assigned_officer_name,
            "title": t.title,
            "status": t.status,
            "can_start_now": t.status in {"READY", "IN_PROGRESS"},
            "depends_on": deps,
            "depends_on_codes": [id_to_code.get(d, d) for d in deps],
            "deadline_at": t.deadline_at.isoformat() if t.deadline_at else None,
            "progress_notes": t.progress_notes,
            "progress_fingerprint": t.progress_fingerprint,
            "transfer_count": t.transfer_count,
            "loop_locked": bool(t.loop_locked),
            "required": bool(t.required),
        })

    required_tasks = [t for t in tasks if t.required]
    all_required_done = (len(required_tasks) == 0) or all(t.status == "COMPLETED" for t in required_tasks)
    return {
        "grievance_id": grievance_id,
        "task_count": len(items),
        "all_required_completed": all_required_done,
        "grievance_can_close": all_required_done,
        "tasks": items,
        "transfer_history": [
            {
                "transfer_id": tr.transfer_id,
                "task_id": tr.task_id,
                "task_code": id_to_code.get(tr.task_id, tr.task_id),
                "from_dept_id": tr.from_dept_id,
                "from_dept_name": depts.get(tr.from_dept_id, tr.from_dept_id),
                "to_dept_id": tr.to_dept_id,
                "to_dept_name": depts.get(tr.to_dept_id, tr.to_dept_id),
                "transferred_by": tr.transferred_by,
                "reason": tr.reason,
                "state_fingerprint": tr.state_fingerprint,
                "loop_detected": bool(tr.loop_detected),
                "timestamp": tr.created_at.isoformat() if tr.created_at else None,
            }
            for tr in transfers
        ],
    }


async def update_task_status_and_unlock(
    session: AsyncSession,
    task: GrievanceTask,
    *,
    new_status: str,
    progress_notes: str | None = None,
    evidence_key: str | None = None,
    actor_name: str = "Officer",
) -> dict[str, Any]:
    """Update task progress/status and automatically promote dependent BLOCKED tasks -> READY."""
    target = new_status.strip().upper()
    if target not in {"READY", "IN_PROGRESS", "COMPLETED"}:
        raise ValueError(f"Unsupported task status '{new_status}'.")
    if task.status == "BLOCKED" and target in {"IN_PROGRESS", "COMPLETED"}:
        raise PermissionError("Task is BLOCKED waiting on prerequisite department task(s).")

    now = clock.now()
    task.status = target
    if progress_notes is not None and progress_notes.strip():
        task.progress_notes = progress_notes.strip()
    if evidence_key:
        evs = json.loads(task.evidence_keys_json or "[]")
        if evidence_key not in evs:
            evs.append(evidence_key)
        task.evidence_keys_json = json.dumps(evs)
    task.progress_fingerprint = compute_progress_fingerprint(task)
    task.updated_at = now
    session.add(task)
    await session.flush()

    unlocked_codes: list[str] = []
    if target == "COMPLETED":
        siblings = list(
            (await session.execute(select(GrievanceTask).where(GrievanceTask.grievance_id == task.grievance_id))).scalars().all()
        )
        done_ids = {s.task_id for s in siblings if s.status == "COMPLETED"}
        for s in siblings:
            if s.status != "BLOCKED":
                continue
            deps = json.loads(s.depends_on_json or "[]")
            if deps and all(d in done_ids for d in deps):
                s.status = "READY"
                s.updated_at = now
                s.progress_fingerprint = compute_progress_fingerprint(s)
                session.add(s)
                unlocked_codes.append(s.task_code)

    await append_audit_log(
        session,
        grievance_id=task.grievance_id,
        actor="HUMAN_OFFICER",
        agent_or_officer_name=actor_name,
        action_type="DAG_TASK_STATUS_UPDATED",
        policy_rule_applied="MULTI_DEPT_DEPENDENCY_UNLOCK",
        reasoning=(
            f"Task {task.task_code} ({task.department_id}) -> {target}. "
            + (f"Auto-unlocked dependent task(s): {', '.join(unlocked_codes)}." if unlocked_codes else "No new unlocks.")
        ),
    )
    return {"task_id": task.task_id, "task_code": task.task_code, "status": task.status, "unlocked_tasks": unlocked_codes}


async def transfer_task_with_loop_guard(
    session: AsyncSession,
    task: GrievanceTask,
    *,
    to_department_id: str,
    reason: str,
    actor_name: str,
) -> dict[str, Any]:
    """Transfer task across departments; halts A->B->A (or any cycle) with unchanged progress fingerprint."""
    to_dept = await session.get(Department, to_department_id.strip().upper())
    if to_dept is None:
        raise ValueError(f"Unknown target department '{to_department_id}'.")
    if task.loop_locked:
        return {
            "loop_stopped": True,
            "already_locked": True,
            "task_id": task.task_id,
            "accountable_owner": task.assigned_officer_name,
            "owner_role": task.owner_role,
            "message": "Transfers remain locked under Senior Officer arbitration.",
        }

    now = clock.now()
    from_dept_id = task.department_id
    curr_fp = compute_progress_fingerprint(task)

    prior_logs = list(
        (await session.execute(select(TaskTransferLog).where(TaskTransferLog.task_id == task.task_id).order_by(TaskTransferLog.created_at.asc()))).scalars().all()
    )
    # Detect unchanged cycle: returning to a department that already transferred away at the same progress fingerprint
    unchanged_cycle = any(
        tr.state_fingerprint == curr_fp and (tr.from_dept_id == to_dept.department_id or (tr.from_dept_id == from_dept_id and tr.to_dept_id == to_dept.department_id))
        for tr in prior_logs
    )

    if unchanged_cycle:
        senior = await _find_senior_officer(session)
        senior_id = senior.user_id if senior else "Officer1"
        senior_name = senior.full_name if senior else "District Senior Nodal Officer"
        task.loop_locked = True
        task.status = "LOOP_ESCALATED"
        task.owner_role = "SENIOR_OFFICER"
        task.assigned_officer_id = senior_id
        task.assigned_officer_name = senior_name
        task.transfer_count += 1
        task.updated_at = now
        session.add(task)

        session.add(TaskTransferLog(
            task_id=task.task_id,
            grievance_id=task.grievance_id,
            from_dept_id=from_dept_id,
            to_dept_id=to_dept.department_id,
            transferred_by=actor_name,
            reason=f"BLOCKED LOOP ({from_dept_id}->{to_dept.department_id} unchanged): {reason}",
            state_fingerprint=curr_fp,
            loop_detected=True,
            created_at=now,
        ))
        await append_audit_log(
            session,
            grievance_id=task.grievance_id,
            actor="AI_SYSTEM",
            agent_or_officer_name="HandoffLoopCircuitBreaker",
            action_type="HANDOFF_LOOP_STOPPED",
            policy_rule_applied="PING_PONG_CIRCUIT_BREAKER",
            reasoning=(
                f"Detected unchanged hand-off loop on task {task.task_code} ({from_dept_id} -> {to_dept.department_id}, "
                f"fingerprint={curr_fp}). Transfers stopped; responsibility assigned to Senior Officer ({senior_name})."
            ),
        )
        return {
            "loop_stopped": True,
            "already_locked": False,
            "task_id": task.task_id,
            "task_code": task.task_code,
            "status": task.status,
            "loop_locked": True,
            "accountable_owner": senior_name,
            "accountable_officer_id": senior_id,
            "owner_role": "SENIOR_OFFICER",
            "state_fingerprint": curr_fp,
            "message": f"Hand-off loop stopped! Senior Officer ({senior_name}) has taken ownership.",
        }

    # Normal valid transfer
    task.department_id = to_dept.department_id
    task.assigned_officer_id = f"OFF-{to_dept.department_id}"
    task.assigned_officer_name = f"{to_dept.department_name} - Duty Officer (Demo)"
    task.transfer_count += 1
    task.updated_at = now
    session.add(task)

    session.add(TaskTransferLog(
        task_id=task.task_id,
        grievance_id=task.grievance_id,
        from_dept_id=from_dept_id,
        to_dept_id=to_dept.department_id,
        transferred_by=actor_name,
        reason=reason or "Department hand-off",
        state_fingerprint=curr_fp,
        loop_detected=False,
        created_at=now,
    ))
    await append_audit_log(
        session,
        grievance_id=task.grievance_id,
        actor="HUMAN_OFFICER",
        agent_or_officer_name=actor_name,
        action_type="DAG_TASK_TRANSFERRED",
        policy_rule_applied="TRACKED_DEPT_HANDOFF",
        reasoning=f"Transferred task {task.task_code} from {from_dept_id} to {to_dept.department_id} (fp={curr_fp}). Reason: {reason}",
    )
    return {
        "loop_stopped": False,
        "task_id": task.task_id,
        "task_code": task.task_code,
        "from_department_id": from_dept_id,
        "to_department_id": to_dept.department_id,
        "accountable_owner": task.assigned_officer_name,
        "state_fingerprint": curr_fp,
    }


async def assert_all_required_tasks_complete(session: AsyncSession, grievance_id: str) -> tuple[bool, list[str]]:
    """Return (can_close, pending_task_codes) enforcing grievance stays open until all tasks finish."""
    tasks = list(
        (await session.execute(select(GrievanceTask).where(GrievanceTask.grievance_id == grievance_id, GrievanceTask.required == True))).scalars().all()  # noqa: E712
    )
    pending = [f"{t.task_code}({t.department_id}:{t.status})" for t in tasks if t.status != "COMPLETED"]
    return (len(pending) == 0, pending)
