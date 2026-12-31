"""LangGraph Multi-Agent Orchestrator — Coordinates Agents 1..6, Langfuse Spans, Audit Logs & SSE."""

from __future__ import annotations

from datetime import datetime, timezone
import inspect
import json
import logging
from typing import Any, Callable, TypedDict
import uuid

from langgraph.graph import END, START, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.action_agent import execute_actions
from app.agents.duplicate_agent import detect_and_group_duplicate
from app.agents.gemini_triage_reviewer import review_and_prioritize_grievance
from app.agents.image_verifier import verify_grievance_images
from app.agents.intake_agent import build_conversational_draft
from app.agents.memory_agent import retrieve_evidence
from app.agents.policy_agent import evaluate_policy_gate
from app.agents.predictive_agent import predict_sla_risk_and_priority
from app.agents.verification_agent import screen_grievance_authenticity
from app.config import settings
from app.db.models import Category, Grievance, IncidentGroup
from app.db.repository import (
    append_audit_log,
    get_category,
    get_department,
    get_grievance,
    list_categories,
)
from app.db.vector_store import vector_store

logger = logging.getLogger(__name__)


def _scrub_safe(text: str) -> str:
    if not text:
        return ""
    try:
        from app.security.pii_vault import scrub_pii_text

        res = scrub_pii_text(text)
        return res[0] if isinstance(res, tuple) else str(res)
    except Exception:
        return text


def _inspect_prompt_flags(text: str) -> list[str]:
    try:
        from app.security.prompt_guard import inspect_and_sanitize

        res = inspect_and_sanitize(text)
        return [str(f) for f in (res.get("flags") or [])] if isinstance(res, dict) else []
    except Exception:
        return []


class _SafeLangfuseSession:
    """Zero-crash dual observability wrapper: Langfuse v5 + LangSmith + public /traces fallback."""

    def __init__(self, grievance_id: str, safe_input: dict[str, Any]) -> None:
        import os

        self.client: Any = None
        self.root_span: Any = None
        self.ls_client: Any = None
        self.ls_root_run: Any = None
        self.trace_id: str = uuid.uuid4().hex
        self.trace_url: str = f"/traces?gid={grievance_id}"
        self.external_trace_url: str = ""

        # 1. Langfuse v5 OpenTelemetry spans (when configured)
        if settings.LANGFUSE_PUBLIC_KEY.strip() and settings.LANGFUSE_SECRET_KEY.strip():
            try:
                from langfuse import Langfuse

                self.client = Langfuse(
                    public_key=settings.LANGFUSE_PUBLIC_KEY,
                    secret_key=settings.LANGFUSE_SECRET_KEY,
                    host=settings.LANGFUSE_HOST,
                    timeout=3,
                )
                self.trace_id = self.client.create_trace_id(seed=grievance_id)
                self.root_span = self.client.start_observation(
                    name="newnivaran_langgraph_pipeline",
                    as_type="agent",
                    trace_context={"trace_id": self.trace_id},
                    input=safe_input,
                    metadata={"grievance_id": grievance_id, "engine": "langgraph.StateGraph"},
                )
                lf_url = str(
                    self.client.get_trace_url(trace_id=self.trace_id)
                    or f"{settings.LANGFUSE_PUBLIC_PROJECT_URL.rstrip('/')}/trace/{self.trace_id}"
                )
                self.external_trace_url = lf_url
                self.trace_url = lf_url
            except Exception as exc:
                logger.debug("Langfuse disabled/offline for trace %s: %s", grievance_id, exc)
                self.client = None
                self.root_span = None

        # 2. LangSmith RunTree tracing (when LANGSMITH_API_KEY or LANGCHAIN_API_KEY is configured)
        ls_key = (
            getattr(settings, "LANGSMITH_API_KEY", "").strip()
            or os.getenv("LANGSMITH_API_KEY", "").strip()
            or os.getenv("LANGCHAIN_API_KEY", "").strip()
        )
        if ls_key:
            try:
                from langsmith import Client as LangSmithClient
                from langsmith.run_trees import RunTree

                ls_endpoint = (
                    getattr(settings, "LANGSMITH_ENDPOINT", "").strip()
                    or os.getenv("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com")
                )
                ls_project = (
                    getattr(settings, "LANGSMITH_PROJECT", "").strip()
                    or os.getenv("LANGSMITH_PROJECT", "newnivaran-observability")
                )
                self.ls_client = LangSmithClient(api_key=ls_key, api_url=ls_endpoint)
                self.ls_root_run = RunTree(
                    name="newnivaran_langgraph_pipeline",
                    run_type="chain",
                    inputs=safe_input,
                    project_name=ls_project,
                    extra={"metadata": {"grievance_id": grievance_id, "engine": "langgraph.StateGraph"}},
                    client=self.ls_client,
                )
                self.ls_root_run.post()
                self.trace_id = str(self.ls_root_run.id)
                try:
                    shared_url = self.ls_client.share_run(self.ls_root_run.id)
                    if shared_url:
                        self.external_trace_url = str(shared_url)
                        self.trace_url = str(shared_url)
                except Exception:
                    ls_proj_url = getattr(settings, "LANGSMITH_PUBLIC_PROJECT_URL", "").strip()
                    if ls_proj_url and not self.external_trace_url:
                        self.external_trace_url = ls_proj_url
                        self.trace_url = ls_proj_url
            except Exception as exc:
                logger.debug("LangSmith disabled/offline for trace %s: %s", grievance_id, exc)
                self.ls_client = None
                self.ls_root_run = None

    def record_child_span(
        self,
        *,
        name: str,
        as_type: str,
        input_data: dict[str, Any],
        output_data: dict[str, Any],
    ) -> str:
        span_id = f"span-{uuid.uuid4().hex[:12]}"
        if self.root_span is not None:
            try:
                child = self.root_span.start_observation(
                    name=name,
                    as_type=as_type,
                    input=input_data,
                    output=output_data,
                )
                child.end()
                span_id = str(getattr(child, "id", None) or span_id)
            except Exception:
                pass
        if self.ls_root_run is not None:
            try:
                run_type = "retriever" if as_type == "retriever" else ("tool" if as_type == "tool" else "chain")
                ls_child = self.ls_root_run.create_child(
                    name=name,
                    run_type=run_type,
                    inputs=input_data,
                )
                ls_child.end(outputs=output_data)
                ls_child.post()
                if span_id.startswith("span-"):
                    span_id = str(ls_child.id)
            except Exception:
                pass
        return span_id

    def close(self, output_data: dict[str, Any]) -> None:
        if self.root_span is not None:
            try:
                self.root_span.update(output=output_data)
                self.root_span.end()
            except Exception:
                pass
        if self.client is not None:
            try:
                self.client.flush()
            except Exception:
                pass
        if self.ls_root_run is not None:
            try:
                self.ls_root_run.end(outputs=output_data)
                self.ls_root_run.patch()
            except Exception:
                pass


