"""Agent 2 — Case Memory RAG retrieving similar past cases as supporting evidence only."""

from __future__ import annotations

from collections import Counter
from typing import Any

from app.db.vector_store import vector_store
from app.security.prompt_guard import sanitize_retrieved_memory

EVIDENCE_DISCLAIMER = "Supporting evidence only — never overrides Policy Gate."


async def retrieve_evidence(
    query_text: str = "",
    top_k: int = 4,
    exclude_id: str | None = None,
    *,
    query: str | None = None,
    exclude_grievance_id: str | None = None,
) -> dict[str, Any]:
    """Retrieve top-k historical/live grievances as non-binding supporting context (RAG taint-scrubbed)."""
    effective_query = (query_text or query or "").strip()
    effective_exclude = exclude_id or exclude_grievance_id
    total_indexed = vector_store.ensure_ready()
    raw_cases = vector_store.search_similar(
        query_text=effective_query,
        top_k=max(1, top_k),
        exclude_id=effective_exclude,
    )
    cases, rag_taint_events = sanitize_retrieved_memory(raw_cases)

    if not cases:
        return {
            "cases": [],
            "matches": [],
            "rag_taint_events": rag_taint_events,
            "evidence_summary": (
                "AI-Generated • Unverified: No closely matching past cases were found in the "
                "800-record district history; this ticket will be assessed directly against policy rules."
            ),
            "disclaimer": EVIDENCE_DISCLAIMER,
            "total_indexed": total_indexed,
            "dominant_category_id": None,
            "avg_similarity": 0.0,
        }

    cat_counts = Counter(c.get("category_id") for c in cases if c.get("category_id"))
    dominant_cat = cat_counts.most_common(1)[0][0] if cat_counts else None
    resolved_cases = [c for c in cases if c.get("resolution_text")]
    human_resolved = sum(1 for c in resolved_cases if c.get("resolution_actor") == "HUMAN_OFFICER")
    ai_demo_resolved = sum(1 for c in resolved_cases if c.get("resolution_actor") == "AI_SYSTEM_DEMO")
    avg_sim = round(
        sum(float(c.get("similarity_score", 0.0)) for c in cases) / len(cases),
        4,
    )

    sample_notes: list[str] = []
    for c in cases[:2]:
        gid = c.get("grievance_id", "GRV")
        sub = c.get("subcategory") or c.get("category") or "Civic issue"
        res_txt = (c.get("resolution_text") or "").strip()
        if res_txt:
            sample_notes.append(f"{gid} ({sub}): {res_txt}")
        else:
            sample_notes.append(f"{gid} ({sub}, status: {c.get('status', 'In Progress')})")

    summary = (
        f"AI-Generated • Unverified: Found {len(cases)} similar past record(s) from the provided "
        f"district archive (avg similarity {avg_sim:.2f}; {human_resolved} resolved by officers, "
        f"{ai_demo_resolved} by routine demo workflow). Precedents: {' | '.join(sample_notes)}"
    )

    return {
        "cases": cases,
        "matches": cases,
        "rag_taint_events": rag_taint_events,
        "evidence_summary": summary,
        "disclaimer": EVIDENCE_DISCLAIMER,
        "total_indexed": total_indexed,
        "dominant_category_id": dominant_cat,
        "avg_similarity": avg_sim,
    }
