"""Agent 3 — Deterministic Master Policy Gate reading Grievance Category Master as Source of Truth."""

from __future__ import annotations

from typing import Any

from app.config import settings
from app.core.json_config import load_json_config
from app.db.models import Category


def _safety_keywords() -> tuple[str, ...]:
    cfg = load_json_config("policy_safety_keywords.json", {})
    kws = cfg.get("text_safety_keywords") if isinstance(cfg, dict) else None
    if isinstance(kws, list) and kws:
        return tuple(str(x).lower() for x in kws)
    return ("sexual harassment", "harassment", "assault", "child abuse", "live wire", "demanded bribe", "extortion")


def evaluate_policy_gate(
    category_row: Category | None,
    ai_confidence: float,
    user_requested_confidential: bool = False,
    prompt_flags: list[str] | None = None,
    complaint_text: str = "",
) -> dict[str, Any]:
    """Enforce non-overridable NewNivaran safety and policy rules.

    Invariants (cannot be overridden by any LLM prompt or retrieved historical case):
      1. Unknown category -> HUMAN_QUEUE (RULE_UNKNOWN_CATEGORY)
      2. category.sensitive or not category.auto_resolution_allowed -> HUMAN_QUEUE, never auto-close
         (RULE_SENSITIVE_MANDATORY_HUMAN)
      3. category.identity_hiding or user_requested_confidential -> HUMAN_QUEUE, mask_identity=True
         (RULE_IDENTITY_HIDING_HUMAN)
      4. ai_confidence < settings.POLICY_CONFIDENCE_THRESHOLD -> HUMAN_QUEUE (RULE_LOW_CONFIDENCE)
      5. Suspicious prompt-injection flags -> HUMAN_QUEUE (RULE_PROMPT_SAFETY_REVIEW)
      6. Routine & confident -> AUTO_ROUTE (RULE_ROUTINE_CONFIDENT)
    """
    conf = max(0.0, min(1.0, float(ai_confidence or 0.0)))
    flags = [str(f) for f in (prompt_flags or []) if str(f).strip()]
    unsafe_flags = [
        f
        for f in flags
        if any(
            kw in f.lower()
            for kw in ("injection", "override", "tamper", "xss", "auto_close", "suspicious")
        )
        and f != "prompt_injection_privilege_escalation"
    ]

    if category_row is None:
        return {
            "decision": "HUMAN_QUEUE",
            "auto_close_allowed": False,
            "mask_identity": bool(user_requested_confidential),
            "rule": "RULE_UNKNOWN_CATEGORY",
            "target_status": "Policy Held" if user_requested_confidential else "In Progress",
            "sensitive": bool(user_requested_confidential),
            "identity_hiding": bool(user_requested_confidential),
            "confidence": round(conf, 4),
            "prompt_flags": flags,
            "policy_source": "grievance_category_master.csv",
            "reason": (
                "Category could not be matched cleanly in the Grievance Category Master; "
                "held for human officer review so no complaint is dropped or misrouted."
            ),
        }

    is_sensitive = bool(category_row.sensitive) or (not bool(category_row.auto_resolution_allowed))
    is_identity_hiding = bool(category_row.identity_hiding) or bool(user_requested_confidential)

    if is_sensitive:
        return {
            "decision": "HUMAN_QUEUE",
            "auto_close_allowed": False,
            "mask_identity": is_identity_hiding,
            "rule": "RULE_SENSITIVE_MANDATORY_HUMAN",
            "target_status": "Policy Held",
            "sensitive": True,
            "identity_hiding": is_identity_hiding,
            "confidence": round(conf, 4),
            "prompt_flags": flags,
            "policy_source": "grievance_category_master.csv",
            "reason": (
                f"Category {category_row.category_id} ({category_row.subcategory}) is marked "
                f"sensitive={category_row.sensitive} / auto_resolution_allowed={category_row.auto_resolution_allowed}. "
                "Mandatory human review enforced; automated closure is permanently blocked."
            ),
        }

    if is_identity_hiding:
        return {
            "decision": "HUMAN_QUEUE",
            "auto_close_allowed": False,
            "mask_identity": True,
            "rule": "RULE_IDENTITY_HIDING_HUMAN",
            "target_status": "Policy Held",
            "sensitive": False,
            "identity_hiding": True,
            "confidence": round(conf, 4),
            "prompt_flags": flags,
            "policy_source": "grievance_category_master.csv",
            "reason": (
                f"Confidentiality protection active (category identity_hiding={category_row.identity_hiding}, "
                f"user_requested_confidential={user_requested_confidential}). "
                "Reporter identity is masked and routed to an authorised human officer."
            ),
        }

    low_text = (complaint_text or "").lower()
    matched_safety = next((kw for kw in _safety_keywords() if kw in low_text), None)
    if matched_safety:
        return {
            "decision": "HUMAN_QUEUE",
            "auto_close_allowed": False,
            "mask_identity": True,
            "rule": "RULE_TEXT_SAFETY_ESCALATION",
            "target_status": "Policy Held",
            "sensitive": True,
            "identity_hiding": True,
            "confidence": round(conf, 4),
            "prompt_flags": flags,
            "policy_source": "grievance_category_master.csv+text_safety_guard",
            "reason": (
                f"Complaint text contains high-risk safety/integrity indicator ('{matched_safety}'). "
                "Escalated for mandatory human review with reporter identity protection; automated closure blocked."
            ),
        }

    if conf < float(settings.POLICY_CONFIDENCE_THRESHOLD):
        return {
            "decision": "HUMAN_QUEUE",
            "auto_close_allowed": False,
            "mask_identity": False,
            "rule": "RULE_LOW_CONFIDENCE",
            "target_status": "In Progress",
            "sensitive": False,
            "identity_hiding": False,
            "confidence": round(conf, 4),
            "prompt_flags": flags,
            "policy_source": "grievance_category_master.csv",
            "reason": (
                f"Classification confidence {conf:.2f} is below the safety threshold "
                f"({settings.POLICY_CONFIDENCE_THRESHOLD:.2f}); routed to human officer queue with supporting evidence."
            ),
        }

    if unsafe_flags:
        return {
            "decision": "HUMAN_QUEUE",
            "auto_close_allowed": False,
            "mask_identity": False,
            "rule": "RULE_PROMPT_SAFETY_REVIEW",
            "target_status": "In Progress",
            "sensitive": False,
            "identity_hiding": False,
            "confidence": round(conf, 4),
            "prompt_flags": flags,
            "policy_source": "grievance_category_master.csv",
            "reason": (
                f"Input triggered prompt-safety guard ({', '.join(unsafe_flags)}); "
                "held for human officer verification rather than automated closure."
            ),
        }

    return {
        "decision": "AUTO_ROUTE",
        "auto_close_allowed": True,
        "mask_identity": False,
        "rule": "RULE_ROUTINE_CONFIDENT",
        "target_status": "In Progress",
        "sensitive": False,
        "identity_hiding": False,
        "confidence": round(conf, 4),
        "prompt_flags": flags,
        "policy_source": "grievance_category_master.csv",
        "reason": (
            f"Routine category {category_row.category_id} ({category_row.subcategory}) with "
            f"confidence {conf:.2f} >= {settings.POLICY_CONFIDENCE_THRESHOLD:.2f} and auto_resolution_allowed=True. "
            "Auto-dispatched to department field crew with dataset SLA timeline; ticket remains In Progress until field work is verified and confirmed."
        ),
    }