class GrievanceGraphState(TypedDict, total=False):
    session: AsyncSession
    grievance: Grievance
    category_row: Category | None
    draft_meta: dict[str, Any]
    prompt_flags: list[str]
    is_protected: bool
    local_rule_require_review: bool
    local_rule_matched: bool
    active_policy_version: str
    tracer: _SafeLangfuseSession
    progress_callback: Callable[..., Any] | None
    evidence: dict[str, Any]
    policy_result: dict[str, Any]
    dup_result: dict[str, Any]
    incident_group: IncidentGroup | None
    linked_count: int
    sla_result: dict[str, Any]
    verification_result: dict[str, Any]
    action_result: dict[str, Any]
    final_output: dict[str, Any]


async def _emit_progress(cb: Callable[..., Any] | None, event_type: str, payload: dict[str, Any]) -> None:
    if cb is None:
        return
    try:
        res = cb(event_type, payload)
        if inspect.isawaitable(res):
            await res
    except Exception:
        pass


async def _node_intake_verify(state: GrievanceGraphState) -> dict[str, Any]:
    session = state["session"]
    g = state["grievance"]
    cb = state.get("progress_callback")
    prompt_flags = _inspect_prompt_flags(g.complaint_text)

    draft_meta: dict[str, Any] = {}
    if g.structured_draft_json:
        try:
            parsed = json.loads(g.structured_draft_json)
            if isinstance(parsed, dict):
                draft_meta = parsed
        except Exception:
            draft_meta = {}

    intake_model = "langchain-intake-confirmed"
    categories = await list_categories(session)
    selected_dept_id = str(draft_meta.get("selected_department_id") or g.department_id or "").strip().upper() or None
    if not g.category_id or not g.ai_summary or float(g.ai_confidence or 0.0) <= 0.0:
        draft_result = await build_conversational_draft(
            text=g.complaint_text,
            language=g.detected_language or "en",
            taluka_hint=g.broad_location_taluka,
            locality_hint=g.broad_location_locality,
            categories=categories,
            department_id=selected_dept_id,
        )
        intake_model = str(draft_result.get("model_used") or "multilingual-civic-fallback-v1")
        server_conf = float(draft_result.get("confidence") or 0.72)
        if not g.category_id:
            g.category_id = draft_result.get("category_id")
            g.ai_confidence = server_conf
        else:
            # Verify confidence independently on server rather than blindly accepting unverified client hints
            g.ai_confidence = (
                server_conf
                if draft_result.get("category_id") == g.category_id
                else min(server_conf, 0.72)
            )
        g.translated_english_text = g.translated_english_text or draft_result.get("translated_english_text")
        g.ai_summary = g.ai_summary or str(draft_result.get("ai_summary") or "")
        if not g.sentiment or g.sentiment == "Neutral":
            g.sentiment = str(draft_result.get("sentiment") or "Concerned")
        g.detected_language = g.detected_language or str(draft_result.get("detected_language") or "en")
        for f in draft_result.get("prompt_flags") or []:
            if f not in prompt_flags:
                prompt_flags.append(f)
    else:
        g.translated_english_text = g.translated_english_text or str(
            draft_meta.get("translated_english_text") or g.complaint_text
        )

    if g.ai_summary and not g.ai_summary.startswith("AI-Generated • Unverified"):
        g.ai_summary = f"AI-Generated • Unverified: {g.ai_summary}"

    from datetime import timedelta
    from app.core.clock import clock
    from app.policy.live_engine import (
        get_active_field_defs,
        get_active_policy_version,
        lookup_active_local_rule,
        validate_answers_for_category,
    )
    from app.workers.silence_monitor import ensure_followup_tracker

    cat = await get_category(session, g.category_id) if g.category_id else None
    active_ver = await get_active_policy_version(session)
    local_rule = None
    local_rule_require_review = False
    if cat is not None:
        g.category = cat.category
        g.subcategory = cat.subcategory
        g.policy_version = active_ver
        g.evidence_mode = cat.evidence_mode or "standard"

        local_rule = await lookup_active_local_rule(
            session, cat.category_id, g.broad_location_taluka or "Nanded", active_ver
        )
        if local_rule is not None:
            lr_dept = await get_department(session, local_rule.department_id)
            g.department_id = local_rule.department_id
            g.assigned_officer = (
                f"{lr_dept.department_name} - Duty Officer (Demo)"
                if lr_dept is not None
                else f"{local_rule.department_id} - Duty Officer (Demo)"
            )
            g.sla_days = int(local_rule.sla_days)
            local_rule_require_review = bool(local_rule.require_review)
        else:
            if not draft_meta.get("selected_department_id") or cat.sensitive or cat.responsible_department_id == selected_dept_id:
                g.department_id = cat.responsible_department_id
                g.assigned_officer = g.assigned_officer or cat.default_assignee
            g.sla_days = int(cat.sla_days)

        base_sub = g.submission_date or clock.now()
        computed_due = base_sub + timedelta(days=int(g.sla_days or 5))
        g.sla_due_at = computed_due
        if g.original_sla_due_at is None:
            g.original_sla_due_at = computed_due

        g.sensitive = bool(cat.sensitive)
        if cat.identity_hiding:
            g.identity_hiding = True
        if cat.default_priority in ("CRITICAL", "HIGH") and g.priority not in ("CRITICAL", "HIGH"):
            g.priority = cat.default_priority

        # Validate required schema fields from active fields.csv (Ext 01)
        try:
            ans_map = json.loads(g.field_answers_json or "{}")
            if not isinstance(ans_map, dict):
                ans_map = {}
        except Exception:
            ans_map = {}
        field_defs = await get_active_field_defs(session, active_ver)
        f_check = validate_answers_for_category(cat.required_fields or "", ans_map, field_defs)
        needed = f_check["missing_fields"] + f_check["invalid_fields"]
        g.missing_fields_json = json.dumps(needed, ensure_ascii=False)
        if needed:
            await ensure_followup_tracker(
                session,
                g,
                kind="MISSING_FIELDS",
                missing_fields=needed,
            )

    is_protected = bool(
        g.identity_hiding
        or g.sensitive
        or (g.reporter_token and g.reporter_token.startswith("ANON-"))
        or bool(draft_meta.get("confidential"))
    )
    safe_input = {
        "grievance_id": g.grievance_id,
        "category_id": g.category_id,
        "taluka": g.broad_location_taluka,
        "detected_language": g.detected_language,
        "complaint_text": _scrub_safe(g.complaint_text) if is_protected else g.complaint_text,
        "sensitive": bool(g.sensitive),
    }
    tracer = _SafeLangfuseSession(g.grievance_id, safe_input)
    g.langfuse_trace_id = tracer.trace_id
    g.langfuse_trace_url = tracer.trace_url

    await append_audit_log(
        session=session,
        grievance_id=g.grievance_id,
        actor="AI_SYSTEM",
        agent_or_officer_name="Agent 1 — Conversational Intake (LangChain)",
        action_type="INTAKE_STRUCTURED",
        model=intake_model,
        confidence=float(g.ai_confidence or 0.0),
        policy_rule_applied="PROMPT_GUARD_AND_DRAFT_CONFIRMED",
        reasoning=(
            f"Verified structured draft in '{g.detected_language}' for "
            f"{g.category_id or 'UNCLASSIFIED'} in {g.broad_location_taluka}."
        ),
        langfuse_span_id=tracer.record_child_span(
            name="agent_1_intake_verification",
            as_type="span",
            input_data=safe_input,
            output_data={"category_id": g.category_id, "confidence": g.ai_confidence, "flags": prompt_flags},
        ),
    )
    await _emit_progress(cb, "agent_step", {"step": "INTAKE_VERIFY", "agent": "LangChain Intake", "state": "done"})
    return {
        "category_row": cat,
        "draft_meta": draft_meta,
        "prompt_flags": prompt_flags,
        "is_protected": is_protected,
        "local_rule_require_review": local_rule_require_review,
        "local_rule_matched": local_rule is not None,
        "active_policy_version": active_ver,
        "tracer": tracer,
    }


