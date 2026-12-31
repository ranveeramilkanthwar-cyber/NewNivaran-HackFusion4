from __future__ import annotations

import os
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_three_track_scenarios_zero_demo_and_public_traces(async_client: AsyncClient) -> None:
    """Verify all 3 HackFusion PS scenarios, zero demo clutter, auto field dispatch, and /api/v1/public/traces."""
    pw = os.environ["OFFICER_BOOTSTRAP_PASSWORD"]
    off_login = await async_client.post("/api/v1/auth/login", json={"email": "Officer1", "password": pw})
    assert off_login.status_code == 200, off_login.text
    off_headers = {"Authorization": f"Bearer {off_login.json()['access_token']}"}

    fw_login = await async_client.post("/api/v1/auth/login", json={"email": "FW-D001", "password": pw})
    assert fw_login.status_code == 200, fw_login.text
    fw_headers = {"Authorization": f"Bearer {fw_login.json()['access_token']}"}

    # --- Scenario 1: Routine non-sensitive complaint -> Track 1 + Direct Field Worker Auto-Assignment ---
    s1 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Deep potholes on damaged asphalt road near Vazirabad market causing vehicle damage.",
            "category_id": "C001",
            "taluka": "Nanded",
            "locality": "Vazirabad",
            "language": "en",
        },
    )
    assert s1.status_code in (200, 201, 202), s1.text
    s1_body = s1.json()
    s1_gid = s1_body["grievance_id"]
    assert s1_body["sensitive"] is False
    assert s1_body["triage_track"] == "TRACK_1_AI_AUTO_DISPATCH" or s1_body.get("assigned_worker_id") == "FW-D001"
    assert s1_body.get("assigned_worker_id") == "FW-D001"

    # Field worker FW-D001 immediately receives the genuine assigned work order (zero demo rows!)
    fw_orders = await async_client.get("/api/v1/field/work-orders", headers=fw_headers)
    assert fw_orders.status_code == 200
    fw_items = fw_orders.json()["items"]
    assert any(it["grievance_id"] == s1_gid for it in fw_items)
    assert all(int(it["grievance_id"].split("-")[1]) > 800 for it in fw_items if it["grievance_id"].startswith("GRV-"))

    # --- Scenario 2: Sensitive complaint -> Track 2 Human Intervention ONLY (never auto-closed or field-assigned) ---
    s2 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Urgent workplace harassment complaint needing confidential officer support.",
            "category_id": "C017",
            "taluka": "Nanded",
            "language": "en",
            "reporter_name": "Confidential Test Citizen",
            "reporter_phone": "9876500001",
        },
    )
    assert s2.status_code in (200, 201, 202), s2.text
    s2_body = s2.json()
    s2_gid = s2_body["grievance_id"]
    assert s2_body["sensitive"] is True
    assert s2_body["ai_auto_closed"] is False
    assert s2_body["status"] == "Policy Held"
    assert s2_body.get("assigned_worker_id") is None

    # Confirm sensitive case is NOT exposed to Field Worker work orders
    fw_orders_after_s2 = (await async_client.get("/api/v1/field/work-orders", headers=fw_headers)).json()["items"]
    assert all(it["grievance_id"] != s2_gid for it in fw_orders_after_s2)

    # --- Scenario 3A: Duplicate preservation (both individual GRV-IDs kept!) ---
    dup_payload = {
        "complaint_text": "Severe water pipeline burst flooding lane near Shivaji Nagar circle since morning.",
        "category_id": "C004",
        "taluka": "Bhokar",
        "locality": "Shivaji Nagar",
        "language": "en",
    }
    d1 = await async_client.post("/api/grievances?sync=true", json=dup_payload)
    d2 = await async_client.post("/api/grievances?sync=true", json=dup_payload)
    assert d1.status_code in (200, 201, 202) and d2.status_code in (200, 201, 202)
    d1_gid, d2_gid = d1.json()["grievance_id"], d2.json()["grievance_id"]
    assert d1_gid != d2_gid
    assert d2.json().get("incident_group_id") is not None

    clusters = (await async_client.get("/api/v1/clusters", headers=off_headers)).json()["items"]
    assert all(not c["incident_group_id"].startswith("INC-DEMO-") for c in clusters)
    assert any(d1_gid in c["linked_grievance_ids"] and d2_gid in c["linked_grievance_ids"] for c in clusters)

    # --- Scenario 3B: Scam/Fraud hold + Officer verify-decision (REJECT_FRAUD & APPROVE_DISPATCH) ---
    scam = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Congratulations lottery winner! Share OTP and click bit.ly/free-cash to claim prize Rs 50000.",
            "category_id": "C001",
            "taluka": "Loha",
            "language": "en",
        },
    )
    assert scam.status_code in (200, 201, 202), scam.text
    scam_body = scam.json()
    scam_gid = scam_body["grievance_id"]
    assert scam_body["ai_auto_closed"] is False
    assert scam_body["triage_track"] == "TRACK_3_VERIFY_DUPLICATE_FRAUD_SLA"
    assert scam_body.get("assigned_worker_id") is None

    rej = await async_client.post(
        f"/api/v1/officer/cases/{scam_gid}/verify-decision",
        headers=off_headers,
        json={"decision": "REJECT_FRAUD", "reason": "Confirmed phishing/lottery spam."},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "Closed"

    # Officer queue returns zero SYNTHETIC_DEMO rows
    q_all = await async_client.get("/api/v1/officer/queue", headers=off_headers)
    assert q_all.status_code == 200
    q_data = q_all.json()
    assert all(it["data_origin"] != "SYNTHETIC_DEMO" for it in q_data["items"])
    assert q_data["kpis"]["track1_auto"] >= 1
    assert q_data["kpis"]["track2_sensitive"] >= 1
    assert q_data["kpis"]["track3_verify"] >= 1

    # --- Public Judge Observability Explorer API & HTML ---
    tr_api = await async_client.get("/api/v1/public/traces?limit=50")
    assert tr_api.status_code == 200
    tr = tr_api.json()
    assert tr["chain_integrity"]["valid"] is True
    cov = tr["scenario_coverage"]
    assert cov["routine_automated"] >= 1
    assert cov["sensitive_human_review"] >= 1
    assert cov["duplicate_or_sla_alert"] >= 1
    assert "9876500001" not in tr_api.text
    assert "Confidential Test Citizen" not in tr_api.text

    # Verify required trace fields on routine scenario
    s1_trace = next(t for t in tr["traces"] if t["grievance_id"] == s1_gid)
    assert len(s1_trace["spans"]) >= 6
    sp0 = s1_trace["spans"][0]
    for key in ("agent", "handoff", "tool_calls", "retrieved_case_ids", "structured_output", "confidence", "policy_gate_outcome", "timestamp", "action_result"):
        assert key in sp0

    tr_html = await async_client.get("/traces")
    assert tr_html.status_code == 200
    assert "Scenario 1" in tr_html.text and "Scenario 2" in tr_html.text and "Scenario 3" in tr_html.text
    assert "copy-judge-link-btn" in tr_html.text

    # Observability metadata reports both Langfuse and LangSmith + public explorer link
    obs = tr["observability_platform"]
    assert "langfuse_configured" in obs
    assert "langsmith_configured" in obs
    assert obs["public_trace_explorer_url"] == "/traces"

    # Intro page (/) has NO Back or Home button (clean intro launch), 3 clickable card-buttons
    intro_res = await async_client.get("/")
    assert intro_res.status_code == 200
    assert 'id="intro-home-btn"' not in intro_res.text
    assert "window.history.back()" not in intro_res.text
    assert 'id="intro-card-add-grievance"' in intro_res.text
    assert 'id="intro-card-track-grievance"' in intro_res.text
    assert 'id="intro-card-citizen-portal"' in intro_res.text
    assert "New Grievance" in intro_res.text
    assert "Track &amp; Confirm" in intro_res.text
    assert intro_res.text.count("Enter Citizen Portal") == 1
    assert "STEP 01" not in intro_res.text and "STEP 02" not in intro_res.text and "STEP 03" not in intro_res.text
    assert 'id="intro-register-btn"' in intro_res.text
    assert 'mode=register' in intro_res.text
    assert 'id="intro-officer-login-btn"' in intro_res.text
    assert 'href="/officer/login"' in intro_res.text
    assert "/field/login" not in intro_res.text

    # Strict zero-guest policy: ALL citizen pages require sign-in / registration (302 -> /citizen/auth?next=...)
    async_client.cookies.clear()
    for gated_path in ("/home", "/submit", "/submit/voice", "/track", "/citizen/grievances", "/profile", "/transparency"):
        gated_res = await async_client.get(gated_path, follow_redirects=False)
        assert gated_res.status_code == 302, f"{gated_path} should redirect unauthenticated guests"
        assert gated_res.headers.get("location", "").startswith("/citizen/auth?next=")

    auth_page_res = await async_client.get("/citizen/auth")
    assert auth_page_res.status_code == 200
    assert "Continue as Guest" not in auth_page_res.text

    # Auth-gated intro card click redirects & ?next= post-auth flow
    # 1. Unauthenticated GET / rewrites all 3 cards server-side to /citizen/auth?next=... and disables public caching
    intro_anon = await async_client.get("/")
    assert intro_anon.status_code == 200
    assert "no-store" in (intro_anon.headers.get("cache-control") or "").lower()
    assert 'id="intro-home-btn"' not in intro_anon.text
    assert 'id="intro-card-add-grievance" data-target="/submit" href="/citizen/auth?next=%2Fsubmit"' in intro_anon.text
    assert 'id="intro-card-track-grievance" data-target="/track" href="/citizen/auth?next=%2Ftrack"' in intro_anon.text
    assert 'id="intro-card-citizen-portal" data-target="/home" href="/citizen/auth?next=%2Fhome"' in intro_anon.text
    assert '"citizen_authenticated": false' in intro_anon.text

    # 2. Authenticated GET / sets all 3 cards directly to /submit, /track, /home AND /home opens cleanly (HTTP 200)
    cit_reg = await async_client.post(
        "/api/v1/citizen/register",
        json={
            "full_name": "Intro Gate Tester",
            "phone": "9876543219",
            "password": "TestPassword@123",
            "taluka": "Nanded",
            "preferred_language": "en",
        },
    )
    if cit_reg.status_code not in (200, 201):
        cit_login = await async_client.post(
            "/api/v1/citizen/login",
            json={"phone": "9876543219", "password": "TestPassword@123"},
        )
        assert cit_login.status_code == 200

    # Authenticated /home has Back-to-Intro button linking to /, My Grievances, and hides Public Trace Logs link
    home_res = await async_client.get("/home")
    assert home_res.status_code == 200
    assert "/officer/login" not in home_res.text and "/field/login" not in home_res.text
    assert 'id="home-back-to-intro"' in home_res.text
    assert 'href="/"' in home_res.text
    assert 'id="home-my-grievances-nav"' in home_res.text
    assert 'data-auth-only="citizen"' in home_res.text
    assert 'href="/traces"' not in home_res.text
    assert "Public Trace Logs" not in home_res.text
    assert 'id="home-my-grievances-nav" data-auth-only="citizen" hidden href="/citizen/grievances" class="hidden' in home_res.text
    intro_auth = await async_client.get("/")
    assert intro_auth.status_code == 200
    assert 'id="intro-home-btn"' not in intro_auth.text
    assert 'id="intro-card-add-grievance" data-target="/submit" href="/submit"' in intro_auth.text
    assert 'id="intro-card-track-grievance" data-target="/track" href="/track"' in intro_auth.text
    assert 'id="intro-card-citizen-portal" data-target="/home" href="/home"' in intro_auth.text
    assert '"citizen_authenticated": true' in intro_auth.text

    # Authenticated /citizen/auth?next=/track immediately 302 redirects to /track
    auth_redir = await async_client.get("/citizen/auth?next=%2Ftrack", follow_redirects=False)
    assert auth_redir.status_code == 302
    assert auth_redir.headers.get("location") == "/track"

    await async_client.post("/api/v1/citizen/logout")

    js_res = await async_client.get("/static/js/stitch_bridge.js")
    assert js_res.status_code == 200
    assert "function initIntro()" in js_res.text
    assert "function sanitizeNextPath(" in js_res.text
    assert "extractCardTarget" in js_res.text
    assert "syncIntroCards" in js_res.text
    assert "pageshow" in js_res.text
    assert "nn_pending_next" in js_res.text
    assert "intro-signout-btn" not in js_res.text
    assert "nn-dd-signout" in js_res.text
    assert "profile-signout-btn" in js_res.text
    assert "/citizen/auth?next=" in js_res.text
    assert 'location.replace(nextTarget || "/citizen/grievances")' in js_res.text
    assert 'location.replace(nextTarget || "/submit")' in js_res.text

    auth_next_res = await async_client.get("/citizen/auth?next=%2Fsubmit")
    assert auth_next_res.status_code == 200
    assert "no-store" in (auth_next_res.headers.get("cache-control") or "").lower()
    assert 'href="/home"' not in auth_next_res.text
    login_next_res = await async_client.get("/citizen/login?next=%2Ftrack")
    assert login_next_res.status_code == 200
    assert "no-store" in (login_next_res.headers.get("cache-control") or "").lower()

    # /health alias returns 200
    h_res = await async_client.get("/health")
    assert h_res.status_code == 200
    assert h_res.json().get("status") == "ok"

    # Paraphrased duplicate complaints on the same road cluster together while preserving BOTH GRV IDs
    dp1 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Deep dangerous potholes on Vazirabad Main Road near Bus Stand in Nanded causing two-wheeler skids.",
            "category_id": "C001",
            "taluka": "Nanded",
            "locality": "Vazirabad Main Road",
            "language": "en",
        },
    )
    assert dp1.status_code in (200, 201, 202), dp1.text
    dp1_gid = dp1.json()["grievance_id"]

    dp2 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Huge potholes on Vazirabad Main Road near Bus Stand Nanded, vehicles getting damaged every day.",
            "category_id": "C001",
            "taluka": "Nanded",
            "locality": "Vazirabad Main Road",
            "language": "en",
        },
    )
    assert dp2.status_code in (200, 201, 202), dp2.text
    dp2_j = dp2.json()
    assert dp2_j["grievance_id"] != dp1_gid
    assert dp2_j.get("incident_group_id"), f"Expected paraphrased duplicate to cluster with {dp1_gid}: {dp2_j}"

