"""Idempotent CSV database seeder loading the 3 configured district civic datasets."""

from __future__ import annotations

import asyncio
import csv
from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import sys

import h3
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

# Allow running directly as `python scripts/seed_database.py` from project root.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import settings
from app.db.models import (
    AuditLog,
    Category,
    Department,
    Grievance,
    IncidentGroup,
    OfficerUser,
)
from app.db.repository import append_audit_log
from app.db.session import async_session_factory, init_db
from app.security.auth import hash_password, verify_password

# Geographic centroids for the 16 Nanded district talukas listed in department_directory.csv.
TALUKA_COORDS: dict[str, tuple[float, float]] = {
    "Nanded": (19.1383, 77.3210),
    "Ardhapur": (19.2869, 77.3812),
    "Mudkhed": (19.1670, 77.5150),
    "Bhokar": (19.2167, 77.6667),
    "Biloli": (18.7700, 77.7300),
    "Degloor": (18.5494, 77.5758),
    "Kandhar": (18.8800, 77.2000),
    "Loha": (18.9667, 77.1000),
    "Naigaon": (18.8560, 77.4500),
    "Hadgaon": (19.4950, 77.6670),
    "Kinwat": (19.6330, 78.2000),
    "Mahur": (19.8320, 77.9150),
    "Dharmabad": (18.8980, 77.8480),
    "Umri": (19.0480, 77.6740),
    "Himayatnagar": (19.3730, 77.8930),
    "Mukhed": (18.7040, 77.3670),
}

_DEMO_OFFICERS: tuple[dict[str, object], ...] = (
    {
        "user_id": "Officer1",
        "email": "officer1@nanded.demo",
        "full_name": "Chief District Officer",
        "role": "SUPERVISOR",
        "department_id": "D020",
        "can_unmask_pii": True,
    },
    {
        "user_id": "OFF-D001",
        "email": "pwd.officer@nanded.demo",
        "full_name": "PWD Duty Officer",
        "role": "DEPT_OFFICER",
        "department_id": "D001",
        "can_unmask_pii": False,
    },
    {
        "user_id": "OFF-D002",
        "email": "water.officer@nanded.demo",
        "full_name": "Water Supply Officer",
        "role": "DEPT_OFFICER",
        "department_id": "D002",
        "can_unmask_pii": False,
    },
    {
        "user_id": "OFF-D017",
        "email": "women.liaison@nanded.demo",
        "full_name": "District Women Support Liaison",
        "role": "SENSITIVE_LIAISON",
        "department_id": "D017",
        "can_unmask_pii": True,
    },
    {
        "user_id": "OFF-D020",
        "email": "supervisor@nanded.demo",
        "full_name": "District Coordination Supervisor",
        "role": "SUPERVISOR",
        "department_id": "D020",
        "can_unmask_pii": True,
    },
    {
        "user_id": "FW-D001",
        "email": "pwd.field@nanded.demo",
        "full_name": "PWD Road Repair Crew",
        "role": "FIELD_WORKER",
        "department_id": "D001",
        "can_unmask_pii": False,
    },
    {
        "user_id": "FW-D002",
        "email": "water.field@nanded.demo",
        "full_name": "Water Pipeline Field Crew",
        "role": "FIELD_WORKER",
        "department_id": "D002",
        "can_unmask_pii": False,
    },
    {
        "user_id": "FW-D005",
        "email": "power.field@nanded.demo",
        "full_name": "MSEDCL Electrical Field Crew",
        "role": "FIELD_WORKER",
        "department_id": "D005",
        "can_unmask_pii": False,
    },
    {
        "user_id": "FW-D020",
        "email": "district.field@nanded.demo",
        "full_name": "District Rapid Response Field Crew",
        "role": "FIELD_WORKER",
        "department_id": "D020",
        "can_unmask_pii": False,
    },
)


def _to_bool(val: object) -> bool:
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in {"true", "1", "yes"}