async def _node_memory_rag(state: GrievanceGraphState) -> dict[str, Any]:
    session = state["session"]
    g = state["grievance"]
    tracer = state["tracer"]
    rag_query = (
        _scrub_safe(g.translated_english_text or g.complaint_text)
        if state["is_protected"]
        else (g.translated_english_text or g.complaint_text)
    )
    evidence = await retrieve_evidence(query_text=rag_query, top_k=4, exclude_id=g.grievance_id)
    retrieved_ids = [c.get("grievance_id") for c in evidence.get("cases", []) if c.get("grievance_id")]
    span_id = tracer.record_child_span(
        name="agent_2_case_memory_rag",
        as_type="retriever",
        input_data={"query": rag_query[:240], "top_k": 4},
        output_data={"retrieved_ids": retrieved_ids, "avg_similarity": evidence.get("avg_similarity")},
    )
    await append_audit_log(
        session=session,
        grievance_id=g.grievance_id,
        actor="AI_SYSTEM",
        agent_or_officer_name="Agent 2 — Case Memory RAG (ChromaDB)",
        action_type="MEMORY_RAG_RETRIEVAL",
        model="chromadb-hybrid-vector-rag",
        confidence=float(evidence.get("avg_similarity") or 0.0),
        policy_rule_applied="SUPPORTING_EVIDENCE_ONLY",
        reasoning=f"Retrieved {len(retrieved_ids)} precedent(s) {retrieved_ids}. {evidence.get('disclaimer')}",
        langfuse_span_id=span_id,
    )
    await _emit_progress(
        state.get("progress_callback"),
        "agent_step",
        {"step": "MEMORY_RAG", "agent": "Case Memory RAG", "retrieved_ids": retrieved_ids, "message": f"Consulted {len(retrieved_ids)} past case(s)."},
    )
    return {"evidence": evidence}


async def _node_policy_gate(state: GrievanceGraphState) -> dict[str, Any]:
    session = state["session"]
    g = state["grievance"]
    tracer = state["tracer"]
    policy_result = evaluate_policy_gate(
        category_row=state["category_row"],
        ai_confidence=float(g.ai_confidence or 0.0),
        user_requested_confidential=bool(g.identity_hiding or state["draft_meta"].get("confidential")),
        prompt_flags=state["prompt_flags"],
        complaint_text=g.complaint_text or "",
    )
    if state.get("local_rule_require_review") and policy_result.get("decision") == "AUTO_ROUTE":
        policy_result = {
            **policy_result,
            "decision": "HUMAN_QUEUE",
            "auto_close_allowed": False,
            "rule": "RULE_LOCAL_POLICY_MANDATORY_REVIEW",
            "target_status": "In Progress",
            "policy_source": f"local_rules.csv ({state.get('active_policy_version', 'V1')})",
            "reason": (
                f"Active local policy ({state.get('active_policy_version', 'V1')}) for "
                f"({g.category_id}, {g.broad_location_taluka}) sets require_review=True. "
                "Routed to human officer review while preserving original master protections."
            ),
        }
    g.sensitive = bool(policy_result["sensitive"])
    g.identity_hiding = bool(policy_result["identity_hiding"])
    g.policy_gate_reason = f"[{policy_result['rule']}] {policy_result['reason']}"

    span_id = tracer.record_child_span(
        name="agent_3_policy_master_gate",
        as_type="guardrail",
        input_data={"category_id": g.category_id, "ai_confidence": g.ai_confidence},
        output_data=policy_result,
    )
    await append_audit_log(
        session=session,
        grievance_id=g.grievance_id,
        actor="AI_SYSTEM",
        agent_or_officer_name="Agent 3 — Deterministic Policy Gate",
        action_type="POLICY_GATE_EVALUATION",
        model="deterministic-category-master-v1",
        confidence=float(policy_result["confidence"]),
        policy_rule_applied=str(policy_result["rule"]),
        reasoning=str(policy_result["reason"]),
        langfuse_span_id=span_id,
    )
    await _emit_progress(
        state.get("progress_callback"),
        "agent_step",
        {
            "step": "POLICY_GATE",
            "agent": "Policy Master Gate",
            "decision": policy_result["decision"],
            "rule": policy_result["rule"],
            "message": "Protected rule enforced — held in human queue." if policy_result["decision"] == "HUMAN_QUEUE" else "Policy check passed.",
        },
    )
    return {"policy_result": policy_result}


def _route_after_policy(state: GrievanceGraphState) -> str:
    return "duplicate_geo"


