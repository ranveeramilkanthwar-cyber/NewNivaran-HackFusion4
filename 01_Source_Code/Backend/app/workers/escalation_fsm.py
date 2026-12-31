"""Ext 07 — Exactly-Once Hierarchical SLA & Dispute Escalation FSM (Virtual Clock Aware).

Escalation Ladder (strictly one level per trigger, preserving ONE immutable grievance_id):
  L1_DUTY_OFFICER -> L2_SUPERVISOR -> L3_SENIOR_OFFICER -> HUMAN_INTERVENTION_REQUIRED

Invariants:
- Reopening via Citizen Dispute OR missing a level's SLA deadline moves up ONE level
- Reads active V4 Category.escalation_hours ('sup_h|senior_h', e.g., '12|6'; earlier default '24|12')
- Preserves original submission_date (overall age NEVER resets), original_sla_due_at,
  all prior evidence, all previous deadlines, and reasons
- Deterministic trigger_key PK in EscalationEvent ensures every trigger is processed EXACTLY ONCE
- When Senior Officer misses deadline -> flags HUMAN_INTERVENTION_REQUIRED and stops further auto-escalations
"""
from __future__ import annotations

from datetime import datetime, timedelta
import hashlib
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.api.common import add_simulated_notification
from app.core.clock import clock
from app.core.json_config import load_json_config
from app.db.models import Category, EscalationEvent, Grievance, OfficerUser
from app.db.repository import append_audit_log
from app.policy.live_engine import parse_escalation_hours


def _load_escalation_ladder() -> tuple[str, ...]:
    cfg = load_json_config("escalation_config.json", {})
    rows = cfg.get("ladder") if isinstance(cfg, dict) else None
    if isinstance(rows, list) and rows:
        return tuple(str(r["level"]) for r in rows if isinstance(r, dict) and r.get("level"))
    return ("L1_DUTY_OFFICER", "L2_SUPERVISOR", "L3_SENIOR_OFFICER", "HUMAN_INTERVENTION_REQUIRED")


ESCALATION_LADDER = _load_escalation_ladder()


def _naive(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=None) if dt.tzinfo else dt


async def _resolve_owner_for_level(session: AsyncSession, grievance: Grievance, level: str) -> str:
    if level == "L2_SUPERVISOR":
        sup = (await session.execute(select(OfficerUser).where(OfficerUser.role == "SUPERVISOR", OfficerUser.is_active == True))).scalars().first()  # noqa: E712
        return sup.full_name if sup else "District Grievance Supervisor (L2)"
    if level == "L3_SENIOR_OFFICER":
        sen = (await session.execute(select(OfficerUser).where(OfficerUser.role == "NODAL_ADMIN", OfficerUser.is_active == True))).scalars().first()  # noqa: E712
        return sen.full_name if sen else "District Senior Nodal Officer (L3)"
    if level == "HUMAN_INTERVENTION_REQUIRED":
        return "District Collector / Emergency Human Intervention Desk"
    return grievance.assigned_officer or "Department Duty Officer (L1)"


async def _get_escalation_windows(session: AsyncSession, grievance: Grievance) -> tuple[int, int]:
    if grievance.category_id:
        cat = await session.get(Category, grievance.category_id)
        if cat is not None:
            return parse_escalation_hours(cat.escalation_hours)
    return (24, 12)


