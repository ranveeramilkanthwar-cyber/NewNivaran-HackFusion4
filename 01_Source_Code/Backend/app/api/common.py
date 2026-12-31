from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import inspect
import ipaddress
import json
import logging
import socket
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import urlparse
import uuid

import httpx
from fastapi import HTTPException, status

from sqlmodel import select
from app.config import settings
from app.db.models import (
    AuditLog,
    Department,
    Grievance,
    NotificationLog,
    OfficerUser,
    WorkOrder,
    utcnow,
)
from app.db.repository import append_audit_log
from app.security.pii_vault import scrub_pii_text

logger = logging.getLogger(__name__)

AI_DISCLAIMER = (
    "AI-Generated • Unverified — Advisory recommendation only; human verification "
    "governs policy and final accountability."
)

NANDED_TALUKAS: List[str] = [
    "Nanded",
    "Ardhapur",
    "Mudkhed",
    "Bhokar",
    "Biloli",
    "Degloor",
    "Kandhar",
    "Loha",
    "Naigaon",
    "Hadgaon",
    "Kinwat",
    "Mahur",
    "Dharmabad",
    "Umri",
    "Himayatnagar",
    "Mukhed",
]

ALLOWED_STATUSES = {
    "Submitted",
    "Policy Held",
    "In Progress",
    "Resolved",
    "Closed",
    "Disputed",
}

SENSITIVE_PII_KEYS = {
    "reporter_name",
    "reporter_phone",
    "reporter_email",
    "phone",
    "email",
    "aadhaar",
    "address",
    "exact_address",
}


def as_naive_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """Normalize aware or naive UTC datetime to naive UTC for safe comparison/subtraction."""
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


async def call_maybe_async(fn: Any, *args: Any, **kwargs: Any) -> Any:
    """Invoke a function whether sync or async."""
    res = fn(*args, **kwargs)
    if inspect.isawaitable(res):
        return await res
    return res