async def _node_duplicate_geo(state: GrievanceGraphState) -> dict[str, Any]:
    session = state["session"]
    g = state["grievance"]
    tracer = state["tracer"]
    dup_result = await detect_and_group_duplicate(session, g)
    inc_grp = dup_result.get("incident_group")
    linked_count = int(dup_result.get("linked_ticket_count") or 1)
    span_id = tracer.record_child_span(
        name="agent_4_duplicate_geo_clustering",
        as_type="tool",
        input_data={"taluka": g.broad_location_taluka, "h3": dup_result.get("h3_cell_index")},
        output_data={"incident_group_id": dup_result.get("incident_group_id"), "linked_ticket_count": linked_count},
    )
    await append_audit_log(
        session=session,
        grievance_id=g.grievance_id,
        actor="AI_SYSTEM",
        agent_or_officer_name="Agent 4 — Duplicate & H3 Geo Agent",
        action_type="DUPLICATE_GEO_CLUSTERING",
        model=str(dup_result.get("model_used") or "h3-res7-tfidf-cluster-v1"),
        confidence=float(dup_result.get("similarity_score") or 0.0),
        policy_rule_applied="ZERO_SILENT_DROPS",
        reasoning=str(dup_result.get("reason")),
        langfuse_span_id=span_id,
    )
    await _emit_progress(
        state.get("progress_callback"),
        "agent_step",
        {"step": "DUPLICATE_GEO", "agent": "Duplicate & H3 Geo Agent", "incident_group_id": dup_result.get("incident_group_id")},
    )
    return {"dup_result": dup_result, "incident_group": inc_grp, "linked_count": linked_count}


async def _node_predictive_sla(state: GrievanceGraphState) -> dict[str, Any]:
    session = state["session"]
    g = state["grievance"]
    tracer = state["tracer"]
    inc_grp = state.get("incident_group")
    linked_count = state.get("linked_count", 1)
    sla_result = predict_sla_risk_and_priority(grievance=g, category=state["category_row"], linked_count=linked_count)
    g.sla_breach_risk = float(sla_result["sla_breach_risk"])
    g.sla_risk_label = str(sla_result["sla_risk_label"])
    g.holistic_priority_score = float(sla_result["holistic_priority_score"])
    g.sla_bottleneck_note = str(sla_result["bottleneck_note"])

    if inc_grp is not None:
        inc_grp.holistic_priority_score = max(float(inc_grp.holistic_priority_score or 0.0), float(sla_result["holistic_priority_score"]))
        inc_grp.severity_score = float(sla_result["severity_score"])
        inc_grp.urgency_score = float(sla_result["urgency_score"])
        inc_grp.estimated_affected_population = int(sla_result["estimated_affected_population"])
        session.add(inc_grp)

    span_id = tracer.record_child_span(
        name="agent_5_predictive_sla_priority",
        as_type="evaluator",
        input_data={"dept": g.department_id, "sla_days": g.sla_days, "linked": linked_count},
        output_data=sla_result,
    )
    await append_audit_log(
        session=session,
        grievance_id=g.grievance_id,
        actor="AI_SYSTEM",
        agent_or_officer_name="Agent 5 — Predictive SLA & Priority (XGBoost)",
        action_type="SLA_PREDICTION_AND_PRIORITY",
        model=str(sla_result.get("model_used")),
        confidence=float(sla_result["sla_breach_risk"]),
        policy_rule_applied="HOLISTIC_SEVERITY_URGENCY_POPULATION",
        reasoning=str(sla_result["bottleneck_note"]),
        langfuse_span_id=span_id,
    )
    if sla_result.get("escalation_alert"):
        await append_audit_log(
            session=session,
            grievance_id=g.grievance_id,
            actor="AI_SYSTEM",
            agent_or_officer_name="Agent 5 — Proactive SLA Radar",
            action_type="PROACTIVE_SLA_ALERT",
            model=str(sla_result.get("model_used")),
            confidence=float(sla_result["sla_breach_risk"]),
            policy_rule_applied="PREEMPTIVE_BREACH_ESCALATION",
            reasoning=f"Pre-emptive SLA escalation raised (risk={sla_result['sla_breach_risk']:.2f}).",
            langfuse_span_id=span_id,
        )
    await _emit_progress(
        state.get("progress_callback"),
        "agent_step",
        {"step": "SLA_PREDICTION", "agent": "Predictive SLA Agent", "sla_risk_label": g.sla_risk_label, "sla_breach_risk": g.sla_breach_risk},
    )
    return {"sla_result": sla_result}


