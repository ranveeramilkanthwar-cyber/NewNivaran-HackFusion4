"""Role-scoped AI Assistant APIs (Strict Citizen / Field Worker / Officer data isolation)."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import and_, delete, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.agents.assistant_agent import compose_assistant_reply, normalize_lang
from app.api.common import (
    call_maybe_async,
    is_full_scope_officer,
    officer_allowed_talukas,
    serialize_grievance_public,
)
from app.db.models import (
    AssistantChatMessage,
    CitizenDraft,
    CitizenUser,
    Grievance,
    IncidentGroup,
    OfficerUser,
    WorkOrder,
    utcnow,
)
from app.db.repository import get_grievance, list_categories, list_departments
import app.db.session as db_session
from app.db.session import get_session, sqlite_write_lock
from app.security.auth import (
    decode_access_token,
    get_optional_citizen,
    get_optional_officer,
    require_abac_case_access,
)
from app.security.pii_vault import decrypt_pii, encrypt_pii
from app.security.prompt_guard import inspect_and_sanitize

logger = logging.getLogger(__name__)
router = APIRouter(tags=["NIVA Role-Scoped Assistant"])

_GRV_RE = re.compile(r"\b(GRV-\d{4}-\d{3,8})\b", re.IGNORECASE)


class AssistantAskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    language: str = Field(default="en", max_length=16)
    current_path: str = Field(default="/", max_length=200)
    portal_hint: str = Field(default="citizen", max_length=24)  # citizen | officer | field
    grievance_id: Optional[str] = Field(default=None, max_length=32)
    conversation_id: Optional[str] = Field(default=None, max_length=64)
    save_history: bool = True


def _resolve_history_owner(
    role: str,
    citizen: Optional[CitizenUser],
    officer: Optional[OfficerUser],
) -> Optional[Tuple[str, str]]:
    if role == "CITIZEN" and citizen is not None:
        return ("CITIZEN", citizen.citizen_id)
    if role in {"OFFICER", "FIELD_WORKER"} and officer is not None:
        return (role, officer.user_id)
    return None


async def _resolve_actor(
    request: Request,
    portal_hint: str,
) -> Tuple[str, str, Optional[CitizenUser], Optional[OfficerUser]]:
    """Enforce strict portal + token identity separation so roles never cross-leak data."""
    hint = (portal_hint or "citizen").strip().lower()
    auth_header = (request.headers.get("Authorization") or "").strip()

    # 1. Explicit Bearer Authorization header takes deterministic precedence
    if auth_header.lower().startswith("bearer "):
        raw_tok = auth_header[7:].strip()
        if raw_tok:
            try:
                payload = decode_access_token(raw_tok)
                if payload.get("type") == "citizen":
                    cit = await get_optional_citizen(request)
                    if cit is not None:
                        try:
                            prof = decrypt_pii(cit.encrypted_profile_b64, cit.nonce_b64)
                            name = str(prof.get("full_name") or "Citizen").split()[0]
                        except Exception:
                            name = "Citizen"
                        return "CITIZEN", name, cit, None
                else:
                    off = await get_optional_officer(request)
                    if off is not None:
                        clean_name = (off.full_name or off.user_id).replace(" (Demo)", "")
                        if str(off.role or "").upper() == "FIELD_WORKER":
                            return "FIELD_WORKER", clean_name, None, off
                        return "OFFICER", clean_name, None, off
            except HTTPException:
                pass

    # 2. Portal-isolated cookie resolution (Citizen tab stays Citizen even if Officer logged in elsewhere)
    if hint == "officer":
        off = await get_optional_officer(request)
        if off is not None and str(off.role or "").upper() != "FIELD_WORKER":
            return "OFFICER", (off.full_name or off.user_id).replace(" (Demo)", ""), None, off
        return "GUEST", "Visitor", None, None

    if hint == "field":
        off = await get_optional_officer(request)
        if off is not None:
            return "FIELD_WORKER", (off.full_name or off.user_id).replace(" (Demo)", ""), None, off
        return "GUEST", "Visitor", None, None

    cit = await get_optional_citizen(request)
    if cit is not None:
        try:
            prof = decrypt_pii(cit.encrypted_profile_b64, cit.nonce_b64)
            name = str(prof.get("full_name") or "Citizen").split()[0]
        except Exception:
            name = "Citizen"
        return "CITIZEN", name, cit, None

    return "GUEST", "Visitor", None, None


async def _gather_scoped_facts(
    *,
    session: AsyncSession,
    role: str,
    citizen: Optional[CitizenUser],
    officer: Optional[OfficerUser],
    question: str,
    explicit_gid: Optional[str],
) -> Dict[str, Any]:
    """Query strictly ONLY data permitted for the resolved role."""
    facts: Dict[str, Any] = {}
    m_grv = _GRV_RE.search(question)
    target_gid = (m_grv.group(1).upper() if m_grv else (explicit_gid or "").strip().upper()) or None

    if target_gid:
        g = await call_maybe_async(get_grievance, session, target_gid)
        if g is not None:
            allowed_ticket = False
            if role == "OFFICER" and officer is not None:
                try:
                    require_abac_case_access(officer, g)
                    allowed_ticket = True
                except HTTPException:
                    allowed_ticket = False
            elif role == "FIELD_WORKER" and officer is not None:
                wo_hit = (
                    await session.execute(
                        select(WorkOrder).where(WorkOrder.grievance_id == g.grievance_id)
                    )
                ).scalars().first()
                if officer.department_id == "D020" or g.department_id == officer.department_id or (
                    wo_hit and wo_hit.assigned_worker_id == officer.user_id
                ):
                    allowed_ticket = True
            elif role == "CITIZEN" and citizen is not None:
                allowed_ticket = bool(g.citizen_id == citizen.citizen_id)
            else:
                allowed_ticket = False

            if allowed_ticket:
                pub = serialize_grievance_public(g)
                facts["queried_ticket"] = {
                    "grievance_id": pub["grievance_id"],
                    "status": pub["status"],
                    "department_id": pub["department_id"],
                    "taluka": pub["broad_location_taluka"],
                    "priority": pub["priority"],
                    "sla_days": pub["sla_days"],
                    "field_evidence": pub.get("field_evidence") or [],
                    "assigned_worker_name": None if role == "GUEST" else pub.get("assigned_worker_name"),
                }

    if role == "CITIZEN" and citizen is not None:
        rows = list(
            (
                await session.execute(
                    select(Grievance)
                    .where(Grievance.citizen_id == citizen.citizen_id)
                    .order_by(Grievance.submission_date.desc())
                    .limit(40)
                )
            ).scalars().all()
        )
        draft_count = int(
            (
                await session.execute(
                    select(func.count())
                    .select_from(CitizenDraft)
                    .where(CitizenDraft.citizen_id == citizen.citizen_id)
                )
            ).scalar()
            or 0
        )
        open_c = sum(1 for r in rows if r.status not in {"Resolved", "Closed"})
        res_c = sum(1 for r in rows if r.status in {"Resolved", "Closed"})
        latest_list: List[Dict[str, Any]] = []
        for r in rows[:5]:
            try:
                d_meta = json.loads(r.structured_draft_json or "{}")
                fe_n = len(d_meta.get("field_evidence") or []) if isinstance(d_meta, dict) else 0
            except Exception:
                fe_n = 0
            latest_list.append(
                {
                    "grievance_id": r.grievance_id,
                    "status": r.status,
                    "department_id": r.department_id,
                    "subcategory": r.subcategory or r.category,
                    "taluka": r.broad_location_taluka,
                    "field_photo_count": fe_n,
                }
            )
        facts["citizen_summary"] = {
            "total_grievances": len(rows),
            "open_count": open_c,
            "resolved_count": res_c,
            "drafts_count": draft_count,
            "latest": latest_list,
        }

    elif role == "FIELD_WORKER" and officer is not None:
        stmt = (
            select(WorkOrder, Grievance)
            .join(Grievance, WorkOrder.grievance_id == Grievance.grievance_id)
            .order_by(WorkOrder.updated_at.desc(), WorkOrder.created_at.desc())
        )
        if officer.department_id and officer.department_id != "D020":
            stmt = stmt.where(
                (WorkOrder.assigned_worker_id == officer.user_id)
                | (WorkOrder.department_id == officer.department_id)
            )
        pairs = (await session.execute(stmt)).all()
        assigned = active = completed = 0
        items: List[Dict[str, Any]] = []
        for wo, g in pairs:
            ws = (getattr(wo, "work_status", None) or "ASSIGNED").upper()
            if ws in {"REJECTED_FRAUD", "CANCELLED"} or not wo.assigned_worker_id:
                continue
            if ws == "ASSIGNED":
                assigned += 1
            elif ws in {"ACCEPTED", "EN_ROUTE", "ON_SITE"}:
                active += 1
            elif ws in {"WORK_COMPLETED", "VERIFIED"}:
                completed += 1
            is_sens = bool(g.sensitive or g.identity_hiding)
            if len(items) < 8:
                items.append(
                    {
                        "work_order_id": wo.work_order_id,
                        "grievance_id": wo.grievance_id,
                        "work_status": ws,
                        "subcategory": g.subcategory,
                        "category": g.category,
                        "taluka": g.broad_location_taluka,
                        "locality": "PROTECTED" if is_sens else g.broad_location_locality,
                        "sensitive": is_sens,
                    }
                )
        facts["field_summary"] = {
            "total": assigned + active + completed,
            "assigned": assigned,
            "active": active,
            "completed": completed,
            "items": items,
        }

    elif role == "OFFICER" and officer is not None:
        full_scope = is_full_scope_officer(officer)
        allowed_talukas = officer_allowed_talukas(officer)
        g_stmt = select(Grievance).where(Grievance.data_origin == "LIVE_SUBMISSION").order_by(Grievance.submission_date.desc())
        if not full_scope and officer.department_id:
            g_stmt = g_stmt.where(Grievance.department_id == officer.department_id)
        g_rows = list((await session.execute(g_stmt)).scalars().all())
        if allowed_talukas is not None:
            g_rows = [g for g in g_rows if (g.broad_location_taluka or "").strip().lower() in allowed_talukas]

        open_c = sum(1 for g in g_rows if g.status not in {"Resolved", "Closed"})
        res_c = sum(1 for g in g_rows if g.status in {"Resolved", "Closed"})
        pol_c = sum(1 for g in g_rows if g.status == "Policy Held" or (g.sensitive and g.status not in {"Resolved", "Closed"}))
        high_sla = sum(1 for g in g_rows if (g.sla_risk_label or "").upper() == "HIGH" and g.status not in {"Resolved", "Closed"})
        top_cases = [
            {
                "grievance_id": g.grievance_id,
                "status": g.status,
                "department_id": g.department_id,
                "taluka": g.broad_location_taluka,
                "sla_risk_label": g.sla_risk_label or "NORMAL",
            }
            for g in g_rows
            if g.status not in {"Resolved", "Closed"}
        ][:5]

        # Field Workers + Work Orders inside Officer's ABAC scope
        fw_stmt = select(OfficerUser).where(and_(OfficerUser.role == "FIELD_WORKER", OfficerUser.is_active == True))  # noqa: E712
        wo_stmt = select(WorkOrder)
        if not full_scope and officer.department_id:
            fw_stmt = fw_stmt.where(OfficerUser.department_id == officer.department_id)
            wo_stmt = wo_stmt.where(WorkOrder.department_id == officer.department_id)
        fw_users = list((await session.execute(fw_stmt)).scalars().all())
        wo_rows = list((await session.execute(wo_stmt)).scalars().all())

        assigned_wos = sum(1 for w in wo_rows if (w.work_status or "").upper() == "ASSIGNED")
        active_wos = sum(1 for w in wo_rows if (w.work_status or "").upper() in {"ACCEPTED", "EN_ROUTE", "ON_SITE"})
        completed_wos = sum(1 for w in wo_rows if (w.work_status or "").upper() in {"WORK_COMPLETED", "VERIFIED"})

        members_summary = []
        for u in fw_users:
            u_wos = [w for w in wo_rows if w.assigned_worker_id == u.user_id]
            members_summary.append(
                {
                    "user_id": u.user_id,
                    "full_name": (u.full_name or u.user_id).replace(" (Demo)", ""),
                    "department_id": u.department_id,
                    "open_wos": sum(1 for w in u_wos if (w.work_status or "").upper() not in {"WORK_COMPLETED", "VERIFIED", "REJECTED_FRAUD"}),
                    "completed_wos": sum(1 for w in u_wos if (w.work_status or "").upper() in {"WORK_COMPLETED", "VERIFIED"}),
                }
            )

        grp_stmt = select(func.count()).select_from(IncidentGroup).where(IncidentGroup.cluster_status == "OPEN")
        if not full_scope and officer.department_id:
            grp_stmt = grp_stmt.where(IncidentGroup.department_id == officer.department_id)
        open_clusters = int((await session.execute(grp_stmt)).scalar() or 0)

        facts["officer_summary"] = {
            "total_live": len(g_rows),
            "open_count": open_c,
            "resolved_count": res_c,
            "policy_held": pol_c,
            "high_sla_risk": high_sla,
            "open_clusters": open_clusters,
            "top_cases": top_cases,
            "field_workers": {
                "crew_count": len(fw_users),
                "assigned_wos": assigned_wos,
                "active_wos": active_wos,
                "completed_wos": completed_wos,
                "members": members_summary,
            },
        }

    return facts


def _suggestions_for_role(role: str, lang: str) -> List[str]:
    if role == "OFFICER":
        return [
            "Show officer queue & high SLA risks",
            "Field workers status & active tasks",
            "Duplicate clusters & fraud alerts",
            "Step-by-step grievance rules",
        ]
    if role == "FIELD_WORKER":
        return [
            "Show my assigned work orders",
            "How to attach site photos directly to citizen?",
            "How to update work stage?",
            "SLA & sensitive case rules",
        ]
    if role == "CITIZEN":
        if lang == "mr":
            return ["तक्रार नोंदवण्याचे ५ टप्पे", "माझ्या तक्रारी दाखवा", "जिओ-टॅग कॅमेरा कसा वापरायचा?", "संवेदनशील तक्रार सुरक्षा"]
        if lang == "hi":
            return ["शिकायत दर्ज करने के ५ चरण", "मेरी शिकायतें दिखाएं", "जियो-टैग कैमरा कैसे उपयोग करें?", "गोपनीय शिकायत सुरक्षा"]
        if lang == "hg":
            return ["Complaint file karne ke 5 steps", "Meri sabhi complaints dikhao", "Geo-tagged camera kaise use karein?", "Sensitive case privacy rules"]
        if lang == "mg":
            return ["Takrar nondavnyache 5 steps", "Mazhya sarva takrari dakhva", "Geo-tagged camera kasa vapraycha?", "Sensitive case privacy"]
        return ["Step-by-step grievance guide", "Show my grievances & drafts", "How to use Geo-Tagged Camera?", "Privacy & sensitive cases"]
    return [
        "Step-by-step grievance guide",
        "Which department fits my problem?",
        "How do 2D/3D map & department cards work?",
        "How is sensitive privacy protected?",
    ]


@router.get("/api/v1/assistant/context")
async def get_assistant_context(
    request: Request,
    portal_hint: str = Query(default="citizen", max_length=24),
    language: str = Query(default="en", max_length=16),
) -> Dict[str, Any]:
    """Return role badge, isolated data scope description, and quick prompt suggestions for NIVA UI."""
    role, actor_label, _cit, _off = await _resolve_actor(request, portal_hint)
    lang = normalize_lang(language)
    scope_desc = {
        "OFFICER": "User Grievances + Field Crew Work Orders + Officer Triage/SLA Scope",
        "FIELD_WORKER": "Assigned User Grievances + Your Field Crew Work Orders Scope",
        "CITIZEN": "Your Own Grievances, Drafts & Public Site Guide Only",
        "GUEST": "Public Step-by-Step Guide, 20 Departments & Non-Sensitive Tracker",
    }[role]
    return {
        "assistant_name": "NIVA",
        "role": role,
        "actor_label": actor_label,
        "data_scope": scope_desc,
        "suggestions": _suggestions_for_role(role, lang),
    }


@router.post("/api/v1/assistant/ask")
async def ask_aarya_assistant(
    body: AssistantAskRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Answer user, officer, or field-worker questions strictly within their authorized data scope."""
    role, actor_label, citizen, officer = await _resolve_actor(request, body.portal_hint)

    guard = inspect_and_sanitize(body.question)
    clean_question = str(
        guard.get("sanitized_text", body.question) if isinstance(guard, dict) else body.question
    ).strip()

    depts = [
        {
            "department_id": d.department_id,
            "department_name": d.department_name,
            "service_scope": d.service_scope,
        }
        for d in list(await call_maybe_async(list_departments, session))
    ]
    cats = [
        {
            "category_id": c.category_id,
            "category": c.category,
            "subcategory": c.subcategory,
            "responsible_department_id": c.responsible_department_id,
            "responsible_department": c.responsible_department,
            "sla_days": c.sla_days,
            "sensitive": bool(c.sensitive),
        }
        for c in list(await call_maybe_async(list_categories, session))
    ]

    scoped_facts = await _gather_scoped_facts(
        session=session,
        role=role,
        citizen=citizen,
        officer=officer,
        question=clean_question,
        explicit_gid=body.grievance_id,
    )

    result = compose_assistant_reply(
        question=clean_question,
        role=role,
        actor_label=actor_label,
        language=body.language,
        scoped_facts=scoped_facts,
        departments=depts,
        categories=cats,
        current_path=body.current_path,
    )
    result["suggestions"] = _suggestions_for_role(role, result["language"])

    conv_id = re.sub(r"[^A-Za-z0-9_-]", "", (body.conversation_id or "").strip())[:64] or f"CONV-{uuid.uuid4().hex[:10].upper()}"
    result["conversation_id"] = conv_id
    owner = _resolve_history_owner(role, citizen, officer)
    saved = False
    if owner is not None and body.save_history:
        owner_type, owner_id = owner
        try:
            u_enc, u_nonce = encrypt_pii({"content": clean_question, "actions": []})
            a_enc, a_nonce = encrypt_pii(
                {
                    "content": str(result.get("answer") or ""),
                    "actions": list(result.get("actions") or []),
                    "intent": str(result.get("intent") or ""),
                }
            )
            now_ts = utcnow()
            async with sqlite_write_lock():
                session.add(
                    AssistantChatMessage(
                        owner_type=owner_type,
                        owner_id=owner_id,
                        conversation_id=conv_id,
                        sender="user",
                        encrypted_payload_b64=u_enc,
                        nonce_b64=u_nonce,
                        language=result["language"],
                        portal_hint=body.portal_hint[:24],
                        created_at=now_ts,
                    )
                )
                session.add(
                    AssistantChatMessage(
                        owner_type=owner_type,
                        owner_id=owner_id,
                        conversation_id=conv_id,
                        sender="assistant",
                        encrypted_payload_b64=a_enc,
                        nonce_b64=a_nonce,
                        language=result["language"],
                        portal_hint=body.portal_hint[:24],
                        created_at=now_ts,
                    )
                )
                await session.commit()
            saved = True
        except Exception as exc:
            logger.warning("Failed to persist NIVA chat history: %s", exc)
    result["saved_to_history"] = saved
    return result


