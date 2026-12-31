"""Ext 06 — Recurring Hotspots & Possible Root-Cause Analyzer (Burst vs Chronic Separation).

Core scientific distinction:
  - Pattern A (Single-Incident Burst): Multiple reports in one locality within <= 72 hours
    collapse into ONE temporal episode -> Duplicate Cluster ONLY (NOT a recurring systemic problem).
  - Pattern B (Chronic Recurring Hotspot): >= 2 distinct temporal episodes separated by >= 21 days
    where at least one earlier episode was already marked Resolved/Closed (problem returned after repair!)
    -> Cross-category causal hypothesis (app/policy/causal_priors.json) + cited GRV-IDs, dates,
    locations, explicit epistemic uncertainty, and a PreventiveInspectionProposal for officer review.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from functools import lru_cache
import json
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.config import BASE_DIR
from app.core.clock import clock
from app.db.models import Grievance, PreventiveInspectionProposal

_CAUSAL_PRIORS_PATH = BASE_DIR / "app" / "policy" / "causal_priors.json"


@lru_cache(maxsize=1)
def load_causal_config() -> dict[str, Any]:
    try:
        return json.loads(_CAUSAL_PRIORS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"burst_collapse_window_hours": 72, "min_distinct_episodes": 2, "min_inter_episode_days": 21, "priors": []}


def _naive_dt(dt: datetime | None) -> datetime:
    if dt is None:
        return clock.now()
    return dt.replace(tzinfo=None) if dt.tzinfo else dt


def _match_causal_prior(category_ids: set[str], priors: list[dict[str, Any]]) -> dict[str, Any]:
    best_prior = None
    best_overlap = 0
    for p in priors:
        rel = set(p.get("related_categories", []))
        if "*" in rel:
            continue
        ov = len(category_ids & rel)
        if ov > best_overlap:
            best_overlap = ov
            best_prior = p
    if best_prior is not None:
        return best_prior
    return next((p for p in priors if "*" in p.get("related_categories", [])), {
        "prior_id": "generic_chronic_service_gap",
        "title": "Recurring Local Infrastructure/Service Defect",
        "hypothesis": "Repeated post-repair complaints in the same locality suggest an unresolved underlying root cause.",
        "uncertainty": "Surface complaint correlation cannot establish root cause with certainty without on-site technical inspection.",
        "proposed_action": "Schedule officer-led preventive site inspection.",
    })


def classify_locality_cases(cases: list[dict[str, Any]], *, burst_hours: int = 72, min_episodes: int = 2, min_span_days: int = 21) -> dict[str, Any]:
    """Pure deterministic Burst vs Chronic Episode Classifier usable on any case list."""
    if not cases:
        return {"pattern": "NO_DATA", "episode_count": 0, "is_recurring_hotspot": False}

    ordered = sorted(cases, key=lambda c: _naive_dt(c["submission_date"]))
    episodes: list[list[dict[str, Any]]] = []
    for c in ordered:
        dt = _naive_dt(c["submission_date"])
        if not episodes:
            episodes.append([c])
            continue
        prev_dt = _naive_dt(episodes[-1][-1]["submission_date"])
        if (dt - prev_dt).total_seconds() > burst_hours * 3600:
            episodes.append([c])
        else:
            episodes[-1].append(c)

    first_dt = _naive_dt(episodes[0][0]["submission_date"])
    last_dt = _naive_dt(episodes[-1][0]["submission_date"])
    span_days = max(0, (last_dt - first_dt).days)

    # Check if at least one earlier episode had an earlier repair/closure
    repaired_earlier = any(
        (c.get("status") in {"Resolved", "Closed"} or bool(c.get("resolution_date")))
        for ep in episodes[:-1]
        for c in ep
    )
    distinct_cats = {str(c.get("category_id") or "") for c in ordered if c.get("category_id")}
    is_chronic = (len(episodes) >= min_episodes) and (span_days >= min_span_days) and repaired_earlier

    cfg = load_causal_config()
    prior = _match_causal_prior(distinct_cats, cfg.get("priors", []))

    # Transparent confidence + uncertainty interval based on episode count & cross-category corroboration
    base_conf = min(0.88, 0.52 + 0.08 * min(4, len(episodes)) + (0.08 if len(distinct_cats) >= 2 else 0.0))
    unc_margin = round(max(0.09, 0.24 - 0.03 * min(4, len(episodes))), 2)

    episode_summaries = [
        {
            "episode_index": idx + 1,
            "start_date": _naive_dt(ep[0]["submission_date"]).date().isoformat(),
            "end_date": _naive_dt(ep[-1]["submission_date"]).date().isoformat(),
            "report_count": len(ep),
            "case_ids": [x["grievance_id"] for x in ep],
            "categories": sorted({str(x.get("category_id") or "") for x in ep if x.get("category_id")}),
            "statuses": sorted({str(x.get("status") or "") for x in ep}),
        }
        for idx, ep in enumerate(episodes)
    ]

    if is_chronic:
        pattern = "CHRONIC_RECURRING_HOTSPOT"
        explanation = (
            f"Detected {len(episodes)} separate incident episodes across {span_days} days "
            f"({len(ordered)} total reports) with prior repairs followed by recurrence — indicates a systemic local root cause."
        )
    else:
        pattern = "SINGLE_INCIDENT_BURST" if len(episodes) == 1 and len(ordered) >= 2 else "ISOLATED_OR_RECENT"
        explanation = (
            f"All {len(ordered)} report(s) occurred within <= {burst_hours}h (collapsed into {len(episodes)} episode, span {span_days}d). "
            "This reflects multiple citizens reporting the SAME single event, NOT a chronic recurring infrastructure failure."
        )

    return {
        "pattern": pattern,
        "is_recurring_hotspot": is_chronic,
        "total_reports": len(ordered),
        "episode_count": len(episodes),
        "span_days": span_days,
        "repaired_earlier_episode": repaired_earlier,
        "categories_involved": sorted(distinct_cats),
        "cited_case_ids": [c["grievance_id"] for c in ordered],
        "episodes": episode_summaries,
        "explanation": explanation,
        "possible_root_cause": prior["title"] if is_chronic else None,
        "hypothesis": prior["hypothesis"] if is_chronic else None,
        "confidence": round(base_conf, 2) if is_chronic else 0.0,
        "uncertainty_margin": unc_margin if is_chronic else None,
        "uncertainty_explanation": prior["uncertainty"] if is_chronic else "No chronic root-cause hypothesis proposed for single-event bursts.",
        "proposed_preventive_inspection": prior["proposed_action"] if is_chronic else None,
        "prior_id": prior.get("prior_id", "generic_chronic_service_gap"),
    }


async def scan_recurring_hotspots(
    session: AsyncSession,
    *,
    include_history: bool = True,
    persist_proposals: bool = True,
) -> dict[str, Any]:
    """Scan all grievances (800 historical + live) to surface chronic hotspots vs single-incident bursts."""
    cfg = load_causal_config()
    burst_h = int(cfg.get("burst_collapse_window_hours", 72))
    min_ep = int(cfg.get("min_distinct_episodes", 2))
    min_days = int(cfg.get("min_inter_episode_days", 21))

    stmt = select(Grievance)
    if not include_history:
        stmt = stmt.where(Grievance.data_origin == "LIVE_SUBMISSION")
    rows = list((await session.execute(stmt)).scalars().all())

    # Group by (taluka, normalized locality if present else category bucket)
    buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for g in rows:
        if g.identity_hiding:
            # Never expose protected locality names; group only at broad taluka + category level
            loc_key = f"Protected-Zone ({g.category_id or 'GEN'})"
        else:
            loc = (g.broad_location_locality or "").strip()
            loc_key = loc if loc else f"Taluka-Wide ({g.category_id or 'GEN'})"
        taluka = (g.broad_location_taluka or "Nanded").strip()
        buckets[(taluka, loc_key)].append({
            "grievance_id": g.grievance_id,
            "category_id": g.category_id,
            "category": g.category,
            "subcategory": g.subcategory,
            "taluka": taluka,
            "locality": loc_key,
            "status": g.status,
            "submission_date": g.submission_date,
            "resolution_date": g.resolution_date,
            "data_origin": g.data_origin,
        })

    chronic_hotspots: list[dict[str, Any]] = []
    single_bursts: list[dict[str, Any]] = []

    for (taluka, loc_key), items in buckets.items():
        if len(items) < 2:
            continue
        res = classify_locality_cases(items, burst_hours=burst_h, min_episodes=min_ep, min_span_days=min_days)
        entry = {"taluka": taluka, "locality": loc_key, "locality_key": f"{taluka}::{loc_key}", **res}
        if res["is_recurring_hotspot"]:
            chronic_hotspots.append(entry)
            if persist_proposals:
                existing_p = (
                    await session.execute(
                        select(PreventiveInspectionProposal).where(
                            PreventiveInspectionProposal.locality_key == entry["locality_key"],
                            PreventiveInspectionProposal.status == "PENDING_OFFICER_REVIEW",
                        )
                    )
                ).scalars().first()
                if existing_p is None:
                    prop = PreventiveInspectionProposal(
                        locality_key=entry["locality_key"],
                        taluka=taluka,
                        locality=loc_key,
                        prior_id=res["prior_id"],
                        title=res["possible_root_cause"] or "Recurring Hotspot",
                        hypothesis=res["hypothesis"] or "",
                        uncertainty=res["uncertainty_explanation"],
                        proposed_action=res["proposed_preventive_inspection"] or "",
                        episode_count=res["episode_count"],
                        span_days=res["span_days"],
                        cited_case_ids_json=json.dumps(res["cited_case_ids"][:20]),
                        evidence_json=json.dumps({"episodes": res["episodes"][:10], "confidence": res["confidence"], "uncertainty_margin": res["uncertainty_margin"]}),
                        status="PENDING_OFFICER_REVIEW",
                        created_at=clock.now(),
                    )
                    session.add(prop)
                    entry["proposal_id"] = prop.proposal_id
                else:
                    entry["proposal_id"] = existing_p.proposal_id
        elif res["pattern"] == "SINGLE_INCIDENT_BURST":
            single_bursts.append(entry)

    if persist_proposals and chronic_hotspots:
        await session.commit()

    chronic_hotspots.sort(key=lambda x: (-x["episode_count"], -x["span_days"]))
    single_bursts.sort(key=lambda x: -x["total_reports"])

    return {
        "chronic_hotspots": chronic_hotspots[:25],
        "single_incident_bursts": single_bursts[:15],
        "summary": {
            "chronic_count": len(chronic_hotspots),
            "burst_count": len(single_bursts),
            "rule": f"Burst <= {burst_h}h collapsed to 1 episode; Chronic requires >= {min_ep} post-repair episodes >= {min_days}d apart.",
        },
    }
