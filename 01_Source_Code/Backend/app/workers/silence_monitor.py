"""Ext 05 — Silent Citizen Monitor & Anti-Silent-Consent Policy Engine.

Invariants:
- Save unfinished reports cleanly (CitizenDraft + client IndexedDB Outbox)
- If a citizen reply is missing (either missing intake fields or missing post-repair confirmation):
    * T+24h -> Reminder #1 logged & sent
    * T+48h -> Reminder #2 logged & sent; urgent/sensitive cases immediately flagged URGENT_HUMAN_ATTENTION
    * T+72h -> Resolution confirmation enters UNCONFIRMED_SILENT_HOLD (NEVER closed!)
- Silence NEVER counts as agreement that a problem is fixed.
"""
from __future__ import annotations

from functools import lru_cache
import json
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.api.common import add_simulated_notification
from app.config import BASE_DIR
from app.core.clock import clock
from app.db.models import CitizenFollowUp, Grievance
from app.db.repository import append_audit_log

_SILENCE_RULES_PATH = BASE_DIR / "app" / "policy" / "silence_rules.json"


@lru_cache(maxsize=1)
def load_silence_rules() -> dict[str, Any]:
    try:
        return json.loads(_SILENCE_RULES_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {
            "silence_counts_as_agreement": False,
            "reminder_1_hours": 24,
            "reminder_2_hours": 48,
            "silent_hold_hours": 72,
            "urgent_human_flag_hours": 48,
            "urgent_priorities": ["HIGH", "CRITICAL"],
        }


async def ensure_followup_tracker(
    session: AsyncSession,
    grievance: Grievance,
    *,
    kind: str,
    missing_fields: list[dict[str, Any]] | None = None,
) -> CitizenFollowUp:
    existing = (
        await session.execute(
            select(CitizenFollowUp).where(
                CitizenFollowUp.grievance_id == grievance.grievance_id,
                CitizenFollowUp.kind == kind,
                CitizenFollowUp.status != "ANSWERED",
            )
        )
    ).scalars().first()
    if existing is not None:
        return existing

    rules = load_silence_rules()
    urgent_prios = set(rules.get("urgent_priorities", ["HIGH", "CRITICAL"]))
    fup = CitizenFollowUp(
        grievance_id=grievance.grievance_id,
        kind=kind,
        status="WAITING",
        is_urgent=bool(grievance.sensitive or (grievance.priority or "").upper() in urgent_prios),
        missing_fields_json=json.dumps(missing_fields or [], ensure_ascii=False),
        reminders_sent=0,
        requested_at=clock.now(),
    )
    session.add(fup)
    await session.flush()
    return fup


async def sweep_silent_citizens(session: AsyncSession, grievance_id: str | None = None) -> dict[str, Any]:
    """Evaluate pending CitizenFollowUp rows against clock.now() and fire reminders/human flags."""
    rules = load_silence_rules()
    r1_h = float(rules.get("reminder_1_hours", 24))
    r2_h = float(rules.get("reminder_2_hours", 48))
    hold_h = float(rules.get("silent_hold_hours", 72))
    now = clock.now()

    stmt = select(CitizenFollowUp).where(CitizenFollowUp.status != "ANSWERED")
    if grievance_id:
        stmt = stmt.where(CitizenFollowUp.grievance_id == grievance_id)
    followups = list((await session.execute(stmt)).scalars().all())

    actions_taken: list[dict[str, Any]] = []
    for fup in followups:
        g = await session.get(Grievance, fup.grievance_id)
        if g is None or g.status == "Closed":
            continue
        req_dt = fup.requested_at.replace(tzinfo=None) if fup.requested_at.tzinfo else fup.requested_at
        elapsed_h = max(0.0, (now - req_dt).total_seconds() / 3600.0)

        # Stage 1: Reminder #1 at >= 24h
        if elapsed_h >= r1_h and fup.reminders_sent < 1:
            fup.reminders_sent = 1
            fup.status = "REMINDER_1"
            fup.last_reminder_at = now
            session.add(fup)
            add_simulated_notification(
                session,
                grievance=g,
                channel="WHATSAPP",
                subject=f"Friendly Reminder: Reply Needed for {g.grievance_id}",
                message_preview=(
                    f"We are awaiting your {'missing details' if fup.kind == 'MISSING_FIELDS' else 'resolution confirmation'} "
                    f"on {g.grievance_id}. Your case will NOT be closed without your explicit confirmation."
                ),
            )
            await append_audit_log(
                session,
                grievance_id=g.grievance_id,
                actor="AI_SYSTEM",
                agent_or_officer_name="SilentCitizenMonitor",
                action_type="CITIZEN_SILENCE_REMINDER_1",
                policy_rule_applied="SILENCE_NEVER_CONSENT",
                reasoning=f"No citizen reply after {elapsed_h:.1f}h ({fup.kind}); sent Reminder #1. Silence does not close the case.",
            )
            actions_taken.append({"grievance_id": g.grievance_id, "followup_id": fup.followup_id, "action": "REMINDER_1", "elapsed_hours": round(elapsed_h, 1)})

        # Stage 2: Reminder #2 + Urgent Human Attention Flag at >= 48h
        if elapsed_h >= r2_h and fup.reminders_sent < 2:
            fup.reminders_sent = 2
            fup.last_reminder_at = now
            if fup.is_urgent:
                fup.status = "URGENT_HUMAN_ATTENTION"
                g.human_intervention_flagged = True
                session.add(g)
            else:
                fup.status = "REMINDER_2"
            session.add(fup)
            add_simulated_notification(
                session,
                grievance=g,
                channel="WHATSAPP",
                subject=f"Second Reminder: Action Pending on {g.grievance_id}",
                message_preview=(
                    f"Second reminder for {g.grievance_id}. "
                    + ("Urgent case has been flagged for human officer attention." if fup.is_urgent else "Please confirm when ready.")
                ),
            )
            await append_audit_log(
                session,
                grievance_id=g.grievance_id,
                actor="AI_SYSTEM",
                agent_or_officer_name="SilentCitizenMonitor",
                action_type="URGENT_SILENT_HUMAN_FLAG" if fup.is_urgent else "CITIZEN_SILENCE_REMINDER_2",
                policy_rule_applied="SILENCE_NEVER_CONSENT",
                reasoning=(
                    f"No citizen reply after {elapsed_h:.1f}h ({fup.kind}). Sent Reminder #2"
                    + ("; flagged urgent case for immediate human officer review." if fup.is_urgent else ".")
                ),
            )
            actions_taken.append({"grievance_id": g.grievance_id, "followup_id": fup.followup_id, "action": fup.status, "elapsed_hours": round(elapsed_h, 1)})

        # Stage 3: T+72h Silence on Resolution Confirmation -> UNCONFIRMED_SILENT_HOLD (NEVER Closed!)
        if elapsed_h >= hold_h and fup.status not in {"UNCONFIRMED_SILENT_HOLD", "URGENT_HUMAN_ATTENTION"}:
            fup.status = "URGENT_HUMAN_ATTENTION" if fup.is_urgent else "UNCONFIRMED_SILENT_HOLD"
            g.human_intervention_flagged = True
            # Explicitly guarantee status is NOT Closed due to silence!
            if g.status == "Closed":
                g.status = "Resolved"
            session.add(g)
            session.add(fup)
            await append_audit_log(
                session,
                grievance_id=g.grievance_id,
                actor="AI_SYSTEM",
                agent_or_officer_name="SilentCitizenMonitor",
                action_type="SILENCE_HOLD_NON_CONSENT",
                policy_rule_applied="SILENCE_NEVER_COUNTS_AS_AGREEMENT",
                reasoning=(
                    f"Citizen remained unresponsive for {elapsed_h:.1f}h on {fup.kind}. "
                    "Ticket held in UNCONFIRMED_SILENT_HOLD for human verification — silence NEVER counts as agreement that the problem is fixed."
                ),
            )
            actions_taken.append({
                "grievance_id": g.grievance_id,
                "followup_id": fup.followup_id,
                "action": fup.status,
                "silence_closed_case": False,
                "elapsed_hours": round(elapsed_h, 1),
            })

    if actions_taken:
        await session.commit()

    return {
        "checked_followups": len(followups),
        "actions_taken": actions_taken,
        "silence_counts_as_agreement": False,
        "clock_now": now.isoformat() + "Z",
    }