def _clean_str(val: object, default: str = "") -> str:
    if val is None:
        return default
    text = str(val).strip()
    return text if text and text.lower() != "nan" else default


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _parse_date(val: object) -> datetime | None:
    text = _clean_str(val)
    if not text:
        return None
    return datetime.strptime(text[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)


def compute_taluka_h3_cell(taluka: str, locality: str = "", resolution: int = 7) -> str:
    """Compute a deterministic H3 hex cell index from taluka centroid and locality offset."""
    base_lat, base_lng = TALUKA_COORDS.get(taluka.strip(), TALUKA_COORDS["Nanded"])
    loc = locality.strip().lower()
    if loc:
        digest = hashlib.md5(loc.encode("utf-8")).digest()
        lat_offset = ((int.from_bytes(digest[0:2], "big") / 65535.0) - 0.5) * 0.016
        lng_offset = ((int.from_bytes(digest[2:4], "big") / 65535.0) - 0.5) * 0.016
        lat, lng = base_lat + lat_offset, base_lng + lng_offset
    else:
        lat, lng = base_lat, base_lng

    if hasattr(h3, "latlng_to_cell"):
        return str(h3.latlng_to_cell(lat, lng, resolution))
    return str(h3.geo_to_h3(lat, lng, resolution))  # pragma: no cover


async def _seed_departments(session: AsyncSession) -> int:
    existing_ids = set((await session.exec(select(Department.department_id))).all())
    rows = _read_csv_rows(settings.DEPARTMENTS_CSV)
    added = 0
    for row in rows:
        dept_id = _clean_str(row.get("department_id"))
        if not dept_id or dept_id in existing_ids:
            continue
        session.add(
            Department(
                department_id=dept_id,
                department_name=_clean_str(row.get("department_name")),
                service_scope=_clean_str(row.get("service_scope")),
                jurisdiction_type=_clean_str(row.get("jurisdiction_type"), "District-wide"),
                jurisdiction_mapping=_clean_str(row.get("jurisdiction_mapping")),
                contact_email_demo=_clean_str(row.get("contact_email_demo")),
                contact_channel=_clean_str(
                    row.get("contact_channel"), "Mock email + mock webhook"
                ),
                mock_webhook_id=_clean_str(row.get("mock_webhook_id")),
                webhook_url=None,
                is_real_contact=_to_bool(row.get("is_real_contact")),
                notes=_clean_str(row.get("notes")),
            )
        )
        added += 1
    await session.flush()
    return added


async def _seed_categories(session: AsyncSession) -> tuple[int, dict[str, str]]:
    existing_cats = list((await session.exec(select(Category))).all())
    existing_ids = {c.category_id for c in existing_cats}
    assignee_map = {c.category_id: c.default_assignee for c in existing_cats}

    rows = _read_csv_rows(settings.CATEGORIES_CSV)
    added = 0
    for row in rows:
        cat_id = _clean_str(row.get("category_id"))
        assignee = _clean_str(row.get("default_assignee"))
        if cat_id:
            assignee_map[cat_id] = assignee
        if not cat_id or cat_id in existing_ids:
            continue
        session.add(
            Category(
                category_id=cat_id,
                category=_clean_str(row.get("category")),
                subcategory=_clean_str(row.get("subcategory")),
                responsible_department_id=_clean_str(row.get("responsible_department_id")),
                responsible_department=_clean_str(row.get("responsible_department")),
                default_assignee=assignee,
                sla_days=int(row.get("sla_days", 5)),
                sensitive=_to_bool(row.get("sensitive")),
                identity_hiding=_to_bool(row.get("identity_hiding")),
                default_priority=_clean_str(row.get("default_priority"), "MEDIUM"),
                auto_resolution_allowed=_to_bool(row.get("auto_resolution_allowed")),
                policy_note=_clean_str(row.get("policy_note")),
            )
        )
        added += 1
    await session.flush()
    return added, assignee_map


_SENSITIVE_DEPTS = {"D009", "D016", "D017", "D018"}


def _all_account_specs() -> list[dict[str, object]]:
    """Named accounts + one Officer and one Field Crew for EVERY department in department_directory.csv."""
    specs = list(_DEMO_OFFICERS)
    taken = {str(s["user_id"]).upper() for s in specs}
    try:
        rows = _read_csv_rows(settings.DEPARTMENTS_CSV)
    except Exception:
        rows = []
    for row in rows:
        did = _clean_str(row.get("department_id"))
        name = _clean_str(row.get("department_name"), did)
        if not did:
            continue
        slug = _clean_str(row.get("contact_email_demo")).split("@")[0].replace("demo-", "") or did.lower()
        sensitive = did in _SENSITIVE_DEPTS
        if f"OFF-{did}" not in taken:
            specs.append({
                "user_id": f"OFF-{did}", "email": f"{slug}.officer@nanded.demo",
                "full_name": f"{name} Officer",
                "role": "SENSITIVE_LIAISON" if sensitive else "DEPT_OFFICER",
                "department_id": did, "can_unmask_pii": sensitive,
            })
        if f"FW-{did}" not in taken:
            specs.append({
                "user_id": f"FW-{did}", "email": f"{slug}.field@nanded.demo",
                "full_name": f"{name} Field Crew", "role": "FIELD_WORKER",
                "department_id": did, "can_unmask_pii": False,
            })
    return specs


async def _seed_officers(session: AsyncSession) -> int:
    import json
    import secrets

    raw_pw = (settings.OFFICER_BOOTSTRAP_PASSWORD or "").strip()
    pw_map: dict[str, str] = {}
    raw_map = (getattr(settings, "OFFICER_ACCOUNT_PASSWORDS_JSON", "") or "").strip()
    if raw_map:
        try:
            loaded = json.loads(raw_map)
            if isinstance(loaded, dict):
                for k, v in loaded.items():
                    ks = str(k).strip()
                    vs = str(v).strip()
                    if ks and vs:
                        pw_map[ks.upper()] = vs
                        pw_map[ks.lower()] = vs
        except Exception:
            pass

    fallback_hash = hash_password(raw_pw) if raw_pw else None
    rows = (await session.exec(select(OfficerUser))).all()
    by_email = {u.email.lower(): u for u in rows}
    by_uid = {u.user_id.upper(): u for u in rows}
    added = 0
    for spec in _all_account_specs():
        uid = str(spec["user_id"])
        email = str(spec["email"])
        acct_pw = pw_map.get(uid.upper()) or pw_map.get(email.lower()) or raw_pw
        row = by_uid.get(uid.upper()) or by_email.get(email.lower())
        if row is not None:
            if acct_pw and not verify_password(acct_pw, row.password_hash):
                row.password_hash = (
                    hash_password(acct_pw)
                    if (acct_pw and acct_pw != raw_pw)
                    else (fallback_hash or hash_password(secrets.token_urlsafe(18)))
                )
            row.email = email
            row.role = str(spec["role"])
            row.department_id = str(spec["department_id"])
            row.can_unmask_pii = bool(spec["can_unmask_pii"])
            row.is_active = True
            session.add(row)
            continue
        pw_hash = (
            hash_password(acct_pw)
            if (acct_pw and acct_pw != raw_pw)
            else (fallback_hash or hash_password(secrets.token_urlsafe(18)))
        )
        session.add(
            OfficerUser(
                user_id=uid,
                email=email,
                full_name=str(spec["full_name"]),
                password_hash=pw_hash,
                role=str(spec["role"]),
                department_id=str(spec["department_id"]),
                allowed_talukas="ALL",
                can_unmask_pii=bool(spec["can_unmask_pii"]),
                is_active=True,
            )
        )
        added += 1
    await session.flush()
    return added


def _initial_sla_risk(
    status: str,
    submission_date: datetime,
    resolution_date: datetime | None,
    sla_days: int,
    priority: str,
) -> tuple[float, str, str | None]:
    if resolution_date is not None and status in {"Resolved", "Closed"}:
        actual_days = max(0, (resolution_date - submission_date).days)
        if actual_days > sla_days:
            return (
                0.85,
                "HIGH",
                f"Historical SLA breached ({actual_days}d vs {sla_days}d SLA).",
            )
        return 0.15, "LOW", None

    if priority == "CRITICAL" or sla_days <= 2:
        return (
            0.78,
            "HIGH",
            f"Open tight-SLA ({sla_days}d) / {priority} priority case.",
        )
    if priority == "HIGH":
        return 0.52, "MEDIUM", f"Open HIGH-priority case ({sla_days}d SLA)."
    return 0.24, "LOW", None


async def _seed_grievances(
    session: AsyncSession, assignee_map: dict[str, str]
) -> int:
    existing_ids = set((await session.exec(select(Grievance.grievance_id))).all())
    rows = _read_csv_rows(settings.HISTORY_CSV)
    added = 0
    priority_scores = {"CRITICAL": 0.92, "HIGH": 0.75, "MEDIUM": 0.50, "LOW": 0.25}

    for row in rows:
        gid = _clean_str(row.get("grievance_id"))
        if not gid or gid in existing_ids:
            continue

        cat_id = _clean_str(row.get("category_id")) or None
        dept_id = _clean_str(row.get("department_id")) or None
        taluka = _clean_str(row.get("broad_location_taluka"), "Nanded")
        locality = _clean_str(row.get("broad_location_locality"))
        sub_date = _parse_date(row.get("submission_date")) or datetime(
            2025, 1, 1, tzinfo=timezone.utc
        )
        res_date = _parse_date(row.get("resolution_date"))
        sla_days = int(row.get("sla_days", 5))
        sla_due_at = sub_date + timedelta(days=sla_days)
        status = _clean_str(row.get("status"), "Submitted")
        priority = _clean_str(row.get("priority"), "MEDIUM").upper()
        sensitive = _to_bool(row.get("sensitive"))
        identity_hiding = _to_bool(row.get("identity_hiding"))
        complaint_text = _clean_str(row.get("complaint_text"))
        subcategory = _clean_str(row.get("subcategory")) or None
        res_text = _clean_str(row.get("resolution_text")) or None
        h3_cell = compute_taluka_h3_cell(taluka, locality)
        risk_score, risk_label, bottleneck = _initial_sla_risk(
            status, sub_date, res_date, sla_days, priority
        )

        reporter_token = (
            f"ANON-{gid.replace('GRV-', 'SEED')}"
            if identity_hiding
            else "CITIZEN-SYNTHETIC"
        )

        session.add(
            Grievance(
                grievance_id=gid,
                reporter_token=reporter_token,
                complaint_text=complaint_text,
                detected_language="en",
                translated_english_text=complaint_text,
                category_id=cat_id,
                category=_clean_str(row.get("category")) or None,
                subcategory=subcategory,
                department_id=dept_id,
                assigned_officer=assignee_map.get(cat_id or "", "Duty Officer (Demo)"),
                broad_location_taluka=taluka,
                broad_location_locality=locality,
                h3_cell_index=h3_cell,
                submission_date=sub_date,
                sla_due_at=sla_due_at,
                resolution_date=res_date,
                status=status,
                resolution_text=res_text,
                citizen_feedback=_clean_str(row.get("citizen_feedback"), "Not yet provided"),
                priority=priority,
                holistic_priority_score=priority_scores.get(priority, 0.50),
                sla_days=sla_days,
                sla_breach_risk=risk_score,
                sla_risk_label=risk_label,
                sla_bottleneck_note=bottleneck,
                sensitive=sensitive,
                identity_hiding=identity_hiding,
                ai_summary=f"[{subcategory or 'Civic'}] {locality or taluka}: {complaint_text[:110]}",
                sentiment="Urgent" if priority in {"CRITICAL", "HIGH"} else "Concerned",
                ai_confidence=0.92,
                policy_gate_reason=(
                    "Sensitive category: mandatory human liaison review"
                    if sensitive
                    else "Seeded synthetic history record"
                ),
                resolution_actor=_clean_str(row.get("resolution_actor"), "NOT_RESOLVED"),
                ai_auto_closed=_to_bool(row.get("ai_auto_closed")),
                data_origin=_clean_str(row.get("data_origin"), "SYNTHETIC_DEMO"),
            )
        )
        added += 1

    await session.flush()
    return added


async def _seed_demo_incident_groups(session: AsyncSession) -> int:
    """Link a few open synthetic duplicate examples into IncidentGroup clusters idempotently."""
    existing_groups = set(
        (await session.exec(select(IncidentGroup.incident_group_id))).all()
    )
    if existing_groups:
        return 0

    open_stmt = (
        select(Grievance)
        .where(
            Grievance.status.in_(["Submitted", "In Progress"]),
            Grievance.sensitive == False,  # noqa: E712
            Grievance.incident_group_id.is_(None),
        )
        .order_by(Grievance.submission_date.desc())
    )
    open_rows = list((await session.exec(open_stmt)).all())

    # Prefer exact (category_id, taluka, locality) duplicates first, then (category_id, taluka).
    buckets: dict[tuple[str, str, str], list[Grievance]] = {}
    for g in open_rows:
        if not g.category_id:
            continue
        key = (g.category_id, g.broad_location_taluka, g.broad_location_locality)
        buckets.setdefault(key, []).append(g)

    candidates = [tickets for tickets in buckets.values() if len(tickets) >= 2]
    if len(candidates) < 2:
        taluka_buckets: dict[tuple[str, str], list[Grievance]] = {}
        for g in open_rows:
            if not g.category_id:
                continue
            key2 = (g.category_id, g.broad_location_taluka)
            taluka_buckets.setdefault(key2, []).append(g)
        candidates = [tickets for tickets in taluka_buckets.values() if len(tickets) >= 2]

    candidates.sort(key=len, reverse=True)
    created = 0
    pending_links: list[tuple[str, list[Grievance]]] = []
    for idx, tickets in enumerate(candidates[:3], start=1):
        group_id = f"INC-DEMO-{idx:03d}"
        sample = tickets[0]
        latest_sub = max(t.submission_date for t in tickets)
        earliest_sub = min(t.submission_date for t in tickets)
        group = IncidentGroup(
            incident_group_id=group_id,
            category_id=sample.category_id,
            department_id=sample.department_id,
            broad_location_taluka=sample.broad_location_taluka,
            h3_cell_index=sample.h3_cell_index or "",
            canonical_summary=(
                f"Clustered {sample.subcategory or sample.category} reports in "
                f"{sample.broad_location_locality or sample.broad_location_taluka} "
                f"({len(tickets)} open tickets)"
            ),
            cluster_status="OPEN",
            linked_ticket_count=len(tickets),
            holistic_priority_score=round(min(0.98, 0.55 + 0.1 * len(tickets)), 2),
            severity_score=0.75 if sample.priority in {"HIGH", "CRITICAL"} else 0.55,
            urgency_score=0.75 if sample.sla_days <= 3 else 0.55,
            estimated_affected_population=50 * len(tickets),
            created_at=earliest_sub,
            window_expires_at=latest_sub + timedelta(hours=settings.DUPLICATE_WINDOW_HOURS),
        )
        session.add(group)
        pending_links.append((group_id, tickets))
        created += 1

    # Flush IncidentGroup inserts first so PRAGMA foreign_keys=ON is satisfied before linking grievances.
    await session.flush()
    for group_id, tickets in pending_links:
        for ticket in tickets:
            ticket.incident_group_id = group_id
            session.add(ticket)

    await session.flush()
    return created


async def _seed_initial_audit_logs(session: AsyncSession) -> int:
    """Seed initial SHA-256 hash-chained audit entries only if audit_logs is empty."""
    existing = (await session.exec(select(AuditLog.log_id).limit(1))).first()
    if existing is not None:
        return 0

    sample_stmt = (
        select(Grievance)
        .where(Grievance.incident_group_id.is_not(None))
        .order_by(Grievance.grievance_id.asc())
        .limit(4)
    )
    samples = list((await session.exec(sample_stmt)).all())
    if not samples:
        samples = list(
            (await session.exec(select(Grievance).order_by(Grievance.grievance_id).limit(4))).all()
        )

    added = 0
    for g in samples:
        await append_audit_log(
            session=session,
            grievance_id=g.grievance_id,
            actor="AI_SYSTEM",
            agent_or_officer_name="NewNivaran Seed & Triage Pipeline",
            action_type="SEED_CLUSTER_TRIAGE",
            reasoning=(
                f"Seeded synthetic grievance in {g.broad_location_taluka} "
                f"mapped to {g.category_id} ({g.department_id}), "
                f"cluster={g.incident_group_id or 'SINGLETON'}."
            ),
            model="deterministic-policy-v1",
            confidence=0.92,
            policy_rule_applied=(
                "SENSITIVE_HUMAN_ONLY" if g.sensitive else "STANDARD_TRIAGE"
            ),
        )
        added += 1
    return added


async def _cleanup_legacy_demo_artifacts(session: AsyncSession) -> int:
    """Remove leftover synthetic INC-DEMO-* clusters and SEED_CLUSTER_TRIAGE audit rows safely.

    Never touches any LIVE_SUBMISSION grievance.
    """
    removed = 0
    demo_groups = list(
        (
            await session.exec(
                select(IncidentGroup).where(IncidentGroup.incident_group_id.like("INC-DEMO-%"))
            )
        ).all()
    )
    if demo_groups:
        demo_ids = [g.incident_group_id for g in demo_groups]
        linked_synth = list(
            (
                await session.exec(
                    select(Grievance).where(
                        Grievance.incident_group_id.in_(demo_ids),
                        Grievance.data_origin != "LIVE_SUBMISSION",
                    )
                )
            ).all()
        )
        for row in linked_synth:
            row.incident_group_id = None
            session.add(row)
        await session.flush()
        for grp in demo_groups:
            live_link = (
                await session.exec(
                    select(Grievance.grievance_id)
                    .where(
                        Grievance.incident_group_id == grp.incident_group_id,
                        Grievance.data_origin == "LIVE_SUBMISSION",
                    )
                    .limit(1)
                )
            ).first()
            if live_link is None:
                await session.delete(grp)
                removed += 1

    seed_audits = list(
        (
            await session.exec(
                select(AuditLog).where(AuditLog.action_type == "SEED_CLUSTER_TRIAGE")
            )
        ).all()
    )
    for aud in seed_audits:
        await session.delete(aud)
        removed += 1
    await session.flush()

    # After stripping legacy genesis seed audit rows, re-anchor the remaining live chain from GENESIS
    from app.db.repository import compute_audit_record_hash, verify_audit_chain

    chain_status = await verify_audit_chain(session)
    if not chain_status.get("valid"):
        remaining = list(
            (
                await session.exec(
                    select(AuditLog).order_by(AuditLog.timestamp.asc(), AuditLog.log_id.asc())
                )
            ).all()
        )
        # Only re-anchor when the genesis link itself was orphaned by prior SEED_CLUSTER_TRIAGE removal
        if remaining and remaining[0].prev_hash != "GENESIS":
            prev_h = "GENESIS"
            for entry in remaining:
                entry.prev_hash = prev_h
                entry.record_hash = compute_audit_record_hash(entry)
                prev_h = entry.record_hash
                session.add(entry)
            await session.flush()
    return removed


async def _seed_with_session(session: AsyncSession) -> dict[str, int]:
    dept_added = await _seed_departments(session)
    cat_added, assignee_map = await _seed_categories(session)
    officer_added = await _seed_officers(session)
    grievance_added = await _seed_grievances(session, assignee_map)
    cleaned_demo = await _cleanup_legacy_demo_artifacts(session)
    await session.commit()
    return {
        "departments_added": dept_added,
        "categories_added": cat_added,
        "officers_added": officer_added,
        "grievances_added": grievance_added,
        "incident_groups_added": 0,
        "audit_logs_added": 0,
        "legacy_demo_cleaned": cleaned_demo,
    }


async def seed_all(session: AsyncSession | None = None) -> dict[str, int]:
    """Idempotently seed departments, categories, officers, and history (standalone or session-injected)."""
    if session is not None:
        return await _seed_with_session(session)

    await init_db()
    async with async_session_factory() as own_session:
        return await _seed_with_session(own_session)


def main() -> None:
    summary = asyncio.run(seed_all())
    print("Seed summary:", summary)


if __name__ == "__main__":
    main()
