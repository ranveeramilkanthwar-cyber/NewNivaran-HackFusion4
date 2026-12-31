"""Agent 5B — Gemini Comparative Priority & Hybrid Triage Reviewer.

Uses the official `google-genai` Interactions API (`gemini-3.5-flash-lite` primary,
`gemini-3.1-flash-lite` fallback) alongside NewNivaran's existing CUDA/XGBoost ML models
(fraud/scam, duplicate clustering, predictive SLA) and Deterministic Policy Gate to:

1. Compare each grievance against all other open grievances and assign a calibrated
   priority tier (`CRITICAL > HIGH > MEDIUM > LOW`) + numeric priority score (`0..100`)
   for strict descending priority ordering in the Officer Portal.
2. Decide and explain review routing:
   - `HUMAN_OFFICER_REQUIRED`: requires human department officer inspection/action
   - `AI_BOT_ELIGIBLE`: routine, non-sensitive, non-fraud, high-confidence query eligible for AI bot handling
   - `DUPLICATE_REVIEW`: overlaps with an existing active grievance in the same area
   - `SCAM_FRAUD_REVIEW`: suspected scam, spam, prank, or fabricated complaint
3. Preserve all hard deterministic invariants:
   - Sensitive / identity-hiding / safety categories ALWAYS require human officer review (never AI-closed).
   - Verified geo-tagged photo complaints ALWAYS retain highest priority (`CRITICAL`, score >= 96).
   - Works gracefully with a deterministic hybrid ML+Policy fallback if `GEMINI_API_KEY` is blank/offline.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import logging
from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.config import settings
from app.db.models import Category, Grievance, IncidentGroup
from app.security.pii_vault import scrub_pii_text

logger = logging.getLogger(__name__)

PRIORITY_ORDER: Dict[str, int] = {
    "CRITICAL": 4,
    "HIGH": 3,
    "MEDIUM": 2,
    "LOW": 1,
}

PriorityTier = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
ReviewRouting = Literal[
    "HUMAN_OFFICER_REQUIRED",
    "AI_BOT_ELIGIBLE",
    "DUPLICATE_REVIEW",
    "SCAM_FRAUD_REVIEW",
]


class GeminiSingleTriageSchema(BaseModel):
    priority: PriorityTier = Field(
        description="Assigned priority tier comparing this grievance against all other open civic grievances."
    )
    priority_score: int = Field(
        ge=1,
        le=100,
        description=(
            "Comparative priority score 1..100: 85-100 CRITICAL (life safety, women/child/electrical/medical emergency, "
            "verified geo-tagged urgent hazard, major community outage), 65-84 HIGH (serious road/water/power/health impact), "
            "40-64 MEDIUM (standard civic repair/service issue), 1-39 LOW (minor/informational/duplicate/suspected scam)."
        ),
    )
    review_routing: ReviewRouting = Field(
        description=(
            "Routing verdict: HUMAN_OFFICER_REQUIRED for physical repairs/sensitive/safety/complex dept action; "
            "AI_BOT_ELIGIBLE only for simple routine non-sensitive info/status/FAQ queries that an AI bot can resolve safely; "
            "DUPLICATE_REVIEW if clearly duplicating an active grievance in the same taluka/locality; "
            "SCAM_FRAUD_REVIEW if spam, prank, gibberish, commercial promotion, or fabricated claim."
        ),
    )
    needs_human_officer: bool = Field(
        description="True when a human department officer must review or dispatch field action."
    )
    ai_bot_solvable: bool = Field(
        description="True ONLY for safe, non-sensitive routine informational requests solvable directly by an AI bot."
    )
    is_duplicate_suspect: bool = Field(
        description="True if this grievance strongly duplicates one of the listed active grievances in the SAME area."
    )
    matched_duplicate_id: str = Field(
        default="",
        description="Exact GRV-ID of the active same-area grievance it duplicates, or empty string if unique.",
    )
    is_scam_or_spam_suspect: bool = Field(
        description="True if the complaint looks like scam, spam, prank, test junk, or fraudulent claim."
    )
    scam_confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence 0.0..1.0 that this complaint is scam/spam/fraud.",
    )
    priority_reason: str = Field(
        description="One concise sentence explaining why this priority tier and score were chosen relative to other cases."
    )
    routing_reason: str = Field(
        description="One concise sentence explaining why Human Officer vs AI Bot vs Duplicate vs Scam review was chosen."
    )
    other_flag: str = Field(
        default="",
        description="Optional short 2-4 word tag (e.g. 'Life Safety', 'Community Outage', 'Needs Site Inspection', or '').",
    )


class GeminiBatchItemSchema(BaseModel):
    grievance_id: str = Field(description="Exact grievance_id from the input list.")
    priority: PriorityTier = Field(description="Comparative priority tier: CRITICAL, HIGH, MEDIUM, or LOW.")
    priority_score: int = Field(
        ge=1,
        le=100,
        description="Distinct comparative priority score 1..100 ranking this case relative to all other cases in the list.",
    )
    review_routing: ReviewRouting = Field(
        description="HUMAN_OFFICER_REQUIRED | AI_BOT_ELIGIBLE | DUPLICATE_REVIEW | SCAM_FRAUD_REVIEW"
    )
    needs_human_officer: bool = Field(description="True if human department officer review is required.")
    ai_bot_solvable: bool = Field(description="True only if safe routine non-sensitive issue solvable directly by AI bot.")
    is_duplicate_suspect: bool = Field(description="True if duplicating another grievance in the SAME area.")
    matched_duplicate_id: str = Field(default="", description="Matched same-area GRV-ID or empty string.")
    is_scam_or_spam_suspect: bool = Field(description="True if suspected scam, spam, prank, or fabricated.")
    scam_confidence: float = Field(ge=0.0, le=1.0, description="Scam/spam probability 0.0..1.0.")
    priority_reason: str = Field(description="Concise 1-sentence comparative rationale for its rank & priority.")
    routing_reason: str = Field(description="Concise 1-sentence reason for Human Officer vs AI Bot vs Duplicate/Scam routing.")
    other_flag: str = Field(default="", description="Optional short tag or empty string.")


class GeminiBatchRankSchema(BaseModel):
    rankings: List[GeminiBatchItemSchema] = Field(
        description="Comparative evaluation for EVERY input grievance, ordered from highest priority_score to lowest."
    )
    overall_summary: str = Field(
        description="One concise sentence summarizing the top priority issues across the compared grievances."
    )


def _safe_scrub(text: str) -> str:
    if not text:
        return ""
    try:
        res = scrub_pii_text(text)
        return str(res[0]) if isinstance(res, tuple) else str(res)
    except Exception:
        return text


def _safe_draft_dict(g: Grievance) -> Dict[str, Any]:
    try:
        raw = json.loads(g.structured_draft_json or "{}")
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def priority_from_score(score: float) -> str:
    s = float(score or 0.0)
    if s >= 85.0:
        return "CRITICAL"
    if s >= 65.0:
        return "HIGH"
    if s >= 40.0:
        return "MEDIUM"
    return "LOW"


def _normalize_priority_floor(priority: str, score: float) -> Tuple[str, float]:
    """Keep tier label and numeric score mutually consistent."""
    p = str(priority or "MEDIUM").strip().upper()
    if p not in PRIORITY_ORDER:
        p = priority_from_score(score)
    s = round(max(1.0, min(100.0, float(score))), 2)
    if p == "CRITICAL" and s < 85.0:
        s = max(85.0, s)
    elif p == "HIGH" and s < 65.0:
        s = max(65.0, s)
    elif p == "HIGH" and s >= 85.0:
        p = "CRITICAL"
    elif p == "MEDIUM" and s >= 65.0:
        p = "HIGH"
    elif p == "MEDIUM" and s < 40.0:
        s = 40.0
    elif p == "LOW" and s >= 40.0:
        s = min(39.0, s)
    return p, round(s, 2)


def _model_candidates() -> List[str]:
    primary = (getattr(settings, "GEMINI_MODEL", "") or "gemini-3.5-flash-lite").strip()
    out: List[str] = []
    for m in (primary, "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-helium"):
        if m and m not in out:
            out.append(m)
    return out


def _call_gemini_structured_sync(
    *,
    api_key: str,
    prompt_text: str,
    schema_cls: type[BaseModel],
    timeout_ms: int = 25_000,
) -> Tuple[Dict[str, Any], str]:
    """Call Gemini Interactions API (google-genai SDK) with strict JSON schema."""
    from google import genai

    client = genai.Client(api_key=api_key, http_options={"timeout": timeout_ms})
    schema = schema_cls.model_json_schema()
    last_exc: Optional[Exception] = None

    for model_name in _model_candidates():
        try:
            interaction = client.interactions.create(
                model=model_name,
                input=prompt_text,
                generation_config={"thinking_level": "minimal"},
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema,
                },
                store=False,
            )
            raw_text = (interaction.output_text or "").strip()
            if not raw_text:
                raise ValueError("Empty response from Gemini Interactions API.")
            parsed = schema_cls.model_validate_json(raw_text)
            return parsed.model_dump(), model_name
        except Exception as exc:
            last_exc = exc
            logger.warning("Gemini comparative triage model '%s' failed: %s", model_name, exc)

    raise RuntimeError(f"All Gemini comparative triage models failed: {last_exc}")


def _build_compact_case_row(g: Grievance) -> Dict[str, Any]:
    """Build PII-safe compact representation of a grievance for Gemini cross-comparison."""
    draft = _safe_draft_dict(g)
    is_prot = bool(g.sensitive or g.identity_hiding)
    raw_txt = g.translated_english_text or g.ai_summary or g.complaint_text or ""
    safe_txt = _safe_scrub(raw_txt)[:220]
    return {
        "grievance_id": g.grievance_id,
        "department_id": g.department_id or "D020",
        "category_id": g.category_id or "C028",
        "category": g.category or "",
        "subcategory": g.subcategory or "",
        "taluka": g.broad_location_taluka or "Nanded",
        "locality": "PROTECTED" if is_prot else (g.broad_location_locality or ""),
        "status": g.status,
        "sensitive": bool(g.sensitive),
        "identity_hiding": bool(g.identity_hiding),
        "geo_verified_photo": bool(draft.get("geo_verified_proof")),
        "existing_priority": g.priority or "MEDIUM",
        "existing_ml_score": round(float(g.holistic_priority_score or 50.0), 1),
        "sla_days": int(g.sla_days or 5),
        "sla_breach_risk": round(float(g.sla_breach_risk or 0.0), 2),
        "ml_fraud_risk": round(float(draft.get("fraud_risk_score") or 0.0), 2),
        "ml_flags": list(draft.get("verification_flags") or []),
        "incident_group_id": g.incident_group_id or "",
        "summary": safe_txt,
    }


def _fuse_with_existing_rules(
    *,
    grievance: Grievance,
    gemini_raw: Optional[Dict[str, Any]],
    existing_ml_score: float,
    existing_priority: str,
    existing_fraud_score: float,
    existing_flags: Sequence[str],
    existing_is_duplicate: bool,
    policy_auto_close_allowed: bool,
    same_area_peer_ids: Dict[str, Tuple[str, str]],
    model_used: str,
    compared_count: int,
) -> Dict[str, Any]:
    """Combine Gemini comparative assessment with our deterministic Policy Gate & ML models."""
    draft = _safe_draft_dict(grievance)
    geo_verified = bool(draft.get("geo_verified_proof"))
    is_protected = bool(grievance.sensitive or grievance.identity_hiding)
    now_iso = datetime.now(timezone.utc).isoformat()

    flags = [str(f) for f in (existing_flags or []) if f]
    non_gemini_flags = [f for f in flags if not f.startswith("GEMINI_")]
    ml_scam = bool(
        (existing_fraud_score >= 0.55 and (non_gemini_flags or not gemini_raw))
        or any("SCAM" in f or "FRAUD" in f or "SPAM" in f for f in non_gemini_flags)
    )

    if gemini_raw:
        g_score = float(gemini_raw.get("priority_score") or existing_ml_score or 50.0)
        g_prio = str(gemini_raw.get("priority") or existing_priority or "MEDIUM").upper()
        g_routing = str(gemini_raw.get("review_routing") or "HUMAN_OFFICER_REQUIRED").upper()
        g_scam = bool(gemini_raw.get("is_scam_or_spam_suspect"))
        g_scam_conf = float(gemini_raw.get("scam_confidence") or 0.0)
        g_dup = bool(gemini_raw.get("is_duplicate_suspect"))
        g_dup_id = str(gemini_raw.get("matched_duplicate_id") or "").strip().upper()
        g_needs_human = bool(gemini_raw.get("needs_human_officer", True))
        g_ai_solvable = bool(gemini_raw.get("ai_bot_solvable", False))
        prio_reason = str(gemini_raw.get("priority_reason") or "").strip()
        route_reason = str(gemini_raw.get("routing_reason") or "").strip()
        other_flag = str(gemini_raw.get("other_flag") or "").strip()
        source = "gemini_comparative_hybrid"
    else:
        g_score = float(existing_ml_score or 50.0)
        g_prio = str(existing_priority or priority_from_score(g_score)).upper()
        g_scam = ml_scam
        g_scam_conf = float(existing_fraud_score or 0.0)
        g_dup = bool(existing_is_duplicate)
        g_dup_id = ""
        g_needs_human = True if (is_protected or not policy_auto_close_allowed) else False
        g_ai_solvable = bool(policy_auto_close_allowed and not is_protected and not ml_scam and not existing_is_duplicate)
        if ml_scam:
            g_routing = "SCAM_FRAUD_REVIEW"
        elif existing_is_duplicate:
            g_routing = "DUPLICATE_REVIEW"
        elif is_protected:
            g_routing = "HUMAN_OFFICER_REQUIRED"
        elif g_ai_solvable:
            g_routing = "AI_BOT_ELIGIBLE"
        else:
            g_routing = "HUMAN_OFFICER_REQUIRED"
        prio_reason = (
            f"Hybrid ML + Policy Priority ({round(g_score, 1)}/100) across {compared_count} active case(s)"
            + (" • Geo-tagged proof elevated to CRITICAL." if geo_verified else ".")
        )
        route_reason = (
            "Sensitive / protected case locked for Department Human Officer review."
            if is_protected
            else (
                "Flagged by ML authenticity screening for officer scam/fraud review."
                if ml_scam
                else (
                    "Exact-area duplicate cluster flagged for officer review (ticket preserved)."
                    if existing_is_duplicate
                    else (
                        "Routine non-sensitive request eligible for AI guidance alongside department tracking."
                        if g_ai_solvable
                        else "Assigned to responsible department officer for review & field dispatch."
                    )
                )
            )
        )
        other_flag = "Geo-Verified Proof" if geo_verified else ("Sensitive Guard" if is_protected else "")
        source = "hybrid_ml_policy_fallback"

    # Verify Gemini's matched duplicate ID is genuinely in the SAME taluka/locality (never cross-area!)
    cur_tal = (grievance.broad_location_taluka or "Nanded").strip().lower()
    cur_loc = (grievance.broad_location_locality or "").strip().lower()
    verified_gemini_dup = False
    if g_dup and g_dup_id and g_dup_id != grievance.grievance_id and g_dup_id in same_area_peer_ids:
        p_tal, p_loc = same_area_peer_ids[g_dup_id]
        if p_tal == cur_tal and (not cur_loc or not p_loc or cur_loc == p_loc or cur_loc in p_loc or p_loc in cur_loc):
            verified_gemini_dup = True
        else:
            g_dup_id = ""
    else:
        g_dup_id = ""

    combined_dup = bool(existing_is_duplicate or verified_gemini_dup)
    combined_scam = bool((ml_scam or (g_scam and g_scam_conf >= 0.72)) and not is_protected)

    # Fuse priority score (55% Gemini comparative + 45% existing XGBoost/Holistic score)
    if gemini_raw:
        fused_score = round(0.55 * g_score + 0.45 * float(existing_ml_score or g_score), 2)
    else:
        fused_score = round(float(existing_ml_score or g_score), 2)

    # Hard deterministic priority invariants
    if geo_verified:
        fused_score = max(96.0, fused_score)
        fused_prio = "CRITICAL"
    elif is_protected:
        # Sensitive / safety / identity-hiding cases must stay HIGH or CRITICAL
        if g_prio == "CRITICAL" or fused_score >= 85.0 or (grievance.category_id in {"C010", "C017", "C018"}):
            fused_score = max(88.0, fused_score)
            fused_prio = "CRITICAL"
        else:
            fused_score = max(72.0, fused_score)
            fused_prio = "HIGH"
    elif combined_scam:
        # Suspected scam/spam drops below real citizen emergencies so real issues stay on top!
        fused_score = min(fused_score, 28.0)
        fused_prio = "LOW"
    else:
        # Use fused score to derive tier, giving Gemini strong say on relative CRITICAL/HIGH/MEDIUM/LOW
        if gemini_raw and g_prio in PRIORITY_ORDER:
            # Allow Gemini tier if within 15 points of fused score, otherwise follow fused score cleanly
            tier_base = priority_from_score(fused_score)
            if PRIORITY_ORDER[g_prio] == PRIORITY_ORDER[tier_base]:
                fused_prio = g_prio
            else:
                fused_prio = tier_base
        else:
            fused_prio = priority_from_score(fused_score)

    fused_prio, fused_score = _normalize_priority_floor(fused_prio, fused_score)

    # Hard deterministic routing invariants
    if is_protected:
        final_routing = "HUMAN_OFFICER_REQUIRED"
        final_needs_human = True
        final_ai_solvable = False
    elif combined_scam:
        final_routing = "SCAM_FRAUD_REVIEW"
        final_needs_human = True
        final_ai_solvable = False
    elif combined_dup:
        final_routing = "DUPLICATE_REVIEW"
        final_needs_human = True
        final_ai_solvable = False
    elif g_routing == "AI_BOT_ELIGIBLE" and g_ai_solvable and policy_auto_close_allowed and not geo_verified:
        final_routing = "AI_BOT_ELIGIBLE"
        final_needs_human = False
        final_ai_solvable = True
    else:
        final_routing = "HUMAN_OFFICER_REQUIRED"
        final_needs_human = True
        final_ai_solvable = False

    combined_flags = list(flags)
    if combined_scam and "GEMINI_SCAM_SUSPECT" not in combined_flags and g_scam:
        combined_flags.append("GEMINI_SCAM_SUSPECT")
    if verified_gemini_dup and "GEMINI_DUPLICATE_MATCH" not in combined_flags:
        combined_flags.append("GEMINI_DUPLICATE_MATCH")

    return {
        "checked": True,
        "source": source,
        "model_used": model_used,
        "compared_count": compared_count,
        "ranked_at": now_iso,
        "priority": fused_prio,
        "priority_score": fused_score,
        "gemini_raw_score": round(g_score, 1),
        "existing_ml_score": round(float(existing_ml_score or 0.0), 1),
        "review_routing": final_routing,
        "needs_human_officer": final_needs_human,
        "ai_bot_solvable": final_ai_solvable,
        "is_duplicate_suspect": combined_dup,
        "matched_duplicate_id": g_dup_id or (grievance.incident_group_id or ""),
        "is_scam_or_spam_suspect": combined_scam,
        "scam_confidence": round(max(float(existing_fraud_score or 0.0), g_scam_conf if g_scam else 0.0), 3),
        "combined_flags": combined_flags,
        "priority_reason": prio_reason or f"Ranked {fused_prio} ({fused_score}/100) by Hybrid Gemini + ML Priority Engine.",
        "routing_reason": route_reason or (
            "Routed to Department Officer for human verification & action."
            if final_needs_human
            else "Eligible for automated AI bot handling under Policy Gate."
        ),
        "other_flag": other_flag,
    }


async def review_and_prioritize_grievance(
    session: AsyncSession,
    *,
    grievance: Grievance,
    category: Optional[Category],
    verification: Dict[str, Any],
    dup_result: Dict[str, Any],
    policy_result: Dict[str, Any],
    sla_result: Dict[str, Any],
) -> Dict[str, Any]:
    """Compare a newly submitted grievance against active live grievances using Gemini + existing ML/Policy."""
    # Load up to 25 recent active live grievances for side-by-side comparison
    peer_rows = list(
        (
            await session.execute(
                select(Grievance)
                .where(
                    Grievance.data_origin == "LIVE_SUBMISSION",
                    Grievance.grievance_id != grievance.grievance_id,
                    Grievance.status.notin_(["Closed", "Resolved"]),
                )
                .order_by(Grievance.holistic_priority_score.desc(), Grievance.submission_date.desc())
                .limit(25)
            )
        )
        .scalars()
        .all()
    )

    same_area_peer_ids: Dict[str, Tuple[str, str]] = {
        p.grievance_id: (
            (p.broad_location_taluka or "Nanded").strip().lower(),
            (p.broad_location_locality or "").strip().lower(),
        )
        for p in peer_rows
    }
    compared_count = 1 + len(peer_rows)

    existing_ml_score = float(sla_result.get("holistic_priority_score") or grievance.holistic_priority_score or 50.0)
    existing_priority = str(grievance.priority or "MEDIUM").upper()
    existing_fraud_score = float(verification.get("fraud_risk_score") or 0.0)
    existing_flags = list(verification.get("verification_flags") or [])
    existing_is_dup = bool(dup_result.get("is_duplicate") or grievance.incident_group_id)
    policy_auto_close = bool(
        policy_result.get("auto_close_allowed")
        and not grievance.sensitive
        and not grievance.identity_hiding
    )

    api_key = (settings.GEMINI_API_KEY or "").strip()
    gemini_raw: Optional[Dict[str, Any]] = None
    model_used = "hybrid-ml-policy-v1"

    if api_key:
        target_row = _build_compact_case_row(grievance)
        peer_compact = [_build_compact_case_row(p) for p in peer_rows[:18]]
        prompt = (
            "You are the Chief Triage & Priority AI Reviewer for NewNivaran (Nanded District Civic Grievance Redressal).\n"
            "Task: Review the TARGET grievance by COMPARING it directly against the ACTIVE OPEN GRIEVANCES list below.\n"
            "Evaluate:\n"
            "1. Comparative Priority (CRITICAL / HIGH / MEDIUM / LOW) and comparative priority_score (1..100):\n"
            "   - Life safety, women/child safety, live electrical hazard, medical/hospital failure, verified geo-tagged hazard, major water/power outage -> CRITICAL (85-100).\n"
            "   - Significant road danger, sewage overflow, chronic outage, high SLA risk -> HIGH (65-84).\n"
            "   - Routine street repair, waste pickup, minor utility complaint -> MEDIUM (40-64).\n"
            "   - Informational query, duplicate repeat, or suspected scam/spam/test junk -> LOW (1-39).\n"
            "2. Review Routing (combine your judgment with the existing ML signals provided):\n"
            "   - HUMAN_OFFICER_REQUIRED: Sensitive/protected cases, physical field repairs, disputes, or complex department work.\n"
            "   - AI_BOT_ELIGIBLE: ONLY simple, non-sensitive informational/status/guidance queries an AI bot can resolve safely without human inspection.\n"
            "   - DUPLICATE_REVIEW: Clearly describes the SAME issue in the SAME taluka & locality as an active grievance in the list.\n"
            "   - SCAM_FRAUD_REVIEW: Suspected spam, prank, gibberish, commercial ad, or fabricated complaint.\n"
            "Never suggest AI_BOT_ELIGIBLE if sensitive=true or identity_hiding=true.\n\n"
            f"TARGET GRIEVANCE:\n{json.dumps(target_row, ensure_ascii=False)}\n\n"
            f"EXISTING ML & POLICY SIGNALS:\n"
            f"- Policy Gate Decision: {policy_result.get('decision')} ({policy_result.get('rule')})\n"
            f"- Auto-Close Allowed by Policy: {policy_auto_close}\n"
            f"- ML Fraud Score: {existing_fraud_score:.2f}, Flags: {existing_flags}\n"
            f"- ML Duplicate Detected: {existing_is_dup} (group={grievance.incident_group_id or 'none'})\n"
            f"- ML SLA Risk: {grievance.sla_risk_label} ({float(grievance.sla_breach_risk or 0.0):.2f}), ML Priority Score: {existing_ml_score:.1f}\n\n"
            f"OTHER ACTIVE OPEN GRIEVANCES ({len(peer_compact)}):\n"
            f"{json.dumps(peer_compact, ensure_ascii=False)}\n"
        )
        try:
            gemini_raw, model_used = await asyncio.to_thread(
                _call_gemini_structured_sync,
                api_key=api_key,
                prompt_text=prompt,
                schema_cls=GeminiSingleTriageSchema,
                timeout_ms=18_000,
            )
        except Exception as exc:
            logger.warning("Gemini single-grievance comparative review skipped for %s: %s", grievance.grievance_id, exc)
            gemini_raw = None

    return _fuse_with_existing_rules(
        grievance=grievance,
        gemini_raw=gemini_raw,
        existing_ml_score=existing_ml_score,
        existing_priority=existing_priority,
        existing_fraud_score=existing_fraud_score,
        existing_flags=existing_flags,
        existing_is_duplicate=existing_is_dup,
        policy_auto_close_allowed=policy_auto_close,
        same_area_peer_ids=same_area_peer_ids,
        model_used=model_used,
        compared_count=compared_count,
    )


async def compare_and_rank_all_grievances(
    session: AsyncSession,
    grievances: Sequence[Grievance],
    *,
    category_map: Optional[Dict[str, Category]] = None,
) -> Dict[str, Any]:
    """Compare ALL active grievances side-by-side via Gemini API + ML/Policy Gate and assign descending priority."""
    cases = list(grievances)[:60]
    if not cases:
        return {
            "compared_count": 0,
            "model_used": "none",
            "source": "empty_queue",
            "overall_summary": "No open grievances to compare.",
            "results_by_id": {},
        }

    same_area_peer_ids: Dict[str, Tuple[str, str]] = {
        g.grievance_id: (
            (g.broad_location_taluka or "Nanded").strip().lower(),
            (g.broad_location_locality or "").strip().lower(),
        )
        for g in cases
    }

    api_key = (settings.GEMINI_API_KEY or "").strip()
    batch_by_id: Dict[str, Dict[str, Any]] = {}
    model_used = "hybrid-ml-policy-v1"
    overall_summary = f"Compared and ranked {len(cases)} grievance(s) in strict descending priority order."

    if api_key:
        compact_list = [_build_compact_case_row(g) for g in cases]
        prompt = (
            "You are the Chief District Grievance Prioritization & Triage AI for NewNivaran (Nanded District).\n"
            f"Compare ALL {len(compact_list)} civic grievances below AGAINST EACH OTHER and rank every single one.\n"
            "Rules:\n"
            "1. Return an entry for EVERY grievance_id in the input list, ordered from highest priority_score to lowest.\n"
            "2. Differentiate scores clearly (avoid giving identical scores when one issue is more urgent/severe than another!):\n"
            "   - CRITICAL (85-100): Life safety, women/child safety, live wire/electrical hazard, hospital/health emergency, geo_verified_photo=true urgent issues, major multi-ward water/power outages.\n"
            "   - HIGH (65-84): Serious roads/drainage/sanitation hazards, prolonged outages, high SLA breach risk.\n"
            "   - MEDIUM (40-64): Standard localized repairs or administrative grievances.\n"
            "   - LOW (1-39): Minor informational requests, duplicate repeats, or suspected scam/spam/prank entries.\n"
            "3. Decide review_routing for each grievance alongside the existing ML flags:\n"
            "   - HUMAN_OFFICER_REQUIRED: Sensitive/identity-hiding cases, field repairs, or department officer action.\n"
            "   - AI_BOT_ELIGIBLE: ONLY simple non-sensitive informational/FAQ queries solvable directly by an AI bot.\n"
            "   - DUPLICATE_REVIEW: Clearly duplicates another listed grievance in the SAME taluka & locality.\n"
            "   - SCAM_FRAUD_REVIEW: Suspected spam, prank, gibberish, or fake complaint.\n"
            "4. Never mark sensitive=true or identity_hiding=true as AI_BOT_ELIGIBLE.\n\n"
            f"GRIEVANCES TO COMPARE ({len(compact_list)}):\n"
            f"{json.dumps(compact_list, ensure_ascii=False)}\n"
        )
        try:
            parsed_batch, model_used = await asyncio.to_thread(
                _call_gemini_structured_sync,
                api_key=api_key,
                prompt_text=prompt,
                schema_cls=GeminiBatchRankSchema,
                timeout_ms=28_000,
            )
            for item in parsed_batch.get("rankings") or []:
                gid_k = str(item.get("grievance_id") or "").strip().upper()
                if gid_k:
                    batch_by_id[gid_k] = item
            if parsed_batch.get("overall_summary"):
                overall_summary = str(parsed_batch["overall_summary"]).strip()
        except Exception as exc:
            logger.warning("Gemini batch comparative ranking fallback triggered: %s", exc)

    results_by_id: Dict[str, Dict[str, Any]] = {}
    for g in cases:
        draft = _safe_draft_dict(g)
        cat = (category_map or {}).get(g.category_id or "")
        policy_auto_close = bool(
            cat
            and getattr(cat, "auto_resolution_allowed", False)
            and not g.sensitive
            and not g.identity_hiding
        )
        fused = _fuse_with_existing_rules(
            grievance=g,
            gemini_raw=batch_by_id.get(g.grievance_id.upper()),
            existing_ml_score=float(g.holistic_priority_score or 50.0),
            existing_priority=str(g.priority or "MEDIUM").upper(),
            existing_fraud_score=float(draft.get("fraud_risk_score") or 0.0),
            existing_flags=list(draft.get("verification_flags") or []),
            existing_is_duplicate=bool(g.incident_group_id),
            policy_auto_close_allowed=policy_auto_close,
            same_area_peer_ids=same_area_peer_ids,
            model_used=model_used if g.grievance_id.upper() in batch_by_id else "hybrid-ml-policy-v1",
            compared_count=len(cases),
        )
        results_by_id[g.grievance_id] = fused

    return {
        "compared_count": len(cases),
        "model_used": model_used,
        "source": "gemini_comparative_hybrid" if batch_by_id else "hybrid_ml_policy_fallback",
        "overall_summary": overall_summary,
        "results_by_id": results_by_id,
    }
