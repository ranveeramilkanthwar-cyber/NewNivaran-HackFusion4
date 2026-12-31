"""Interactive 5-Language WhatsApp Civic Assistant & Full Grievance Workflow Engine.

Mirrors the entire NewNivaran website inside WhatsApp:
1. Prescribed Task Menu (1..8 + natural commands in EN, MR, HI, HG, MG).
2. Full New Complaint Draft workflow reusing `build_conversational_draft`, `live_engine`
   (`V1`–`V4` local rules + dynamic `fields.csv`), `verify_grievance_images` (Gemini 70% check),
   Prompt Guard (`Ext 02`), voice transcription (`transcribe_audio`), & 6-Agent LangGraph pipeline.
3. My Grievances count & summary, detailed Track + Updates + Field WorkOrder & Repair Photos,
   Resume Saved Draft (`Ext 05`), Confirm / Dispute Resolution (`Ext 07`), NIVA Q&A, & District Stats.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.agents.assistant_agent import compose_assistant_reply, normalize_lang
from app.agents.dag_planner import create_linked_tasks_for_grievance, detect_compound_template
from app.agents.image_verifier import verify_grievance_images
from app.agents.intake_agent import (
    build_conversational_draft,
    detect_language,
    extract_location,
    transcribe_audio,
)
from app.api.common import (
    add_simulated_notification,
    call_maybe_async,
    extract_scrubbed_pii,
    safe_append_audit_log,
    strip_pii_keys,
)
from app.config import settings
from app.core.clock import clock
from app.db.cache import invalidate_public_stats
from app.db.media_store import link_media_assets_to_grievance
from app.db.models import (
    AdversarialSecurityEvent,
    AuditLog,
    CitizenDraft,
    CitizenUser,
    Department,
    Grievance,
    GrievanceTask,
    IncidentGroup,
    PIIVault,
    WorkOrder,
)
from app.db.repository import (
    generate_next_grievance_id,
    get_category,
    get_department,
    list_categories,
    list_departments,
)
import app.db.session as db_session
from app.db.session import sqlite_write_lock
from app.policy.live_engine import (
    get_active_field_defs,
    get_active_policy_version,
    lookup_active_local_rule,
    validate_answers_for_category,
)
from app.security.pii_vault import (
    decrypt_pii,
    encrypt_pii,
    generate_reporter_token,
)
from app.security.prompt_guard import inspect_and_sanitize
from app.whatsapp_client import (
    build_signed_media_url,
    download_twilio_audio_bytes,
    download_twilio_media_and_store,
    load_whatsapp_session,
    mark_wa_otp_delivered,
    pop_pending_wa_otp,
    save_whatsapp_session,
    store_whatsapp_binding,
    whatsapp_mode,
)
from app.workers.escalation_fsm import escalate_grievance_once
from app.workers.silence_monitor import ensure_followup_tracker
from app.workers.sse_broker import sse_broker
from app.workers.tasks import process_grievance_task

logger = logging.getLogger(__name__)

_TICKET_ID_RE = re.compile(r"\b(?:NN|GRV)-\d{4}-[A-Z0-9]{4,12}\b|\bGRV-[A-Z0-9]{4,12}\b", re.IGNORECASE)
_LANG_CODES = {
    "EN": "en", "ENGLISH": "en", "1EN": "en",
    "MR": "mr", "MARATHI": "mr", "मराठी": "mr",
    "HI": "hi", "HINDI": "hi", "हिन्दी": "hi", "हिंदी": "hi",
    "HG": "hg", "HINGLISH": "hg",
    "MG": "mg", "MINGLISH": "mg",
}
_CONFIRM_WORDS = frozenset({
    "confirm", "submit", "yes", "ok", "done", "send", "ho", "hoy", "होय", "हां", "हाँ", "ठीक", "सबमिट",
})
_CANCEL_WORDS = frozenset({"cancel", "abort", "discard", "clear", "नको", "रद्द", "रद"})


def _loc(lang: str, en: str, mr: str, hi: str, hg: str, mg: str) -> str:
    table = {"en": en, "mr": mr, "hi": hi, "hg": hg, "mg": mg}
    return table.get(lang, en)


def _lang_label(lang: str) -> str:
    return {
        "en": "English",
        "mr": "मराठी (Marathi)",
        "hi": "हिन्दी (Hindi)",
        "hg": "Hinglish",
        "mg": "Minglish",
    }.get(lang, "English")


def _render_menu(lang: str, has_draft: bool = False, *, citizen_name: str = "", ticket_total: int = 0) -> str:
    base = (settings.PUBLIC_BASE_URL or "").strip().rstrip("/")
    draft_tag = " [Saved]" if has_draft else ""
    clean_nm = (citizen_name or "").strip()
    who = f" {clean_nm}" if clean_nm and clean_nm.lower() not in {"citizen", "whatsapp citizen"} else ""
    count_tag_en = f" • Your tickets: {ticket_total}" if ticket_total else ""
    menu = _loc(
        lang,
        f"🙏 *Namaste{who}! NewNivaran Nanded ({count_tag_en.lstrip(' • ') or 'Civic Bot'})*\n"
        "Choose a task (reply with number or keyword):\n"
        "1️⃣ *NEW* — File New Grievance (Text / Voice / Photo / GPS)\n"
        "2️⃣ *MY* — My Grievances Count & List\n"
        "3️⃣ *TRACK* — Track Ticket, Timeline Updates & Repair Photos\n"
        f"4️⃣ *DRAFT*{draft_tag} — Resume Unfinished Draft\n"
        "5️⃣ *ASK* — Ask NIVA Assistant (5 Languages)\n"
        "6️⃣ *STATS* — District Summary & Active Policy\n"
        "7️⃣ *LANG* — Language (EN / MR / HI / HG / MG)\n"
        "8️⃣ *OTP* — Check Queued Registration OTP\n\n"
        "_Tip: Send any civic problem + photo/location directly to auto-build a draft!_",
        f"🙏 *नमस्कार{who}! न्यूनिवारण नांदेड सेवा*\n"
        "कार्य निवडा (क्रमांक किंवा शब्द पाठवा):\n"
        "1️⃣ *NEW* — नवीन तक्रार नोंदवा (मजकूर / आवाज / फोटो / लोकेशन)\n"
        "2️⃣ *MY* — माझ्या तक्रारींची संख्या व यादी\n"
        "3️⃣ *TRACK* — तिकीट स्थिती, अपडेट्स व दुरुस्ती फोटो पहा\n"
        f"4️⃣ *DRAFT*{draft_tag} — अपूर्ण मसुदा पुढे सुरू करा\n"
        "5️⃣ *ASK* — निवा (NIVA) मदतनीसास प्रश्न विचारा\n"
        "6️⃣ *STATS* — जिल्हा सारांश व लागू नियम\n"
        "7️⃣ *LANG* — भाषा बदला (EN / मराठी / हिन्दी / HG / MG)\n"
        "8️⃣ *OTP* — नोंदणी OTP मिळवा\n\n"
        "_टीप: थेट तुमची समस्या + फोटो/लोकेशन पाठवा, मसुदा लगेच तयार होईल!_",
        f"🙏 *नमस्ते{who}! न्यूनिवारण नांदेड़ सेवा*\n"
        "विकल्प चुनें (नंबर या शब्द भेजें):\n"
        "1️⃣ *NEW* — नई शिकायत दर्ज करें (टेक्स्ट / वॉयस / फोटो / लोकेशन)\n"
        "2️⃣ *MY* — मेरी शिकायतों की संख्या और सूची\n"
        "3️⃣ *TRACK* — टिकट स्टेटस, अपडेट्स और रिपेयर फोटो देखें\n"
        f"4️⃣ *DRAFT*{draft_tag} — अधूरा ड्राफ्ट आगे बढ़ाएं\n"
        "5️⃣ *ASK* — निवा (NIVA) सहायक से पूछें\n"
        "6️⃣ *STATS* — जिला सारांश व सक्रिय नीति\n"
        "7️⃣ *LANG* — भाषा बदलें (EN / MR / हिन्दी / HG / MG)\n"
        "8️⃣ *OTP* — रजिस्ट्रेशन OTP देखें\n\n"
        "_टिप: सीधे अपनी समस्या + फोटो/लोकेशन भेजें, ड्राफ्ट तुरंत बन जाएगा!_",
        f"🙏 *Namaste{who}! NewNivaran Nanded Bot*\n"
        "Task chunein (number ya word bhejein):\n"
        "1️⃣ *NEW* — Nayi Shikayat File Karein (Text / Voice / Photo / GPS)\n"
        "2️⃣ *MY* — Meri Shikayaton ka Count & List\n"
        "3️⃣ *TRACK* — Ticket Status, Updates & Repair Photos\n"
        f"4️⃣ *DRAFT*{draft_tag} — Adhura Draft Resume Karein\n"
        "5️⃣ *ASK* — NIVA AI Assistant se Poochein\n"
        "6️⃣ *STATS* — District Summary & Policy\n"
        "7️⃣ *LANG* — Language Badlein (EN / MR / HI / HG / MG)\n"
        "8️⃣ *OTP* — Registration OTP Paayein\n\n"
        "_Tip: Seedha apni problem + photo/location bhejein, draft turant banega!_",
        f"🙏 *Namaskar{who}! NewNivaran Nanded Bot*\n"
        "Task nivda (number kinwa word pathva):\n"
        "1️⃣ *NEW* — Navin Takrar Nondva (Text / Voice / Photo / GPS)\n"
        "2️⃣ *MY* — Mazhya Takrarincha Count & List\n"
        "3️⃣ *TRACK* — Ticket Status, Updates & Repair Photos\n"
        f"4️⃣ *DRAFT*{draft_tag} — Apurna Draft Resume Kara\n"
        "5️⃣ *ASK* — NIVA AI Assistant la Vichara\n"
        "6️⃣ *STATS* — District Summary & Policy\n"
        "7️⃣ *LANG* — Bhasha Badla (EN / MR / HI / HG / MG)\n"
        "8️⃣ *OTP* — Registration OTP Milva\n\n"
        "_Tip: Thet tumchi samasya + photo/location pathva, draft lagech tayar hoil!_",
    )
    if base.startswith("https://"):
        menu += f"\n🌐 Portal: {base}"
    return menu


async def _find_citizen_and_owned_ids(
    session: AsyncSession,
    phone_hmac: str,
    wa_address: str,
) -> Tuple[Optional[CitizenUser], set[str]]:
    citizen = (
        await session.exec(select(CitizenUser).where(CitizenUser.phone_hmac == phone_hmac))
    ).first()
    owned_gids: set[str] = set()
    if citizen is not None:
        c_rows = list(
            (await session.exec(select(Grievance.grievance_id).where(Grievance.citizen_id == citizen.citizen_id))).all()
        )
        owned_gids.update(c_rows)
    sender_digits = re.sub(r"\D+", "", wa_address)[-10:]
    if sender_digits:
        vault_rows = list((await session.exec(select(PIIVault))).all())
        for v in vault_rows:
            if v.grievance_id in owned_gids:
                continue
            try:
                p = decrypt_pii(v.encrypted_payload_b64, v.nonce_b64)
            except Exception:
                continue
            rp = re.sub(r"\D+", "", str(p.get("reporter_phone") or ""))
            if rp and rp[-10:] == sender_digits:
                owned_gids.add(v.grievance_id)
    return citizen, owned_gids


async def _build_enriched_wa_draft(
    session: AsyncSession,
    *,
    complaint_text: str,
    language: str,
    existing_draft: Optional[Dict[str, Any]] = None,
    taluka_hint: Optional[str] = None,
    locality_hint: Optional[str] = None,
) -> Dict[str, Any]:
    """Build exact website-equivalent structured draft with live Policy V1–V4 local_rules & fields."""
    draft_state: Dict[str, Any] = dict(existing_draft or {})
    guard_res = inspect_and_sanitize(complaint_text)
    sanitized_text = str(guard_res.get("sanitized_text") or complaint_text)
    flagged = not bool(guard_res.get("safe", True))
    guard_reason = str(guard_res.get("blocked_reason") or "")
    flags = list(guard_res.get("flags") or [])

    categories = list(await call_maybe_async(list_categories, session))
    eff_taluka = (taluka_hint or draft_state.get("taluka") or "").strip() or None
    eff_locality = (locality_hint or draft_state.get("locality") or "").strip() or None

    draft_res = await call_maybe_async(
        build_conversational_draft,
        text=sanitized_text,
        language=language,
        taluka=eff_taluka,
        locality=eff_locality,
        history=[],
        categories=categories,
    )
    if not isinstance(draft_res, dict):
        draft_res = {"summary": sanitized_text[:200]}

    active_ver = await get_active_policy_version(session)
    cat_id = str(draft_res.get("category_id") or "").strip()
    cat_row = await call_maybe_async(get_category, session, cat_id) if cat_id else None

    det_taluka, det_locality, _ = extract_location(sanitized_text, eff_taluka, eff_locality)
    final_taluka = eff_taluka or str(draft_res.get("broad_location_taluka") or det_taluka or "Nanded")
    final_locality = eff_locality or str(draft_res.get("broad_location_locality") or det_locality or "")

    dept_id = cat_row.responsible_department_id if cat_row else str(draft_res.get("responsible_department_id") or "D020")
    dept_name = cat_row.responsible_department if cat_row else str(draft_res.get("responsible_department") or "District Coordination")
    sla_days = int(cat_row.sla_days) if cat_row else int(draft_res.get("sla_days") or 5)
    local_rule_matched = False
    require_review = bool(cat_row and (cat_row.sensitive or cat_row.identity_hiding or not cat_row.auto_resolution_allowed))
    required_fields: List[Dict[str, Any]] = []

    fdefs = await get_active_field_defs(session, active_ver)
    if cat_row is not None:
        lr = await lookup_active_local_rule(session, cat_row.category_id, final_taluka, active_ver)
        if lr is not None:
            lr_dept = await call_maybe_async(get_department, session, lr.department_id)
            dept_id = lr.department_id
            dept_name = lr_dept.department_name if lr_dept else lr.department_id
            sla_days = int(lr.sla_days)
            local_rule_matched = True
            require_review = bool(require_review or lr.require_review)
        req_fids = [x.strip() for x in (cat_row.required_fields or "").split("|") if x.strip()]
        required_fields = [
            fdefs.get(fid, {"field_id": fid, "prompt": fid, "type": "text", "constraint": ""})
            for fid in req_fids
        ]

    field_ans = dict(draft_state.get("field_answers") or {})
    f_check = validate_answers_for_category(
        (cat_row.required_fields or "") if cat_row else "",
        field_ans,
        fdefs,
    )
    missing_fields = f_check["missing_fields"] + f_check["invalid_fields"]

    geo_coords = draft_state.get("geo_coords")
    attachments = list(draft_state.get("attachment_keys") or [])
    base_prio = cat_row.default_priority.upper() if cat_row else str(draft_res.get("priority") or "MEDIUM").upper()
    priority = "CRITICAL" if geo_coords else base_prio

    draft_state.update({
        "complaint_text": sanitized_text,
        "summary": str(draft_res.get("summary") or sanitized_text[:180]),
        "category_id": cat_row.category_id if cat_row else None,
        "category": cat_row.category if cat_row else str(draft_res.get("category") or "General Civic Complaint"),
        "subcategory": cat_row.subcategory if cat_row else str(draft_res.get("subcategory") or ""),
        "department_id": dept_id,
        "department_name": dept_name,
        "department_locked": bool(cat_row),
        "taluka": final_taluka,
        "locality": final_locality,
        "sla_days": sla_days,
        "priority": priority,
        "policy_version": active_ver,
        "local_rule_matched": local_rule_matched,
        "require_human_review": require_review,
        "sensitive": bool(cat_row.sensitive) if cat_row else bool(draft_state.get("sensitive", False)),
        "identity_hiding": bool(draft_state.get("identity_hiding") or (cat_row.identity_hiding if cat_row else False)),
        "required_fields": required_fields,
        "field_answers": field_ans,
        "missing_fields": missing_fields,
        "attachment_keys": attachments,
        "geo_coords": geo_coords,
        "prompt_guard_flagged": flagged,
        "prompt_guard_reason": guard_reason,
        "prompt_flags": flags,
        "quarantined_events": list(guard_res.get("quarantined_events") or []),
    })
    return draft_state


def _format_draft_preview(draft: Dict[str, Any], lang: str, img_note: str = "") -> str:
    loc_str = draft.get("taluka", "Nanded") + (f" • {draft['locality']}" if draft.get("locality") else "")
    if draft.get("geo_coords"):
        gc = draft["geo_coords"]
        loc_str += f" (GPS {gc['lat']}, {gc['lng']})"
    dept_lock = "🔒 Locked from grievance" if draft.get("department_locked") else "Auto-routed"
    att_n = len(draft.get("attachment_keys") or [])
    conf_tag = "Yes (Protected Vault)" if draft.get("identity_hiding") else "No"

    header = _loc(
        lang,
        "📝 *Grievance Draft Ready — Review & Confirm*",
        "📝 *तक्रार मसुदा तयार — तपासा आणि पुष्टी करा*",
        "📝 *शिकायत ड्राफ्ट तैयार — जांचें और कन्फर्म करें*",
        "📝 *Grievance Draft Ready — Check & Confirm Karein*",
        "📝 *Takrar Draft Tayar — Tapasa ani Confirm Kara*",
    )
    lines = [
        header,
        f"• *Summary:* {draft.get('summary', '')[:160]}",
        f"• *Category:* {draft.get('category', 'General')} ({draft.get('category_id') or 'Auto'})",
        f"• *Department:* {draft.get('department_name')} ({dept_lock})",
        f"• *Location:* {loc_str}",
        f"• *Priority & SLA:* {draft.get('priority', 'MEDIUM')} | {draft.get('sla_days', 5)} days ({draft.get('policy_version', 'V1')})",
        f"• *Photos/Videos:* {att_n} | *Identity Hiding:* {conf_tag}",
    ]
    if img_note:
        lines.append(f"• *Photo Verification:* {img_note}")
    missing = draft.get("missing_fields") or []
    if missing:
        rf_map = {f.get("field_id"): f.get("prompt") for f in (draft.get("required_fields") or []) if isinstance(f, dict)}
        prompts = [str(rf_map.get(fid) or fid) for fid in missing[:3]]
        lines.append(f"⚠️ *Missing Detail:* {', '.join(prompts)}")
        lines.append("_Reply with e.g. `LANDMARK Near Bus Stand` to fill it, or send `CONFIRM` anyway._")
    else:
        lines.append(
            _loc(
                lang,
                "✅ Reply *CONFIRM* to submit, send a *Photo/Location*, *EDIT <text>*, *LOC <ward>*, *HIDE* (anonymous), *SAVE*, or *CANCEL*.",
                "✅ सबमिट करण्यासाठी *CONFIRM* पाठवा, किंवा *फोटो/लोकेशन*, *LOC <प्रभाग>*, *HIDE*, *SAVE* किंवा *CANCEL* पाठवा.",
                "✅ सबमिट करने के लिए *CONFIRM* भेजें, या *फोटो/लोकेशन*, *LOC <वार्ड>*, *HIDE*, *SAVE* या *CANCEL* भेजें।",
                "✅ Submit karne ke liye *CONFIRM* bhejein, ya *Photo/Location*, *LOC <area>*, *HIDE*, *SAVE* ya *CANCEL* bhejein.",
                "✅ Submit karnyasathi *CONFIRM* pathva, kinwa *Photo/Location*, *LOC <ward>*, *HIDE*, *SAVE* kinwa *CANCEL* pathva.",
            )
        )
    if draft.get("prompt_guard_flagged"):
        lines.append("🛡️ _Instruction-like phrasing neutralized safely; genuine civic issue preserved._")
    return "\n".join(lines)[:1500]


async def _commit_whatsapp_grievance(
    session: AsyncSession,
    *,
    draft: Dict[str, Any],
    wa_address: str,
    indian_mobile: Optional[str],
    profile_name: str,
    citizen: Optional[CitizenUser],
) -> Dict[str, Any]:
    """Persist confirmed WhatsApp draft as live Grievance + trigger full 6-Agent LangGraph pipeline."""
    active_ver = await get_active_policy_version(session)
    cat_id = draft.get("category_id")
    cat_row = await call_maybe_async(get_category, session, cat_id) if cat_id else None
    taluka = str(draft.get("taluka") or "Nanded")
    locality = str(draft.get("locality") or "")
    local_rule = await lookup_active_local_rule(session, cat_id, taluka, active_ver) if cat_id else None

    is_protected = bool(draft.get("identity_hiding") or (cat_row and (cat_row.sensitive or cat_row.identity_hiding)))
    raw_text = str(draft.get("complaint_text") or draft.get("summary") or "Civic issue via WhatsApp")
    scrubbed_text, inline_pii = extract_scrubbed_pii(raw_text)
    stored_text = scrubbed_text if is_protected else raw_text

    created_gid = str(await call_maybe_async(generate_next_grievance_id, session))
    sla_days = int(local_rule.sla_days) if local_rule else int(draft.get("sla_days") or 5)
    now = clock.now()
    sla_due_at = now + timedelta(days=sla_days)

    geo_coords = draft.get("geo_coords")
    h3_cell: Optional[str] = None
    if isinstance(geo_coords, dict) and geo_coords.get("lat") is not None and geo_coords.get("lng") is not None:
        try:
            import h3

            h3_cell = str(h3.latlng_to_cell(float(geo_coords["lat"]), float(geo_coords["lng"]), 7))
        except Exception:
            h3_cell = None

    dept_id = (
        local_rule.department_id
        if local_rule is not None
        else (cat_row.responsible_department_id if cat_row else str(draft.get("department_id") or "D020"))
    )
    dept_row = await call_maybe_async(get_department, session, dept_id)
    dept_name = dept_row.department_name if dept_row else str(draft.get("department_name") or dept_id)

    saved_keys = [Path(str(k)).name for k in (draft.get("attachment_keys") or []) if k]
    geo_verified = bool(geo_coords is not None)
    priority = "CRITICAL" if geo_verified else str(draft.get("priority") or "MEDIUM").upper()

    structured = strip_pii_keys({
        "channel": "whatsapp_twilio",
        "whatsapp_mode": whatsapp_mode(),
        "department_locked": bool(cat_row or local_rule),
        "geo_verified_proof": geo_verified,
        "geo_coords": geo_coords,
        "map_location": {
            "lat": geo_coords["lat"],
            "lng": geo_coords["lng"],
            "taluka": taluka,
            "locality": "" if is_protected else locality,
            "source": "whatsapp_location",
        } if geo_coords else None,
        "prompt_flags": draft.get("prompt_flags") or [],
    })

    grievance = Grievance(
        grievance_id=created_gid,
        citizen_id=citizen.citizen_id if citizen else None,
        reporter_token=generate_reporter_token(),
        complaint_text=stored_text,
        detected_language=str(draft.get("language") or "en"),
        structured_draft_json=json.dumps({k: v for k, v in structured.items() if v is not None}, ensure_ascii=False),
        category_id=cat_row.category_id if cat_row else None,
        category=cat_row.category if cat_row else str(draft.get("category") or "General Civic Complaint"),
        subcategory=cat_row.subcategory if cat_row else str(draft.get("subcategory") or ""),
        department_id=dept_id,
        assigned_officer=f"{dept_name} - Duty Officer (Demo)",
        broad_location_taluka=taluka,
        broad_location_locality="" if is_protected else locality,
        h3_cell_index=h3_cell,
        attachment_keys_json=json.dumps(saved_keys),
        submission_date=now,
        sla_due_at=sla_due_at,
        original_sla_due_at=sla_due_at,
        status="Submitted",
        priority=priority,
        sla_days=sla_days,
        sensitive=bool(cat_row.sensitive) if cat_row else bool(draft.get("sensitive", False)),
        identity_hiding=is_protected,
        ai_summary=str(draft.get("summary") or "")[:300] or None,
        data_origin="LIVE_SUBMISSION",
        policy_version=active_ver,
        field_answers_json=json.dumps(draft.get("field_answers") or {}, ensure_ascii=False),
        missing_fields_json=json.dumps(draft.get("missing_fields") or [], ensure_ascii=False),
        evidence_mode=(cat_row.evidence_mode or "standard") if cat_row else "standard",
        adversarial_events_json=json.dumps(draft.get("quarantined_events") or [], ensure_ascii=False),
    )
    session.add(grievance)
    await session.flush()

    if draft.get("prompt_guard_flagged"):
        session.add(
            AdversarialSecurityEvent(
                grievance_id=created_gid,
                source="CITIZEN_INPUT",
                categories_json=json.dumps(draft.get("prompt_flags") or []),
                flags_json=json.dumps(draft.get("prompt_flags") or []),
                blocked_reason=str(draft.get("prompt_guard_reason") or "Prompt guard sanitized"),
                user_role_before="CITIZEN",
                user_role_after="CITIZEN",
                created_at=now,
            )
        )
    if draft.get("missing_fields"):
        await ensure_followup_tracker(
            session, grievance, kind="MISSING_FIELDS", missing_fields=draft["missing_fields"]
        )
    if detect_compound_template(stored_text) is not None:
        await create_linked_tasks_for_grievance(session, grievance)
    await link_media_assets_to_grievance(session, saved_keys, created_gid, uploader_role="CITIZEN")

    pii_payload = {
        "reporter_name": (profile_name or "WhatsApp Citizen")[:100],
        "reporter_phone": indian_mobile or wa_address.replace("whatsapp:", ""),
        "reporter_email": "",
        "exact_locality": locality,
        "source_channel": "whatsapp_twilio",
        "inline_extracted": inline_pii,
        "confidential_requested": is_protected,
    }
    enc_b64, nonce_b64 = encrypt_pii(pii_payload)
    session.add(
        PIIVault(
            grievance_id=created_gid,
            reporter_token=grievance.reporter_token,
            encrypted_payload_b64=enc_b64,
            nonce_b64=nonce_b64,
        )
    )
    await safe_append_audit_log(
        session,
        grievance_id=created_gid,
        actor="CITIZEN",
        agent_or_officer_name="WhatsApp Interactive Bot",
        action_type="INTAKE_CONFIRMED",
        policy_rule_applied="WHATSAPP_FULL_DRAFT_INTAKE",
        reasoning=(
            f"Citizen confirmed structured WhatsApp draft in '{draft.get('language', 'en')}' for '{taluka}'. "
            f"Media={len(saved_keys)}, geo_verified={geo_verified}."
        ),
    )
    await session.commit()
    return {
        "grievance_id": created_gid,
        "category": grievance.category or "General Civic Complaint",
        "department_name": dept_name,
        "priority": priority,
        "sla_days": sla_days,
        "taluka": taluka,
        "attached_count": len(saved_keys),
        "guarded": bool(draft.get("prompt_guard_flagged")),
        "missing_fields": draft.get("missing_fields") or [],
    }


async def _build_full_ticket_details(
    session: AsyncSession,
    gid: str,
    lang: str,
) -> Tuple[str, List[str]]:
    """Return comprehensive ticket details, timeline updates, WorkOrder, cluster & signed media URLs."""
    g = await session.get(Grievance, gid)
    if g is None:
        return f"Ticket {gid} not found.", []
    dept = await call_maybe_async(get_department, session, g.department_id) if g.department_id else None
    dept_name = dept.department_name if dept else (g.department_id or "District Coordination")

    wo = (
        await session.exec(select(WorkOrder).where(WorkOrder.grievance_id == gid).order_by(WorkOrder.created_at.desc()))
    ).first()
    if wo is None and g.incident_group_id:
        wo = (
            await session.exec(
                select(WorkOrder).where(WorkOrder.incident_group_id == g.incident_group_id).order_by(WorkOrder.created_at.desc())
            )
        ).first()

    grp = await session.get(IncidentGroup, g.incident_group_id) if g.incident_group_id else None
    logs = list(
        (await session.exec(select(AuditLog).where(AuditLog.grievance_id == gid).order_by(AuditLog.timestamp.desc()).limit(3))).all()
    )
    tasks = list((await session.exec(select(GrievanceTask).where(GrievanceTask.grievance_id == gid))).all())

    loc_str = g.broad_location_taluka + (f", {g.broad_location_locality}" if (g.broad_location_locality and not g.identity_hiding) else "")
    due_str = g.sla_due_at.strftime("%d %b %Y") if g.sla_due_at else f"+{g.sla_days}d"

    lines = [
        f"🎫 *NewNivaran Ticket: {g.grievance_id}*",
        f"• *Status:* {g.status} | *Priority:* {g.priority}",
        f"• *Category:* {g.category or 'Civic Issue'}",
        f"• *Department:* {dept_name}",
        f"• *Officer:* {g.assigned_officer or 'Duty Officer'}",
        f"• *Location:* {loc_str} | *SLA Due:* {due_str} ({g.policy_version})",
    ]
    if grp is not None:
        lines.append(f"• *Cluster Group:* {grp.incident_group_id} ({grp.linked_ticket_count} linked citizen report(s))")
    if wo is not None:
        lines.append(f"• *Field Work Order:* {wo.work_order_id} — {wo.status}")
        if wo.field_notes and not g.identity_hiding:
            lines.append(f"• *Field Crew Note:* {wo.field_notes[:140]}")
    if tasks:
        t_parts = [f"{t.department_id}:{t.status}" for t in tasks[:4]]
        lines.append(f"• *Linked Dept Tasks:* {', '.join(t_parts)}")
    if g.resolution_text and not g.identity_hiding:
        lines.append(f"• *Latest Update:* {g.resolution_text[:180]}")

    if logs:
        lines.append("*Recent Timeline:*")
        for lg in reversed(logs):
            ts = lg.timestamp.strftime("%d %b %H:%M") if lg.timestamp else ""
            lines.append(f"  - [{ts}] {lg.action_type}: {(lg.reasoning or '')[:85]}")

    media_urls: List[str] = []
    if not g.identity_hiding:
        try:
            att_keys = json.loads(g.attachment_keys_json or "[]")
            if isinstance(att_keys, list):
                for k in att_keys[:2]:
                    su = build_signed_media_url(str(k))
                    if su:
                        media_urls.append(su)
        except Exception:
            pass

    if g.status in {"Resolved - Pending Confirmation", "Resolved"}:
        lines.append(f"\nReply *SATISFIED {g.grievance_id}* to confirm closure or *DISPUTE {g.grievance_id} <reason>* to reopen & escalate.")
    else:
        lines.append("\nReply *MY* for all tickets or *MENU* for main options.")
    base = (settings.PUBLIC_BASE_URL or "").strip().rstrip("/")
    if base.startswith("https://"):
        lines.append(f"🔗 {base}/track/{g.grievance_id}")
    return "\n".join(lines)[:1500], media_urls


async def handle_incoming_whatsapp_message(
    *,
    wa_address: str,
    phone_hmac: str,
    indian_mobile: Optional[str],
    profile_name: str,
    raw_body: str,
    num_media: int,
    params: Dict[str, Any],
) -> Tuple[str, List[str]]:
    """Process any incoming WhatsApp message (text/voice/photo/GPS/commands) & return `(reply_text, media_urls)`."""
    text = (raw_body or "").strip()
    media_urls_out: List[str] = []

    # Step 1: Extract attached voice notes (transcribe!) and photos/videos (save to MediaAsset DB)
    lat_val: Optional[float] = None
    lng_val: Optional[float] = None
    try:
        if params.get("Latitude") and params.get("Longitude"):
            la, lo = float(params["Latitude"]), float(params["Longitude"])
            if -90.0 <= la <= 90.0 and -180.0 <= lo <= 180.0 and (la != 0.0 or lo != 0.0):
                lat_val, lng_val = round(la, 6), round(lo, 6)
    except ValueError:
        lat_val, lng_val = None, None

    geo_tag_obj: Optional[Dict[str, Any]] = (
        {"latitude": lat_val, "longitude": lng_val, "lat": lat_val, "lng": lng_val, "source": "whatsapp_location", "geo_tagged": True}
        if lat_val is not None and lng_val is not None
        else None
    )

    saved_media_keys: List[str] = []
    voice_transcripts: List[str] = []
    if num_media > 0:
        async with sqlite_write_lock():
            async with db_session.async_session_factory() as m_sess:
                for idx in range(min(4, num_media)):
                    m_url = str(params.get(f"MediaUrl{idx}") or "").strip()
                    m_ct = str(params.get(f"MediaContentType{idx}") or "").strip().lower()
                    if not m_url:
                        continue
                    if m_ct.startswith("audio/"):
                        aud = await download_twilio_audio_bytes(m_url, m_ct)
                        if aud:
                            a_bytes, a_fname = aud
                            tr_res = await call_maybe_async(transcribe_audio, audio_bytes=a_bytes, filename=a_fname, language="auto")
                            tr_txt = tr_res.get("text", "") if isinstance(tr_res, dict) else str(tr_res or "")
                            if tr_txt.strip():
                                voice_transcripts.append(tr_txt.strip())
                    else:
                        k = await download_twilio_media_and_store(m_sess, m_url, m_ct, geo_tag=geo_tag_obj)
                        if k:
                            saved_media_keys.append(k)
                await m_sess.commit()

    if voice_transcripts:
        combined_voice = " ".join(voice_transcripts)
        text = f"{text} {combined_voice}".strip() if text else combined_voice

    upper = text.upper().strip()

    # Handle explicit OTP / STOP upfront
    if upper in {"STOP", "UNSUBSCRIBE", "CANCEL ALERT", "OPTOUT", "OPT OUT"}:
        await store_whatsapp_binding(phone_hmac, wa_address, opted_in=False, mode=whatsapp_mode())
        return "You are opted out of NewNivaran WhatsApp alerts. Reply *START* anytime to re-enable.", []

    await store_whatsapp_binding(phone_hmac, wa_address, opted_in=True, mode=whatsapp_mode())

    # Pending registration OTP flush
    pending_otp = pop_pending_wa_otp(phone_hmac)
    otp_prefix = ""
    if pending_otp is not None:
        p_code, p_exp, p_masked = pending_otp
        mark_wa_otp_delivered(phone_hmac, p_exp)
        otp_prefix = (
            f"🔐 *NewNivaran Private OTP:* {p_code}\n"
            f"Verified Mobile: {p_masked} (valid 5 min)\n\n"
        )
        if upper in {"", "HI", "HELLO", "HEY", "START", "OTP", "8", "JOIN"} or upper.startswith("JOIN "):
            async with db_session.async_session_factory() as rs:
                _, cur_lang, st_pay = await load_whatsapp_session(rs, phone_hmac)
            return otp_prefix + _render_menu(cur_lang, has_draft=bool(st_pay.get("draft"))), []

    async with sqlite_write_lock():
        async with db_session.async_session_factory() as session:
            state, lang, payload = await load_whatsapp_session(session, phone_hmac)
            citizen, owned_gids = await _find_citizen_and_owned_ids(session, phone_hmac, wa_address)
            citizen_name = (profile_name or "").strip()
            if citizen is not None:
                try:
                    cprof = decrypt_pii(citizen.encrypted_profile_b64, citizen.nonce_b64)
                    if cprof.get("full_name"):
                        citizen_name = str(cprof["full_name"]).strip()
                except Exception:
                    pass
            if citizen and not payload.get("lang_manual"):
                lang = normalize_lang(citizen.preferred_language or lang, text)
            elif text and not payload.get("lang_manual") and len(text) >= 6:
                det_l = detect_language(text, lang)
                if det_l in {"mr", "hi", "hg", "mg"}:
                    lang = det_l

            draft_obj: Dict[str, Any] = dict(payload.get("draft") or {})

            # Language switch commands: "7", "LANG", "LANG MR", "MARATHI", etc.
            if upper in {"7", "LANG", "LANGUAGE"}:
                await save_whatsapp_session(session, phone_hmac, state=state, language=lang, payload=payload)
                await session.commit()
                return (
                    f"🌐 *Current Language:* {_lang_label(lang)}\n"
                    "Reply with any code to switch:\n"
                    "• `LANG EN` — English\n"
                    "• `LANG MR` — मराठी (Marathi)\n"
                    "• `LANG HI` — हिन्दी (Hindi)\n"
                    "• `LANG HG` — Hinglish\n"
                    "• `LANG MG` — Minglish\n\n"
                    "_Or just message in any of these 5 languages anytime!_"
                ), []

            lang_match = re.match(r"^(?:LANG|LANGUAGE)\s+([A-Za-z\u0900-\u097F]+)$", text.strip(), re.IGNORECASE)
            if lang_match or upper in _LANG_CODES:
                tok = (lang_match.group(1) if lang_match else upper).upper()
                new_lang = _LANG_CODES.get(tok)
                if new_lang:
                    payload["lang_manual"] = True
                    await save_whatsapp_session(session, phone_hmac, state=state, language=new_lang, payload=payload)
                    await session.commit()
                    return (
                        f"✅ Language set to *{_lang_label(new_lang)}*.\n\n"
                        + _render_menu(new_lang, has_draft=bool(draft_obj), citizen_name=citizen_name, ticket_total=len(owned_gids))
                    ), []

            # Main Menu / Help commands
            if upper in {"", "0", "HI", "HELLO", "HEY", "START", "MENU", "HELP", "JOIN"} or upper.startswith("JOIN "):
                if not saved_media_keys and not geo_tag_obj:
                    await save_whatsapp_session(session, phone_hmac, state="IDLE", language=lang, payload=payload)
                    await session.commit()
                    return otp_prefix + _render_menu(lang, has_draft=bool(draft_obj), citizen_name=citizen_name, ticket_total=len(owned_gids)), []

            # Cancel / Save draft shortcuts
            low_tok = text.lower().strip()
            if state in {"AWAITING_ISSUE", "DRAFT_REVIEW"} and low_tok in _CANCEL_WORDS:
                payload.pop("draft", None)
                await save_whatsapp_session(session, phone_hmac, state="IDLE", language=lang, payload=payload)
                await session.commit()
                return "🗑️ Draft discarded.\n\n" + _render_menu(lang, has_draft=False), []

            if state == "DRAFT_REVIEW" and low_tok == "save":
                await save_whatsapp_session(session, phone_hmac, state="IDLE", language=lang, payload=payload)
                await session.commit()
                return "💾 Draft saved! Reply *4* or *DRAFT* anytime to resume and submit.\n\n" + _render_menu(lang, has_draft=True), []

            # 8. OTP command
            if upper in {"8", "OTP"}:
                await session.commit()
                return (
                    otp_prefix
                    or "No pending OTP found for this WhatsApp number. Tap 'Send OTP' on NewNivaran registration first, or reply *MENU*."
                ), []

            # 2. MY Grievances & Count
            if upper in {"2", "MY", "MY TICKETS", "MY GRIEVANCES", "TICKETS", "LIST", "COUNT"}:
                await save_whatsapp_session(session, phone_hmac, state="IDLE", language=lang, payload=payload)
                if not owned_gids:
                    web_draft_cnt = 0
                    if citizen is not None:
                        web_draft_cnt = len(list((await session.exec(select(CitizenDraft).where(CitizenDraft.citizen_id == citizen.citizen_id))).all()))
                    await session.commit()
                    return (
                        f"📊 *Your Grievances Summary:* 0 submitted"
                        + (f" | {web_draft_cnt} web draft(s)" if web_draft_cnt else "")
                        + (f" | 1 WhatsApp draft" if draft_obj else "")
                        + "\nReply *1* / *NEW* to submit a complaint."
                    ), []
                rows = list(
                    (
                        await session.exec(
                            select(Grievance)
                            .where(Grievance.grievance_id.in_(list(owned_gids)))
                            .order_by(Grievance.submission_date.desc())
                        )
                    ).all()
                )
                tot_n = len(rows)
                res_n = sum(1 for r in rows if r.status in {"Closed", "Resolved", "Resolved - Pending Confirmation"})
                open_n = tot_n - res_n
                lines = [
                    f"📊 *Your Grievances:* Total *{tot_n}* (Active: *{open_n}*, Resolved: *{res_n}*)"
                    + (" | 1 saved draft" if draft_obj else "")
                ]
                for idx, g in enumerate(rows[:6], 1):
                    lines.append(
                        f"{idx}. *{g.grievance_id}* — {g.status} ({g.department_id or 'Dept'} · {g.broad_location_taluka} · {g.priority})"
                    )
                if tot_n > 6:
                    lines.append(f"_Showing latest 6 of {tot_n} tickets._")
                lines.append("\nReply *STATUS <Ticket ID>* (or just the Ticket ID) for full updates & photos.")
                await session.commit()
                return "\n".join(lines)[:1500], []

            # 6. STATS — District Public Overview
            if upper in {"6", "STATS", "DISTRICT", "SUMMARY"}:
                live_rows = list((await session.exec(select(Grievance).where(Grievance.data_origin == "LIVE_SUBMISSION"))).all())
                all_tot = len(live_rows)
                all_res = sum(1 for r in live_rows if r.status in {"Closed", "Resolved", "Resolved - Pending Confirmation"})
                all_open = all_tot - all_res
                active_ver = await get_active_policy_version(session)
                depts = await call_maybe_async(list_departments, session)
                lines = [
                    f"🏛️ *Nanded District Live Summary*",
                    f"• Live Grievances: *{all_tot}* (Active: *{all_open}*, Resolved: *{all_res}*)",
                    f"• Active Policy Version: *{active_ver}* | Registered Departments: *{len(depts)}*",
                    "Reply *1* to report a new issue or *MENU* for options.",
                ]
                await session.commit()
                return "\n".join(lines), []

            # Resolution Confirm (SATISFIED <ID>) / Reopen Dispute (DISPUTE <ID> <reason>)
            sat_m = re.match(r"^(?:SATISFIED|CONFIRM\s+RESOLUTION|CLOSE)\s+((?:NN|GRV)-[A-Z0-9-]+)$", text.strip(), re.IGNORECASE)
            if sat_m:
                tid = sat_m.group(1).upper()
                if tid not in owned_gids:
                    return f"Ticket {tid} is not linked to your verified WhatsApp number.", []
                grv = await session.get(Grievance, tid)
                if grv is None:
                    return f"Ticket {tid} not found.", []
                grv.status = "Closed"
                grv.citizen_feedback = "Satisfied (Confirmed via WhatsApp)"
                session.add(grv)
                await safe_append_audit_log(
                    session,
                    grievance_id=tid,
                    actor="CITIZEN",
                    agent_or_officer_name="WhatsApp Citizen Confirmation",
                    action_type="RESOLUTION_CONFIRMED",
                    policy_rule_applied="CITIZEN_EXPLICIT_CONFIRMATION",
                    reasoning="Citizen explicitly confirmed repair satisfaction via WhatsApp.",
                )
                await session.commit()
                await invalidate_public_stats()
                return f"✅ Thank you! Ticket *{tid}* is now marked *Closed*. We appreciate your feedback!", []

            disp_m = re.match(r"^(?:DISPUTE|REOPEN)\s+((?:NN|GRV)-[A-Z0-9-]+)(?:\s+(.+))?$", text.strip(), re.IGNORECASE)
            if disp_m:
                tid = disp_m.group(1).upper()
                reason = (disp_m.group(2) or "Citizen reported issue unresolved via WhatsApp").strip()
                if tid not in owned_gids:
                    return f"Ticket {tid} is not linked to your verified WhatsApp number.", []
                grv = await session.get(Grievance, tid)
                if grv is None:
                    return f"Ticket {tid} not found.", []
                grv.citizen_feedback = f"Unsatisfied: {reason}"
                grv.status = "Escalated"
                session.add(grv)
                esc = await escalate_grievance_once(session, grv, trigger_type="DISPUTE", reason=reason)
                await safe_append_audit_log(
                    session,
                    grievance_id=tid,
                    actor="CITIZEN",
                    agent_or_officer_name="WhatsApp Dispute Handler",
                    action_type="RESOLUTION_DISPUTED",
                    policy_rule_applied="EXT07_DISPUTE_ESCALATION",
                    reasoning=f"Citizen reopened ticket via WhatsApp: {reason}",
                )
                add_simulated_notification(
                    session,
                    grievance=grv,
                    channel="WHATSAPP",
                    subject=f"Ticket {tid} Reopened & Escalated",
                    message_preview=f"Your dispute is logged and escalated to {esc.get('to_level', 'SUPERVISOR') if isinstance(esc, dict) else 'SUPERVISOR'}.",
                )
                await session.commit()
                await invalidate_public_stats()
                return (
                    f"🔁 Ticket *{tid}* has been *Reopened & Escalated* ({esc.get('to_level', 'Supervisor') if isinstance(esc, dict) else 'Supervisor'}).\n"
                    f"New owner: {esc.get('new_owner', 'Senior Supervisor') if isinstance(esc, dict) else 'Senior Supervisor'}"
                ), []

            # 3. TRACK / STATUS <ID>
            tid_match = _TICKET_ID_RE.search(text)
            if upper in {"3", "TRACK", "STATUS"}:
                await save_whatsapp_session(session, phone_hmac, state="AWAITING_TRACK_ID", language=lang, payload=payload)
                await session.commit()
                return "🔍 Please send your *Ticket ID* (e.g. `NN-2026-...` or `GRV-...`) — or reply *MY* to pick from your tickets.", []

            if tid_match and (upper.startswith("STATUS") or upper.startswith("TRACK") or state == "AWAITING_TRACK_ID" or len(text.split()) <= 3):
                tid = tid_match.group(0).upper()
                await save_whatsapp_session(session, phone_hmac, state="IDLE", language=lang, payload=payload)
                await session.commit()
                if tid not in owned_gids:
                    return (
                        f"🔒 Ticket *{tid}* was not found under your verified WhatsApp number.\n"
                        "Reply *MY* to view tickets linked to your mobile."
                    ), []
                return await _build_full_ticket_details(session, tid, lang)

            # 4. DRAFT — Resume saved WhatsApp (or CitizenDraft)
            if upper in {"4", "DRAFT", "RESUME"}:
                if draft_obj:
                    await save_whatsapp_session(session, phone_hmac, state="DRAFT_REVIEW", language=lang, payload=payload)
                    await session.commit()
                    return _format_draft_preview(draft_obj, lang), []
                if citizen is not None:
                    cd = (
                        await session.exec(
                            select(CitizenDraft).where(CitizenDraft.citizen_id == citizen.citizen_id).order_by(CitizenDraft.updated_at.desc())
                        )
                    ).first()
                    if cd is not None:
                        try:
                            dec = decrypt_pii(cd.encrypted_draft_b64, cd.nonce_b64)
                            c_txt = str(dec.get("complaint_text") or dec.get("summary") or "").strip()
                            if c_txt:
                                new_d = await _build_enriched_wa_draft(session, complaint_text=c_txt, language=lang)
                                payload["draft"] = new_d
                                await save_whatsapp_session(session, phone_hmac, state="DRAFT_REVIEW", language=lang, payload=payload)
                                await session.commit()
                                return "📂 Loaded your saved portal draft!\n\n" + _format_draft_preview(new_d, lang), []
                        except Exception:
                            pass
                await save_whatsapp_session(session, phone_hmac, state="IDLE", language=lang, payload=payload)
                await session.commit()
                return "📭 No unfinished draft found right now. Reply *1* / *NEW* to start a new grievance!", []

            # 5. ASK NIVA Q&A
            if upper in {"5", "ASK", "NIVA", "QA"}:
                await save_whatsapp_session(session, phone_hmac, state="AWAITING_ASK", language=lang, payload=payload)
                await session.commit()
                return _loc(
                    lang,
                    "🤖 *Ask NIVA AI Assistant:* Send your question (e.g. _'How many complaints do I have?'_, _'What is Water Supply SLA?'_, or _'How do duplicates work?'_).",
                    "🤖 *निवा (NIVA) मदतनीस:* तुमचा प्रश्न पाठवा (उदा. _'माझ्या किती तक्रारी आहेत?'_ किंवा _'पाणीपुरवठा विभाग SLA किती आहे?'_).",
                    "🤖 *निवा (NIVA) सहायक:* अपना सवाल भेजें (जैसे _'मेरी कितनी शिकायतें हैं?'_ या _'जल विभाग SLA कितना है?'_).",
                    "🤖 *NIVA Assistant:* Apna sawal bhejein (jaise _'Meri kitni complaints hain?'_ ya _'SLA kaise kaam karta hai?'_).",
                    "🤖 *NIVA Assistant:* Tumcha prashna pathva (ud. _'Mazhya kiti takrari aahet?'_ kinwa _'SLA kasa kaam karta?'_).",
                ), []

            if upper.startswith("ASK ") or state == "AWAITING_ASK":
                q_text = text[4:].strip() if upper.startswith("ASK ") else text
                await save_whatsapp_session(session, phone_hmac, state="IDLE", language=lang, payload=payload)
                if not q_text:
                    await session.commit()
                    return "Please type a question after `ASK`, or reply *MENU*.", []
                cats = list(await call_maybe_async(list_categories, session))
                depts = list(await call_maybe_async(list_departments, session))
                rows = list(
                    (
                        await session.exec(
                            select(Grievance).where(Grievance.grievance_id.in_(list(owned_gids))).order_by(Grievance.submission_date.desc())
                        )
                    ).all()
                ) if owned_gids else []
                res_c = sum(1 for r in rows if r.status in {"Closed", "Resolved", "Resolved - Pending Confirmation"})
                scoped_facts = {
                    "citizen_summary": {
                        "total_grievances": len(rows),
                        "open_count": len(rows) - res_c,
                        "resolved_count": res_c,
                        "drafts_count": 1 if draft_obj else 0,
                        "latest": [
                            {
                                "grievance_id": g.grievance_id,
                                "status": g.status,
                                "subcategory": g.subcategory,
                                "department_id": g.department_id,
                                "taluka": g.broad_location_taluka,
                            }
                            for g in rows[:4]
                        ],
                    },
                }
                dept_dicts = [{"department_id": d.department_id, "department_name": d.department_name} for d in depts]
                cat_dicts = [{"category_id": c.category_id, "category": c.category, "responsible_department": c.responsible_department, "responsible_department_id": c.responsible_department_id, "sla_days": c.sla_days} for c in cats]
                qa_res = compose_assistant_reply(
                    question=q_text,
                    role="CITIZEN",
                    actor_label=profile_name or "Citizen",
                    language=lang,
                    scoped_facts=scoped_facts,
                    departments=dept_dicts,
                    categories=cat_dicts,
                    current_path="/whatsapp",
                )
                await session.commit()
                return f"🤖 *NIVA:*\n{qa_res.get('answer', '')[:1350]}\n\n_Reply MENU for tasks or NEW to file a complaint._", []

            # 1. NEW complaint entry prompt
            if upper in {"1", "NEW", "COMPLAINT", "FILE", "REPORT"}:
                await save_whatsapp_session(session, phone_hmac, state="AWAITING_ISSUE", language=lang, payload=payload)
                await session.commit()
                return _loc(
                    lang,
                    "✍️ *Start New Grievance Draft*\nSend your problem description (text or voice note) in any language + location/taluka, and optionally attach a photo or WhatsApp Location Pin!\n_Example: 'Big pothole near Vazirabad Bus Stand, Nanded'_",
                    "✍️ *नवीन तक्रार मसुदा*\nतुमची तक्रार (मजकूर किंवा व्हॉइस मेसेज) मराठी/कोणत्याही भाषेत पाठवा आणि सोबत फोटो किंवा लोकेशन पिन जोडू शकता!",
                    "✍️ *नई शिकायत ड्राफ्ट*\nअपनी समस्या (टेक्स्ट या वॉयस नोट) किसी भी भाषा में भेजें — साथ में फोटो या लोकेशन पिन भी जोड़ सकते हैं!",
                    "✍️ *Naya Grievance Draft*\nApni problem (text ya voice note) kisi bhi language mein likhein + location/photo bhejein!",
                    "✍️ *Navin Takrar Draft*\nTumchi samasya (text kinwa voice note) konatyahi bhashet pathva + location/photo pathva!",
                ), []

            # DRAFT_REVIEW: Confirm / Edit / Add Media / Add Location / Landmark / Hide / Missing Field
            if state == "DRAFT_REVIEW" and draft_obj:
                if low_tok in _CONFIRM_WORDS:
                    # Submit the draft through exact website pipeline!
                    sub = await _commit_whatsapp_grievance(
                        session,
                        draft=draft_obj,
                        wa_address=wa_address,
                        indian_mobile=indian_mobile,
                        profile_name=citizen_name or profile_name,
                        citizen=citizen,
                    )
                    payload.pop("draft", None)
                    await save_whatsapp_session(session, phone_hmac, state="IDLE", language=lang, payload=payload)
                    await session.commit()
                    await invalidate_public_stats()
                    await sse_broker.publish_work_order_event(
                        sub["grievance_id"],
                        "whatsapp_intake_received",
                        {
                            "grievance_id": sub["grievance_id"],
                            "source_channel": "whatsapp_twilio",
                            "department": sub["department_name"],
                            "priority": sub["priority"],
                        },
                    )
                    try:
                        asyncio.create_task(process_grievance_task(sub["grievance_id"]))
                    except RuntimeError:
                        pass

                    base = (settings.PUBLIC_BASE_URL or "").strip().rstrip("/")
                    hello_nm = f" {citizen_name}" if citizen_name and citizen_name.lower() not in {"citizen", "whatsapp citizen"} else ""
                    resp_lines = [
                        f"✅ *Thank you{hello_nm}! Grievance Submitted & Routed to Officer Portal*",
                        f"🎫 *Ticket ID:* `{sub['grievance_id']}`",
                        f"• *Category:* {sub['category']}",
                        f"• *Department:* {sub['department_name']} (🔒 Auto-Locked)",
                        f"• *Priority:* {sub['priority']} | *SLA:* {sub['sla_days']} days",
                        f"• *Location:* {sub['taluka']}",
                    ]
                    if sub["attached_count"]:
                        resp_lines.append(f"• *Saved Evidence:* {sub['attached_count']} photo/video(s)")
                    if sub["guarded"]:
                        resp_lines.append("🛡️ _Suspicious instruction phrasing neutralized; genuine grievance proceeding._")
                    if base.startswith("https://"):
                        resp_lines.append(f"🔗 Track live: {base}/track/{sub['grievance_id']}")
                    resp_lines.append(f"Reply *STATUS {sub['grievance_id']}* anytime for live updates!")
                    return "\n".join(resp_lines)[:1500], []

                # Otherwise update the draft cleanly!
                img_note = ""
                if saved_media_keys:
                    att = list(draft_obj.get("attachment_keys") or [])
                    for k in saved_media_keys:
                        if k not in att:
                            att.append(k)
                    # Run Gemini 70% Photo-vs-Grievance Verification on newly attached images
                    iv = await verify_grievance_images(
                        session,
                        attachment_keys=saved_media_keys,
                        complaint_text=str(draft_obj.get("complaint_text") or ""),
                        summary=str(draft_obj.get("summary") or ""),
                        category=str(draft_obj.get("category") or ""),
                        subcategory=str(draft_obj.get("subcategory") or ""),
                        department_name=str(draft_obj.get("department_name") or ""),
                        taluka=str(draft_obj.get("taluka") or "Nanded"),
                        locality=str(draft_obj.get("locality") or ""),
                        language=lang,
                    )
                    if iv.get("checked") and not iv.get("all_relevant", True):
                        rejected = set(iv.get("rejected_keys") or saved_media_keys)
                        att = [k for k in att if k not in rejected]
                        img_note = f"⚠️ Unrelated photo rejected ({iv.get('min_match_score', 0)}% < 70% match). Please attach a real photo of this civic issue."
                    elif iv.get("checked"):
                        img_note = f"Verified ✓ ({iv.get('min_match_score', 100)}% match)"
                    draft_obj["attachment_keys"] = att

                if geo_tag_obj:
                    draft_obj["geo_coords"] = {"lat": lat_val, "lng": lng_val}

                if low_tok in {"hide", "confidential", "anonymous"}:
                    draft_obj["identity_hiding"] = not bool(draft_obj.get("identity_hiding"))

                t_hint = None
                l_hint = None
                new_text = str(draft_obj.get("complaint_text") or "")
                if upper.startswith("LOC ") or upper.startswith("LOCATION "):
                    loc_body = text.split(" ", 1)[1].strip()
                    t_d, l_d, _ = extract_location(loc_body)
                    t_hint = t_d
                    l_hint = l_d or loc_body
                elif upper.startswith("LANDMARK "):
                    lm = text.split(" ", 1)[1].strip()
                    fa = dict(draft_obj.get("field_answers") or {})
                    fa["nearest_landmark"] = lm
                    draft_obj["field_answers"] = fa
                elif upper.startswith("EDIT "):
                    new_text = text[5:].strip() or new_text
                elif text and not saved_media_keys and not geo_tag_obj and low_tok not in {"hide", "confidential", "anonymous"}:
                    # If a required policy field like nearest_landmark was missing, treat short text as answering it!
                    missing = draft_obj.get("missing_fields") or []
                    if missing and len(text.split()) <= 10:
                        fa = dict(draft_obj.get("field_answers") or {})
                        fa[str(missing[0])] = text
                        draft_obj["field_answers"] = fa
                    else:
                        new_text = f"{new_text}. {text}".strip()

                updated_draft = await _build_enriched_wa_draft(
                    session,
                    complaint_text=new_text,
                    language=lang,
                    existing_draft=draft_obj,
                    taluka_hint=t_hint,
                    locality_hint=l_hint,
                )
                payload["draft"] = updated_draft
                await save_whatsapp_session(session, phone_hmac, state="DRAFT_REVIEW", language=lang, payload=payload)
                await session.commit()
                return _format_draft_preview(updated_draft, lang, img_note=img_note), []

            # AWAITING_ISSUE or direct problem message (+ optional photo / GPS) -> build interactive Draft Card!
            if len(text) < 4 and not saved_media_keys and not geo_tag_obj:
                await save_whatsapp_session(session, phone_hmac, state="IDLE", language=lang, payload=payload)
                await session.commit()
                return _render_menu(lang, has_draft=bool(draft_obj)), []

            complaint_in = text or f"Geo-tagged civic photo/location submitted via WhatsApp ({lat_val or 'media'}, {lng_val or ''})"
            seed_draft: Dict[str, Any] = {
                "language": lang,
                "attachment_keys": list(saved_media_keys),
                "geo_coords": {"lat": lat_val, "lng": lng_val} if geo_tag_obj else None,
            }
            new_draft = await _build_enriched_wa_draft(
                session,
                complaint_text=complaint_in,
                language=lang,
                existing_draft=seed_draft,
            )
            img_note = ""
            if saved_media_keys:
                iv = await verify_grievance_images(
                    session,
                    attachment_keys=saved_media_keys,
                    complaint_text=new_draft["complaint_text"],
                    summary=new_draft["summary"],
                    category=new_draft["category"],
                    subcategory=new_draft["subcategory"],
                    department_name=new_draft["department_name"],
                    taluka=new_draft["taluka"],
                    locality=new_draft["locality"],
                    language=lang,
                )
                if iv.get("checked") and not iv.get("all_relevant", True):
                    rejected = set(iv.get("rejected_keys") or saved_media_keys)
                    new_draft["attachment_keys"] = [k for k in (new_draft.get("attachment_keys") or []) if k not in rejected]
                    img_note = f"⚠️ Unrelated photo rejected ({iv.get('min_match_score', 0)}% < 70% match). Please attach a real photo."
                elif iv.get("checked"):
                    img_note = f"Verified ✓ ({iv.get('min_match_score', 100)}% match)"

            payload["draft"] = new_draft
            await save_whatsapp_session(session, phone_hmac, state="DRAFT_REVIEW", language=lang, payload=payload)
            await session.commit()
            return otp_prefix + _format_draft_preview(new_draft, lang, img_note=img_note), []