@router.get("/api/v1/assistant/history")
async def get_assistant_chat_history(
    request: Request,
    portal_hint: str = Query(default="citizen", max_length=24),
    limit: int = Query(default=60, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Return ONLY this authenticated user's persisted NIVA conversation history (encrypted at rest)."""
    role, actor_label, citizen, officer = await _resolve_actor(request, portal_hint)
    owner = _resolve_history_owner(role, citizen, officer)
    if owner is None:
        return {
            "authenticated": False,
            "role": role,
            "actor_label": actor_label,
            "items": [],
            "sessions": [],
        }

    owner_type, owner_id = owner
    rows = list(
        (
            await session.execute(
                select(AssistantChatMessage)
                .where(
                    AssistantChatMessage.owner_type == owner_type,
                    AssistantChatMessage.owner_id == owner_id,
                )
                .order_by(AssistantChatMessage.created_at.desc(), AssistantChatMessage.message_id.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    rows.reverse()

    items: List[Dict[str, Any]] = []
    sessions_map: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        try:
            dec = decrypt_pii(r.encrypted_payload_b64, r.nonce_b64)
        except Exception:
            continue
        item = {
            "message_id": r.message_id,
            "conversation_id": r.conversation_id,
            "sender": r.sender,
            "content": str(dec.get("content") or ""),
            "actions": list(dec.get("actions") or []),
            "language": r.language,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        items.append(item)
        cid = r.conversation_id or "default"
        bucket = sessions_map.get(cid)
        if bucket is None:
            bucket = {
                "conversation_id": cid,
                "started_at": item["created_at"],
                "updated_at": item["created_at"],
                "preview": item["content"][:90] if r.sender == "user" else "",
                "messages": [],
            }
            sessions_map[cid] = bucket
        bucket["messages"].append(item)
        bucket["updated_at"] = item["created_at"]
        if r.sender == "user" and not bucket["preview"]:
            bucket["preview"] = item["content"][:90]

    sessions = sorted(
        sessions_map.values(),
        key=lambda s: str(s.get("updated_at") or ""),
        reverse=True,
    )
    return {
        "authenticated": True,
        "role": role,
        "actor_label": actor_label,
        "items": items,
        "sessions": sessions,
    }


@router.delete("/api/v1/assistant/history")
async def clear_assistant_chat_history(
    request: Request,
    portal_hint: str = Query(default="citizen", max_length=24),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    """Delete ONLY the signed-in user's own NIVA assistant conversation history."""
    role, _actor_label, citizen, officer = await _resolve_actor(request, portal_hint)
    owner = _resolve_history_owner(role, citizen, officer)
    if owner is None:
        raise HTTPException(status_code=401, detail="Sign in to clear personal assistant chat history.")
    owner_type, owner_id = owner
    async with sqlite_write_lock():
        res = await session.execute(
            delete(AssistantChatMessage).where(
                AssistantChatMessage.owner_type == owner_type,
                AssistantChatMessage.owner_id == owner_id,
            )
        )
        await session.commit()
    return {"cleared": True, "deleted_count": int(getattr(res, "rowcount", 0) or 0)}
