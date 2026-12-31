"""Agent 4B — Deterministic Scam / Fraud / Spam Screening & 3-Track Triage Router."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
import re
from typing import Any

import joblib
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.agents.ml_features import extract_civic_concepts, extract_fraud_features, extract_fraud_signals
from app.config import settings
from app.db.models import Grievance

TRACK_1_AUTO = "TRACK_1_AI_AUTO_DISPATCH"
TRACK_2_SENSITIVE = "TRACK_2_SENSITIVE_HUMAN_REVIEW"
TRACK_3_VERIFY = "TRACK_3_VERIFY_DUPLICATE_FRAUD_SLA"


@lru_cache(maxsize=1)
def _load_fraud_model() -> dict[str, Any] | None:
    path = settings.MODEL_ARTIFACT_DIR / "fraud_scam_model.joblib"
    if not path.exists():
        return None
    try:
        bundle = joblib.load(path)
        if isinstance(bundle, dict) and bundle.get("xgb_model") is not None:
            try:
                bundle["xgb_model"].set_params(device="cpu")
            except Exception:
                pass
        return bundle if isinstance(bundle, dict) else None
    except Exception:
        return None

_SCAM_RE = re.compile(
    r"\b(lottery|winner|won\s+rs|jackpot|send\s+otp|share\s+otp|verify\s+upi|upi\s+pin|"
    r"bank\s+transfer\s+reward|crypto|bitcoin|free\s+cash|claim\s+prize|double\s+money|"
    r"click\s+here\s+to\s+claim|loan\s+approval\s+fee|kyc\s+blocked|impersonat\w*|"
    r"bit\.ly/|tinyurl\.com/|t\.me/)\b",
    re.IGNORECASE,
)
_TEST_SPAM_RE = re.compile(
    r"^(test+|testing|asdf+|qwerty+|hjkl+|aaa+|xxx+|hello\s*world|12345+|spam+|fake+)[\s.!0-9]*$",
    re.IGNORECASE,
)
_REPEAT_CHARS_RE = re.compile(r"(.)\1{5,}")
_KEYBOARD_SMASH_RE = re.compile(r"\b(?:asdfg|sdfgh|dfghj|qwerty|zxcvb|hjkl;|123456)\b", re.IGNORECASE)


def _norm_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _to_utc_aware(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def screen_grievance_authenticity(
    session: AsyncSession,
    *,
    grievance: Grievance,
    policy_result: dict[str, Any],
    prompt_flags: list[str] | None = None,
    dup_result: dict[str, Any] | None = None,
    sla_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Screen authenticity deterministically and route each grievance into one of 3 PS tracks.

    Tracks:
      - TRACK_1_AI_AUTO_DISPATCH: routine, confident, non-sensitive, authentic -> auto-resolve
        with safeguard AND auto-assign matching department Field Worker immediately.
      - TRACK_2_SENSITIVE_HUMAN_REVIEW: sensitive, identity-hiding, unknown category,
        auto_resolution_allowed=False, or low confidence -> Policy Held, NEVER auto-closed,
        NEVER auto-assigned to field crew.
      - TRACK_3_VERIFY_DUPLICATE_FRAUD_SLA: suspected scam/fraud/spam, duplicate cluster,
        or proactive SLA breach alert -> reviewable alert while preserving individual GRV-ID.
    """
    raw_text = (grievance.complaint_text or "").strip()
    english_text = (grievance.translated_english_text or raw_text).strip()
    combined = f"{raw_text} {english_text}".strip()
    flags: list[str] = []
    risk_score = 0.0

    # 1. Prompt-injection / override attempts
    pflags = [str(f) for f in (prompt_flags or []) if str(f).strip()]
    if any(
        kw in f.lower()
        for f in pflags
        for kw in ("injection", "override", "tamper", "xss", "auto_close", "suspicious", "system")
    ):
        flags.append("PROMPT_INJECTION_ATTEMPT")
        risk_score += 0.65

    # 2. Scam / phishing / financial-bait indicators
    if _SCAM_RE.search(combined):
        flags.append("SCAM_OR_FINANCIAL_BAIT")
        risk_score += 0.60

    # 3. Gibberish / test / repeated-character spam
    alpha_tokens = re.findall(r"[^\W\d_]{2,}", raw_text, flags=re.UNICODE)
    if (
        _TEST_SPAM_RE.match(raw_text)
        or _REPEAT_CHARS_RE.search(raw_text)
        or _KEYBOARD_SMASH_RE.search(raw_text)
        or len(alpha_tokens) < 2
    ):
        flags.append("GIBBERISH_OR_TEST_SPAM")
        risk_score += 0.55

    # 4. Rapid burst identical submission from same citizen within 10 minutes
    rapid_burst = False
    if grievance.citizen_id and not grievance.sensitive and not grievance.identity_hiding:
        cutoff = _to_utc_aware(grievance.submission_date) - timedelta(minutes=10)
        norm_cur = _norm_text(raw_text)
        if norm_cur:
            recent_rows = list(
                (
                    await session.exec(
                        select(Grievance).where(
                            Grievance.citizen_id == grievance.citizen_id,
                            Grievance.grievance_id != grievance.grievance_id,
                            Grievance.data_origin == "LIVE_SUBMISSION",
                            Grievance.submission_date >= cutoff,
                        )
                    )
                ).all()
            )
            if any(_norm_text(r.complaint_text) == norm_cur for r in recent_rows):
                rapid_burst = True
                flags.append("RAPID_BURST_SPAM")
                risk_score += 0.50

    # Merge deterministic ML signals + trained NLP/XGBoost ensemble when available
    ml_signals = extract_fraud_signals(combined, prompt_flags=prompt_flags, rapid_burst=rapid_burst)
    for sig in ml_signals:
        if sig not in flags:
            flags.append(sig)

    policy_rule = str(policy_result.get("rule") or "")
    nlp_fraud_prob: float | None = None
    xgb_fraud_prob: float | None = None
    model_used = "deterministic-fraud-triage-v1"

    bundle = _load_fraud_model()
    if bundle is not None:
        try:
            feats = extract_fraud_features(combined, prompt_flags=prompt_flags, rapid_burst=rapid_burst).reshape(1, -1)
            nlp_pipe = bundle["nlp_pipeline"]
            xgb_clf = bundle["xgb_model"]
            w_nlp = float(bundle.get("nlp_weight", 0.55))
            w_xgb = float(bundle.get("xgb_weight", 0.45))
            nlp_fraud_prob = float(nlp_pipe.predict_proba([combined])[0, 1])
            xgb_fraud_prob = float(xgb_clf.predict_proba(feats)[0, 1])
            ml_risk = w_nlp * nlp_fraud_prob + w_xgb * xgb_fraud_prob
            risk_score = ml_risk
            model_used = str(bundle.get("version") or "fraud-scam-xgb-nlp-ensemble-v2")
        except Exception:
            nlp_fraud_prob = None
            xgb_fraud_prob = None
            model_used = "deterministic-fraud-triage-v1"

    civic_hits = len(extract_civic_concepts(combined))
    if ("PROMPT_INJECTION_ATTEMPT" in flags) or ("SCAM_OR_FINANCIAL_BAIT" in flags and civic_hits == 0) or ("OBFUSCATED_SCAM_EVASION" in flags and civic_hits == 0):
        risk_score = max(risk_score, 0.72)
    if "GIBBERISH_OR_TEST_SPAM" in flags and civic_hits == 0:
        risk_score = max(risk_score, 0.65)
    if rapid_burst:
        risk_score = max(risk_score, 0.60)

    risk_score = round(min(1.0, max(0.0, risk_score)), 4)

    dup_flag = bool((dup_result or {}).get("is_duplicate"))
    sla_alert = bool((sla_result or {}).get("escalation_alert"))
    is_human_policy = (
        bool(grievance.sensitive)
        or bool(grievance.identity_hiding)
        or policy_result.get("decision") != "AUTO_ROUTE"
        or policy_rule
        in {
            "RULE_SENSITIVE_MANDATORY_HUMAN",
            "RULE_IDENTITY_HIDING_HUMAN",
            "RULE_TEXT_SAFETY_ESCALATION",
            "RULE_UNKNOWN_CATEGORY",
            "RULE_LOW_CONFIDENCE",
            "RULE_PROMPT_SAFETY_REVIEW",
        }
    )

    is_suspected_fraud = (
        risk_score >= 0.55
        and not (grievance.sensitive or grievance.identity_hiding or policy_rule == "RULE_TEXT_SAFETY_ESCALATION")
    )

    if is_suspected_fraud and not (grievance.sensitive or grievance.identity_hiding):
        # Prompt-injection or scam complaints must be held in Track 3 fraud verification
        # unless the category itself is a protected sensitive/identity-hiding case.
        triage_track = TRACK_3_VERIFY
        allow_auto_field_dispatch = False
        scenario_type = "fraud_or_scam_verification"
        concise_reason = (
            f"Authenticity screening flagged {', '.join(flags)} (fraud_risk={risk_score:.2f}). "
            "Held for human officer verification before dispatching field crew."
        )
    elif is_human_policy:
        triage_track = TRACK_2_SENSITIVE
        allow_auto_field_dispatch = False
        scenario_type = "sensitive_human_review"
        concise_reason = (
            f"Policy rule {policy_rule or 'HUMAN_REVIEW'} requires human intervention; "
            "case is retained in officer review and blocked from auto-closure or auto-dispatch."
        )
    elif dup_flag:
        triage_track = TRACK_3_VERIFY
        allow_auto_field_dispatch = False
        scenario_type = "duplicate_cluster_alert"
        linked_cnt = int((dup_result or {}).get("linked_ticket_count") or 2)
        group_id = (dup_result or {}).get("incident_group_id") or "PENDING"
        concise_reason = (
            f"Matched {linked_cnt} related open report(s) under cluster {group_id}. "
            "Individual grievance record preserved; held for shared crew dispatch review."
        )
    elif sla_alert:
        triage_track = TRACK_3_VERIFY
        allow_auto_field_dispatch = True
        scenario_type = "sla_breach_alert"
        concise_reason = (
            "Routine non-sensitive complaint carries elevated SLA breach risk; "
            "field worker auto-assigned immediately and flagged with a reviewable SLA alert."
        )
    else:
        triage_track = TRACK_1_AUTO
        allow_auto_field_dispatch = True
        scenario_type = "routine_automated"
        concise_reason = (
            "Authentic routine non-sensitive complaint passed policy and authenticity checks; "
            "allowed automated workflow triggered with direct field worker assignment."
        )

    return {
        "triage_track": triage_track,
        "fraud_risk_score": risk_score,
        "is_suspected_fraud": is_suspected_fraud,
        "verification_flags": flags,
        "is_duplicate": dup_flag,
        "sla_escalation_alert": sla_alert,
        "allow_auto_field_dispatch": allow_auto_field_dispatch,
        "scenario_type": scenario_type,
        "concise_reason": concise_reason,
        "model_used": model_used,
        "nlp_fraud_prob": round(nlp_fraud_prob, 4) if nlp_fraud_prob is not None else None,
        "xgb_fraud_prob": round(xgb_fraud_prob, 4) if xgb_fraud_prob is not None else None,
    }