async def _node_action_dispatch(state: GrievanceGraphState) -> dict[str, Any]:
    session = state["session"]
    g = state["grievance"]
    tracer = state["tracer"]
    policy_result = state["policy_result"]
    dup_result = state.get("dup_result") or {}
    inc_grp = state.get("incident_group")
    evidence = state["evidence"]
    sla_result = state["sla_result"]

    verification = await screen_grievance_authenticity(
        session,
        grievance=g,
        policy_result=policy_result,
        prompt_flags=state.get("prompt_flags"),
        dup_result=dup_result,
        sla_result=sla_result,
    )
    ver_span_id = tracer.record_child_span(
        name="agent_4b_authenticity_and_3track_triage",
        as_type="guardrail",
        input_data={"is_duplicate": verification["is_duplicate"], "sla_alert": verification["sla_escalation_alert"]},
        output_data=verification,
    )
    await append_audit_log(
        session=session,
        grievance_id=g.grievance_id,
        actor="AI_SYSTEM",
        agent_or_officer_name="Agent 4B — Scam/Fraud & 3-Track Triage",
        action_type="VERIFICATION_AND_TRACK_TRIAGE",
        model=str(verification.get("model_used") or "deterministic-fraud-triage-v1"),
        confidence=round(1.0 - float(verification["fraud_risk_score"]), 4),
        policy_rule_applied=str(verification["triage_track"]),
        reasoning=str(verification["concise_reason"]),
        langfuse_span_id=ver_span_id,
    )

    dept = await get_department(session, g.department_id) if g.department_id else None

    # Agent 1B — Gemini Multimodal Image Verification (attached & geo-tagged photos, 70% threshold)
    try:
        raw_att_keys = json.loads(g.attachment_keys_json or "[]")
        att_keys = [str(k) for k in raw_att_keys if k] if isinstance(raw_att_keys, list) else []
    except Exception:
        att_keys = []

    image_verification = await verify_grievance_images(
        session,
        attachment_keys=att_keys,
        complaint_text=g.complaint_text or "",
        translated_english_text=g.translated_english_text or "",
        summary=g.ai_summary or "",
        category=g.category or "",
        subcategory=g.subcategory or "",
        department_name=dept.department_name if dept else "",
        taluka=g.broad_location_taluka or "Nanded",
        locality=g.broad_location_locality or "",
        language=g.detected_language or "en",
    )

    if image_verification.get("checked"):
        img_score = int(image_verification.get("match_score") or 0)
        img_thr = int(image_verification.get("threshold") or 70)
        img_fake = bool(image_verification.get("auto_resolved_fake"))
        img_span_id = tracer.record_child_span(
            name="agent_1b_gemini_image_verification",
            as_type="guardrail",
            input_data={
                "scanned_keys": image_verification.get("scanned_keys") or [],
                "geo_tagged": bool(image_verification.get("geo_tagged")),
                "threshold": img_thr,
            },
            output_data={
                "status": image_verification.get("status"),
                "match_score": img_score,
                "passed": bool(image_verification.get("passed")),
                "auto_resolved_fake": img_fake,
                "detected_subject": image_verification.get("detected_subject"),
                "model_used": image_verification.get("model_used"),
            },
        )
        await append_audit_log(
            session=session,
            grievance_id=g.grievance_id,
            actor="AI_SYSTEM",
            agent_or_officer_name="Agent 1B — Gemini Vision Image Verifier",
            action_type="GEMINI_IMAGE_VERIFICATION",
            model=str(image_verification.get("model_used") or settings.GEMINI_VISION_MODEL),
            confidence=round(img_score / 100.0, 4),
            policy_rule_applied=(
                "IMAGE_MISMATCH_AUTO_RESOLVED" if img_fake else "IMAGE_VERIFIED_70PCT_PASS"
            ),
            reasoning=(
                f"Gemini multimodal image scan score={img_score}% (threshold={img_thr}%, "
                f"geo_tagged={bool(image_verification.get('geo_tagged'))}). "
                f"Detected: {image_verification.get('detected_subject') or 'N/A'}. "
                f"{image_verification.get('comparison_reason') or ''}"
            ),
            langfuse_span_id=img_span_id,
        )
        if img_fake:
            verification = {
                **verification,
                "triage_track": "TRACK_3_IMAGE_MISMATCH_AUTO_RESOLVED",
                "scenario_type": "fake_or_unrelated_image_auto_resolved",
                "allow_auto_field_dispatch": False,
                "fraud_risk_score": max(float(verification.get("fraud_risk_score") or 0.0), round(1.0 - img_score / 100.0, 4)),
                "verification_flags": list(dict.fromkeys([*(verification.get("verification_flags") or []), "FAKE_OR_UNRELATED_IMAGE"])),
                "concise_reason": (
                    f"Gemini Vision detected fake/unrelated image ({img_score}% match < {img_thr}%). "
                    "Ticket automatically resolved; citizen instructed to submit a new grievance with a genuine photo."
                ),
            }

    # Agent 5B — Gemini Comparative Priority & Hybrid Review (runs alongside existing ML/Policy Gate!)
    gemini_triage: Optional[Dict[str, Any]] = None
    if not image_verification.get("auto_resolved_fake"):
        gemini_triage = await review_and_prioritize_grievance(
            session,
            grievance=g,
            category=state.get("category_row"),
            verification=verification,
            dup_result=dup_result,
            policy_result=policy_result,
            sla_result=sla_result,
        )
        g.priority = str(gemini_triage["priority"])
        g.holistic_priority_score = float(gemini_triage["priority_score"])
        if inc_grp is not None:
            inc_grp.holistic_priority_score = max(
                float(inc_grp.holistic_priority_score or 0.0),
                float(g.holistic_priority_score or 0.0),
            )
            session.add(inc_grp)

        merged_flags = list(dict.fromkeys([*(verification.get("verification_flags") or []), *(gemini_triage.get("combined_flags") or [])]))
        if gemini_triage.get("is_scam_or_spam_suspect") and not (g.sensitive or g.identity_hiding):
            verification = {
                **verification,
                "is_suspected_fraud": True,
                "fraud_risk_score": max(float(verification.get("fraud_risk_score") or 0.0), float(gemini_triage.get("scam_confidence") or 0.78)),
                "verification_flags": merged_flags,
                "triage_track": "TRACK_3_VERIFY_DUPLICATE_FRAUD_SLA",
                "scenario_type": "fraud_or_scam_flagged_hybrid",
                "allow_auto_field_dispatch": False,
                "concise_reason": (
                    f"{verification.get('concise_reason', '')} | Gemini Hybrid Review: {gemini_triage.get('routing_reason', '')}"
                ).strip(" |"),
            }
        elif gemini_triage.get("is_duplicate_suspect") and not (g.sensitive or g.identity_hiding):
            verification = {
                **verification,
                "is_duplicate": True,
                "verification_flags": merged_flags,
                "triage_track": "TRACK_3_VERIFY_DUPLICATE_FRAUD_SLA",
                "concise_reason": (
                    f"{verification.get('concise_reason', '')} | Gemini Duplicate Review: {gemini_triage.get('routing_reason', '')}"
                ).strip(" |"),
            }
        else:
            verification = {
                **verification,
                "verification_flags": merged_flags,
            }

        gt_span_id = tracer.record_child_span(
            name="agent_5b_gemini_comparative_priority",
            as_type="evaluator",
            input_data={
                "compared_count": gemini_triage.get("compared_count"),
                "ml_priority_score": gemini_triage.get("existing_ml_score"),
            },
            output_data={
                "priority": gemini_triage.get("priority"),
                "priority_score": gemini_triage.get("priority_score"),
                "review_routing": gemini_triage.get("review_routing"),
                "needs_human_officer": gemini_triage.get("needs_human_officer"),
                "ai_bot_solvable": gemini_triage.get("ai_bot_solvable"),
                "is_duplicate_suspect": gemini_triage.get("is_duplicate_suspect"),
                "is_scam_or_spam_suspect": gemini_triage.get("is_scam_or_spam_suspect"),
                "model_used": gemini_triage.get("model_used"),
            },
        )
        await append_audit_log(
            session=session,
            grievance_id=g.grievance_id,
            actor="AI_SYSTEM",
            agent_or_officer_name="Agent 5B — Gemini Comparative Priority & Hybrid Reviewer",
            action_type="GEMINI_HYBRID_TRIAGE",
            model=str(gemini_triage.get("model_used") or settings.GEMINI_MODEL),
            confidence=round(float(gemini_triage.get("priority_score") or 50.0) / 100.0, 4),
            policy_rule_applied=str(gemini_triage.get("review_routing") or "HUMAN_OFFICER_REQUIRED"),
            reasoning=(
                f"Compared across {gemini_triage.get('compared_count', 1)} open case(s): "
                f"Priority={gemini_triage['priority']} ({gemini_triage['priority_score']}/100), "
                f"Routing={gemini_triage['review_routing']}. "
                f"{gemini_triage.get('priority_reason', '')} {gemini_triage.get('routing_reason', '')}"
            ),
            langfuse_span_id=gt_span_id,
        )

    action_result = await execute_actions(
        session=session,
        grievance=g,
        department=dept,
        policy_result=policy_result,
        incident_group=inc_grp,
        verification_result=verification,
        image_verification=image_verification,
    )
    span_id = tracer.record_child_span(
        name="agent_6_action_dispatch",
        as_type="tool",
        input_data={"decision": policy_result["decision"], "triage_track": verification["triage_track"], "dept": g.department_id},
        output_data=action_result,
    )
    await append_audit_log(
        session=session,
        grievance_id=g.grievance_id,
        actor="AI_SYSTEM",
        agent_or_officer_name="Agent 6 — Real-World Action Agent",
        action_type="ACTION_EXECUTION",
        model="langgraph-action-dispatcher-v1",
        confidence=float(policy_result["confidence"]),
        policy_rule_applied=str(policy_result["rule"]),
        reasoning=(
            f"Track={verification['triage_track']}; status='{g.status}', actor='{g.resolution_actor}', "
            f"auto_closed={g.ai_auto_closed}; work_order={action_result['work_order_id']} "
            f"({action_result.get('work_status')}, worker={action_result.get('assigned_worker_id') or 'HELD'})."
        ),
        langfuse_span_id=span_id,
    )

    # Persist public-safe, PII-free trace spans + 3-track metadata inside structured_draft_json
    now_iso = datetime.now(timezone.utc).isoformat()
    retrieved_ids = [c.get("grievance_id") for c in (evidence.get("cases") or []) if c.get("grievance_id")]
    is_protected = bool(g.sensitive or g.identity_hiding)
    trace_spans = [
        {
            "step_index": 1,
            "agent": "Agent 1 — Intake & Prompt Guard",
            "handoff": "citizen_submission -> intake_verify -> memory_rag",
            "tool_calls": ["prompt_guard.inspect_and_sanitize", "category_master.lookup"],
            "retrieved_case_ids": [],
            "structured_output": {
                "category_id": g.category_id,
                "department_id": g.department_id,
                "detected_language": g.detected_language,
                "taluka": g.broad_location_taluka,
                "prompt_flags": state.get("prompt_flags") or [],
            },
            "confidence": round(float(g.ai_confidence or 0.0), 3),
            "policy_gate_outcome": "PASSED",
            "policy_rule": "PROMPT_GUARD_AND_DRAFT_CONFIRMED",
            "explanation": f"Verified structured draft for {g.category_id or 'UNCLASSIFIED'} in {g.broad_location_taluka}.",
            "timestamp": now_iso,
            "action_result": "draft_verified",
        },
        {
            "step_index": 2,
            "agent": "Agent 2 — Case Memory RAG (ChromaDB)",
            "handoff": "intake_verify -> memory_rag -> policy_gate",
            "tool_calls": ["vector_store.hybrid_search(top_k=4)"],
            "retrieved_case_ids": retrieved_ids,
            "structured_output": {
                "retrieved_count": len(retrieved_ids),
                "avg_similarity": round(float(evidence.get("avg_similarity") or 0.0), 3),
            },
            "confidence": round(float(evidence.get("avg_similarity") or 0.0), 3),
            "policy_gate_outcome": "ADVISORY_ONLY",
            "policy_rule": "SUPPORTING_EVIDENCE_ONLY",
            "explanation": f"Retrieved {len(retrieved_ids)} precedent case(s) for context only; policy rules remain authoritative.",
            "timestamp": now_iso,
            "action_result": f"retrieved_{len(retrieved_ids)}_cases",
        },
        {
            "step_index": 3,
            "agent": "Agent 3 — Deterministic Policy Gate",
            "handoff": "memory_rag -> policy_gate -> duplicate_geo",
            "tool_calls": ["policy_agent.evaluate_policy_gate"],
            "retrieved_case_ids": [],
            "structured_output": {
                "decision": policy_result.get("decision"),
                "auto_close_allowed": bool(policy_result.get("auto_close_allowed")),
                "sensitive": bool(g.sensitive),
                "identity_hiding": bool(g.identity_hiding),
            },
            "confidence": round(float(policy_result.get("confidence") or 0.0), 3),
            "policy_gate_outcome": str(policy_result.get("decision")),
            "policy_rule": str(policy_result.get("rule")),
            "explanation": str(policy_result.get("reason") or ""),
            "timestamp": now_iso,
            "action_result": "held_for_human" if policy_result.get("decision") == "HUMAN_QUEUE" else "allowed_auto_route",
        },
        {
            "step_index": 4,
            "agent": "Agent 4 — Duplicate & H3 Geo Clustering",
            "handoff": "policy_gate -> duplicate_geo -> predictive_sla",
            "tool_calls": ["h3.latlng_to_cell(res=7)", "tfidf_similarity_match"],
            "retrieved_case_ids": list(dup_result.get("matched_grievance_ids") or []),
            "structured_output": {
                "is_duplicate": bool(dup_result.get("is_duplicate")),
                "incident_group_id": g.incident_group_id,
                "linked_ticket_count": int(state.get("linked_count", 1)),
                "similarity_score": round(float(dup_result.get("similarity_score") or 0.0), 3),
                "h3_cell_index": g.h3_cell_index,
                "duplicate_model_used": str(dup_result.get("model_used") or "h3-res7-tfidf-cluster-v1"),
            },
            "confidence": round(float(dup_result.get("similarity_score") or 0.0), 3),
            "policy_gate_outcome": "PROTECTED_ISOLATED" if is_protected else ("CLUSTER_ALERT" if dup_result.get("is_duplicate") else "UNIQUE"),
            "policy_rule": "ZERO_SILENT_DROPS",
            "explanation": str(dup_result.get("reason") or ""),
            "timestamp": now_iso,
            "action_result": f"linked_{g.incident_group_id}" if g.incident_group_id else "singleton_preserved",
        },
        {
            "step_index": 5,
            "agent": "Agent 4B — Authenticity & 3-Track Triage",
            "handoff": "duplicate_geo -> verification_agent -> predictive_sla",
            "tool_calls": ["verification_agent.screen_grievance_authenticity"],
            "retrieved_case_ids": [],
            "structured_output": {
                "triage_track": verification["triage_track"],
                "scenario_type": verification["scenario_type"],
                "fraud_risk_score": verification["fraud_risk_score"],
                "fraud_nlp_prob": verification.get("nlp_fraud_prob"),
                "fraud_xgb_prob": verification.get("xgb_fraud_prob"),
                "model_used": str(verification.get("model_used") or "deterministic-fraud-triage-v1"),
                "verification_flags": verification["verification_flags"],
                "allow_auto_field_dispatch": verification["allow_auto_field_dispatch"],
            },
            "confidence": round(1.0 - float(verification["fraud_risk_score"]), 3),
            "policy_gate_outcome": verification["triage_track"],
            "policy_rule": verification["triage_track"],
            "explanation": verification["concise_reason"],
            "timestamp": now_iso,
            "action_result": "flagged_verify" if verification["is_suspected_fraud"] else "track_assigned",
        },
        {
            "step_index": 6,
            "agent": "Agent 5 — Predictive SLA & Priority",
            "handoff": "verification_agent -> predictive_sla -> action_dispatch",
            "tool_calls": ["xgboost_sla_predictor.predict"],
            "retrieved_case_ids": [],
            "structured_output": {
                "sla_breach_risk": round(float(g.sla_breach_risk or 0.0), 3),
                "sla_risk_label": g.sla_risk_label,
                "holistic_priority_score": round(float(g.holistic_priority_score or 0.0), 3),
                "escalation_alert": bool(sla_result.get("escalation_alert")),
            },
            "confidence": round(float(g.sla_breach_risk or 0.0), 3),
            "policy_gate_outcome": "PREEMPTIVE_ALERT" if sla_result.get("escalation_alert") else "NORMAL_SLA",
            "policy_rule": "HOLISTIC_SEVERITY_URGENCY_POPULATION",
            "explanation": str(sla_result.get("bottleneck_note") or ""),
            "timestamp": now_iso,
            "action_result": "sla_alert_raised" if sla_result.get("escalation_alert") else "sla_tracked",
        },
        {
            "step_index": 7,
            "agent": "Agent 6 — Action & Field Worker Dispatch",
            "handoff": "predictive_sla -> action_dispatch -> END",
            "tool_calls": ["db.persist_grievance", "work_orders.dispatch_hmac", "notifications.send_simulated"],
            "retrieved_case_ids": [],
            "structured_output": {
                "status": g.status,
                "work_order_id": action_result["work_order_id"],
                "work_status": action_result.get("work_status"),
                "assigned_worker_id": action_result.get("assigned_worker_id"),
                "ai_auto_closed": bool(g.ai_auto_closed),
            },
            "confidence": round(float(policy_result.get("confidence") or 0.0), 3),
            "policy_gate_outcome": "AUTO_DISPATCHED" if action_result.get("assigned_worker_id") else "HELD_FOR_HUMAN",
            "policy_rule": str(policy_result.get("rule")),
            "explanation": f"Status '{g.status}', work_status='{action_result.get('work_status')}', worker='{action_result.get('assigned_worker_id') or 'NONE_HELD'}'.",
            "timestamp": now_iso,
            "action_result": action_result["delivery_status"],
        },
    ]
    if image_verification.get("checked"):
        trace_spans.insert(
            1,
            {
                "step_index": 2,
                "agent": "Agent 1B — Gemini Vision Image Verifier",
                "handoff": "intake_verify -> gemini_image_verifier -> memory_rag",
                "tool_calls": [f"gemini.interactions.create({image_verification.get('model_used')})"],
                "retrieved_case_ids": [],
                "structured_output": {
                    "match_score": image_verification.get("match_score"),
                    "threshold": image_verification.get("threshold"),
                    "passed": bool(image_verification.get("passed")),
                    "auto_resolved_fake": bool(image_verification.get("auto_resolved_fake")),
                    "geo_tagged": bool(image_verification.get("geo_tagged")),
                    "detected_subject": image_verification.get("detected_subject"),
                },
                "confidence": round(float(image_verification.get("match_score") or 0) / 100.0, 3),
                "policy_gate_outcome": (
                    "AUTO_RESOLVED_FAKE_IMAGE"
                    if image_verification.get("auto_resolved_fake")
                    else "IMAGE_VERIFIED"
                ),
                "policy_rule": (
                    "IMAGE_MISMATCH_AUTO_RESOLVED"
                    if image_verification.get("auto_resolved_fake")
                    else "IMAGE_VERIFIED_70PCT_PASS"
                ),
                "explanation": str(image_verification.get("comparison_reason") or ""),
                "timestamp": now_iso,
                "action_result": (
                    "auto_resolved_fake_image"
                    if image_verification.get("auto_resolved_fake")
                    else "verified_image_continue"
                ),
            },
        )

    if gemini_triage:
        trace_spans.append(
            {
                "step_index": len(trace_spans) + 1,
                "agent": "Agent 5B — Gemini Comparative Priority & Hybrid Reviewer",
                "handoff": "predictive_sla -> gemini_comparative_priority -> action_dispatch",
                "tool_calls": [f"gemini.interactions.create({gemini_triage.get('model_used')})"],
                "retrieved_case_ids": (
                    [gemini_triage["matched_duplicate_id"]]
                    if gemini_triage.get("matched_duplicate_id")
                    else []
                ),
                "structured_output": {
                    "priority": gemini_triage.get("priority"),
                    "priority_score": gemini_triage.get("priority_score"),
                    "review_routing": gemini_triage.get("review_routing"),
                    "needs_human_officer": gemini_triage.get("needs_human_officer"),
                    "ai_bot_solvable": gemini_triage.get("ai_bot_solvable"),
                    "compared_count": gemini_triage.get("compared_count"),
                },
                "confidence": round(float(gemini_triage.get("priority_score") or 50.0) / 100.0, 3),
                "policy_gate_outcome": str(gemini_triage.get("review_routing")),
                "policy_rule": str(gemini_triage.get("review_routing")),
                "explanation": f"{gemini_triage.get('priority_reason', '')} {gemini_triage.get('routing_reason', '')}".strip(),
                "timestamp": now_iso,
                "action_result": f"priority_{str(gemini_triage.get('priority', 'MEDIUM')).lower()}",
            }
        )

    draft_meta = dict(state.get("draft_meta") or {})
    if image_verification.get("auto_resolved_fake"):
        draft_meta["geo_verified_proof"] = False
    draft_meta.update(
        {
            "triage_track": verification["triage_track"],
            "scenario_type": verification["scenario_type"],
            "fraud_risk_score": verification["fraud_risk_score"],
            "verification_flags": verification["verification_flags"],
            "image_verification": image_verification,
            "gemini_triage": gemini_triage,
            "duplicate_match_evidence": dup_result.get("duplicate_evidence"),
            "work_order_id": action_result["work_order_id"],
            "work_status": action_result.get("work_status"),
            "assigned_worker_id": action_result.get("assigned_worker_id"),
            "assigned_worker_name": action_result.get("assigned_worker_name"),
            "trace_spans": trace_spans,
        }
    )
    g.structured_draft_json = json.dumps(draft_meta, ensure_ascii=False)
    session.add(g)
    await session.commit()
    await session.refresh(g)

    try:
        vector_store.add_document(
            {
                "grievance_id": g.grievance_id,
                "complaint_text": g.complaint_text,
                "translated_english_text": g.translated_english_text or "",
                "category_id": g.category_id or "",
                "category": g.category or "",
                "subcategory": g.subcategory or "",
                "department_id": g.department_id or "",
                "broad_location_taluka": g.broad_location_taluka,
                "broad_location_locality": g.broad_location_locality,
                "status": g.status,
                "resolution_text": g.resolution_text or "",
                "resolution_actor": g.resolution_actor,
                "priority": g.priority,
                "sla_days": g.sla_days,
                "sensitive": g.sensitive,
                "identity_hiding": g.identity_hiding,
                "submission_date": g.submission_date.isoformat() if g.submission_date else "",
            },
            persist=False,
        )
    except Exception:
        pass

    final_output = {
        "grievance_id": g.grievance_id,
        "status": g.status,
        "decision": policy_result["decision"],
        "policy_rule": policy_result["rule"],
        "policy_gate_reason": g.policy_gate_reason,
        "resolution_actor": g.resolution_actor,
        "ai_auto_closed": bool(g.ai_auto_closed),
        "sensitive": bool(g.sensitive),
        "identity_hiding": bool(g.identity_hiding),
        "incident_group_id": g.incident_group_id,
        "linked_ticket_count": state.get("linked_count", 1),
        "h3_cell_index": g.h3_cell_index,
        "sla_breach_risk": g.sla_breach_risk,
        "sla_risk_label": g.sla_risk_label,
        "holistic_priority_score": g.holistic_priority_score,
        "estimated_resolution_hours": sla_result.get("estimated_resolution_hours"),
        "triage_track": verification["triage_track"],
        "scenario_type": verification["scenario_type"],
        "fraud_risk_score": verification["fraud_risk_score"],
        "verification_flags": verification["verification_flags"],
        "image_verification": image_verification,
        "work_order_id": action_result["work_order_id"],
        "work_status": action_result.get("work_status"),
        "assigned_worker_id": action_result.get("assigned_worker_id"),
        "assigned_worker_name": action_result.get("assigned_worker_name"),
        "delivery_status": action_result["delivery_status"],
        "evidence_cases": evidence.get("cases", []),
        "evidence_summary": evidence.get("evidence_summary"),
        "langfuse_trace_id": tracer.trace_id,
        "langfuse_trace_url": tracer.trace_url,
    }
    tracer.close(final_output)
    await _emit_progress(
        state.get("progress_callback"),
        "agent_step",
        {"step": "ACTION_DISPATCH", "agent": "Action Agent", "status": g.status, "work_order_id": action_result["work_order_id"], "triage_track": verification["triage_track"], "assigned_worker_id": action_result.get("assigned_worker_id")},
    )
    return {"verification_result": verification, "action_result": action_result, "final_output": final_output}