async def escalate_grievance_once(
    session: AsyncSession,
    grievance: Grievance,
    *,
    trigger_type: str,
    reason: str,
    trigger_nonce: str | None = None,
) -> dict[str, Any]:
    """Advance grievance up one escalation level with strict exactly-once idempotency."""
    now = clock.now()
    curr_level = grievance.escalation_level or "L1_DUTY_OFFICER"
    if curr_level not in ESCALATION_LADDER:
        curr_level = "L1_DUTY_OFFICER"

    if curr_level == "HUMAN_INTERVENTION_REQUIRED":
        return {
            "escalated": False,
            "already_at_top": True,
            "grievance_id": grievance.grievance_id,
            "escalation_level": curr_level,
            "human_intervention_flagged": True,
        }

    prev_deadline = _naive(grievance.active_level_due_at) or _naive(grievance.sla_due_at)
    if grievance.original_sla_due_at is None and grievance.sla_due_at is not None:
        grievance.original_sla_due_at = grievance.sla_due_at

    # Deterministic idempotency key so the same trigger (e.g. missed L2 deadline) fires EXACTLY ONCE!
    ref_token = trigger_nonce or (prev_deadline.isoformat() if prev_deadline else "OPEN")
    trig_key = f"ESC-{hashlib.sha256(f'{grievance.grievance_id}:{curr_level}:{trigger_type}:{ref_token}'.encode()).hexdigest()[:24]}"

    existing_ev = await session.get(EscalationEvent, trig_key)
    if existing_ev is not None:
        return {
            "escalated": False,
            "skipped_duplicate_trigger": True,
            "trigger_key": trig_key,
            "grievance_id": grievance.grievance_id,
            "escalation_level": grievance.escalation_level,
        }

    curr_idx = ESCALATION_LADDER.index(curr_level)
    next_level = ESCALATION_LADDER[min(curr_idx + 1, len(ESCALATION_LADDER) - 1)]
    sup_h, sen_h = await _get_escalation_windows(session, grievance)

    if next_level == "L2_SUPERVISOR":
        next_deadline = now + timedelta(hours=sup_h)
        window_note = f"{sup_h}h supervisor SLA"
    elif next_level == "L3_SENIOR_OFFICER":
        next_deadline = now + timedelta(hours=sen_h)
        window_note = f"{sen_h}h senior officer SLA"
    else:
        next_deadline = None
        window_note = "top-level deadline missed -> mandatory human intervention"

    new_owner = await _resolve_owner_for_level(session, grievance, next_level)
    sub_dt = _naive(grievance.submission_date) or now
    orig_age_hours = round(max(0.0, (now - sub_dt).total_seconds() / 3600.0), 2)

    grievance.escalation_level = next_level
    grievance.assigned_officer = new_owner
    grievance.active_level_due_at = next_deadline
    if trigger_type == "DISPUTE":
        grievance.status = "Disputed"
        grievance.ai_auto_closed = False
        grievance.resolution_actor = "NOT_RESOLVED"
    if next_level == "HUMAN_INTERVENTION_REQUIRED":
        grievance.human_intervention_flagged = True
        if grievance.status in {"Resolved", "Closed"}:
            grievance.status = "Policy Held"
    session.add(grievance)

    ev = EscalationEvent(
        trigger_key=trig_key,
        grievance_id=grievance.grievance_id,
        from_level=curr_level,
        to_level=next_level,
        trigger_type=trigger_type,
        reason=reason,
        new_owner=new_owner,
        prev_deadline_at=prev_deadline,
        new_deadline_at=next_deadline,
        original_age_hours=orig_age_hours,
        triggered_at=now,
    )
    session.add(ev)

    add_simulated_notification(
        session,
        grievance=grievance,
        channel="EMAIL",
        subject=f"Escalation ({curr_level} -> {next_level}): {grievance.grievance_id}",
        message_preview=(
            f"Assigned to {new_owner} ({window_note}). Reason: {reason}. "
            f"Original case age: {orig_age_hours}h (submitted {sub_dt.isoformat()})."
        ),
    )
    await append_audit_log(
        session,
        grievance_id=grievance.grievance_id,
        actor="AI_SYSTEM" if trigger_type == "SLA_BREACH" else "CITIZEN",
        agent_or_officer_name="EscalationLadderFSM",
        action_type=f"ESCALATED_TO_{next_level}",
        policy_rule_applied=f"EXT07_{trigger_type}_LADDER",
        reasoning=(
            f"Escalated {grievance.grievance_id} from {curr_level} to {next_level} ({new_owner}) due to {trigger_type}: {reason}. "
            f"Window: {window_note}. Preserved original age={orig_age_hours}h & prior deadline={prev_deadline}."
        ),
    )
    await session.flush()

    return {
        "escalated": True,
        "skipped_duplicate_trigger": False,
        "trigger_key": trig_key,
        "grievance_id": grievance.grievance_id,
        "from_level": curr_level,
        "to_level": next_level,
        "new_owner": new_owner,
        "window_hours": sup_h if next_level == "L2_SUPERVISOR" else (sen_h if next_level == "L3_SENIOR_OFFICER" else None),
        "prev_deadline_at": prev_deadline.isoformat() if prev_deadline else None,
        "new_deadline_at": next_deadline.isoformat() if next_deadline else None,
        "original_age_hours": orig_age_hours,
        "human_intervention_flagged": bool(grievance.human_intervention_flagged),
    }


