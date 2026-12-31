"""Agent 6 — Real-World Action Execution (DB, WorkOrders, SSRF-Safe Webhooks, Notifications & Dispute Loop)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import logging
import secrets
from typing import Any
import uuid

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.config import settings
from app.core.json_config import load_json_config
from app.telegram_bot import schedule_telegram_notification
from app.whatsapp_client import is_whatsapp_configured, schedule_whatsapp_notification
from app.db.models import (
    Department,
    Grievance,
    IncidentGroup,
    NotificationLog,
    OfficerUser,
    WorkOrder,
    utcnow,
)
from app.db.repository import append_audit_log, get_department

logger = logging.getLogger(__name__)


def _scrub_text_safe(text: str) -> str:
    if not text:
        return ""
    try:
        from app.security.pii_vault import scrub_pii_text

        res = scrub_pii_text(text)
        return res[0] if isinstance(res, tuple) else str(res)
    except Exception:
        return text


def _anon_token_safe() -> str:
    try:
        from app.security.pii_vault import generate_reporter_token

        tok = str(generate_reporter_token())
        return tok if tok.startswith("ANON-") else f"ANON-{secrets.token_hex(3).upper()}"
    except Exception:
        return f"ANON-{secrets.token_hex(3).upper()}"


def _validate_webhook_safe(url: str) -> bool:
    try:
        from app.security.ssrf_guard import validate_webhook_url

        res = validate_webhook_url(url)
        return bool(res[0]) if isinstance(res, tuple) else bool(res)
    except Exception:
        return False


def _sign_payload_safe(payload_bytes: bytes) -> str:
    try:
        from app.security.ssrf_guard import sign_webhook_payload

        return str(sign_webhook_payload(payload_bytes))
    except Exception:
        return hmac.new(
            settings.WEBHOOK_HMAC_SECRET.encode("utf-8"),
            payload_bytes,
            hashlib.sha256,
        ).hexdigest()


def _humanized_resolution_copy(
    lang: str,
    grievance: Grievance,
    dept_name: str,
) -> str:
    area = (
        f"{grievance.broad_location_locality}, {grievance.broad_location_taluka}"
        if grievance.broad_location_locality
        else grievance.broad_location_taluka
    )
    issue = grievance.subcategory or grievance.category or "your civic request"
    sla_days = grievance.sla_days or 5
    tpls = (load_json_config("notification_templates.json", {}) or {}).get("dispatch_copy") or {}
    tmpl = tpls.get(lang) or tpls.get("en") or (
        "Your grievance ({gid}) has been routed to {dept_name} for '{issue}' in {area} (SLA: {sla_days} day(s))."
    )
    return str(tmpl).format(gid=grievance.grievance_id, dept_name=dept_name, area=area, issue=issue, sla_days=sla_days)


def _humanized_notification_copy(
    lang: str,
    grievance: Grievance,
    dept_name: str,
    is_auto_routed: bool,
    mask_identity: bool,
) -> tuple[str, str]:
    gid = grievance.grievance_id
    sla_days = grievance.sla_days or 5
    notifs = (load_json_config("notification_templates.json", {}) or {}).get("notifications") or {}
    bucket = "auto_routed" if is_auto_routed else ("masked_sensitive" if mask_identity else "human_review")
    pair = (notifs.get(bucket) or {}).get(lang) or (notifs.get(bucket) or {}).get("en")
    if isinstance(pair, list) and len(pair) == 2:
        return (
            str(pair[0]).format(gid=gid, dept_name=dept_name, sla_days=sla_days),
            str(pair[1]).format(gid=gid, dept_name=dept_name, sla_days=sla_days),
        )
    return (f"Ticket {gid} update — {dept_name}", f"Your ticket {gid} is being processed by {dept_name}.")


async def _dispatch_work_order(
    session: AsyncSession,
    *,
    grievance: Grievance,
    department: Department | None,
    event_name: str,
    mask_identity: bool,
    incident_group: IncidentGroup | None = None,
    extra_notes: str = "",
    auto_assign_worker: bool = True,
    initial_work_status: str = "ASSIGNED",
) -> WorkOrder:
    work_order_id = f"WO-{uuid.uuid4().hex[:8].upper()}"
    idempotency_key = f"{grievance.grievance_id}:{event_name}:{uuid.uuid4().hex[:8]}"
    dept_id = grievance.department_id or (department.department_id if department else "D020")
    dept_name = department.department_name if department else "District Grievance Coordination Cell"
    mock_webhook_id = (
        department.mock_webhook_id
        if department and department.mock_webhook_id
        else f"MOCK-WEBHOOK-{dept_id}"
    )

    candidate_url = (settings.WEBHOOK_BASE_URL or "").strip()
    if not candidate_url and department and department.webhook_url and department.is_real_contact:
        candidate_url = department.webhook_url.strip()

    safe_summary = grievance.ai_summary or _scrub_text_safe(grievance.complaint_text)[:200]
    if mask_identity:
        safe_summary = _scrub_text_safe(safe_summary)

    payload = {
        "event": event_name,
        "work_order_id": work_order_id,
        "idempotency_key": idempotency_key,
        "grievance_id": grievance.grievance_id,
        "incident_group_id": incident_group.incident_group_id if incident_group else grievance.incident_group_id,
        "department_id": dept_id,
        "department_name": dept_name,
        "mock_webhook_id": mock_webhook_id,
        "broad_location_taluka": grievance.broad_location_taluka,
        "broad_location_locality": "PROTECTED-MASKED" if mask_identity else grievance.broad_location_locality,
        "priority": grievance.priority,
        "sla_days": grievance.sla_days,
        "sla_due_at": grievance.sla_due_at.isoformat() if grievance.sla_due_at else None,
        "sla_breach_risk": grievance.sla_breach_risk,
        "sensitive": bool(grievance.sensitive),
        "identity_hiding": mask_identity,
        "reporter_token": "PROTECTED" if mask_identity else "CITIZEN-STANDARD",
        "ai_summary": safe_summary,
        "notes": extra_notes,
        "dispatched_at": datetime.now(timezone.utc).isoformat(),
    }
    payload_bytes = json.dumps(payload, default=str, ensure_ascii=False).encode("utf-8")
    signature = _sign_payload_safe(payload_bytes)

    target_url = f"mock://{mock_webhook_id}"
    delivery_status = "DISPATCHED_MOCK"
    http_status: int | None = 200

    if candidate_url and ".invalid" not in candidate_url.lower():
        if _validate_webhook_safe(candidate_url):
            target_url = candidate_url
            try:
                async with httpx.AsyncClient(timeout=4.0, follow_redirects=False) as client:
                    resp = await client.post(
                        candidate_url,
                        content=payload_bytes,
                        headers={
                            "Content-Type": "application/json",
                            "X-NewNivaran-Signature": f"sha256={signature}",
                            "X-Idempotency-Key": idempotency_key,
                        },
                    )
                http_status = resp.status_code
                delivery_status = "DELIVERED_WEBHOOK" if 200 <= resp.status_code < 300 else "DISPATCHED_MOCK"
            except Exception as exc:
                logger.warning("Webhook post failed (%s); falling back to DISPATCHED_MOCK: %s", candidate_url, exc)
                delivery_status = "DISPATCHED_MOCK"
                http_status = None
        else:
            logger.warning("Blocked unsafe webhook URL via SSRF guard: %s", candidate_url)
            target_url = f"mock://{mock_webhook_id}"
            delivery_status = "DISPATCHED_MOCK"
            http_status = None

    field_worker = None
    if auto_assign_worker:
        worker_stmt = select(OfficerUser).where(
            OfficerUser.role == "FIELD_WORKER",
            OfficerUser.department_id == dept_id,
            OfficerUser.is_active == True,  # noqa: E712
        )
        field_worker = (await session.execute(worker_stmt)).scalars().first()
        if field_worker is None:
            fallback_stmt = select(OfficerUser).where(
                OfficerUser.role == "FIELD_WORKER",
                OfficerUser.department_id == "D020",
                OfficerUser.is_active == True,  # noqa: E712
            )
            field_worker = (await session.execute(fallback_stmt)).scalars().first()

    work_order = WorkOrder(
        work_order_id=work_order_id,
        grievance_id=grievance.grievance_id,
        incident_group_id=incident_group.incident_group_id if incident_group else grievance.incident_group_id,
        department_id=dept_id,
        mock_webhook_id=mock_webhook_id,
        target_url=target_url,
        payload_json=payload_bytes.decode("utf-8"),
        delivery_status=delivery_status,
        http_status=http_status,
        idempotency_key=idempotency_key,
        retry_count=0,
        assigned_worker_id=field_worker.user_id if field_worker else None,
        assigned_worker_name=field_worker.full_name if field_worker else None,
        work_status=initial_work_status,
        field_notes=extra_notes or None,
        updated_at=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
    )
    session.add(work_order)
    return work_order


def _log_notifications(
    session: AsyncSession,
    *,
    grievance: Grievance,
    subject: str,
    preview: str,
    mask_identity: bool,
) -> list[NotificationLog]:
    whatsapp_recipient = "Protected Contact" if mask_identity else "+91-XXXXXX4210"
    email_recipient = "Protected Contact" if mask_identity else "citizen-***@demo.invalid"
    wa_enabled = is_whatsapp_configured()
    logs = [
        NotificationLog(
            grievance_id=grievance.grievance_id,
            channel="WHATSAPP",
            recipient_masked=whatsapp_recipient,
            subject=subject,
            message_preview=preview[:300],
            status="QUEUED_TWILIO" if wa_enabled else "SENT_SIMULATED",
            sent_at=datetime.now(timezone.utc),
        ),
        NotificationLog(
            grievance_id=grievance.grievance_id,
            channel="EMAIL",
            recipient_masked=email_recipient,
            subject=subject,
            message_preview=preview[:300],
            status="SENT_SIMULATED",
            sent_at=datetime.now(timezone.utc),
        ),
    ]
    for item in logs:
        session.add(item)
    att_keys: list[str] = []
    try:
        raw_atts = json.loads(grievance.attachment_keys_json or "[]")
        if isinstance(raw_atts, list):
            att_keys = [str(k) for k in raw_atts if k]
    except Exception:
        att_keys = []
    schedule_telegram_notification(
        grievance_id=grievance.grievance_id,
        citizen_id=grievance.citizen_id,
        subject=subject,
        message_preview=preview,
        masked=mask_identity,
        attachment_keys=att_keys,
    )
    schedule_whatsapp_notification(
        grievance_id=grievance.grievance_id,
        citizen_id=grievance.citizen_id,
        subject=subject,
        message_preview=preview,
        masked=mask_identity,
        attachment_keys=att_keys,
    )
    return logs


def _to_utc_aware(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def execute_actions(
    session: AsyncSession,
    grievance: Grievance,
    department: Department | None,
    policy_result: dict[str, Any],
    incident_group: IncidentGroup | None = None,
    verification_result: dict[str, Any] | None = None,
    image_verification: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute autonomous DB state updates, 3-track WorkOrder dispatch, and citizen notifications."""
    if department is None and grievance.department_id:
        department = await get_department(session, grievance.department_id)

    dept_id = department.department_id if department else (grievance.department_id or "D020")
    dept_name = department.department_name if department else "District Grievance Coordination Cell"
    grievance.department_id = dept_id
    if not grievance.assigned_officer:
        grievance.assigned_officer = f"{dept_name} - Duty Officer (Demo)"

    sub_dt = _to_utc_aware(grievance.submission_date)
    if grievance.sla_due_at is None:
        grievance.sla_due_at = sub_dt + timedelta(days=int(grievance.sla_days or 5))

    mask_identity = bool(
        policy_result.get("mask_identity")
        or grievance.identity_hiding
        or grievance.sensitive
    )
    if mask_identity:
        grievance.identity_hiding = True
        if not grievance.reporter_token or not grievance.reporter_token.startswith("ANON-"):
            grievance.reporter_token = _anon_token_safe()
        grievance.broad_location_locality = ""
        grievance.complaint_text = _scrub_text_safe(grievance.complaint_text)

    # Gemini Multimodal Image Verification Gate (< 70% match -> Auto-Resolved Fake/Unrelated Image)
    img_ver = image_verification or {}
    if img_ver.get("checked") and img_ver.get("auto_resolved_fake"):
        score = int(img_ver.get("match_score") or 0)
        threshold = int(img_ver.get("threshold") or 70)
        img_desc = str(img_ver.get("image_description") or "").strip()
        res_msg = str(img_ver.get("resolution_message") or "").strip() or (
            f"Fake or unrelated image detected ({score}% match < {threshold}%). "
            "Automatically resolved — please generate a new grievance with a correct image."
        )
        notif_subj = str(img_ver.get("notification_subject") or "").strip() or (
            f"Ticket {grievance.grievance_id} Auto-Resolved: Fake / Unrelated Image ({score}%)"
        )
        grievance.status = "Resolved"
        grievance.resolution_actor = "AI_IMAGE_VERIFIER"
        grievance.ai_auto_closed = True
        grievance.resolution_date = utcnow()
        grievance.priority = "LOW"
        grievance.policy_gate_reason = (
            f"[IMAGE_MISMATCH_AUTO_RESOLVED] Gemini Vision scan matched {score}% (< {threshold}% required). "
            "Fake or unrelated image detected; grievance automatically resolved."
        )
        grievance.resolution_text = res_msg
        grievance.before_image_hint = (
            f"Fake / Unrelated Image ({score}% < {threshold}%): {img_desc}"
        )[:300]
        session.add(grievance)

        notifs = _log_notifications(
            session,
            grievance=grievance,
            subject=notif_subj,
            preview=res_msg,
            mask_identity=mask_identity,
        )
        return {
            "decision": "AUTO_RESOLVED_FAKE_IMAGE",
            "triage_track": "TRACK_3_IMAGE_MISMATCH_AUTO_RESOLVED",
            "status": grievance.status,
            "resolution_actor": grievance.resolution_actor,
            "ai_auto_closed": grievance.ai_auto_closed,
            "mask_identity": mask_identity,
            "work_order_id": None,
            "work_status": "AUTO_RESOLVED_FAKE_IMAGE",
            "assigned_worker_id": None,
            "assigned_worker_name": None,
            "delivery_status": "SKIPPED_FAKE_IMAGE",
            "notifications_sent": len(notifs),
            "notification_channels": [n.channel for n in notifs],
            "resolution_text": grievance.resolution_text,
        }

    if img_ver.get("checked") and img_ver.get("passed") and not grievance.before_image_hint:
        score = int(img_ver.get("match_score") or 0)
        img_desc = str(img_ver.get("image_description") or "").strip()
        if img_desc:
            grievance.before_image_hint = f"Verified Photo ({score}% match): {img_desc}"[:300]

    ver = verification_result or {}
    is_suspected_fraud = bool(ver.get("is_suspected_fraud"))
    is_duplicate = bool(ver.get("is_duplicate"))
    allow_auto_field_dispatch = bool(ver.get("allow_auto_field_dispatch", True))
    triage_track = str(ver.get("triage_track") or ("TRACK_2_SENSITIVE_HUMAN_REVIEW" if (grievance.sensitive or grievance.identity_hiding) else "TRACK_1_AI_AUTO_DISPATCH"))

    # Belt-and-suspenders enforcement: sensitive, identity-hiding, fraud, or duplicate NEVER auto-closes
    can_auto_resolve = (
        policy_result.get("decision") == "AUTO_ROUTE"
        and bool(policy_result.get("auto_close_allowed"))
        and not bool(grievance.sensitive)
        and not bool(grievance.identity_hiding)
        and not is_suspected_fraud
        and not is_duplicate
        and allow_auto_field_dispatch
    )

    lang = (grievance.detected_language or "en").strip().lower()
    if lang in ("hinglish", "hg", "hl"):
        lang = "hg"
    elif lang in ("minglish", "mg", "ml"):
        lang = "mg"
    elif lang[:2] in ("mr", "hi", "en"):
        lang = lang[:2]
    else:
        lang = "en"

    auto_assign_worker = False
    initial_work_status = "ASSIGNED"

    if can_auto_resolve:
        # Never mark a newly submitted grievance 'Resolved' before field work actually completes!
        # Eligibility allows immediate automated WorkOrder + Field Crew dispatch while keeping status 'In Progress'.
        grievance.status = "In Progress"
        grievance.resolution_actor = "NOT_RESOLVED"
        grievance.ai_auto_closed = False
        grievance.resolution_date = None
        grievance.resolution_text = _humanized_resolution_copy(lang, grievance, dept_name)
        event_name = "WORK_ORDER_AUTO_DISPATCH"
        auto_assign_worker = True
        initial_work_status = "ASSIGNED"
    elif grievance.sensitive or grievance.identity_hiding or policy_result.get("rule") in (
        "RULE_SENSITIVE_MANDATORY_HUMAN",
        "RULE_IDENTITY_HIDING_HUMAN",
    ):
        grievance.status = "Policy Held"
        grievance.resolution_actor = "NOT_RESOLVED"
        grievance.ai_auto_closed = False
        grievance.resolution_date = None
        event_name = "SENSITIVE_HUMAN_LIAISON_REVIEW"
        auto_assign_worker = False
        initial_work_status = "HELD_SENSITIVE_REVIEW"
    elif is_suspected_fraud:
        grievance.status = "In Progress"
        grievance.resolution_actor = "NOT_RESOLVED"
        grievance.ai_auto_closed = False
        grievance.resolution_date = None
        event_name = "FRAUD_VERIFICATION_HOLD"
        auto_assign_worker = False
        initial_work_status = "HELD_FRAUD_REVIEW"
    elif is_duplicate:
        grievance.status = "In Progress"
        grievance.resolution_actor = "NOT_RESOLVED"
        grievance.ai_auto_closed = False
        grievance.resolution_date = None
        event_name = "DUPLICATE_CLUSTER_PENDING_DISPATCH"
        auto_assign_worker = False
        initial_work_status = "CLUSTER_PENDING_DISPATCH"
    else:
        grievance.status = "In Progress"
        grievance.resolution_actor = "NOT_RESOLVED"
        grievance.ai_auto_closed = False
        grievance.resolution_date = None
        event_name = "HUMAN_OFFICER_REVIEW_QUEUE"
        auto_assign_worker = False
        initial_work_status = "HELD_SENSITIVE_REVIEW"

    session.add(grievance)

    note_parts = []
    if is_suspected_fraud:
        note_parts.append(str(ver.get("concise_reason") or "Flagged for authenticity verification."))
    elif is_duplicate:
        note_parts.append(
            f"Linked duplicate cluster {incident_group.incident_group_id if incident_group else grievance.incident_group_id or ''}; awaiting shared crew dispatch confirmation."
        )
    elif grievance.sensitive or grievance.identity_hiding:
        note_parts.append("Held strictly for authorized human officer review (never auto-dispatched to field crew).")
    if float(grievance.sla_breach_risk or 0.0) >= float(settings.SLA_ALERT_RISK_THRESHOLD):
        note_parts.append("Proactive SLA breach alert attached.")
    escalation_note = " ".join(note_parts).strip()

    # If this is a duplicate joining an existing area/department cluster, reuse the ONE shared primary WorkOrder
    # and immediately mirror the primary's assigned Field Worker, SLA, status, solution & direct field photos!
    shared_cluster_wo: WorkOrder | None = None
    if is_duplicate and not mask_identity and (incident_group is not None or grievance.incident_group_id):
        grp_id = incident_group.incident_group_id if incident_group is not None else grievance.incident_group_id
        sib_rows = list(
            (
                await session.execute(
                    select(Grievance)
                    .where(
                        Grievance.incident_group_id == grp_id,
                        Grievance.grievance_id != grievance.grievance_id,
                        Grievance.sensitive == False,  # noqa: E712
                        Grievance.identity_hiding == False,  # noqa: E712
                    )
                    .order_by(Grievance.submission_date.asc())
                )
            )
            .scalars()
            .all()
        )
        sib_ids = [s.grievance_id for s in sib_rows]
        if sib_ids:
            wo_cands = list(
                (
                    await session.execute(
                        select(WorkOrder)
                        .where(
                            (WorkOrder.incident_group_id == grp_id)
                            | (WorkOrder.grievance_id.in_(sib_ids))
                        )
                        .order_by(WorkOrder.updated_at.desc(), WorkOrder.created_at.desc())
                    )
                )
                .scalars()
                .all()
            )
            # Prefer a work order that already has an assigned Field Worker
            shared_cluster_wo = next((w for w in wo_cands if w.assigned_worker_id), None) or (wo_cands[0] if wo_cands else None)

        if shared_cluster_wo is not None:
            if not shared_cluster_wo.incident_group_id:
                shared_cluster_wo.incident_group_id = grp_id
            shared_cluster_wo.updated_at = utcnow()
            session.add(shared_cluster_wo)

            primary_sib = sib_rows[0]
            if primary_sib.assigned_officer:
                grievance.assigned_officer = primary_sib.assigned_officer
            if primary_sib.sla_days:
                grievance.sla_days = primary_sib.sla_days
            if primary_sib.sla_due_at:
                grievance.sla_due_at = primary_sib.sla_due_at
            if primary_sib.status in {"In Progress", "Resolved"}:
                grievance.status = primary_sib.status
            if primary_sib.resolution_text:
                grievance.resolution_text = primary_sib.resolution_text
            if primary_sib.status == "Resolved":
                grievance.resolution_actor = primary_sib.resolution_actor
                grievance.resolution_date = primary_sib.resolution_date
            if primary_sib.after_image_hint and not grievance.after_image_hint:
                grievance.after_image_hint = primary_sib.after_image_hint

            # Mirror any direct Field Worker site photos already attached to the primary ticket
            try:
                p_draft = json.loads(primary_sib.structured_draft_json or "{}")
                p_fe = p_draft.get("field_evidence") if isinstance(p_draft, dict) else []
            except Exception:
                p_fe = []
            if isinstance(p_fe, list) and p_fe:
                try:
                    g_keys = json.loads(grievance.attachment_keys_json or "[]")
                    if not isinstance(g_keys, list):
                        g_keys = []
                except Exception:
                    g_keys = []
                try:
                    g_draft = json.loads(grievance.structured_draft_json or "{}")
                    if not isinstance(g_draft, dict):
                        g_draft = {}
                except Exception:
                    g_draft = {}
                for fe_item in p_fe:
                    fk = str((fe_item or {}).get("key") or "")
                    if fk and fk not in g_keys:
                        g_keys.append(fk)
                g_draft["field_evidence"] = p_fe
                grievance.attachment_keys_json = json.dumps(g_keys)
                grievance.structured_draft_json = json.dumps(g_draft, ensure_ascii=False)

            if incident_group is not None and shared_cluster_wo.assigned_worker_id:
                incident_group.cluster_status = "DISPATCHED"
                session.add(incident_group)
            session.add(grievance)

            worker_disp = (shared_cluster_wo.assigned_worker_name or "Department Field Crew").replace(" (Demo)", "")
            wo_stage = (getattr(shared_cluster_wo, "work_status", "ASSIGNED") or "ASSIGNED").replace("_", " ").title()
            subject = f"Linked to Active Area Crew ({grp_id} • {grievance.grievance_id})"
            preview = (
                f"Your grievance {grievance.grievance_id} matches an active {dept_name} issue in the same area ({grp_id}). "
                f"Shared Work Order {shared_cluster_wo.work_order_id} ({worker_disp} • Stage: {wo_stage}) is synced directly to your ticket."
            )
            notifs = _log_notifications(
                session,
                grievance=grievance,
                subject=subject,
                preview=preview,
                mask_identity=False,
            )
            return {
                "decision": "AUTO_ROUTE" if shared_cluster_wo.assigned_worker_id else "HUMAN_QUEUE",
                "triage_track": triage_track,
                "status": grievance.status,
                "resolution_actor": grievance.resolution_actor,
                "ai_auto_closed": grievance.ai_auto_closed,
                "mask_identity": False,
                "work_order_id": shared_cluster_wo.work_order_id,
                "work_status": getattr(shared_cluster_wo, "work_status", "ASSIGNED") or "ASSIGNED",
                "assigned_worker_id": shared_cluster_wo.assigned_worker_id,
                "assigned_worker_name": shared_cluster_wo.assigned_worker_name,
                "delivery_status": "LINKED_SHARED_CLUSTER_WO",
                "notifications_sent": len(notifs),
                "notification_channels": [n.channel for n in notifs],
                "resolution_text": grievance.resolution_text,
            }

    work_order = await _dispatch_work_order(
        session,
        grievance=grievance,
        department=department,
        event_name=event_name,
        mask_identity=mask_identity,
        incident_group=incident_group,
        extra_notes=escalation_note,
        auto_assign_worker=auto_assign_worker,
        initial_work_status=initial_work_status,
    )

    subject, preview = _humanized_notification_copy(
        lang,
        grievance,
        dept_name,
        is_auto_routed=can_auto_resolve,
        mask_identity=mask_identity,
    )
    notifs = _log_notifications(
        session,
        grievance=grievance,
        subject=subject,
        preview=preview,
        mask_identity=mask_identity,
    )

    return {
        "decision": "AUTO_ROUTE" if can_auto_resolve else "HUMAN_QUEUE",
        "triage_track": triage_track,
        "status": grievance.status,
        "resolution_actor": grievance.resolution_actor,
        "ai_auto_closed": grievance.ai_auto_closed,
        "mask_identity": mask_identity,
        "work_order_id": work_order.work_order_id,
        "work_status": work_order.work_status,
        "assigned_worker_id": work_order.assigned_worker_id,
        "assigned_worker_name": work_order.assigned_worker_name,
        "delivery_status": work_order.delivery_status,
        "notifications_sent": len(notifs),
        "notification_channels": [n.channel for n in notifs],
        "resolution_text": grievance.resolution_text,
    }


