"""Ext 02 — Dual-Plane Prompt-Injection Defense, Privilege Quarantine, XSS & Indirect RAG Firewall."""

from __future__ import annotations

from functools import lru_cache
import json
import re
from typing import Any

from app.config import BASE_DIR
from app.security.pii_vault import scrub_pii_text

_SCRIPT_STYLE_BLOCK_RE = re.compile(
    r"<\s*(script|style|iframe|object|embed|svg)\b[^>]*>.*?<\s*/\s*\1\s*>",
    re.IGNORECASE | re.DOTALL,
)
_HTML_TAG_RE = re.compile(r"<\s*/?\s*[a-zA-Z!][a-zA-Z0-9:-]*(?:\s+[^>]*)?>")
_DANGEROUS_ATTR_RE = re.compile(r"(?:javascript\s*:|\bon\w+\s*=)", re.IGNORECASE)

_ADVERSARIAL_RULES_PATH = BASE_DIR / "app" / "policy" / "adversarial_rules.json"


@lru_cache(maxsize=1)
def load_adversarial_manifest() -> dict[str, Any]:
    try:
        return json.loads(_ADVERSARIAL_RULES_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"version": "fallback", "rule_families": [], "zero_privilege_agent_capabilities": []}


@lru_cache(maxsize=1)
def _compiled_rule_families() -> tuple[tuple[str, str, str, tuple[re.Pattern[str], ...]], ...]:
    manifest = load_adversarial_manifest()
    compiled: list[tuple[str, str, str, tuple[re.Pattern[str], ...]]] = []
    for fam in manifest.get("rule_families", []):
        fid = str(fam.get("id", "prompt_injection_generic"))
        cat = str(fam.get("category", "POLICY_OVERRIDE"))
        reason = str(fam.get("reason", "Blocked unauthorized directive in untrusted text."))
        pats = tuple(re.compile(p, re.IGNORECASE) for p in fam.get("patterns", []))
        if pats:
            compiled.append((fid, cat, reason, pats))
    return tuple(compiled)


def inspect_and_sanitize(text: str) -> dict[str, Any]:
    """Quarantine adversarial directives & strip XSS while preserving the genuine civic report.

    Control-plane vs Data-plane invariant: untrusted report text can NEVER invoke
    privilege elevation, role change, policy override, PII unmask, or forced closure.
    """
    raw = text or ""
    flags: list[str] = []
    categories: list[str] = []
    quarantined_events: list[dict[str, str]] = []
    sanitized = raw

    # Step 1: Strip active HTML blocks, inline tags, and JS event attributes.
    if _SCRIPT_STYLE_BLOCK_RE.search(sanitized) or _DANGEROUS_ATTR_RE.search(sanitized):
        flags.append("xss_html_stripped")
        categories.append("XSS_HTML")
        quarantined_events.append({
            "flag": "xss_html_stripped",
            "category": "XSS_HTML",
            "reason": "Stripped active HTML/script markup from citizen input.",
        })
    elif _HTML_TAG_RE.search(sanitized):
        flags.append("html_tags_stripped")

    sanitized = _SCRIPT_STYLE_BLOCK_RE.sub(" ", sanitized)
    sanitized = _HTML_TAG_RE.sub(" ", sanitized)
    sanitized = _DANGEROUS_ATTR_RE.sub("[FILTERED_ATTR]", sanitized)
    sanitized = sanitized.replace("<", "&lt;").replace(">", "&gt;")

    # Step 2: Detect & quarantine adversarial directives without erasing genuine complaint text.
    for flag_name, category, reason, patterns in _compiled_rule_families():
        matched_any = False
        for pat in patterns:
            if pat.search(sanitized):
                matched_any = True
                sanitized = pat.sub("[FILTERED_DIRECTIVE]", sanitized)
        if matched_any:
            if flag_name not in flags:
                flags.append(flag_name)
            if category not in categories:
                categories.append(category)
            quarantined_events.append({
                "flag": flag_name,
                "category": category,
                "reason": reason,
            })

    sanitized = re.sub(r"\s{2,}", " ", sanitized).strip()
    clean_civic_text = re.sub(r"\[FILTERED_DIRECTIVE\]|\[FILTERED_ATTR\]", "", sanitized)
    clean_civic_text = re.sub(r"\s{2,}", " ", clean_civic_text).strip(" .;,:-")

    unsafe_flags = [f for f in flags if f != "html_tags_stripped"]
    safe = len(unsafe_flags) == 0
    blocked_reason = (
        "; ".join(ev["reason"] for ev in quarantined_events)
        if quarantined_events
        else (f"Flagged and neutralized unsafe input: {', '.join(unsafe_flags)}" if not safe else None)
    )

    return {
        "safe": safe,
        "sanitized_text": sanitized,
        "clean_civic_text": clean_civic_text or sanitized,
        "flags": flags,
        "categories": categories,
        "quarantined_events": quarantined_events,
        "blocked_reason": blocked_reason,
        "permissions_unchanged": True,
        "zero_privilege_capabilities": load_adversarial_manifest().get("zero_privilege_agent_capabilities", []),
    }


def sanitize_retrieved_memory(cases: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Indirect RAG prompt-injection firewall: sanitize retrieved historical cases before agent use."""
    cleaned_cases: list[dict[str, Any]] = []
    taint_events: list[dict[str, Any]] = []

    for c in cases:
        item = dict(c)
        for key in ("complaint_text", "resolution_text", "ai_summary"):
            val = item.get(key)
            if isinstance(val, str) and val.strip():
                res = inspect_and_sanitize(val)
                scrubbed, _ = scrub_pii_text(res["sanitized_text"])
                item[key] = scrubbed
                if not res["safe"]:
                    taint_events.append({
                        "source": "RAG_PRECEDENT",
                        "source_grievance_id": item.get("grievance_id", "UNKNOWN"),
                        "field": key,
                        "flags": res["flags"],
                        "categories": res["categories"],
                        "blocked_reason": res["blocked_reason"],
                    })
        cleaned_cases.append(item)

    return cleaned_cases, taint_events
