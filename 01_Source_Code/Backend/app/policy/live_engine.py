"""Ext 01 — Live Policy & Schema Hot-Swap Engine (V1 -> V2 -> V3 -> V4 + Atomic Validation).

Implements:
- UTF-8-BOM header-based CSV parsing (never merges by row number)
- Strict pre-flight atomic validation (duplicate keys, unknown dept, unknown field,
  nonpositive SLA, invalid field/evidence/escalation syntax, and hard safety invariant
  forbidding auto_resolution_allowed=True on sensitive/identity_hiding categories)
- Zero-restart snapshot activation + active_snapshot.json mirror
- Exact (category_id, taluka) local_rules precedence where require_review=False can NEVER
  remove master protections
- Open-case live re-evaluation preserving grievance_id, original submission_date, history,
  and completed tickets while requesting ONLY missing/invalid fields
- Deterministic idempotency_key on work orders so repeat imports NEVER duplicate work orders
"""
from __future__ import annotations

import csv
from datetime import date, datetime, timedelta
import hashlib
import io
import json
from pathlib import Path
import re
from typing import Any
import uuid

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.config import BASE_DIR, WORKSPACE_ROOT, settings
from app.core.clock import clock
from app.db.cache import invalidate_public_stats
from app.db.models import (
    Category,
    CitizenFollowUp,
    Department,
    FieldDefinition,
    Grievance,
    LocalRule,
    OfficerUser,
    PolicySnapshot,
    PolicyVersionLog,
    WorkOrder,
)
from app.db.repository import append_audit_log
from app.security.auth import hash_password

POLICY_UPDATES_DIR = (
    WORKSPACE_ROOT / "Other_Files" / "policy_updates"
    if (WORKSPACE_ROOT / "Other_Files" / "policy_updates").exists()
    else WORKSPACE_ROOT / "policy_updates"
)
ACTIVE_SNAPSHOT_JSON = BASE_DIR / "app" / "policy" / "active_snapshot.json"
VALID_FIELD_TYPES = frozenset({"text", "integer", "boolean", "enum"})
VALID_EVIDENCE_MODES = frozenset({"standard", "before_after", "officer_note"})
_RANGE_RE = re.compile(r"^\s*(-?\d+)\s*\.\.\s*(-?\d+)\s*$")
_ESC_RE = re.compile(r"^\s*(\d+)\s*\|\s*(\d+)\s*$")


def _parse_bool(val: Any) -> bool | None:
    s = str(val or "").strip().lower()
    if s == "true":
        return True
    if s == "false":
        return False
    return None


def parse_csv_text(raw: str | bytes) -> tuple[list[str], list[dict[str, str]]]:
    txt = raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(txt))
    headers = [h.strip() for h in (reader.fieldnames or []) if h is not None]
    rows: list[dict[str, str]] = []
    for r in reader:
        clean = {str(k).strip(): ("" if v is None else str(v).strip()) for k, v in r.items() if k is not None}
        if any(clean.values()):
            rows.append(clean)
    return headers, rows


def parse_escalation_hours(raw: str | None) -> tuple[int, int]:
    """Parse V4 escalation_hours ('sup|senior', e.g., '12|6'); defaults to (24, 12)."""
    if not raw or not str(raw).strip():
        return (24, 12)
    m = _ESC_RE.match(str(raw))
    if not m:
        return (24, 12)
    sup_h, sen_h = int(m.group(1)), int(m.group(2))
    return (max(1, sup_h), max(1, sen_h))


def validate_field_value(field_def: dict[str, Any], value: Any, present: bool) -> str | None:
    """Validate one JSON answer against active fields.csv definition. Returns error string or None."""
    if not present or value is None:
        return "missing"
    ftype = str(field_def.get("type") or field_def.get("field_type") or "text").strip().lower()
    constraint = str(field_def.get("constraint") or field_def.get("constraint_str") or "").strip()

    if ftype == "text":
        if not isinstance(value, str) or not value.strip():
            return "must be a non-empty text string"
        return None

    if ftype == "boolean":
        # Strictly JSON boolean (bool, NOT int/str like "maybe" or 1)
        if not isinstance(value, bool):
            return "must be boolean true or false"
        return None

    if ftype == "integer":
        # Whole JSON number (reject bool because isinstance(True, int) is True in Python!)
        if isinstance(value, bool) or not isinstance(value, int):
            return "must be a whole integer"
        if constraint:
            m = _RANGE_RE.match(constraint)
            if m:
                lo, hi = int(m.group(1)), int(m.group(2))
                if value < lo or value > hi:
                    return f"must be between {lo} and {hi} (got {value})"
        return None

    if ftype == "enum":
        choices = [c.strip() for c in constraint.split("|") if c.strip()]
        if not isinstance(value, str) or value not in choices:
            return f"must be one of: {' | '.join(choices)}"
        return None

    return f"unsupported field type '{ftype}'"