async def reopen_on_dispute(
    session: AsyncSession,
    grievance: Grievance | str | None = None,
    dispute_reason: str = "",
    *,
    grievance_id: str | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    """Reopen a resolved ticket immediately on citizen dispute and escalate to human review."""
    if isinstance(grievance, str):
        grievance_id = grievance
        grievance = None

    if grievance is None and grievance_id:
        grievance = await session.get(Grievance, grievance_id)

    if grievance is None:
        raise ValueError("Grievance record not found for dispute reopen.")

    clean_reason = (dispute_reason or reason or "Citizen reported issue remains unresolved.").strip()

    grievance.status = "Disputed"
    grievance.ai_auto_closed = False
    grievance.resolution_actor = "NOT_RESOLVED"
    grievance.resolution_date = None
    grievance.citizen_feedback = f"Disputed: {clean_reason}"[:500]
    grievance.priority = "CRITICAL" if grievance.priority in ("HIGH", "CRITICAL") else "HIGH"
    grievance.sla_breach_risk = max(float(grievance.sla_breach_risk or 0.0), 0.80)
    grievance.sla_risk_label = "HIGH"
    session.add(grievance)

    dept = await get_department(session, grievance.department_id) if grievance.department_id else None
    mask_identity = bool(grievance.identity_hiding or grievance.sensitive)

    work_order = await _dispatch_work_order(
        session,
        grievance=grievance,
        department=dept,
        event_name="CITIZEN_DISPUTE_ESCALATION",
        mask_identity=mask_identity,
        extra_notes=f"Citizen disputed resolution: {clean_reason}",
    )

    lang = (grievance.detected_language or "en").strip().lower()
    if lang in ("hinglish", "hg", "hl"):
        lang = "hg"
    elif lang in ("minglish", "mg", "ml"):
        lang = "mg"
    else:
        lang = lang[:2] if lang[:2] in ("mr", "hi", "en") else "en"

    dispute_subject = (
        f"तक्रार {grievance.grievance_id} पुन्हा उघडली (Human Review)"
        if lang == "mr"
        else f"शिकायत {grievance.grievance_id} पुनः खोली गई"
        if lang == "hi"
        else f"Complaint {grievance.grievance_id} wapas open ho gayi (Officer Review)"
        if lang == "hg"
        else f"Complaint {grievance.grievance_id} punha open zali (Officer Review)"
        if lang == "mg"
        else f"Ticket {grievance.grievance_id} Reopened for Human Review"
    )
    dispute_preview = (
        f"तुमची तक्रार {grievance.grievance_id} तात्काळ पुन्हा उघडून मानवी अधिकाऱ्याकडे पाठवली आहे."
        if lang == "mr"
        else f"आपकी शिकायत {grievance.grievance_id} तुरंत पुनः खोलकर अधिकारी समीक्षा में भेज दी गई है।"
        if lang == "hi"
        else f"Aapka feedback mil gaya hai — complaint {grievance.grievance_id} turant reopen karke officer review mein bhej di gayi hai."
        if lang == "hg"
        else f"Tumcha feedback milala aahe — complaint {grievance.grievance_id} lagech reopen karun officer review sathi pathavli aahe."
        if lang == "mg"
        else f"We heard you — ticket {grievance.grievance_id} has been reopened immediately and escalated to a human officer for direct follow-up."
    )
    _log_notifications(
        session,
        grievance=grievance,
        subject=dispute_subject,
        preview=dispute_preview,
        mask_identity=mask_identity,
    )

    await append_audit_log(
        session=session,
        grievance_id=grievance.grievance_id,
        actor="CITIZEN",
        agent_or_officer_name="Citizen Dispute Loop",
        action_type="CITIZEN_DISPUTE",
        policy_rule_applied="DISPUTE_MANDATORY_HUMAN_REOPEN",
        reasoning=f"Citizen disputed prior resolution: {clean_reason}",
    )

    await append_audit_log(
        session=session,
        grievance_id=grievance.grievance_id,
        actor="AI_SYSTEM",
        agent_or_officer_name="Agent 6 — Action & Dispute Agent",
        action_type="DISPUTE_ESCALATION_DISPATCH",
        model="deterministic-dispute-loop-v1",
        confidence=1.0,
        policy_rule_applied="DISPUTE_MANDATORY_HUMAN_REOPEN",
        reasoning=(
            f"Automatically reopened {grievance.grievance_id} to status='Disputed', "
            f"cleared ai_auto_closed=False, created urgent escalation work order {work_order.work_order_id}."
        ),
    )

    return {
        "grievance_id": grievance.grievance_id,
        "status": grievance.status,
        "ai_auto_closed": grievance.ai_auto_closed,
        "resolution_actor": grievance.resolution_actor,
        "priority": grievance.priority,
        "work_order_id": work_order.work_order_id,
        "delivery_status": work_order.delivery_status,
    }
