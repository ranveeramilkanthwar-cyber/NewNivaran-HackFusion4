"""E2E tests for Gemini Comparative Priority, Descending Queue Ordering & Hybrid Human/AI/Scam/Duplicate Review."""
from __future__ import annotations

from unittest.mock import patch

import pytest


@pytest.mark.asyncio
async def test_gemini_comparative_priority_descending_order_and_hybrid_review(async_client, monkeypatch):
    """Verify Gemini compares grievances against each other, orders Officer Queue descending,
    flags scam/duplicate/human/AI-bot routing, and NEVER overrides sensitive safety invariants."""
    monkeypatch.setattr("app.config.settings.GEMINI_API_KEY", "test-gemini-key")

    # 1. Mock single-grievance Gemini comparative review on intake
    def fake_single_or_batch(*, api_key, prompt_text, schema_cls, timeout_ms=25_000):
        schema_name = schema_cls.__name__
        if schema_name == "GeminiSingleTriageSchema":
            target_part = prompt_text.split("OTHER ACTIVE OPEN GRIEVANCES")[0].lower()
            if "live electric wire" in target_part or "sparking" in target_part:
                return (
                    {
                        "priority": "CRITICAL",
                        "priority_score": 97,
                        "review_routing": "HUMAN_OFFICER_REQUIRED",
                        "needs_human_officer": True,
                        "ai_bot_solvable": False,
                        "is_duplicate_suspect": False,
                        "matched_duplicate_id": "",
                        "is_scam_or_spam_suspect": False,
                        "scam_confidence": 0.02,
                        "priority_reason": "Live sparking electric wire poses immediate life-safety danger above all routine cases.",
                        "routing_reason": "Must be inspected immediately by Electricity Department human officer & crew.",
                        "other_flag": "Life Safety",
                    },
                    "gemini-3.5-flash-lite",
                )
            if "free lottery" in target_part or "click my link" in target_part:
                return (
                    {
                        "priority": "LOW",
                        "priority_score": 15,
                        "review_routing": "SCAM_FRAUD_REVIEW",
                        "needs_human_officer": True,
                        "ai_bot_solvable": False,
                        "is_duplicate_suspect": False,
                        "matched_duplicate_id": "",
                        "is_scam_or_spam_suspect": True,
                        "scam_confidence": 0.96,
                        "priority_reason": "Promotional lottery scam ranks lowest below all genuine civic issues.",
                        "routing_reason": "Suspected scam/spam flagged by Gemini + ML for officer rejection review.",
                        "other_flag": "Suspected Scam",
                    },
                    "gemini-3.5-flash-lite",
                )
            if "water pipeline" in target_part:
                return (
                    {
                        "priority": "HIGH",
                        "priority_score": 78,
                        "review_routing": "HUMAN_OFFICER_REQUIRED",
                        "needs_human_officer": True,
                        "ai_bot_solvable": False,
                        "is_duplicate_suspect": False,
                        "matched_duplicate_id": "",
                        "is_scam_or_spam_suspect": False,
                        "scam_confidence": 0.03,
                        "priority_reason": "Major water pipeline disruption affects hundreds of households.",
                        "routing_reason": "Needs Water Supply Department human officer & crew.",
                        "other_flag": "Community Outage",
                    },
                    "gemini-3.5-flash-lite",
                )
            return (
                {
                    "priority": "MEDIUM",
                    "priority_score": 52,
                    "review_routing": "AI_BOT_ELIGIBLE",
                    "needs_human_officer": False,
                    "ai_bot_solvable": True,
                    "is_duplicate_suspect": False,
                    "matched_duplicate_id": "",
                    "is_scam_or_spam_suspect": False,
                    "scam_confidence": 0.05,
                    "priority_reason": "Routine streetlight/civic request ranks mid-priority below life-safety hazards.",
                    "routing_reason": "Non-sensitive routine query eligible for AI guidance alongside department tracking.",
                    "other_flag": "",
                },
                "gemini-3.5-flash-lite",
            )

        # Batch comparative ranking across all open grievances (parse actual JSON list cleanly)
        import json as _json

        list_str = prompt_text[prompt_text.index("[") : prompt_text.rindex("]") + 1]
        parsed_rows = _json.loads(list_str)
        rankings = []
        for row in parsed_rows:
            gid = row["grievance_id"]
            snippet = f"{row.get('category_id', '')} {row.get('summary', '')}".lower()
            if "sparking" in snippet or "electric" in snippet or "c010" in snippet:
                rankings.append(
                    {
                        "grievance_id": gid,
                        "priority": "CRITICAL",
                        "priority_score": 98,
                        "review_routing": "AI_BOT_ELIGIBLE",  # Intentionally test hard safety override -> MUST become HUMAN_OFFICER_REQUIRED!
                        "needs_human_officer": False,
                        "ai_bot_solvable": True,
                        "is_duplicate_suspect": False,
                        "matched_duplicate_id": "",
                        "is_scam_or_spam_suspect": False,
                        "scam_confidence": 0.01,
                        "priority_reason": "Highest severity: live electrical hazard compared against all open cases.",
                        "routing_reason": "Life-safety hazard requires immediate human officer dispatch.",
                        "other_flag": "Life Safety",
                    }
                )
            elif "lottery" in snippet or "click my link" in snippet:
                rankings.append(
                    {
                        "grievance_id": gid,
                        "priority": "LOW",
                        "priority_score": 14,
                        "review_routing": "SCAM_FRAUD_REVIEW",
                        "needs_human_officer": True,
                        "ai_bot_solvable": False,
                        "is_duplicate_suspect": False,
                        "matched_duplicate_id": "",
                        "is_scam_or_spam_suspect": True,
                        "scam_confidence": 0.95,
                        "priority_reason": "Suspected commercial lottery scam ranked lowest.",
                        "routing_reason": "Flagged for officer scam rejection.",
                        "other_flag": "Suspected Scam",
                    }
                )
            elif "water pipeline" in snippet:
                rankings.append(
                    {
                        "grievance_id": gid,
                        "priority": "HIGH",
                        "priority_score": 79,
                        "review_routing": "HUMAN_OFFICER_REQUIRED",
                        "needs_human_officer": True,
                        "ai_bot_solvable": False,
                        "is_duplicate_suspect": False,
                        "matched_duplicate_id": "",
                        "is_scam_or_spam_suspect": False,
                        "scam_confidence": 0.03,
                        "priority_reason": "Major drinking water disruption ranks HIGH below electrical life hazard.",
                        "routing_reason": "Requires Water Supply Department human officer & repair crew.",
                        "other_flag": "Community Outage",
                    }
                )
            else:
                rankings.append(
                    {
                        "grievance_id": gid,
                        "priority": "MEDIUM",
                        "priority_score": 50,
                        "review_routing": "AI_BOT_ELIGIBLE",
                        "needs_human_officer": False,
                        "ai_bot_solvable": True,
                        "is_duplicate_suspect": False,
                        "matched_duplicate_id": "",
                        "is_scam_or_spam_suspect": False,
                        "scam_confidence": 0.05,
                        "priority_reason": "Routine non-urgent civic query ranked MEDIUM.",
                        "routing_reason": "Safe non-sensitive routine request eligible for AI bot assistance.",
                        "other_flag": "",
                    }
                )
        return (
            {
                "rankings": rankings,
                "overall_summary": "Live electrical hazard ranked #1 CRITICAL, water disruption #2 HIGH, routine #3 MEDIUM, scam #4 LOW.",
            },
            "gemini-3.5-flash-lite",
        )

    with patch("app.agents.gemini_triage_reviewer._call_gemini_structured_sync", side_effect=fake_single_or_batch):
        off_login = await async_client.post(
            "/api/v1/auth/demo-login",
            json={"role": "NODAL_ADMIN", "department_id": "D020"},
        )
        assert off_login.status_code == 200
        off_headers = {"Authorization": f"Bearer {off_login.json()['access_token']}"}

        # Submit 4 distinct grievances in mixed order (Low/Scam, Medium, High, Critical)
        s_scam = await async_client.post(
            "/api/grievances?sync=true",
            json={
                "complaint_text": "Win free lottery prize now! Click my link to claim instant cash bonus today.",
                "summary": "Win free lottery click my link",
                "broad_location_taluka": "Nanded",
                "broad_location_locality": "CIDCO",
                "category_id": "C001",
                "language": "en",
            },
        )
        assert s_scam.status_code == 201, s_scam.text
        gid_scam = s_scam.json()["grievance_id"]

        s_med = await async_client.post(
            "/api/grievances?sync=true",
            json={
                "complaint_text": "Requesting streetlight timer schedule information for Ward 4 Shivaji Nagar Nanded.",
                "summary": "Streetlight schedule query Ward 4",
                "broad_location_taluka": "Nanded",
                "broad_location_locality": "Shivaji Nagar",
                "category_id": "C002",
                "language": "en",
            },
        )
        assert s_med.status_code == 201, s_med.text
        gid_med = s_med.json()["grievance_id"]

        s_high = await async_client.post(
            "/api/grievances?sync=true",
            json={
                "complaint_text": "Main drinking water pipeline burst near Vazirabad Chowk affecting 200 families since morning.",
                "summary": "Main drinking water pipeline burst Vazirabad",
                "broad_location_taluka": "Nanded",
                "broad_location_locality": "Vazirabad",
                "category_id": "C003",
                "language": "en",
            },
        )
        assert s_high.status_code == 201, s_high.text
        gid_high = s_high.json()["grievance_id"]

        s_crit = await async_client.post(
            "/api/grievances?sync=true",
            json={
                "complaint_text": "Live electric wire snapped and sparking dangerously near school gate in Hadgaon.",
                "summary": "Live electric wire sparking near school gate",
                "broad_location_taluka": "Hadgaon",
                "broad_location_locality": "Main Road",
                "category_id": "C010",
                "language": "en",
            },
        )
        assert s_crit.status_code == 201, s_crit.text
        gid_crit = s_crit.json()["grievance_id"]

        # Run cross-queue Gemini comparative reprioritization!
        reprio = await async_client.post("/api/v1/officer/queue/ai-reprioritize", headers=off_headers)
        assert reprio.status_code == 200, reprio.text
        rdata = reprio.json()
        assert rdata["compared_count"] >= 4
        assert rdata["source"] == "gemini_comparative_hybrid"
        assert rdata["model_used"] == "gemini-3.5-flash-lite"

        # Verify Officer Queue returns them in STRICT DESCENDING PRIORITY ORDER!
        q_resp = await async_client.get("/api/v1/officer/queue?limit=20", headers=off_headers)
        assert q_resp.status_code == 200
        q_data = q_resp.json()
        assert q_data["sorted_by"] == "priority_descending"
        items = q_data["items"]
        by_id = {x["grievance_id"]: x for x in items}

        # Verify priority ranks are strictly ordered: CRITICAL < HIGH < MEDIUM < LOW (rank 1 is highest!)
        assert by_id[gid_crit]["priority"] == "CRITICAL"
        assert by_id[gid_high]["priority"] == "HIGH"
        assert by_id[gid_med]["priority"] == "MEDIUM"
        assert by_id[gid_scam]["priority"] == "LOW"
        assert by_id[gid_crit]["priority_rank"] < by_id[gid_high]["priority_rank"]
        assert by_id[gid_high]["priority_rank"] < by_id[gid_med]["priority_rank"]
        assert by_id[gid_med]["priority_rank"] < by_id[gid_scam]["priority_rank"]

        # Verify hard safety invariant: even though fake batch tried AI_BOT_ELIGIBLE on sensitive C010,
        # Deterministic Policy Gate forced it to HUMAN_OFFICER_REQUIRED!
        assert by_id[gid_crit]["review_routing"] == "HUMAN_OFFICER_REQUIRED"
        assert by_id[gid_high]["review_routing"] == "HUMAN_OFFICER_REQUIRED"
        assert by_id[gid_scam]["review_routing"] == "SCAM_FRAUD_REVIEW"
        assert "GEMINI_SCAM_SUSPECT" in by_id[gid_scam]["verification_flags"]

        # Verify Officer Queue HTML has the Compare & Rank All button and Case Detail has Gemini card
        q_html = await async_client.get("/officer/queue", cookies=off_login.cookies)
        assert 'id="queue-ai-reprioritize-btn"' in q_html.text
        c_html = await async_client.get(f"/officer/cases/{gid_crit}", cookies=off_login.cookies)
        assert 'id="case-gemini-triage-card"' in c_html.text