def safe_json_loads(raw: Optional[str], default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def strip_pii_keys(obj: Any) -> Any:
    """Recursively remove reporter PII keys from structured JSON drafts before display."""
    if isinstance(obj, dict):
        return {
            k: strip_pii_keys(v)
            for k, v in obj.items()
            if str(k).lower() not in SENSITIVE_PII_KEYS
        }
    if isinstance(obj, list):
        return [strip_pii_keys(item) for item in obj]
    return obj


def extract_scrubbed_pii(text: Optional[str]) -> Tuple[str, Dict[str, Any]]:
    """Run scrub_pii_text safely and unpack (scrubbed_text, extracted_dict)."""
    if not text:
        return "", {"phones": [], "emails": [], "id_numbers": [], "pii_detected": False}
    try:
        res = scrub_pii_text(text)
        if isinstance(res, tuple):
            scrubbed = str(res[0])
            extracted = res[1] if len(res) > 1 and isinstance(res[1], dict) else {}
            return scrubbed, extracted
        return str(res), {}
    except Exception:
        return text, {}


def safe_scrub_text(text: Optional[str]) -> str:
    scrubbed, _ = extract_scrubbed_pii(text)
    return scrubbed


def _scrub_nested_strings(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _scrub_nested_strings(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_scrub_nested_strings(item) for item in obj]
    if isinstance(obj, str):
        return safe_scrub_text(obj)
    return obj


def _mask_recipient_display(recipient: Optional[str], channel: str = "") -> str:
    val = str(recipient or "").strip()
    if not val or val.startswith("ANON-") or "PROTECTED" in val.upper():
        return "Protected Contact"
    return val


TALUKA_CENTROID_COORDS: Dict[str, Tuple[float, float]] = {
    "Nanded": (19.1602, 77.3149),
    "Ardhapur": (19.2711, 77.3812),
    "Mudkhed": (19.1704, 77.5157),
    "Bhokar": (19.2167, 77.6689),
    "Biloli": (18.7735, 77.7278),
    "Degloor": (18.5504, 77.5754),
    "Kandhar": (18.8824, 77.1995),
    "Loha": (18.9525, 77.1103),
    "Naigaon": (18.8781, 77.5133),
    "Hadgaon": (19.4932, 77.6664),
    "Kinwat": (19.6311, 78.2036),
    "Mahur": (19.8358, 77.9125),
    "Dharmabad": (18.8992, 77.8547),
    "Umri": (19.0442, 77.6949),
    "Himayatnagar": (19.4036, 77.8712),
    "Mukhed": (18.7043, 77.3627),
}


def resolve_grievance_map_location(
    g: Grievance,
    draft_dict: Dict[str, Any],
    *,
    allow_exact_protected: bool = False,
) -> Dict[str, Any]:
    """Return Leaflet-ready {lat, lng, taluka, locality, source} respecting privacy protection."""
    tal = (g.broad_location_taluka or "Nanded").strip() or "Nanded"
    is_prot = bool(g.identity_hiding or g.sensitive)
    loc = "" if (is_prot and not allow_exact_protected) else (g.broad_location_locality or "")
    fallback_lat, fallback_lng = TALUKA_CENTROID_COORDS.get(tal, (19.1602, 77.3149))

    if is_prot and not allow_exact_protected:
        return {
            "lat": fallback_lat,
            "lng": fallback_lng,
            "taluka": tal,
            "locality": "PROTECTED",
            "source": "taluka_protected",
        }

    ml = draft_dict.get("map_location")
    if isinstance(ml, dict) and ml.get("lat") is not None and ml.get("lng") is not None:
        try:
            return {
                "lat": round(float(ml["lat"]), 6),
                "lng": round(float(ml["lng"]), 6),
                "taluka": str(ml.get("taluka") or tal),
                "locality": str(ml.get("locality") or loc),
                "source": str(ml.get("source") or "map_pin"),
            }
        except Exception:
            pass

    gc = draft_dict.get("geo_coords")
    if isinstance(gc, dict) and gc.get("lat") is not None and gc.get("lng") is not None:
        try:
            return {
                "lat": round(float(gc["lat"]), 6),
                "lng": round(float(gc["lng"]), 6),
                "taluka": tal,
                "locality": loc,
                "source": "geo_camera",
            }
        except Exception:
            pass

    return {
        "lat": fallback_lat,
        "lng": fallback_lng,
        "taluka": tal,
        "locality": loc,
        "source": "voice_text_auto",
    }


def serialize_grievance_public(
    g: Grievance,
    department_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Citizen/public-safe grievance view — NEVER leaks reporter PII or confidential vault tokens."""
    is_protected = bool(g.identity_hiding or g.sensitive)
    complaint_text = safe_scrub_text(g.complaint_text) if is_protected else g.complaint_text
    draft = strip_pii_keys(safe_json_loads(g.structured_draft_json, {}))
    if is_protected:
        draft = _scrub_nested_strings(draft)
    attachments = safe_json_loads(g.attachment_keys_json, [])
    ai_summary_val = (
        safe_scrub_text(g.ai_summary) if is_protected and g.ai_summary else g.ai_summary
    )
    sla_due = g.sla_due_at or (
        (g.submission_date + timedelta(days=g.sla_days or 5)) if g.submission_date else None
    )

    draft_dict = draft if isinstance(draft, dict) else {}
    triage_track = str(draft_dict.get("triage_track") or "").strip()
    if not triage_track:
        if is_protected or g.status == "Policy Held":
            triage_track = "TRACK_2_SENSITIVE_HUMAN_REVIEW"
        elif g.incident_group_id:
            triage_track = "TRACK_3_VERIFY_DUPLICATE_FRAUD_SLA"
        elif g.ai_auto_closed:
            triage_track = "TRACK_1_AI_AUTO_DISPATCH"
        else:
            triage_track = "TRACK_2_SENSITIVE_HUMAN_REVIEW"

    return {
        "grievance_id": g.grievance_id,
        "incident_group_id": None if is_protected else g.incident_group_id,
        "pii_protected": is_protected,
        "identity_protected": is_protected,
        "complaint_text": complaint_text,
        "detected_language": g.detected_language,
        "translated_english_text": (
            safe_scrub_text(g.translated_english_text)
            if is_protected and g.translated_english_text
            else g.translated_english_text
        ),
        "structured_draft": draft_dict,
        "source_channel": str(draft_dict.get("channel") or "web_portal"),
        "triage_track": triage_track,
        "scenario_type": str(draft_dict.get("scenario_type") or (
            "sensitive_human_review" if is_protected else ("duplicate_cluster_alert" if g.incident_group_id else "routine_automated")
        )),
        "fraud_risk_score": float(draft_dict.get("fraud_risk_score") or 0.0),
        "verification_flags": list(draft_dict.get("verification_flags") or []),
        "image_verification": (
            draft_dict.get("image_verification")
            if isinstance(draft_dict.get("image_verification"), dict)
            else None
        ),
        "gemini_triage": (
            draft_dict.get("gemini_triage")
            if isinstance(draft_dict.get("gemini_triage"), dict)
            else None
        ),
        "review_routing": str(
            (draft_dict.get("gemini_triage") or {}).get("review_routing")
            if isinstance(draft_dict.get("gemini_triage"), dict)
            else (
                "HUMAN_OFFICER_REQUIRED"
                if is_protected
                else (
                    "SCAM_FRAUD_REVIEW"
                    if float(draft_dict.get("fraud_risk_score") or 0.0) >= 0.55
                    else ("DUPLICATE_REVIEW" if g.incident_group_id else "HUMAN_OFFICER_REQUIRED")
                )
            )
        ),
        "assigned_worker_id": None if is_protected else draft_dict.get("assigned_worker_id"),
        "assigned_worker_name": None if is_protected else draft_dict.get("assigned_worker_name"),
        "category_id": g.category_id,
        "category": g.category,
        "subcategory": g.subcategory,
        "department_id": g.department_id,
        "department_name": department_name,
        "assigned_officer": (
            "Protected Review Queue"
            if is_protected
            else ((g.assigned_officer or "").replace(" (Demo)", "") or None)
        ),
        "broad_location_taluka": g.broad_location_taluka,
        "broad_location_locality": "PROTECTED" if is_protected else g.broad_location_locality,
        "h3_cell_index": None if is_protected else g.h3_cell_index,
        "map_location": resolve_grievance_map_location(g, draft_dict, allow_exact_protected=False),
        "attachment_keys": attachments if isinstance(attachments, list) else [],
        "field_evidence": (
            draft_dict.get("field_evidence")
            if isinstance(draft_dict.get("field_evidence"), list)
            else []
        ),
        "before_image_hint": g.before_image_hint,
        "after_image_hint": g.after_image_hint,
        "submission_date": g.submission_date.isoformat() if g.submission_date else None,
        "sla_due_at": sla_due.isoformat() if sla_due else None,
        "resolution_date": g.resolution_date.isoformat() if g.resolution_date else None,
        "status": g.status,
        "resolution_text": g.resolution_text,
        "citizen_feedback": g.citizen_feedback,
        "citizen_rating": g.citizen_rating,
        "priority": g.priority,
        "holistic_priority_score": g.holistic_priority_score,
        "sla_days": g.sla_days,
        "sla_breach_risk": g.sla_breach_risk,
        "sla_risk_label": g.sla_risk_label,
        "sla_bottleneck_note": g.sla_bottleneck_note,
        "sensitive": bool(g.sensitive),
        "identity_hiding": bool(g.identity_hiding),
        "ai_summary": ai_summary_val,
        "sentiment": g.sentiment,
        "ai_confidence": g.ai_confidence,
        "policy_gate_reason": g.policy_gate_reason,
        "resolution_actor": g.resolution_actor,
        "ai_auto_closed": bool(g.ai_auto_closed),
        "data_origin": g.data_origin,
        "policy_version": getattr(g, "policy_version", "V1") or "V1",
        "original_sla_due_at": g.original_sla_due_at.isoformat() if getattr(g, "original_sla_due_at", None) else None,
        "field_answers": safe_json_loads(getattr(g, "field_answers_json", "{}"), {}),
        "missing_fields": safe_json_loads(getattr(g, "missing_fields_json", "[]"), []),
        "evidence_mode": getattr(g, "evidence_mode", "standard") or "standard",
        "escalation_level": getattr(g, "escalation_level", "L1_DUTY_OFFICER") or "L1_DUTY_OFFICER",
        "active_level_due_at": g.active_level_due_at.isoformat() if getattr(g, "active_level_due_at", None) else None,
        "human_intervention_flagged": bool(getattr(g, "human_intervention_flagged", False)),
        "adversarial_events": safe_json_loads(getattr(g, "adversarial_events_json", "[]"), []),
        "forensic_report": safe_json_loads(getattr(g, "forensic_report_json", None), None),
        "ai_disclaimer": AI_DISCLAIMER,
    }


def serialize_grievance_officer(
    g: Grievance,
    department_name: Optional[str] = None,
    has_vault_record: bool = False,
) -> Dict[str, Any]:
    """Officer view preserving explainability metadata & vault token while keeping PII masked until unmasked."""
    payload = serialize_grievance_public(g, department_name=department_name)
    is_protected = bool(g.identity_hiding or g.sensitive or has_vault_record)
    payload["reporter_token"] = (
        g.reporter_token
        if (g.reporter_token and g.reporter_token.startswith("ANON-"))
        else ("PROTECTED-ANON" if is_protected else (g.reporter_token or "CITIZEN-STANDARD"))
    )
    payload["incident_group_id"] = g.incident_group_id
    payload["h3_cell_index"] = g.h3_cell_index
    draft_raw = safe_json_loads(g.structured_draft_json, {})
    payload["map_location"] = resolve_grievance_map_location(
        g, draft_raw if isinstance(draft_raw, dict) else {}, allow_exact_protected=True
    )
    payload["langfuse_trace_id"] = g.langfuse_trace_id
    payload["langfuse_trace_url"] = g.langfuse_trace_url or settings.LANGFUSE_PUBLIC_PROJECT_URL
    payload["pii_masked"] = is_protected
    payload["has_vault_record"] = bool(has_vault_record)
    return payload


def is_full_scope_officer(officer: OfficerUser) -> bool:
    return (
        officer.role in {"SUPERVISOR", "NODAL_ADMIN"}
        or officer.department_id == "D020"
    )


def officer_allowed_talukas(officer: OfficerUser) -> Optional[set[str]]:
    raw = (officer.allowed_talukas or "ALL").strip()
    if not raw or raw.upper() == "ALL":
        return None
    return {item.strip().lower() for item in raw.split(",") if item.strip()}


def check_officer_case_access(officer: OfficerUser, grievance: Grievance) -> bool:
    """Evaluate ABAC permission for an officer viewing or mutating a grievance."""
    if is_full_scope_officer(officer):
        return True
    talukas = officer_allowed_talukas(officer)
    if talukas is not None:
        if (grievance.broad_location_taluka or "").strip().lower() not in talukas:
            return False
    if officer.role == "SENSITIVE_LIAISON":
        if grievance.sensitive or grievance.identity_hiding:
            return True
        return grievance.department_id == officer.department_id
    return grievance.department_id == officer.department_id


async def enforce_abac(
    require_abac_fn: Any,
    officer: OfficerUser,
    grievance: Grievance,
) -> None:
    """Delegate to auth.require_abac_case_access and enforce local ABAC guard."""
    if require_abac_fn is not None:
        try:
            res = await call_maybe_async(require_abac_fn, officer, grievance)
            if res is False:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="ABAC access denied for this grievance.",
                )
        except HTTPException:
            raise
        except TypeError:
            pass
    if not check_officer_case_access(officer, grievance):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ABAC policy restricts access to your assigned department/taluka scope.",
        )


async def safe_append_audit_log(
    session: Any,
    *,
    grievance_id: str,
    actor: str,
    agent_or_officer_name: str,
    action_type: str,
    reasoning: str,
    model: Optional[str] = None,
    confidence: Optional[float] = None,
    policy_rule_applied: Optional[str] = None,
    langfuse_span_id: Optional[str] = None,
) -> AuditLog:
    """Call repository.append_audit_log cleanly regardless of minor parameter variance."""
    sig = inspect.signature(append_audit_log)
    candidate_kwargs = {
        "session": session,
        "grievance_id": grievance_id,
        "actor": actor,
        "agent_or_officer_name": agent_or_officer_name,
        "action_type": action_type,
        "reasoning": reasoning,
        "model": model,
        "confidence": confidence,
        "policy_rule_applied": policy_rule_applied,
        "langfuse_span_id": langfuse_span_id,
    }
    accepted = {k: v for k, v in candidate_kwargs.items() if k in sig.parameters}
    if "session" not in accepted and len(sig.parameters) > 0:
        first_param = next(iter(sig.parameters))
        accepted[first_param] = session

    result = append_audit_log(**accepted)
    if inspect.isawaitable(result):
        return await result
    return result


def sign_webhook_payload(payload_bytes: bytes) -> str:
    digest = hmac.new(
        settings.WEBHOOK_HMAC_SECRET.encode("utf-8"),
        payload_bytes,
        hashlib.sha256,
    ).hexdigest()
    return f"sha256={digest}"


def validate_webhook_url(url: str) -> Tuple[bool, str]:
    """Validate external webhook URL against SSRF rules, allowed hosts, and resolved private IPs."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        return False, "Only http/https webhook URLs are permitted."
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return False, "Missing webhook hostname."

    try:
        from app.security.ssrf_guard import validate_webhook_url as ext_validate  # type: ignore

        ok = ext_validate(url)
        allowed_ok = bool(ok[0]) if isinstance(ok, tuple) else bool(ok)
        if not allowed_ok:
            reason = str(ok[1]) if isinstance(ok, tuple) and len(ok) > 1 else "Rejected by ssrf_guard"
            return False, reason
    except ImportError:
        allowed = settings.allowed_webhook_hosts_list
        if not any(host == entry or host.endswith(f".{entry}") for entry in allowed):
            return False, f"Webhook host '{host}' is not in WEBHOOK_ALLOWED_HOSTS."
    except Exception as exc:
        return False, f"SSRF validation rejected URL: {exc}"

    if host in {"localhost", "127.0.0.1"}:
        return True, "Allowlisted local demo webhook host."

    try:
        addr_infos = socket.getaddrinfo(host, None)
        for info in addr_infos:
            ip_obj = ipaddress.ip_address(info[4][0])
            if (
                ip_obj.is_private
                or ip_obj.is_loopback
                or ip_obj.is_link_local
                or ip_obj.is_multicast
                or ip_obj.is_reserved
                or ip_obj.is_unspecified
            ):
                return False, f"Webhook hostname resolved to restricted IP {ip_obj}."
    except socket.gaierror:
        return True, "Hostname accepted via allowlist (offline DNS)."
    return True, "Webhook URL passed SSRF validation."


async def resolve_field_worker_for_department(
    session: Any,
    department_id: Optional[str],
    explicit_worker_id: Optional[str] = None,
) -> Optional[OfficerUser]:
    """Resolve explicit or default FIELD_WORKER account matching department_id (fallback D020 rapid crew)."""
    if explicit_worker_id:
        explicit = (
            await session.execute(
                select(OfficerUser).where(
                    OfficerUser.user_id == explicit_worker_id.strip(),
                    OfficerUser.is_active == True,  # noqa: E712
                )
            )
        ).scalar_one_or_none()
        if explicit is not None:
            return explicit

    if department_id:
        dept_worker = (
            await session.execute(
                select(OfficerUser).where(
                    OfficerUser.role == "FIELD_WORKER",
                    OfficerUser.department_id == department_id.strip(),
                    OfficerUser.is_active == True,  # noqa: E712
                )
            )
        ).scalars().first()
        if dept_worker is not None:
            return dept_worker

    return (
        await session.execute(
            select(OfficerUser).where(
                OfficerUser.role == "FIELD_WORKER",
                OfficerUser.department_id == "D020",
                OfficerUser.is_active == True,  # noqa: E712
            )
        )
    ).scalars().first()


async def dispatch_work_order_record(
    session: Any,
    *,
    grievance: Grievance,
    department: Optional[Department],
    event_type: str = "WORK_ORDER_DISPATCH",
    incident_group_id: Optional[str] = None,
    notes: Optional[str] = None,
    explicit_target_url: Optional[str] = None,
    linked_grievance_ids: Optional[Iterable[str]] = None,
    assigned_worker_id: Optional[str] = None,
) -> WorkOrder:
    """Create a WorkOrder record and safely dispatch an HMAC-signed webhook or mock outbox."""
    work_order_id = f"WO-{uuid.uuid4().hex[:8].upper()}"
    idempotency_key = f"{grievance.grievance_id}:{event_type}:{uuid.uuid4().hex[:10]}"
    mock_webhook_id = (
        department.mock_webhook_id
        if department and department.mock_webhook_id
        else f"MOCK-WEBHOOK-{grievance.department_id or 'GENERAL'}"
    )

    candidate_url = (explicit_target_url or settings.WEBHOOK_BASE_URL or "").strip()
    if not candidate_url and department and department.webhook_url and department.is_real_contact:
        candidate_url = department.webhook_url.strip()

    is_protected = bool(grievance.identity_hiding or grievance.sensitive)
    summary_text = (
        grievance.ai_summary
        or (safe_scrub_text(grievance.complaint_text)[:220] if is_protected else grievance.complaint_text[:220])
    )
    sla_due = grievance.sla_due_at or (
        (grievance.submission_date + timedelta(days=grievance.sla_days or 5))
        if grievance.submission_date
        else utcnow() + timedelta(days=grievance.sla_days or 5)
    )

    payload: Dict[str, Any] = {
        "event": event_type,
        "work_order_id": work_order_id,
        "idempotency_key": idempotency_key,
        "grievance_id": grievance.grievance_id,
        "incident_group_id": incident_group_id or grievance.incident_group_id,
        "linked_grievance_ids": list(linked_grievance_ids or [grievance.grievance_id]),
        "department_id": grievance.department_id,
        "department_name": department.department_name if department else "",
        "mock_webhook_id": mock_webhook_id,
        "broad_location_taluka": grievance.broad_location_taluka,
        "broad_location_locality": grievance.broad_location_locality if not is_protected else "PROTECTED-LOCALITY",
        "priority": grievance.priority,
        "sla_due_at": sla_due.isoformat(),
        "sensitive": bool(grievance.sensitive),
        "identity_hiding": bool(grievance.identity_hiding),
        "reporter_token": "PROTECTED" if is_protected else "CITIZEN-STANDARD",
        "ai_summary": summary_text,
        "notes": notes or "",
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    payload_bytes = json.dumps(payload, default=str, ensure_ascii=False).encode("utf-8")
    signature = sign_webhook_payload(payload_bytes)

    delivery_status = "DISPATCHED_MOCK"
    http_status: Optional[int] = 200
    target_display = f"mock://{mock_webhook_id}"

    if candidate_url and ".invalid" not in candidate_url.lower():
        ok, reason = validate_webhook_url(candidate_url)
        if not ok:
            raise HTTPException(status_code=400, detail=f"Webhook blocked by SSRF guard: {reason}")
        target_display = candidate_url
        try:
            async with httpx.AsyncClient(timeout=5.0, follow_redirects=False) as client:
                resp = await client.post(
                    candidate_url,
                    content=payload_bytes,
                    headers={
                        "Content-Type": "application/json",
                        "X-NewNivaran-Signature": signature,
                        "X-Idempotency-Key": idempotency_key,
                    },
                )
            http_status = resp.status_code
            delivery_status = "DELIVERED_WEBHOOK" if 200 <= resp.status_code < 300 else "WEBHOOK_HTTP_ERROR"
        except Exception as exc:
            logger.warning("Webhook delivery failed (%s); recorded mock outbox fallback: %s", candidate_url, exc)
            delivery_status = "DISPATCHED_MOCK_FALLBACK"
            http_status = None

    dept_id = grievance.department_id or (department.department_id if department else "D020")
    worker = await resolve_field_worker_for_department(session, dept_id, assigned_worker_id)

    work_order = WorkOrder(
        work_order_id=work_order_id,
        grievance_id=grievance.grievance_id,
        incident_group_id=incident_group_id or grievance.incident_group_id,
        department_id=dept_id,
        mock_webhook_id=mock_webhook_id,
        target_url=target_display,
        payload_json=payload_bytes.decode("utf-8"),
        delivery_status=delivery_status,
        http_status=http_status,
        idempotency_key=idempotency_key,
        retry_count=0,
        assigned_worker_id=worker.user_id if worker else None,
        assigned_worker_name=worker.full_name if worker else None,
        work_status="ASSIGNED",
        field_notes=notes or None,
        updated_at=utcnow(),
    )
    session.add(work_order)
    return work_order


def add_simulated_notification(
    session: Any,
    *,
    grievance: Grievance,
    channel: str,
    subject: str,
    message_preview: str,
    attachment_keys: Optional[Sequence[str]] = None,
) -> NotificationLog:
    """Create a zero-PII notification log and dispatch private Telegram + WhatsApp text & images."""
    from app.whatsapp_client import is_whatsapp_configured, schedule_whatsapp_notification

    recipient_masked = (
        "Protected Contact"
        if grievance.identity_hiding
        or grievance.sensitive
        or (grievance.reporter_token and grievance.reporter_token.startswith("ANON-"))
        else "citizen-***@demo.invalid" if channel == "EMAIL" else "+91-XXXXXX0000"
    )
    ch_upper = (channel or "").upper()
    wa_ready = is_whatsapp_configured()
    notif = NotificationLog(
        grievance_id=grievance.grievance_id,
        channel=channel,
        recipient_masked=recipient_masked,
        subject=subject,
        message_preview=message_preview[:300],
        status="QUEUED_TWILIO" if (ch_upper == "WHATSAPP" and wa_ready) else "SENT_SIMULATED",
    )
    session.add(notif)
    if ch_upper != "EMAIL":
        resolved_keys: List[str] = []
        if attachment_keys is not None:
            resolved_keys = [str(k) for k in attachment_keys if k]
        else:
            try:
                raw_keys = json.loads(grievance.attachment_keys_json or "[]")
                if isinstance(raw_keys, list):
                    resolved_keys = [str(k) for k in raw_keys if k]
            except Exception:
                resolved_keys = []
        is_masked = bool(
            grievance.identity_hiding
            or grievance.sensitive
            or (grievance.reporter_token and grievance.reporter_token.startswith("ANON-"))
        )
        try:
            from app.telegram_bot import schedule_telegram_notification

            schedule_telegram_notification(
                grievance_id=grievance.grievance_id,
                citizen_id=grievance.citizen_id,
                subject=subject,
                message_preview=message_preview,
                masked=is_masked,
                attachment_keys=resolved_keys,
            )
        except Exception:
            pass
        try:
            schedule_whatsapp_notification(
                grievance_id=grievance.grievance_id,
                citizen_id=grievance.citizen_id,
                subject=subject,
                message_preview=message_preview,
                masked=is_masked,
                attachment_keys=resolved_keys,
            )
        except Exception:
            pass
    return notif
