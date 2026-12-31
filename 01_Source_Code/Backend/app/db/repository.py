"""Async database CRUD helpers and hash-chained AuditLog persistence."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
from typing import Any
import weakref

from sqlalchemy import func, or_
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.config import settings
from app.db.models import AuditLog, Category, Department, Grievance

_GID_COUNTERS: dict[str, int] = {}
_GID_LOCKS: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = weakref.WeakKeyDictionary()


def _get_gid_lock() -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    lock = _GID_LOCKS.get(loop)
    if lock is None:
        lock = asyncio.Lock()
        _GID_LOCKS[loop] = lock
    return lock


async def list_categories(session: AsyncSession) -> list[Category]:
    """Return all grievance categories ordered by category_id."""
    result = await session.exec(select(Category).order_by(Category.category_id))
    return list(result.all())


async def get_category(session: AsyncSession, category_id: str) -> Category | None:
    """Fetch a single category by primary key."""
    return await session.get(Category, category_id)


async def list_departments(session: AsyncSession) -> list[Department]:
    """Return all departments ordered by department_id."""
    result = await session.exec(select(Department).order_by(Department.department_id))
    return list(result.all())


async def get_department(session: AsyncSession, department_id: str) -> Department | None:
    """Fetch a single department by primary key."""
    return await session.get(Department, department_id)


async def list_grievances(
    session: AsyncSession,
    status: str | None = None,
    category_id: str | None = None,
    department_id: str | None = None,
    taluka: str | None = None,
    sensitive: bool | None = None,
    sla_risk_label: str | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Grievance]:
    """List grievances with optional filtering, full-text search, and pagination."""
    stmt = select(Grievance)

    if status and status.upper() != "ALL":
        stmt = stmt.where(Grievance.status == status)
    if category_id and category_id.upper() != "ALL":
        stmt = stmt.where(Grievance.category_id == category_id)
    if department_id and department_id.upper() != "ALL":
        stmt = stmt.where(Grievance.department_id == department_id)
    if taluka and taluka.upper() != "ALL":
        stmt = stmt.where(
            func.lower(Grievance.broad_location_taluka) == taluka.strip().lower()
        )
    if sensitive is not None:
        stmt = stmt.where(Grievance.sensitive == sensitive)
    if sla_risk_label and sla_risk_label.upper() != "ALL":
        stmt = stmt.where(
            func.upper(Grievance.sla_risk_label) == sla_risk_label.strip().upper()
        )
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Grievance.grievance_id.ilike(pattern),
                Grievance.complaint_text.ilike(pattern),
                Grievance.broad_location_taluka.ilike(pattern),
                Grievance.broad_location_locality.ilike(pattern),
                Grievance.category.ilike(pattern),
                Grievance.subcategory.ilike(pattern),
                Grievance.ai_summary.ilike(pattern),
            )
        )

    stmt = (
        stmt.order_by(Grievance.submission_date.desc(), Grievance.grievance_id.desc())
        .offset(max(0, offset))
        .limit(max(1, limit))
    )
    result = await session.exec(stmt)
    return list(result.all())


async def get_grievance(session: AsyncSession, grievance_id: str) -> Grievance | None:
    """Fetch a single grievance robustly by exact ID, case-insensitive ID, year-prefixed ID, or numeric suffix."""
    raw = (grievance_id or "").strip().lstrip("#").strip()
    if not raw:
        return None
    exact = await session.get(Grievance, raw)
    if exact is not None:
        return exact

    norm = re.sub(r"[\s_]+", "-", raw).upper()
    candidates = [norm]
    m_year = re.fullmatch(r"GRV-\d{4}-(\d{1,8})", norm)
    if m_year:
        num = m_year.group(1)
        candidates.append(f"GRV-{num.zfill(5)}")
        candidates.append(f"GRV-{num}")
    elif re.fullmatch(r"GRV-(\d{1,8})", norm):
        num = re.fullmatch(r"GRV-(\d{1,8})", norm).group(1)
        candidates.append(f"GRV-{num.zfill(5)}")
    elif norm.isdigit():
        candidates.append(f"GRV-{norm.zfill(5)}")
        candidates.append(f"GRV-{norm}")

    for cand in candidates:
        row = await session.get(Grievance, cand)
        if row is not None:
            return row

    res = await session.exec(select(Grievance).where(func.upper(Grievance.grievance_id) == norm))
    return res.first()


async def generate_next_grievance_id(session: AsyncSession) -> str:
    """Compute the next sequential GRV-XXXXX identifier safely under high concurrency."""
    scope = hashlib.md5((settings.DATABASE_URL or "").encode("utf-8")).hexdigest()[:12]
    async with _get_gid_lock():
        if scope not in _GID_COUNTERS:
            result = await session.exec(select(Grievance.grievance_id))
            max_num = 0
            for gid in result.all():
                if isinstance(gid, str) and gid.startswith("GRV-"):
                    suffix = gid[4:]
                    if suffix.isdigit():
                        max_num = max(max_num, int(suffix))
            _GID_COUNTERS[scope] = max_num
        _GID_COUNTERS[scope] += 1
        candidate = f"GRV-{_GID_COUNTERS[scope]:05d}"
        if await session.get(Grievance, candidate) is not None:
            result = await session.exec(select(Grievance.grievance_id))
            max_num = _GID_COUNTERS[scope]
            for gid in result.all():
                if isinstance(gid, str) and gid.startswith("GRV-"):
                    suffix = gid[4:]
                    if suffix.isdigit():
                        max_num = max(max_num, int(suffix))
            _GID_COUNTERS[scope] = max_num + 1
            candidate = f"GRV-{_GID_COUNTERS[scope]:05d}"
        return candidate


def compute_audit_record_hash(entry: AuditLog) -> str:
    """Compute deterministic SHA-256 hash over an AuditLog entry and its prev_hash."""
    confidence_val = round(entry.confidence, 6) if entry.confidence is not None else None
    ts_utc = (
        entry.timestamp.replace(tzinfo=timezone.utc)
        if entry.timestamp.utcoffset() is None
        else entry.timestamp.astimezone(timezone.utc)
    )
    ts_str = ts_utc.replace(tzinfo=None).isoformat(timespec="microseconds")
    payload = {
        "log_id": entry.log_id,
        "grievance_id": entry.grievance_id,
        "actor": entry.actor,
        "agent_or_officer_name": entry.agent_or_officer_name,
        "model": entry.model or "",
        "confidence": confidence_val,
        "action_type": entry.action_type,
        "policy_rule_applied": entry.policy_rule_applied or "",
        "reasoning": entry.reasoning,
        "timestamp": ts_str,
        "langfuse_span_id": entry.langfuse_span_id or "",
        "prev_hash": entry.prev_hash,
    }
    canonical = json.dumps(
        payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def append_audit_log(
    session: AsyncSession,
    grievance_id: str,
    actor: str,
    agent_or_officer_name: str,
    action_type: str,
    reasoning: str,
    model: str | None = None,
    confidence: float | None = None,
    policy_rule_applied: str | None = None,
    langfuse_span_id: str | None = None,
    commit: bool = False,
) -> AuditLog:
    """Append a tamper-evident SHA-256 hash-chained record to the audit_logs table."""
    latest_stmt = (
        select(AuditLog)
        .order_by(AuditLog.timestamp.desc(), AuditLog.log_id.desc())
        .limit(1)
    )
    latest = (await session.exec(latest_stmt)).first()

    prev_hash = latest.record_hash if latest and latest.record_hash else "GENESIS"
    ts = datetime.now(timezone.utc)
    if latest is not None:
        latest_ts = (
            latest.timestamp.replace(tzinfo=timezone.utc)
            if latest.timestamp.utcoffset() is None
            else latest.timestamp.astimezone(timezone.utc)
        )
        if ts <= latest_ts:
            ts = latest_ts + timedelta(microseconds=1)

    entry = AuditLog(
        grievance_id=grievance_id,
        actor=actor,
        agent_or_officer_name=agent_or_officer_name,
        model=model,
        confidence=round(confidence, 6) if confidence is not None else None,
        action_type=action_type,
        policy_rule_applied=policy_rule_applied,
        reasoning=reasoning,
        timestamp=ts,
        langfuse_span_id=langfuse_span_id,
        prev_hash=prev_hash,
    )
    entry.record_hash = compute_audit_record_hash(entry)
    session.add(entry)
    await session.flush()
    if commit:
        await session.commit()
    return entry


async def list_audit_logs(
    session: AsyncSession,
    grievance_id: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[AuditLog]:
    """List audit logs, chronologically for a case or reverse-chronologically globally."""
    stmt = select(AuditLog)
    if grievance_id:
        stmt = stmt.where(AuditLog.grievance_id == grievance_id).order_by(
            AuditLog.timestamp.asc(), AuditLog.log_id.asc()
        )
    else:
        stmt = stmt.order_by(AuditLog.timestamp.desc(), AuditLog.log_id.desc())

    stmt = stmt.offset(max(0, offset)).limit(max(1, limit))
    result = await session.exec(stmt)
    return list(result.all())


async def verify_audit_chain(
    session: AsyncSession,
    grievance_id: str | None = None,
) -> dict[str, Any]:
    """Verify SHA-256 hash chain integrity across all logs or for a specific grievance."""
    stmt = select(AuditLog).order_by(AuditLog.timestamp.asc(), AuditLog.log_id.asc())
    all_entries = list((await session.exec(stmt)).all())

    if not all_entries:
        return {
            "valid": True,
            "checked_count": 0,
            "broken_log_id": None,
            "reason": None,
        }

    if grievance_id is None:
        expected_prev = "GENESIS"
        for entry in all_entries:
            if entry.prev_hash != expected_prev:
                return {
                    "valid": False,
                    "checked_count": len(all_entries),
                    "broken_log_id": entry.log_id,
                    "reason": f"prev_hash mismatch at {entry.log_id}",
                }
            recomputed = compute_audit_record_hash(entry)
            if entry.record_hash != recomputed:
                return {
                    "valid": False,
                    "checked_count": len(all_entries),
                    "broken_log_id": entry.log_id,
                    "reason": f"record_hash mismatch at {entry.log_id}",
                }
            expected_prev = entry.record_hash

        return {
            "valid": True,
            "checked_count": len(all_entries),
            "broken_log_id": None,
            "reason": None,
        }

    # Verify global chain links up to each matching grievance entry and validate its hash.
    known_hashes = {"GENESIS"}
    checked = 0
    for entry in all_entries:
        if entry.grievance_id == grievance_id:
            checked += 1
            if entry.prev_hash not in known_hashes:
                return {
                    "valid": False,
                    "checked_count": checked,
                    "broken_log_id": entry.log_id,
                    "reason": f"prev_hash link broken at {entry.log_id}",
                }
            if entry.record_hash != compute_audit_record_hash(entry):
                return {
                    "valid": False,
                    "checked_count": checked,
                    "broken_log_id": entry.log_id,
                    "reason": f"record_hash mismatch at {entry.log_id}",
                }
        known_hashes.add(entry.record_hash)

    return {
        "valid": True,
        "checked_count": checked,
        "broken_log_id": None,
        "reason": None,
    }