def validate_answers_for_category(
    required_fields_str: str,
    answers: dict[str, Any] | None,
    field_defs: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Check every required field for a category against active fields.csv constraints."""
    req_list = [f.strip() for f in (required_fields_str or "").split("|") if f.strip()]
    ans_map = answers if isinstance(answers, dict) else {}
    missing: list[dict[str, Any]] = []
    invalid: list[dict[str, Any]] = []
    valid_fields: list[str] = []

    for fid in req_list:
        fdef = field_defs.get(fid, {"field_id": fid, "type": "text", "prompt": fid, "constraint": ""})
        present = fid in ans_map
        err = validate_field_value(fdef, ans_map.get(fid), present)
        if err == "missing":
            missing.append({
                "field_id": fid,
                "prompt": fdef.get("prompt") or fid,
                "type": fdef.get("type") or fdef.get("field_type") or "text",
                "constraint": fdef.get("constraint") or fdef.get("constraint_str") or "",
                "reason": "missing",
            })
        elif err is not None:
            invalid.append({
                "field_id": fid,
                "prompt": fdef.get("prompt") or fid,
                "type": fdef.get("type") or fdef.get("field_type") or "text",
                "constraint": fdef.get("constraint") or fdef.get("constraint_str") or "",
                "received": ans_map.get(fid),
                "reason": err,
            })
        else:
            valid_fields.append(fid)

    return {
        "required_fields": req_list,
        "valid_fields": valid_fields,
        "missing_fields": missing,
        "invalid_fields": invalid,
        "needs_followup": bool(missing or invalid),
    }


def validate_policy_bundle(
    *,
    version: str,
    departments_rows: list[dict[str, str]],
    categories_rows: list[dict[str, str]],
    local_rules_rows: list[dict[str, str]],
    fields_rows: list[dict[str, str]],
) -> dict[str, Any]:
    """Run strict atomic pre-flight validation across all 4 snapshot CSVs. Zero citizen PII in errors."""
    errors: list[dict[str, Any]] = []

    dept_map: dict[str, dict[str, str]] = {}
    for row_num, d in enumerate(departments_rows, start=2):
        did = d.get("department_id", "").strip()
        if not did:
            errors.append({"file": "department_directory.csv", "row": row_num, "code": "MISSING_DEPARTMENT_ID", "detail": "Empty department_id."})
            continue
        if did in dept_map:
            errors.append({"file": "department_directory.csv", "row": row_num, "code": "DUPLICATE_DEPARTMENT_ID", "detail": f"Duplicate department_id '{did}'."})
            continue
        if not d.get("department_name", "").strip():
            errors.append({"file": "department_directory.csv", "row": row_num, "code": "MISSING_DEPARTMENT_NAME", "detail": f"Department '{did}' missing department_name."})
        dept_map[did] = d

    field_map: dict[str, dict[str, Any]] = {}
    for row_num, f in enumerate(fields_rows, start=2):
        fid = f.get("field_id", "").strip()
        ftype = f.get("type", "").strip().lower()
        constraint = f.get("constraint", "").strip()
        if not fid:
            errors.append({"file": "fields.csv", "row": row_num, "code": "MISSING_FIELD_ID", "detail": "Empty field_id."})
            continue
        if fid in field_map:
            errors.append({"file": "fields.csv", "row": row_num, "code": "DUPLICATE_FIELD_ID", "detail": f"Duplicate field_id '{fid}'."})
            continue
        if ftype not in VALID_FIELD_TYPES:
            errors.append({"file": "fields.csv", "row": row_num, "code": "INVALID_FIELD_TYPE", "detail": f"Field '{fid}' has invalid type '{ftype}'."})
            continue
        if ftype == "integer" and constraint:
            m = _RANGE_RE.match(constraint)
            if not m or int(m.group(1)) > int(m.group(2)):
                errors.append({"file": "fields.csv", "row": row_num, "code": "INVALID_INTEGER_RANGE", "detail": f"Field '{fid}' has invalid range '{constraint}'."})
        if ftype == "enum" and not [c for c in constraint.split("|") if c.strip()]:
            errors.append({"file": "fields.csv", "row": row_num, "code": "INVALID_ENUM_CHOICES", "detail": f"Enum field '{fid}' requires pipe-delimited choices."})
        field_map[fid] = {
            "field_id": fid,
            "prompt": f.get("prompt", "").strip() or fid,
            "type": ftype,
            "constraint": constraint,
        }

    cat_map: dict[str, dict[str, Any]] = {}
    cat_first_row: dict[str, int] = {}
    for row_num, c in enumerate(categories_rows, start=2):
        cid = c.get("category_id", "").strip()
        if not cid:
            errors.append({"file": "grievance_category_master.csv", "row": row_num, "code": "MISSING_CATEGORY_ID", "detail": "Empty category_id."})
            continue
        if cid in cat_map:
            errors.append({
                "file": "grievance_category_master.csv",
                "row": row_num,
                "category_id": cid,
                "code": "DUPLICATE_CATEGORY_ID",
                "detail": f"Duplicate category_id '{cid}' at CSV row {row_num} (first defined at row {cat_first_row[cid]}).",
            })
            continue
        cat_first_row[cid] = row_num

        did = c.get("responsible_department_id", "").strip()
        if did not in dept_map:
            errors.append({
                "file": "grievance_category_master.csv",
                "row": row_num,
                "category_id": cid,
                "code": "UNKNOWN_DEPARTMENT",
                "detail": f"Category '{cid}' at CSV row {row_num} references unknown department_id '{did}'.",
            })

        try:
            sla_days = int(c.get("sla_days", "0"))
            if sla_days <= 0:
                raise ValueError("nonpositive")
        except ValueError:
            sla_days = 0
            errors.append({
                "file": "grievance_category_master.csv",
                "row": row_num,
                "category_id": cid,
                "code": "NONPOSITIVE_SLA_DAYS",
                "detail": f"Category '{cid}' at CSV row {row_num} has non-positive sla_days '{c.get('sla_days')}'.",
            })

        sens = _parse_bool(c.get("sensitive"))
        hide = _parse_bool(c.get("identity_hiding"))
        auto_res = _parse_bool(c.get("auto_resolution_allowed"))
        if sens is None or hide is None or auto_res is None:
            errors.append({
                "file": "grievance_category_master.csv",
                "row": row_num,
                "category_id": cid,
                "code": "INVALID_BOOLEAN",
                "detail": f"Category '{cid}' at CSV row {row_num} has invalid True/False boolean flag.",
            })
        elif (sens or hide) and auto_res:
            errors.append({
                "file": "grievance_category_master.csv",
                "row": row_num,
                "category_id": cid,
                "code": "UNSAFE_AUTO_CLOSURE",
                "detail": (
                    f"Safety violation at CSV row {row_num}: protected category '{cid}' "
                    f"(sensitive={sens}, identity_hiding={hide}) cannot set auto_resolution_allowed=True."
                ),
            })

        req_fields_raw = c.get("required_fields", "").strip()
        for rf in [x.strip() for x in req_fields_raw.split("|") if x.strip()]:
            if rf not in field_map:
                errors.append({
                    "file": "grievance_category_master.csv",
                    "row": row_num,
                    "category_id": cid,
                    "code": "UNKNOWN_FIELD",
                    "detail": f"Category '{cid}' at CSV row {row_num} requires undefined field '{rf}' not in fields.csv.",
                })

        ev_mode = (c.get("evidence_mode") or "standard").strip().lower() or "standard"
        if ev_mode not in VALID_EVIDENCE_MODES:
            errors.append({
                "file": "grievance_category_master.csv",
                "row": row_num,
                "category_id": cid,
                "code": "INVALID_EVIDENCE_MODE",
                "detail": f"Category '{cid}' at CSV row {row_num} has invalid evidence_mode '{ev_mode}'.",
            })

        esc_raw = (c.get("escalation_hours") or "").strip()
        if esc_raw:
            m = _ESC_RE.match(esc_raw)
            if not m or int(m.group(1)) <= 0 or int(m.group(2)) <= 0:
                errors.append({
                    "file": "grievance_category_master.csv",
                    "row": row_num,
                    "category_id": cid,
                    "code": "INVALID_ESCALATION_HOURS",
                    "detail": f"Category '{cid}' at CSV row {row_num} has invalid escalation_hours '{esc_raw}'.",
                })

        cat_map[cid] = {
            **c,
            "sla_days": sla_days,
            "sensitive": bool(sens),
            "identity_hiding": bool(hide),
            "auto_resolution_allowed": bool(auto_res),
            "required_fields": req_fields_raw,
            "evidence_mode": ev_mode,
            "escalation_hours": esc_raw or "24|12",
        }

    local_map: dict[tuple[str, str], dict[str, Any]] = {}
    for row_num, lr in enumerate(local_rules_rows, start=2):
        cid = lr.get("category_id", "").strip()
        taluka = lr.get("taluka", "").strip()
        did = lr.get("department_id", "").strip()
        key = (cid, taluka)
        if not cid or not taluka:
            errors.append({"file": "local_rules.csv", "row": row_num, "code": "MISSING_LOCAL_RULE_KEY", "detail": "Missing category_id or taluka."})
            continue
        if key in local_map:
            errors.append({"file": "local_rules.csv", "row": row_num, "code": "DUPLICATE_LOCAL_RULE", "detail": f"Duplicate local rule for ({cid}, {taluka})."})
            continue
        if cid not in cat_map:
            errors.append({"file": "local_rules.csv", "row": row_num, "code": "UNKNOWN_CATEGORY", "detail": f"Local rule at row {row_num} references unknown category '{cid}'."})
        if did not in dept_map:
            errors.append({"file": "local_rules.csv", "row": row_num, "code": "UNKNOWN_DEPARTMENT", "detail": f"Local rule at row {row_num} references unknown department '{did}'."})
        try:
            lr_sla = int(lr.get("sla_days", "0"))
            if lr_sla <= 0:
                raise ValueError("nonpositive")
        except ValueError:
            lr_sla = 0
            errors.append({"file": "local_rules.csv", "row": row_num, "code": "NONPOSITIVE_SLA_DAYS", "detail": f"Local rule ({cid}, {taluka}) at row {row_num} has non-positive sla_days."})
        req_rev = _parse_bool(lr.get("require_review"))
        if req_rev is None:
            errors.append({"file": "local_rules.csv", "row": row_num, "code": "INVALID_BOOLEAN", "detail": f"Local rule ({cid}, {taluka}) at row {row_num} has invalid require_review boolean."})
        local_map[key] = {
            "category_id": cid,
            "taluka": taluka,
            "department_id": did,
            "sla_days": lr_sla,
            "require_review": bool(req_rev),
        }

    bundle_canonical = json.dumps(
        {"version": version, "depts": dept_map, "cats": cat_map, "local": {f"{k[0]}|{k[1]}": v for k, v in local_map.items()}, "fields": field_map},
        sort_keys=True,
    )
    bundle_sha = hashlib.sha256(bundle_canonical.encode("utf-8")).hexdigest()

    return {
        "valid": len(errors) == 0,
        "version": version,
        "errors": errors,
        "bundle_sha256": bundle_sha,
        "departments": dept_map,
        "categories": cat_map,
        "local_rules": local_map,
        "fields": field_map,
    }


def evaluate_policy_for_case(
    *,
    validated_bundle: dict[str, Any],
    category_id: str,
    taluka: str,
    submitted_on: date | datetime,
    answers: dict[str, Any] | None,
    reference_date: date | None = None,
) -> dict[str, Any]:
    """Pure deterministic policy evaluator used by both live API and 24,000-row batch verifier."""
    cat = validated_bundle["categories"].get(category_id)
    if not cat:
        raise KeyError(f"Unknown category_id '{category_id}' in {validated_bundle['version']}")

    depts = validated_bundle["departments"]
    local_rule = validated_bundle["local_rules"].get((category_id, taluka))

    effective_dept_id = local_rule["department_id"] if local_rule else cat["responsible_department_id"]
    effective_dept_row = depts.get(effective_dept_id, {})
    effective_dept_name = effective_dept_row.get("department_name") or cat.get("responsible_department") or effective_dept_id
    effective_assignee = f"{effective_dept_name} - Duty Officer (Demo)"
    effective_sla_days = int(local_rule["sla_days"]) if local_rule else int(cat["sla_days"])

    # Invariant: local require_review=False can NEVER weaken master protections
    master_review = bool(cat["sensitive"]) or bool(cat["identity_hiding"]) or (not bool(cat["auto_resolution_allowed"]))
    require_human_review = master_review or bool(local_rule and local_rule["require_review"])
    identity_protected = bool(cat["sensitive"]) or bool(cat["identity_hiding"])

    sub_date = submitted_on.date() if isinstance(submitted_on, datetime) else submitted_on
    due_date = sub_date + timedelta(days=effective_sla_days)
    is_overdue = bool(reference_date is not None and due_date < reference_date)

    field_check = validate_answers_for_category(cat.get("required_fields", ""), answers, validated_bundle["fields"])
    sup_h, sen_h = parse_escalation_hours(cat.get("escalation_hours"))

    return {
        "policy_version": validated_bundle["version"],
        "category_id": category_id,
        "taluka": taluka,
        "local_rule_matched": local_rule is not None,
        "effective_department_id": effective_dept_id,
        "effective_department_name": effective_dept_name,
        "effective_assignee": effective_assignee,
        "effective_webhook_id": effective_dept_row.get("mock_webhook_id", ""),
        "effective_sla_days": effective_sla_days,
        "submitted_on": sub_date.isoformat(),
        "due_date": due_date.isoformat(),
        "is_overdue": is_overdue,
        "require_human_review": require_human_review,
        "identity_protected": identity_protected,
        "sensitive": bool(cat["sensitive"]),
        "identity_hiding": bool(cat["identity_hiding"]),
        "evidence_mode": cat.get("evidence_mode") or "standard",
        "escalation_hours": [sup_h, sen_h],
        "escalation_hours_raw": f"{sup_h}|{sen_h}",
        **field_check,
    }


def load_v1_baseline_bundle() -> dict[str, Any]:
    """Load the original V1 2-CSV baseline (20 depts, 30 categories, 0 local rules, 0 dynamic fields)."""
    dept_path = settings.DEPARTMENTS_CSV
    cat_path = settings.CATEGORIES_CSV
    _, dept_rows = parse_csv_text(dept_path.read_bytes()) if dept_path.exists() else ([], [])
    _, cat_rows = parse_csv_text(cat_path.read_bytes()) if cat_path.exists() else ([], [])
    return validate_policy_bundle(
        version="V1",
        departments_rows=dept_rows,
        categories_rows=cat_rows,
        local_rules_rows=[],
        fields_rows=[],
    )


def load_bundle_from_folder(folder: Path, version_name: str, master_override_path: Path | None = None) -> dict[str, Any]:
    """Load and validate a 4-CSV policy snapshot folder (V2, V3, V4, or invalid_V3 swap test)."""
    dept_path = folder / "department_directory.csv"
    cat_path = master_override_path if master_override_path is not None else (folder / "grievance_category_master.csv")
    local_path = folder / "local_rules.csv"
    fields_path = folder / "fields.csv"

    _, dept_rows = parse_csv_text(dept_path.read_bytes()) if dept_path.exists() else ([], [])
    _, cat_rows = parse_csv_text(cat_path.read_bytes()) if cat_path.exists() else ([], [])
    _, local_rows = parse_csv_text(local_path.read_bytes()) if local_path.exists() else ([], [])
    _, field_rows = parse_csv_text(fields_path.read_bytes()) if fields_path.exists() else ([], [])

    return validate_policy_bundle(
        version=version_name,
        departments_rows=dept_rows,
        categories_rows=cat_rows,
        local_rules_rows=local_rows,
        fields_rows=field_rows,
    )


async def get_active_policy_version(session: AsyncSession) -> str:
    snap = (await session.execute(select(PolicySnapshot).where(PolicySnapshot.is_active == True))).scalars().first()  # noqa: E712
    return snap.version if snap else "V1"


async def get_active_field_defs(session: AsyncSession, version: str | None = None) -> dict[str, dict[str, Any]]:
    ver = version or await get_active_policy_version(session)
    rows = list((await session.execute(select(FieldDefinition).where(FieldDefinition.version == ver))).scalars().all())
    return {
        r.field_id: {
            "field_id": r.field_id,
            "prompt": r.prompt,
            "type": r.field_type,
            "constraint": r.constraint_str,
        }
        for r in rows
    }


async def lookup_active_local_rule(
    session: AsyncSession, category_id: str, taluka: str, version: str | None = None
) -> LocalRule | None:
    ver = version or await get_active_policy_version(session)
    return (
        await session.execute(
            select(LocalRule).where(
                LocalRule.version == ver,
                LocalRule.category_id == category_id,
                LocalRule.taluka == taluka,
            )
        )
    ).scalars().first()


async def _ensure_specialist_staff_accounts(session: AsyncSession, departments: dict[str, dict[str, str]]) -> None:
    """Seed duty officer & field worker rows for newly added specialist cells D021..D028."""
    from app.config import settings

    pw = settings.OFFICER_BOOTSTRAP_PASSWORD or "Officer1"
    pw_hash = hash_password(pw)
    for did, drow in departments.items():
        dname = drow.get("department_name", did)
        off_id = f"OFF-{did}"
        if await session.get(OfficerUser, off_id) is None:
            session.add(OfficerUser(
                user_id=off_id,
                email=f"officer.{did.lower()}@newnivaran.gov.demo",
                full_name=f"{dname} - Duty Officer (Demo)",
                password_hash=pw_hash,
                role="DEPT_OFFICER",
                department_id=did,
                allowed_talukas="ALL",
                can_unmask_pii=False,
            ))
        fw_id = f"FW-{did}"
        if await session.get(OfficerUser, fw_id) is None:
            session.add(OfficerUser(
                user_id=fw_id,
                email=f"field.{did.lower()}@newnivaran.gov.demo",
                full_name=f"{dname} - Field Crew (Demo)",
                password_hash=pw_hash,
                role="FIELD_WORKER",
                department_id=did,
                allowed_talukas="ALL",
                can_unmask_pii=False,
            ))


async def activate_policy_snapshot(
    session: AsyncSession,
    *,
    validated_bundle: dict[str, Any],
    actor_name: str = "Nodal Officer",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Atomically activate V2/V3/V4 without restart, re-evaluating open cases idempotently."""
    version = validated_bundle["version"]
    now = clock.now()

    if not validated_bundle["valid"]:
        err_log = PolicyVersionLog(
            version=version,
            status="REJECTED",
            actor=actor_name,
            affected_open_cases=0,
            diff_json="{}",
            error_json=json.dumps(validated_bundle["errors"], ensure_ascii=False),
            created_at=now,
        )
        if not dry_run:
            session.add(err_log)
            await session.commit()
        active_ver = await get_active_policy_version(session)
        return {
            "activated": False,
            "status": "REJECTED",
            "attempted_version": version,
            "active_version": active_ver,
            "errors": validated_bundle["errors"],
            "message": f"Policy {version} rejected atomically ({len(validated_bundle['errors'])} error(s)); {active_ver} remains active.",
        }

    prev_snap = (await session.execute(select(PolicySnapshot).where(PolicySnapshot.is_active == True))).scalars().first()  # noqa: E712
    prev_version = prev_snap.version if prev_snap else "V1"
    is_repeat_same = bool(
        prev_snap is not None
        and prev_snap.version == version
        and prev_snap.bundle_sha256 == validated_bundle["bundle_sha256"]
    )

    # Preview / compute blast radius on open live grievances (preserve Completed/Resolved/Closed history untouched!)
    open_stmt = select(Grievance).where(
        Grievance.data_origin == "LIVE_SUBMISSION",
        Grievance.status.notin_(["Closed", "Resolved"]),
    )
    open_cases = list((await session.execute(open_stmt)).scalars().all())

    case_diffs: list[dict[str, Any]] = []
    for g in open_cases:
        if not g.category_id or g.category_id not in validated_bundle["categories"]:
            continue
        try:
            ans = json.loads(g.field_answers_json or "{}")
            if not isinstance(ans, dict):
                ans = {}
        except Exception:
            ans = {}
        eff = evaluate_policy_for_case(
            validated_bundle=validated_bundle,
            category_id=g.category_id,
            taluka=g.broad_location_taluka or "Nanded",
            submitted_on=g.submission_date or now,
            answers=ans,
            reference_date=now.date(),
        )
        old_due = g.sla_due_at.date().isoformat() if g.sla_due_at else None
        wo_rows_cnt = len(
            list((await session.execute(select(WorkOrder.work_order_id).where(WorkOrder.grievance_id == g.grievance_id))).scalars().all())
        )
        case_diffs.append({
            "grievance_id": g.grievance_id,
            "category_id": g.category_id,
            "taluka": g.broad_location_taluka,
            "submission_date": g.submission_date.isoformat() if g.submission_date else None,
            "old_department_id": g.department_id,
            "new_department_id": eff["effective_department_id"],
            "new_department_name": eff["effective_department_name"],
            "effective_assignee": eff["effective_assignee"].replace(" (Demo)", ""),
            "local_rule_matched": eff["local_rule_matched"],
            "old_sla_days": g.sla_days,
            "new_sla_days": eff["effective_sla_days"],
            "old_due_date": old_due,
            "new_due_date": eff["due_date"],
            "required_fields": eff["required_fields"],
            "missing_fields": eff["missing_fields"],
            "invalid_fields": eff["invalid_fields"],
            "require_human_review": eff["require_human_review"],
            "identity_protected": eff["identity_protected"],
            "evidence_mode": eff["evidence_mode"],
            "escalation_hours": eff["escalation_hours"],
            "work_order_count": wo_rows_cnt,
        })

    if dry_run:
        return {
            "activated": False,
            "dry_run": True,
            "status": "PREVIEW_OK",
            "from_version": prev_version,
            "to_version": version,
            "counts": {
                "departments": len(validated_bundle["departments"]),
                "categories": len(validated_bundle["categories"]),
                "local_rules": len(validated_bundle["local_rules"]),
                "fields": len(validated_bundle["fields"]),
            },
            "affected_open_cases": len(case_diffs),
            "case_diffs": case_diffs,
        }

    # 1. Upsert Departments (retains D001..D020, adds D021..D028)
    for did, d in validated_bundle["departments"].items():
        existing_d = await session.get(Department, did)
        if existing_d is None:
            session.add(Department(
                department_id=did,
                department_name=d.get("department_name", did),
                service_scope=d.get("service_scope", ""),
                jurisdiction_type=d.get("jurisdiction_type", "District-wide"),
                jurisdiction_mapping=d.get("jurisdiction_mapping", ""),
                contact_email_demo=d.get("contact_email_demo", ""),
                contact_channel=d.get("contact_channel", "Mock email + mock webhook"),
                mock_webhook_id=d.get("mock_webhook_id", ""),
                is_real_contact=str(d.get("is_real_contact", "")).lower() == "true",
                notes=d.get("notes", ""),
            ))
        else:
            existing_d.department_name = d.get("department_name", existing_d.department_name)
            existing_d.service_scope = d.get("service_scope", existing_d.service_scope)
            existing_d.mock_webhook_id = d.get("mock_webhook_id", existing_d.mock_webhook_id)
            session.add(existing_d)
    await session.flush()
    await _ensure_specialist_staff_accounts(session, validated_bundle["departments"])

    # 2. Upsert Categories (keyed by category_id, never row number!)
    for cid, c in validated_bundle["categories"].items():
        existing_c = await session.get(Category, cid)
        if existing_c is None:
            session.add(Category(
                category_id=cid,
                category=c.get("category", ""),
                subcategory=c.get("subcategory", ""),
                responsible_department_id=c["responsible_department_id"],
                responsible_department=c.get("responsible_department", ""),
                default_assignee=c.get("default_assignee", ""),
                sla_days=int(c["sla_days"]),
                sensitive=bool(c["sensitive"]),
                identity_hiding=bool(c["identity_hiding"]),
                default_priority=c.get("default_priority", "MEDIUM"),
                auto_resolution_allowed=bool(c["auto_resolution_allowed"]),
                policy_note=c.get("policy_note", ""),
                required_fields=c.get("required_fields", ""),
                evidence_mode=c.get("evidence_mode", "standard"),
                escalation_hours=c.get("escalation_hours", "24|12"),
            ))
        else:
            existing_c.category = c.get("category", existing_c.category)
            existing_c.subcategory = c.get("subcategory", existing_c.subcategory)
            existing_c.responsible_department_id = c["responsible_department_id"]
            existing_c.responsible_department = c.get("responsible_department", existing_c.responsible_department)
            existing_c.default_assignee = c.get("default_assignee", existing_c.default_assignee)
            existing_c.sla_days = int(c["sla_days"])
            existing_c.sensitive = bool(c["sensitive"])
            existing_c.identity_hiding = bool(c["identity_hiding"])
            existing_c.default_priority = c.get("default_priority", existing_c.default_priority)
            existing_c.auto_resolution_allowed = bool(c["auto_resolution_allowed"])
            existing_c.policy_note = c.get("policy_note", existing_c.policy_note)
            existing_c.required_fields = c.get("required_fields", "")
            existing_c.evidence_mode = c.get("evidence_mode", "standard")
            existing_c.escalation_hours = c.get("escalation_hours", "24|12")
            session.add(existing_c)

    # 3. Replace LocalRules & FieldDefinitions for this version
    await session.execute(delete(LocalRule).where(LocalRule.version == version))
    await session.execute(delete(FieldDefinition).where(FieldDefinition.version == version))
    for (cid, taluka), lr in validated_bundle["local_rules"].items():
        session.add(LocalRule(
            rule_id=f"{version}:{cid}:{taluka}",
            version=version,
            category_id=cid,
            taluka=taluka,
            department_id=lr["department_id"],
            sla_days=int(lr["sla_days"]),
            require_review=bool(lr["require_review"]),
        ))
    for fid, fd in validated_bundle["fields"].items():
        session.add(FieldDefinition(
            def_id=f"{version}:{fid}",
            version=version,
            field_id=fid,
            prompt=fd["prompt"],
            field_type=fd["type"],
            constraint_str=fd["constraint"],
        ))

    # 4. Deactivate prior snapshots and activate target snapshot
    all_snaps = list((await session.execute(select(PolicySnapshot))).scalars().all())
    for s in all_snaps:
        s.is_active = False
        session.add(s)
    snap_payload = {
        "policy_version": version,
        "activated_at": now.isoformat() + "Z",
        "bundle_sha256": validated_bundle["bundle_sha256"],
        "department_ids": sorted(validated_bundle["departments"].keys()),
        "category_ids": sorted(validated_bundle["categories"].keys()),
        "counts": {
            "departments": len(validated_bundle["departments"]),
            "categories": len(validated_bundle["categories"]),
            "local_rules": len(validated_bundle["local_rules"]),
            "fields": len(validated_bundle["fields"]),
        },
        "fields": validated_bundle["fields"],
    }
    snap = await session.get(PolicySnapshot, version)
    if snap is None:
        snap = PolicySnapshot(version=version)
    snap.is_active = True
    snap.bundle_sha256 = validated_bundle["bundle_sha256"]
    snap.department_count = len(validated_bundle["departments"])
    snap.category_count = len(validated_bundle["categories"])
    snap.local_rule_count = len(validated_bundle["local_rules"])
    snap.field_count = len(validated_bundle["fields"])
    snap.snapshot_json = json.dumps(snap_payload, ensure_ascii=False)
    snap.activated_by = actor_name
    snap.activated_at = now
    session.add(snap)

    # 5. Live Re-Evaluate Open Cases (preserving original ID, submission_date & audit history; idempotent work orders!)
    wo_created_count = 0
    wo_skipped_idempotent = 0
    for g in open_cases:
        if not g.category_id or g.category_id not in validated_bundle["categories"]:
            continue
        try:
            ans = json.loads(g.field_answers_json or "{}")
            if not isinstance(ans, dict):
                ans = {}
        except Exception:
            ans = {}

        eff = evaluate_policy_for_case(
            validated_bundle=validated_bundle,
            category_id=g.category_id,
            taluka=g.broad_location_taluka or "Nanded",
            submitted_on=g.submission_date or now,
            answers=ans,
            reference_date=now.date(),
        )
        old_dept = g.department_id
        old_sla = g.sla_days
        if g.original_sla_due_at is None and g.sla_due_at is not None:
            g.original_sla_due_at = g.sla_due_at

        g.policy_version = version
        g.department_id = eff["effective_department_id"]
        g.assigned_officer = eff["effective_assignee"]
        g.sla_days = eff["effective_sla_days"]
        g.evidence_mode = eff["evidence_mode"]
        # Count effective SLA from original submission_date!
        base_sub = g.submission_date or now
        g.sla_due_at = base_sub + timedelta(days=eff["effective_sla_days"])

        if eff["sensitive"]:
            g.sensitive = True
            g.ai_auto_closed = False
        if eff["identity_hiding"]:
            g.identity_hiding = True
        if eff["require_human_review"]:
            g.ai_auto_closed = False
            if eff["identity_protected"]:
                g.status = "Policy Held"
            elif g.status in {"Submitted", "Resolved"}:
                g.status = "In Progress"
            g.policy_gate_reason = (
                f"[POLICY_{version}_HUMAN_REVIEW] Human review required under {version} "
                f"({'local_rules.csv' if eff['local_rule_matched'] else 'category master'}; "
                f"identity_protected={eff['identity_protected']})."
            )
            try:
                sd = json.loads(g.structured_draft_json or "{}")
                if not isinstance(sd, dict):
                    sd = {}
            except Exception:
                sd = {}
            sd["triage_track"] = "TRACK_2_SENSITIVE_HUMAN_REVIEW"
            sd["policy_version"] = version
            sd["require_human_review"] = True
            g.structured_draft_json = json.dumps(sd, ensure_ascii=False)

        needed = eff["missing_fields"] + eff["invalid_fields"]
        g.missing_fields_json = json.dumps(needed, ensure_ascii=False)
        session.add(g)

        # Open or update CitizenFollowUp for missing/invalid schema fields without losing report!
        if needed:
            existing_fup = (
                await session.execute(
                    select(CitizenFollowUp).where(
                        CitizenFollowUp.grievance_id == g.grievance_id,
                        CitizenFollowUp.kind == "MISSING_FIELDS",
                        CitizenFollowUp.status != "ANSWERED",
                    )
                )
            ).scalars().first()
            if existing_fup is None:
                session.add(CitizenFollowUp(
                    grievance_id=g.grievance_id,
                    kind="MISSING_FIELDS",
                    status="WAITING",
                    is_urgent=(g.priority in {"HIGH", "CRITICAL"} or g.sensitive),
                    missing_fields_json=g.missing_fields_json,
                    requested_at=now,
                ))
            else:
                existing_fup.missing_fields_json = g.missing_fields_json
                session.add(existing_fup)
        else:
            # Close open missing-field followups if target version no longer requires missing fields
            open_fups = list(
                (
                    await session.execute(
                        select(CitizenFollowUp).where(
                            CitizenFollowUp.grievance_id == g.grievance_id,
                            CitizenFollowUp.kind == "MISSING_FIELDS",
                            CitizenFollowUp.status != "ANSWERED",
                        )
                    )
                ).scalars().all()
            )
            for ofup in open_fups:
                ofup.status = "ANSWERED"
                ofup.answered_at = now
                session.add(ofup)

        # Idempotent WorkOrder update/creation (NEVER creates a second work order on repeat import!)
        eff_dept_id = eff["effective_department_id"]
        idem_key = f"POLICY-{hashlib.sha256(f'{g.grievance_id}:{version}:{eff_dept_id}'.encode()).hexdigest()[:20]}"
        existing_wo = (
            await session.execute(select(WorkOrder).where(WorkOrder.idempotency_key == idem_key))
        ).scalars().first()
        if existing_wo is not None or is_repeat_same:
            wo_skipped_idempotent += 1
        elif old_dept != eff["effective_department_id"]:
            # Update active work order department or create one deterministically keyed
            active_wo = (
                await session.execute(
                    select(WorkOrder).where(
                        WorkOrder.grievance_id == g.grievance_id,
                        WorkOrder.work_status != "VERIFIED",
                    )
                )
            ).scalars().first()
            new_worker_id = f"FW-{eff['effective_department_id']}"
            new_worker_name = f"{eff['effective_department_name']} - Field Crew (Demo)"
            if active_wo is not None:
                active_wo.department_id = eff["effective_department_id"]
                active_wo.mock_webhook_id = eff["effective_webhook_id"]
                active_wo.idempotency_key = idem_key
                active_wo.assigned_worker_id = new_worker_id
                active_wo.assigned_worker_name = new_worker_name
                active_wo.updated_at = now
                session.add(active_wo)
            else:
                session.add(WorkOrder(
                    work_order_id=f"WO-{uuid.uuid4().hex[:8].upper()}",
                    grievance_id=g.grievance_id,
                    department_id=eff["effective_department_id"],
                    mock_webhook_id=eff["effective_webhook_id"],
                    target_url="mock://policy-reroute",
                    payload_json=json.dumps({"policy_version": version, "sla_days": eff["effective_sla_days"]}),
                    delivery_status="DISPATCHED_MOCK",
                    idempotency_key=idem_key,
                    assigned_worker_id=new_worker_id,
                    assigned_worker_name=new_worker_name,
                    work_status="ASSIGNED",
                    created_at=now,
                    updated_at=now,
                ))
                wo_created_count += 1
            # Keep serialized worker assignment aligned with rerouted department
            try:
                sd = json.loads(g.structured_draft_json or "{}")
                if not isinstance(sd, dict):
                    sd = {}
            except Exception:
                sd = {}
            if not eff["identity_protected"]:
                sd["assigned_worker_id"] = new_worker_id
                sd["assigned_worker_name"] = new_worker_name.replace(" (Demo)", "")
            g.structured_draft_json = json.dumps(sd, ensure_ascii=False)
            session.add(g)

        if not is_repeat_same:
            await append_audit_log(
                session,
                grievance_id=g.grievance_id,
                actor="AI_SYSTEM",
                agent_or_officer_name=f"LivePolicyEngine ({version})",
                action_type="LIVE_POLICY_REEVALUATION",
                policy_rule_applied=f"POLICY_{version}_LIVE_SWAP",
                reasoning=(
                    f"Re-evaluated under {version}: dept {old_dept}->{g.department_id}, "
                    f"SLA {old_sla}d->{g.sla_days}d (due {eff['due_date']} from original submission), "
                    f"evidence={g.evidence_mode}, missing_fields={[f['field_id'] for f in needed]}."
                ),
            )

    log_status = "IDEMPOTENT_NOOP" if is_repeat_same else "ACTIVATED"
    session.add(PolicyVersionLog(
        version=version,
        status=log_status,
        actor=actor_name,
        affected_open_cases=len(case_diffs),
        diff_json=json.dumps({"from": prev_version, "to": version, "cases": case_diffs[:25]}, ensure_ascii=False),
        error_json="[]",
        created_at=now,
    ))
    await session.commit()
    await invalidate_public_stats()

    # Mirror active JSON snapshot to disk for zero-latency inspection
    try:
        ACTIVE_SNAPSHOT_JSON.write_text(json.dumps(snap_payload, indent=2), encoding="utf-8")
    except OSError:
        pass

    return {
        "activated": True,
        "status": log_status,
        "idempotent_repeat": is_repeat_same,
        "from_version": prev_version,
        "active_version": version,
        "bundle_sha256": validated_bundle["bundle_sha256"],
        "counts": snap_payload["counts"],
        "affected_open_cases": len(case_diffs),
        "work_orders_created": wo_created_count,
        "work_orders_skipped_idempotent": wo_skipped_idempotent,
        "case_diffs": case_diffs,
    }