async def sweep_overdue_escalations(session: AsyncSession, grievance_id: str | None = None) -> dict[str, Any]:
    """Check all open/disputed live cases against clock.now() and escalate overdue deadlines once."""
    now = clock.now()
    stmt = select(Grievance).where(
        Grievance.data_origin == "LIVE_SUBMISSION",
        Grievance.status != "Closed",
        Grievance.escalation_level != "HUMAN_INTERVENTION_REQUIRED",
    )
    if grievance_id:
        stmt = stmt.where(Grievance.grievance_id == grievance_id)
    cases = list((await session.execute(stmt)).scalars().all())

    escalations: list[dict[str, Any]] = []
    for g in cases:
        due = _naive(g.active_level_due_at) if g.escalation_level != "L1_DUTY_OFFICER" else (_naive(g.active_level_due_at) or _naive(g.sla_due_at))
        if due is None or now <= due:
            continue
        res = await escalate_grievance_once(
            session,
            g,
            trigger_type="SLA_BREACH",
            reason=f"Missed {g.escalation_level} deadline ({due.isoformat()}) as of {now.isoformat()}",
        )
        if res.get("escalated"):
            escalations.append(res)

    if escalations:
        await session.commit()

    return {
        "checked_cases": len(cases),
        "escalations_triggered": escalations,
        "clock": clock.snapshot(),
    }


async def build_unified_escalation_timeline(session: AsyncSession, grievance_id: str) -> dict[str, Any]:
    """Return complete single-ID timeline: original age, original deadline, all escalation tiers & reasons."""
    g = await session.get(Grievance, grievance_id)
    if g is None:
        return {"error": "not_found"}
    events = list(
        (await session.execute(select(EscalationEvent).where(EscalationEvent.grievance_id == grievance_id).order_by(EscalationEvent.triggered_at.asc()))).scalars().all()
    )
    now = clock.now()
    sub_dt = _naive(g.submission_date) or now
    age_h = round(max(0.0, (now - sub_dt).total_seconds() / 3600.0), 2)
    sup_h, sen_h = await _get_escalation_windows(session, g)

    return {
        "grievance_id": g.grievance_id,
        "status": g.status,
        "policy_version": g.policy_version,
        "escalation_level": g.escalation_level,
        "assigned_officer": g.assigned_officer,
        "human_intervention_flagged": bool(g.human_intervention_flagged),
        "original_submission_date": sub_dt.isoformat(),
        "original_age_hours": age_h,
        "original_sla_due_at": (_naive(g.original_sla_due_at) or _naive(g.sla_due_at)).isoformat() if (g.original_sla_due_at or g.sla_due_at) else None,
        "current_sla_due_at": _naive(g.sla_due_at).isoformat() if g.sla_due_at else None,
        "active_level_due_at": _naive(g.active_level_due_at).isoformat() if g.active_level_due_at else None,
        "escalation_windows_hours": {"supervisor": sup_h, "senior_officer": sen_h},
        "clock": clock.snapshot(),
        "escalation_history": [
            {
                "trigger_key": ev.trigger_key,
                "from_level": ev.from_level,
                "to_level": ev.to_level,
                "trigger_type": ev.trigger_type,
                "reason": ev.reason,
                "new_owner": ev.new_owner,
                "prev_deadline_at": _naive(ev.prev_deadline_at).isoformat() if ev.prev_deadline_at else None,
                "new_deadline_at": _naive(ev.new_deadline_at).isoformat() if ev.new_deadline_at else None,
                "original_age_hours": ev.original_age_hours,
                "triggered_at": _naive(ev.triggered_at).isoformat() if ev.triggered_at else None,
            }
            for ev in events
        ],
    }