def _build_compiled_graph():
    builder = StateGraph(GrievanceGraphState)
    builder.add_node("intake_verify", _node_intake_verify)
    builder.add_node("memory_rag", _node_memory_rag)
    builder.add_node("policy_gate", _node_policy_gate)
    builder.add_node("duplicate_geo", _node_duplicate_geo)
    builder.add_node("predictive_sla", _node_predictive_sla)
    builder.add_node("action_dispatch", _node_action_dispatch)

    builder.add_edge(START, "intake_verify")
    builder.add_edge("intake_verify", "memory_rag")
    builder.add_edge("memory_rag", "policy_gate")
    builder.add_conditional_edges("policy_gate", _route_after_policy, {"duplicate_geo": "duplicate_geo"})
    builder.add_edge("duplicate_geo", "predictive_sla")
    builder.add_edge("predictive_sla", "action_dispatch")
    builder.add_edge("action_dispatch", END)
    return builder.compile()


_COMPILED_GRAPH = _build_compiled_graph()


def get_langgraph_topology() -> dict[str, Any]:
    """Return executable LangGraph StateGraph topology metadata for System Architecture UI."""
    return {
        "orchestrator": "langgraph.StateGraph",
        "llm_framework": "langchain-core (ChatGoogleGenerativeAI + ChatGroq)",
        "nodes": [
            {"id": "intake_verify", "label": "Agent 1: Multilingual Intake & Prompt Guard"},
            {"id": "memory_rag", "label": "Agent 2: Case Memory RAG (ChromaDB)"},
            {"id": "policy_gate", "label": "Agent 3: Deterministic Category Master Gate"},
            {"id": "duplicate_geo", "label": "Agent 4: H3 + Semantic Clustering (Zero Drops)"},
            {"id": "predictive_sla", "label": "Agent 5: XGBoost SLA Risk & Holistic Priority"},
            {"id": "action_dispatch", "label": "Agent 6: HMAC Work-Order & Citizen Dispute Loop"},
        ],
        "edges": [
            "START -> intake_verify",
            "intake_verify -> memory_rag",
            "memory_rag -> policy_gate",
            "policy_gate -[HUMAN_QUEUE | AUTO_ROUTE]-> duplicate_geo",
            "duplicate_geo -> predictive_sla",
            "predictive_sla -> action_dispatch -> END",
        ],
    }


async def run_grievance_pipeline(
    session: AsyncSession,
    grievance_id: str,
    progress_callback: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Execute the compiled 6-Agent LangGraph pipeline for a grievance and return its summary."""
    grievance = await get_grievance(session, grievance_id)
    if grievance is None:
        raise ValueError(f"Grievance '{grievance_id}' not found.")

    result_state = await _COMPILED_GRAPH.ainvoke({
        "session": session,
        "grievance": grievance,
        "progress_callback": progress_callback,
    })
    return result_state["final_output"]
