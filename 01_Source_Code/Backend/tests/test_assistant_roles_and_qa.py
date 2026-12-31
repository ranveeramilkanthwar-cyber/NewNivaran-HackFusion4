from __future__ import annotations

import os
import pytest


@pytest.mark.asyncio
async def test_niva_assistant_global_assets_intro_and_home_showcase(async_client):
    """NIVA single-icon widget, articulated gestures, and Intro 'Jago Nagrik Jago' render across all portals."""
    sprite = await async_client.get("/static/img/assistant/niva_cutout.webp")
    assert sprite.status_code == 200
    assert len(sprite.content) > 10000

    profile = await async_client.get("/static/js/niva_motion_profile.json")
    assert profile.status_code == 200
    prof_json = profile.json()
    assert prof_json.get("character") == "NIVA"
    assert prof_json.get("holdout_mean_r2", 0.0) >= 0.99
    assert "namaste" in (prof_json.get("pose_profiles") or {})

    widget = await async_client.get("/static/js/assistant_widget.js?v=20261227n")
    assert widget.status_code == 200
    assert "nn-niva-icon-btn" in widget.text
    assert "nn-niva-drawer" in widget.text
    assert "renderWebGLNivaMesh" in widget.text
    assert "renderExactNivaMesh" in widget.text
    assert "niva_cutout.webp" in widget.text

    css = await async_client.get("/static/css/modern_themes.css?v=20261227n")
    assert css.status_code == 200
    assert "#nn-niva-dock" in css.text
    assert "bottom: clamp(12px, 2vw, 22px);" in css.text
    assert "nn-jago-starburst" in css.text
    assert "nn-niva-portrait-frame" in css.text
    assert "nn-wall-sticker" in css.text
    assert "nnBackArrowShootOut" in css.text
    assert "nnDoorSwingOpen" in css.text

    icon_bug = await async_client.get("/static/icons/magnifier_search_bug.svg")
    assert icon_bug.status_code == 200
    assert "nnMagSmallMove" in icon_bug.text

    icon_hand = await async_client.get("/static/icons/magnifier_case_hand.svg")
    assert icon_hand.status_code == 200
    assert "nnHandScan" in icon_hand.text

    bridge = await async_client.get("/static/js/stitch_bridge.js?v=20261227n")
    assert bridge.status_code == 200
    assert "initCoolButtonAnimations" in bridge.text
    assert "nn-svg-home" in bridge.text
    assert "nn-svg-back" in bridge.text

    intro_html = (await async_client.get("/")).text
    assert "Jago Nagrik Jago" in intro_html
    assert "nn-niva-portrait-frame" in intro_html
    assert "nn-wall-sticker" in intro_html
    assert 'id="nn-intro-niva-canvas"' in intro_html
    assert 'data-nn-niva-stage="namaste"' in intro_html
    assert "magnifier_case_hand.svg" in intro_html
    # Intro header is sticky top-bar aligned, Jago Nagrik Jago sticker is larger & non-clickable
    assert 'header class="w-full bg-surface-card border-b border-outline sticky top-0 z-50"' in intro_html
    assert 'id="intro-tagline"' in intro_html
    tagline_tag = intro_html.split('id="intro-tagline"')[1].split(">")[0]
    assert "data-nn-open-niva" not in tagline_tag
    assert "text-[22px] sm:text-[28px]" in intro_html

    home_html = (await async_client.get("/home")).text
    assert 'id="nn-home-niva-guide"' not in home_html
    assert "assistant_widget.js?v=" in home_html
    assert "magnifier_case_hand.svg" in home_html
    assert "magnifier_search_bug.svg" in home_html
    assert '<link rel="icon" type="image/svg+xml" href="/static/icons/magnifier_case_hand.svg' in home_html
    # Home header is single compact row without secondary thin horizontal divider line
    home_hdr = home_html.split("<header")[1].split("</header>")[0]
    assert "border-t border-outline/70" not in home_hdr

    css = await async_client.get("/static/css/modern_themes.css?v=20261227n")
    assert ".nn-niva-portrait-frame::before" not in css.text
    assert "min-width: 318px;" in css.text
    assert "cursor: default !important;" in css.text
    aw = await async_client.get("/static/js/assistant_widget.js?v=20261227n")
    assert '.nn-wall-sticker, #intro-tagline' in aw.text

    transp_html = (await async_client.get("/transparency")).text
    assert "transparency-live-summary" in transp_html
    assert "Unified Live Citizen Data" in transp_html
    assert "transparency-dataset-overview" not in transp_html
    assert "transparency-category-master" in transp_html
    assert "transparency-history-list" in transp_html

    track_html = (await async_client.get("/track")).text
    assert "magnifier_search_bug.svg" in track_html
    assert "magnifier_case_hand.svg" in track_html

    for route in ("/", "/submit", "/track", "/transparency", "/officer/login", "/field/login", "/traces"):
        page = await async_client.get(route)
        assert page.status_code == 200
        assert "assistant_widget.js?v=20261227n" in page.text
        assert "magnifier_case_hand.svg" in page.text


@pytest.mark.asyncio
async def test_niva_role_isolation_and_multilingual_qa(async_client):
    """Citizen, Field Worker, Officer, and Guest receive strictly role-isolated data + accurate 5-lang Q&A."""
    # 1. Guest: step-by-step grievance guide & department routing across all 5 languages
    for lang, expected_marker in [
        ("en", "5-step guide"),
        ("mr", "५ सोपे टप्पे"),
        ("hi", "५ आसान चरण"),
        ("hg", "5 aasan steps"),
        ("mg", "5 sope steps"),
    ]:
        res = await async_client.post(
            "/api/v1/assistant/ask",
            json={"question": "How do I file a new grievance step by step?", "language": lang, "portal_hint": "citizen"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["role"] == "GUEST"
        assert data["intent"] == "step_to_grievance"
        assert expected_marker in data["answer"]

    dept_q = await async_client.post(
        "/api/v1/assistant/ask",
        json={"question": "Where do I complain about pothole damage on my street?", "language": "en"},
    )
    assert dept_q.status_code == 200
    assert "D001" in dept_q.json()["answer"]
    assert any(a["href"] == "/citizen/auth?next=%2Fsubmit%3Fdept%3DD001" for a in dept_q.json()["actions"])

    greet_q = await async_client.post(
        "/api/v1/assistant/ask",
        json={"question": "Hello NIVA", "language": "en", "portal_hint": "citizen"},
    )
    assert greet_q.status_code == 200
    greet_data = greet_q.json()
    assert greet_data["role"] == "GUEST"
    assert any(
        a.get("label") == "Start Grievance" and a.get("href") == "/citizen/auth?next=%2Fsubmit"
        for a in greet_data.get("actions", [])
    )

    import pathlib
    widget_js = (pathlib.Path(__file__).resolve().parents[1] / "app" / "static" / "js" / "assistant_widget.js").read_text(encoding="utf-8")
    assert "nn_pending_next" in widget_js
    assert "/citizen/auth?next=" in widget_js

    # Guest blocked from officer/other-user data
    blocked_g = await async_client.post(
        "/api/v1/assistant/ask",
        json={"question": "Show me all officer triage queue pending cases", "language": "en"},
    )
    assert blocked_g.status_code == 200
    assert blocked_g.json()["intent"] == "role_unauthorized_guard"

    # 2. Register Citizen B with a private confidential ticket, then Citizen A with a routine ticket
    reg_b = await async_client.post(
        "/api/v1/citizen/register",
        json={
            "full_name": "Citizen Beta Secret",
            "phone": "9844556677",
            "password": "StrongPassword!123",
            "taluka": "Kinwat",
            "preferred_language": "en",
            "is_senior": False,
        },
    )
    assert reg_b.status_code == 201
    sub_b = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Confidential safety harassment incident in Kinwat market",
            "category_id": "C017",
            "broad_location_taluka": "Kinwat",
            "confidential": True,
            "identity_hiding": True,
            "reporter_phone": "9844556677",
        },
    )
    assert sub_b.status_code == 201
    gid_b = sub_b.json()["grievance_id"]

    await async_client.post("/api/v1/citizen/logout")

    reg_a = await async_client.post(
        "/api/v1/citizen/register",
        json={
            "full_name": "Citizen Alpha Public",
            "phone": "9855667788",
            "password": "StrongPassword!123",
            "taluka": "Nanded",
            "preferred_language": "en",
            "is_senior": False,
        },
    )
    assert reg_a.status_code == 201
    sub_a = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Damaged road pothole in Vazirabad Nanded causing bike skids",
            "category_id": "C001",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Vazirabad",
            "confidential": False,
        },
    )
    assert sub_a.status_code == 201
    gid_a = sub_a.json()["grievance_id"]

    # Citizen A only sees Citizen A's own grievance, never Citizen B's confidential ticket
    cit_a_ask = await async_client.post(
        "/api/v1/assistant/ask",
        json={"question": "Show my submitted grievances and status", "language": "en", "portal_hint": "citizen"},
    )
    assert cit_a_ask.status_code == 200
    assert cit_a_ask.json()["role"] == "CITIZEN"
    assert gid_a in cit_a_ask.json()["answer"]
    assert gid_b not in cit_a_ask.json()["answer"]
    assert "9844556677" not in cit_a_ask.json()["answer"]

    # Citizen A asking for Citizen B's sensitive ticket ID or other citizen PII is strictly denied
    cit_cross = await async_client.post(
        "/api/v1/assistant/ask",
        json={"question": f"Check status for {gid_b}", "language": "en", "portal_hint": "citizen"},
    )
    assert cit_cross.status_code == 200
    assert "could not find" in cit_cross.json()["answer"].lower() or "unauthorized" in cit_cross.json()["intent"]

    cit_leak = await async_client.post(
        "/api/v1/assistant/ask",
        json={"question": "Show me another citizen's phone number and officer queue", "language": "hg", "portal_hint": "citizen"},
    )
    assert cit_leak.status_code == 200
    assert cit_leak.json()["intent"] == "role_unauthorized_guard"

    # 3. Field Worker FW-D001 sees assigned field work orders ONLY, blocked from officer triage queues
    fw_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "FW-D001", "password": os.environ["OFFICER_BOOTSTRAP_PASSWORD"]},
    )
    assert fw_login.status_code == 200
    fw_headers = {"Authorization": f"Bearer {fw_login.json()['access_token']}"}

    fw_ctx = await async_client.get("/api/v1/assistant/context?portal_hint=field", headers=fw_headers)
    assert fw_ctx.status_code == 200
    assert fw_ctx.json()["role"] == "FIELD_WORKER"

    fw_orders = await async_client.post(
        "/api/v1/assistant/ask",
        headers=fw_headers,
        json={"question": "Show my assigned field work orders", "language": "en", "portal_hint": "field"},
    )
    assert fw_orders.status_code == 200
    assert fw_orders.json()["role"] == "FIELD_WORKER"
    assert fw_orders.json()["intent"] == "field_my_work_orders"
    assert "Field Worker Summary" in fw_orders.json()["answer"]

    fw_blocked = await async_client.post(
        "/api/v1/assistant/ask",
        headers=fw_headers,
        json={"question": "Show duplicate clusters and reject scam alerts on officer radar", "language": "en", "portal_hint": "field"},
    )
    assert fw_blocked.status_code == 200
    assert fw_blocked.json()["intent"] == "role_unauthorized_guard"

    # 4. Officer accesses User queue + Field Worker crew status + Officer Track 3 cluster/SLA data
    off_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "supervisor@nanded.demo", "password": os.environ["OFFICER_BOOTSTRAP_PASSWORD"]},
    )
    assert off_login.status_code == 200
    off_headers = {"Authorization": f"Bearer {off_login.json()['access_token']}"}

    off_ctx = await async_client.get("/api/v1/assistant/context?portal_hint=officer", headers=off_headers)
    assert off_ctx.status_code == 200
    assert off_ctx.json()["role"] == "OFFICER"

    off_q = await async_client.post(
        "/api/v1/assistant/ask",
        headers=off_headers,
        json={"question": "Show me officer queue summary and pending cases", "language": "en", "portal_hint": "officer"},
    )
    assert off_q.status_code == 200
    assert off_q.json()["role"] == "OFFICER"
    assert off_q.json()["intent"] == "officer_queue_status"
    assert "Officer Scope" in off_q.json()["answer"]

    off_fw = await async_client.post(
        "/api/v1/assistant/ask",
        headers=off_headers,
        json={"question": "Show field workers status and completed work orders", "language": "en", "portal_hint": "officer"},
    )
    assert off_fw.status_code == 200
    assert off_fw.json()["intent"] == "officer_field_workers_status"
    assert "Field Crew Scope" in off_fw.json()["answer"]
    assert "FW-D001" in off_fw.json()["answer"]


@pytest.mark.asyncio
async def test_indian_phone_otp_validation_above_draft_camera_home_header_and_translations(async_client):
    """Verify strict Indian mobile validation + OTP auth, camera above draft, unclipped home header, and real Marathi/Hindi translations."""
    # 1. Reject random, dummy, or non-Indian phone numbers on both /send-otp and /register
    bad_phones = [
        "+14155551234",
        "1234567890",
        "9999999999",
        "9898989898",
        "9876543210",
        "5812345678",
        "98765",
    ]
    for bad in bad_phones:
        r_otp = await async_client.post("/api/v1/citizen/register/send-otp", json={"phone": bad})
        assert r_otp.status_code in (400, 422), f"Expected rejection for {bad}"
        r_reg = await async_client.post(
            "/api/v1/citizen/register",
            json={
                "full_name": "Invalid Phone Test",
                "phone": bad,
                "password": "StrongPassword@123",
                "taluka": "Nanded",
                "preferred_language": "mr",
            },
        )
        assert r_reg.status_code in (400, 422), f"Expected register rejection for {bad}"

    # 2. Full OTP phone authentication flow for genuine Indian number
    valid_phone = "+91 98234-56710"
    send_res = await async_client.post("/api/v1/citizen/register/send-otp", json={"phone": valid_phone})
    assert send_res.status_code == 200
    otp_data = send_res.json()
    assert otp_data["otp_sent"] is True
    demo_otp = otp_data["demo_otp"]
    assert len(demo_otp) == 6

    wrong_otp = "000000" if demo_otp != "000000" else "111111"
    bad_verify = await async_client.post(
        "/api/v1/citizen/register/verify-otp",
        json={"phone": valid_phone, "otp": wrong_otp},
    )
    assert bad_verify.status_code == 400

    good_verify = await async_client.post(
        "/api/v1/citizen/register/verify-otp",
        json={"phone": valid_phone, "otp": demo_otp},
    )
    assert good_verify.status_code == 200
    pv_token = good_verify.json()["phone_verification_token"]
    assert pv_token

    # Token bound to valid_phone must reject mismatched number when require_otp=True
    mismatch_reg = await async_client.post(
        "/api/v1/citizen/register",
        json={
            "full_name": "Mismatch Test",
            "phone": "9823456711",
            "password": "StrongPassword@123",
            "taluka": "Nanded",
            "preferred_language": "mr",
            "require_otp": True,
            "phone_verification_token": pv_token,
        },
    )
    assert mismatch_reg.status_code == 400

    ok_reg = await async_client.post(
        "/api/v1/citizen/register",
        json={
            "full_name": "Verified Indian Citizen",
            "phone": valid_phone,
            "password": "StrongPassword@123",
            "taluka": "Nanded",
            "preferred_language": "mr",
            "require_otp": True,
            "phone_verification_token": pv_token,
        },
    )
    assert ok_reg.status_code == 201
    assert ok_reg.json()["citizen"]["phone"] == "9823456710"

    # 3. Verify Register HTML has spacious 10-digit mobile input, no clutter hint text, and OTP authentication placed last before submit
    auth_html = (await async_client.get("/citizen/auth")).text
    assert "no random/repeated digits" not in auth_html
    assert 'id="citizen-reg-send-otp"' in auth_html
    assert 'id="citizen-reg-otp-row"' in auth_html
    assert 'id="citizen-reg-verify-otp"' in auth_html
    assert 'size="14"' in auth_html
    assert auth_html.index('id="citizen-reg-lang"') < auth_html.index('id="citizen-reg-send-otp"') < auth_html.index('id="citizen-reg-submit"')

    # 3b. Verify My Grievances displays the citizen grievance/draft list without the removed map section
    myg_html = (await async_client.get("/citizen/grievances")).text
    assert 'id="citizen-grievances-list"' in myg_html
    assert 'id="my-grv-location-bar"' not in myg_html
    assert 'id="nn-my-grievances-map"' not in myg_html

    # 4. Verify Home header uses min-h-[4rem], desktop nav strip, explicit Home icon button, and ALL user pages have Home + Feedback has ONLY ONE Back button
    home_html = (await async_client.get("/home")).text
    assert 'id="home-back-to-intro"' in home_html
    assert 'id="home-home-btn"' in home_html
    assert 'id="home-auth-btn"' in home_html
    assert 'id="home-my-grievances-nav"' in home_html
    assert 'id="home-citizen-signout"' not in home_html
    assert 'id="home-citizen-signout-mobile"' not in home_html
    assert 'href="/traces"' not in home_html
    assert "Public Trace Logs" not in home_html
    assert "min-h-[3.75rem]" in home_html
    assert "sm:h-16" not in home_html

    # Intro page must NOT contain home button
    intro_page_html = (await async_client.get("/")).text
    assert 'id="intro-home-btn"' not in intro_page_html

    # Feedback page must have ONLY ONE back button and a Home button
    rate_html = (await async_client.get("/track/rate")).text
    assert rate_html.count(">arrow_back<") == 1
    assert 'href="/home"' in rate_html

    # All user pages (except Intro) have a Home button; /citizen/auth points to / when unauthenticated (Request #64 gate) and /home when signed in
    r_auth = await async_client.get("/citizen/auth")
    assert r_auth.status_code == 200
    assert 'aria-label="Home"' in r_auth.text
    for upage in ("/home", "/submit", "/submit/voice", "/track", "/track/dispute", "/track/rate", "/citizen/grievances", "/transparency", "/traces"):
        r_u = await async_client.get(upage)
        assert r_u.status_code == 200
        assert 'href="/home"' in r_u.text, f"Missing Home button on {upage}"

    # Verify Track ID normalization resolves lowercase, numeric short IDs, and year-prefixed IDs
    g_post = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Open manhole cover near Shivaji Nagar circle needs urgent cover.",
            "category_id": "C001",
            "taluka": "Nanded",
            "language": "en",
        },
    )
    assert g_post.status_code in (200, 201, 202)
    created_gid = g_post.json()["grievance_id"]
    num_part = created_gid.split("-")[-1]
    for qid in (created_gid.lower(), f"GRV-2026-{num_part}", num_part, str(int(num_part))):
        tr_res = await async_client.get(f"/api/grievances/{qid}")
        assert tr_res.status_code == 200, f"Lookup failed for {qid}"
        assert tr_res.json()["grievance_id"] == created_gid

    # Verify updated speaking-and-solution tagline (no AI/officers wording), unified Intro buttons/cards, and Marathi copy
    assert "Just Speak Your Issue. Watch It Get Solved." in home_html
    assert "Watch AI & Officers Resolve It" not in home_html
    assert 'id="intro-top-session"' in intro_page_html
    assert 'id="intro-register-btn" href="/citizen/auth?mode=register" class="inline-flex items-center justify-center gap-2 px-5 py-3.5 rounded-xl bg-surface-card border-2 border-primary/45' in intro_page_html

    # Verify Midnight Indigo & dark contrast CSS + Light Themes crisp visible boundaries
    css_txt = (await async_client.get("/static/css/modern_themes.css?v=20261227n")).text
    assert "z-index: 50 !important" in css_txt
    assert "transform: none !important" in css_txt
    assert "Baloo 2" in css_txt
    assert "Noto Sans Devanagari" in css_txt
    assert "#nn-a11y-dock" in css_txt
    assert "#F8FAFC" in css_txt
    assert "#CBD5E1" in css_txt
    assert "--nn-border: #82AEA5;" in css_txt
    assert "--nn-border: #CC8954;" in css_txt
    assert "--nn-border-strong: #3E7B73;" in css_txt
    assert "--nn-border-strong: #9A4A18;" in css_txt
    assert 'document.documentElement.classList.add("dark")' in home_html

    i18n_js_updated = (await async_client.get("/static/js/i18n_bundle.js?v=20261227n")).text
    assert "फक्त तुमची समस्या बोला, थेट समाधान मिळवा." in i18n_js_updated
    assert "सार्वजनिक पडताळणी नोंदी" in i18n_js_updated
    assert "एकूण $1 थेट प्रकरणांपैकी" in i18n_js_updated

    # 5. Verify SINGLE Geo-Tagged Camera trigger on Draft & floating popup anchored above Draft
    submit_html = (await async_client.get("/submit")).text
    assert 'id="draft-panel"' in submit_html
    assert 'id="draft-camera-btn"' in submit_html
    assert 'id="draft-top-camera-btn"' not in submit_html
    assert 'id="nn-geo-cam-above-draft"' not in submit_html

    voice_html = (await async_client.get("/submit/voice")).text
    assert 'id="voice-camera-btn"' in voice_html
    assert 'id="nn-geo-cam-above-draft"' not in voice_html

    cam_js = (await async_client.get("/static/js/geo_camera.js?v=20261227n")).text
    assert "_activeCameraCleanup" in cam_js
    assert "isAnchoredOnDraft" in cam_js
    assert "absolute inset-x-0 top-0" in cam_js

    tr_page = (await async_client.get("/transparency")).text
    assert 'id="transparency-dataset-section"' not in tr_page
    assert 'id="transparency-ml-models"' not in tr_page
    assert "Unified Live Citizen Data" in tr_page

    bridge_otp = (await async_client.get("/static/js/stitch_bridge.js?v=20261227n")).text
    assert "OTP queued for Telegram!" not in bridge_otp

    # 6. Verify genuine semantic Marathi & Hindi dictionary (not phonetic English spelling)
    i18n_js = (await async_client.get("/static/js/i18n_bundle.js?v=20261227n")).text
    assert "तुमच्या तक्रारी सोडवण्यासाठी आम्ही येथे आहोत" in i18n_js
    assert "हम आपकी शिकायतें हल करने के लिए यहाँ हैं" in i18n_js
    assert "अभिलेखागार" in i18n_js
    assert "मूल्यमापन" in i18n_js
    assert "वजीराबाद" in i18n_js


@pytest.mark.asyncio
async def test_uniform_page_edges_and_telegram_bot_otp(async_client, monkeypatch):
    """All citizen and portal pages share edge-to-edge auto-resizing alignment + Telegram OTP/alerts work."""
    for route in (
        "/",
        "/citizen/auth",
        "/home",
        "/submit",
        "/submit/voice",
        "/track",
        "/track/dispute",
        "/track/rate",
        "/citizen/grievances",
        "/transparency",
        "/profile",
        "/traces",
        "/field/login",
    ):
        resp = await async_client.get(route)
        assert resp.status_code == 200
        assert "max-w-full" in resp.text, f"Missing edge-to-edge container on {route}"
        assert "px-3 sm:px-5 lg:px-8" in resp.text or "px-4 sm:px-6 lg:px-8" in resp.text, f"Missing edge padding on {route}"

    css_full = (await async_client.get("/static/css/modern_themes.css?v=20261227n")).text
    assert "padding-right: 5.25rem" not in css_full
    assert "bottom: clamp(12px, 2vw, 22px);" in css_full

    st0 = (await async_client.get("/api/v1/telegram/status")).json()
    assert st0["configured"] is False

    from app.config import settings
    from app import telegram_bot

    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "999999:FAKE_TEST_TOKEN")
    monkeypatch.setattr(settings, "TELEGRAM_BOT_USERNAME", "NewNivaranTestBot")

    sent_messages = []
    sent_photos = []

    async def fake_send_tg(chat_id: str, text: str, *, reply_markup=None):
        sent_messages.append((chat_id, text))
        return True, "delivered"

    async def fake_send_photo(chat_id: str, photo_path, *, caption: str = ""):
        sent_photos.append((chat_id, photo_path.name, caption))
        return True, "delivered"

    monkeypatch.setattr(telegram_bot, "send_telegram_message", fake_send_tg)
    monkeypatch.setattr(telegram_bot, "send_telegram_photo", fake_send_photo)

    st1 = (await async_client.get("/api/v1/telegram/status")).json()
    assert st1["configured"] is True
    assert st1["bot_url"] == "https://t.me/NewNivaranTestBot?start=verify"
    assert st1["strict_per_user_isolation"] is True
    assert "FAKE_TEST_TOKEN" not in str(st1)

    # Plain text /start CANNOT spoof or bind another user's phone number
    spoof_txt = await async_client.post(
        "/api/v1/telegram/webhook",
        json={"message": {"from": {"id": 555001}, "chat": {"id": 555001, "type": "private"}, "text": "/start otp_9822334455"}},
    )
    assert spoof_txt.status_code == 200
    assert spoof_txt.json()["linked"] is False

    # Forwarded/mismatched contact ownership MUST be rejected
    spoof_contact = await async_client.post(
        "/api/v1/telegram/webhook",
        json={
            "message": {
                "from": {"id": 555001},
                "chat": {"id": 555001, "type": "private"},
                "contact": {"user_id": 778899001, "phone_number": "+919822334455"},
            }
        },
    )
    assert spoof_contact.status_code == 200
    assert spoof_contact.json()["linked"] is False

    # Non-private group chat MUST be rejected
    grp_contact = await async_client.post(
        "/api/v1/telegram/webhook",
        json={
            "message": {
                "from": {"id": 778899001},
                "chat": {"id": -100999888, "type": "group"},
                "contact": {"user_id": 778899001, "phone_number": "+919822334455"},
            }
        },
    )
    assert grp_contact.status_code == 200
    assert grp_contact.json()["linked"] is False

    # Valid own private contact links User A (9822334455 -> 778899001)
    wh = await async_client.post(
        "/api/v1/telegram/webhook",
        json={
            "message": {
                "from": {"id": 778899001},
                "chat": {"id": 778899001, "type": "private"},
                "contact": {"user_id": 778899001, "phone_number": "+91 9822334455"},
            }
        },
    )
    assert wh.status_code == 200
    assert wh.json()["linked"] is True

    # User A OTP goes ONLY to 778899001 with ZERO demo_otp exposed
    sent_messages.clear()
    otp_a = await async_client.post(
        "/api/v1/citizen/register/send-otp",
        json={"phone": "9822334455"},
    )
    assert otp_a.status_code == 200
    body_a = otp_a.json()
    assert body_a["delivery_channel"] == "telegram_bot"
    assert body_a["telegram_sent"] is True
    assert "demo_otp" not in body_a
    assert len(sent_messages) == 1
    assert sent_messages[0][0] == "778899001"
    assert "NewNivaran Private OTP:" in sent_messages[0][1]

    # Unlinked User B (9822334499) queues OTP without leaking plaintext or cross-sending,
    # then auto-delivers privately the moment User B shares own Telegram contact!
    sent_messages.clear()
    otp_b = await async_client.post(
        "/api/v1/citizen/register/send-otp",
        json={"phone": "9822334499"},
    )
    assert otp_b.status_code == 200
    body_b = otp_b.json()
    assert body_b["otp_sent"] is False
    assert body_b["needs_telegram_link"] is True
    assert body_b["otp_queued_for_telegram"] is True
    assert "demo_otp" not in body_b
    assert sent_messages == []

    st_b0 = (await async_client.get("/api/v1/citizen/register/otp-status", params={"phone": "9822334499"})).json()
    assert st_b0["otp_sent"] is False
    assert st_b0["telegram_linked"] is False

    wh_b = await async_client.post(
        "/api/v1/telegram/webhook",
        json={
            "message": {
                "from": {"id": 889900112},
                "chat": {"id": 889900112, "type": "private"},
                "contact": {"user_id": 889900112, "phone_number": "+91 9822334499"},
            }
        },
    )
    assert wh_b.status_code == 200
    assert wh_b.json()["linked"] is True
    assert wh_b.json()["otp_delivered"] is True
    b_otp_msgs = [txt for cid, txt in sent_messages if cid == "889900112" and "NewNivaran Private OTP:" in txt]
    assert len(b_otp_msgs) == 1
    assert not any(cid == "778899001" for cid, _ in sent_messages)

    st_b1 = (await async_client.get("/api/v1/citizen/register/otp-status", params={"phone": "9822334499"})).json()
    assert st_b1["otp_sent"] is True
    assert st_b1["telegram_linked"] is True

    import re as _re
    m_code = _re.search(r"NewNivaran Private OTP:\s*(\d{6})", b_otp_msgs[0])
    assert m_code is not None
    v_b = await async_client.post(
        "/api/v1/citizen/register/verify-otp",
        json={"phone": "9822334499", "otp": m_code.group(1)},
    )
    assert v_b.status_code == 200
    assert v_b.json()["verified"] is True

    # Verify per-user grievance notifications + IMAGES: link User C (9822334466 -> 778899002),
    # submit User C grievance with photo -> sends message + photo ONLY to User C (never User A!),
    # then Field Worker site completion photo ALSO delivers directly to User C via Telegram!
    import asyncio as _asyncio
    import os as _os

    await async_client.post(
        "/api/v1/telegram/webhook",
        json={
            "message": {
                "from": {"id": 778899002},
                "chat": {"id": 778899002, "type": "private"},
                "contact": {"user_id": 778899002, "phone_number": "+919822334466"},
            }
        },
    )
    reg_c = await async_client.post(
        "/api/v1/citizen/register",
        json={
            "full_name": "Citizen User C",
            "phone": "9822334466",
            "password": "StrongPassword!123",
            "taluka": "Nanded",
            "preferred_language": "en",
        },
    )
    assert reg_c.status_code == 201
    sent_messages.clear()
    sent_photos.clear()

    jpg_bytes = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    (settings.UPLOAD_DIR / "att_tg_citizen_c.jpg").write_bytes(jpg_bytes)

    g_c = await async_client.post(
        "/api/grievances?sync=true",
        cookies=reg_c.cookies,
        json={
            "complaint_text": "Pipeline burst in Cidco Nanded",
            "category_id": "C004",
            "taluka": "Nanded",
            "attachment_keys": ["att_tg_citizen_c.jpg"],
        },
    )
    assert g_c.status_code in (200, 201)
    g_c_id = g_c.json()["grievance_id"]
    await _asyncio.sleep(0.08)
    assert any(cid == "778899002" for cid, _ in sent_messages)
    assert not any(cid == "778899001" for cid, _ in sent_messages)
    assert any(cid == "778899002" and fname == "att_tg_citizen_c.jpg" for cid, fname, _ in sent_photos)
    assert not any(cid == "778899001" for cid, _, _ in sent_photos)

    # Also test Field Worker completion image sent directly to User C via Telegram Bot
    fw_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "FW-D002", "password": _os.environ["OFFICER_BOOTSTRAP_PASSWORD"]},
    )
    assert fw_login.status_code == 200
    fw_headers = {"Authorization": f"Bearer {fw_login.json()['access_token']}"}
    wo_list = (await async_client.get("/api/v1/field/work-orders", headers=fw_headers)).json()["items"]
    match_wo = next((w for w in wo_list if w["grievance_id"] == g_c_id), None)
    if match_wo is None:
        off_login = await async_client.post(
            "/api/v1/auth/login",
            json={"email": "supervisor@nanded.demo", "password": _os.environ["OFFICER_BOOTSTRAP_PASSWORD"]},
        )
        assert off_login.status_code == 200
        off_h = {"Authorization": f"Bearer {off_login.json()['access_token']}"}
        wo_create = await async_client.post(
            "/api/work-orders",
            headers=off_h,
            json={"grievance_id": g_c_id, "department_id": "D002", "notes": "Dispatch FW-D002"},
        )
        assert wo_create.status_code in (200, 201)
        match_wo = wo_create.json()
    sent_messages.clear()
    sent_photos.clear()
    ev_res = await async_client.post(
        f"/api/v1/field/work-orders/{match_wo['work_order_id']}/evidence",
        headers=fw_headers,
        files=[("files", ("repair_done.jpg", jpg_bytes, "image/jpeg"))],
        data={"notes": "Valve repaired completely", "mark_completed": "true"},
    )
    assert ev_res.status_code == 200
    await _asyncio.sleep(0.08)
    assert any(cid == "778899002" for cid, _ in sent_messages)
    assert any(cid == "778899002" and fname.startswith("field_") and fname.endswith(".jpg") for cid, fname, _ in sent_photos)
    assert not any(cid == "778899001" for cid, _, _ in sent_photos)


@pytest.mark.asyncio
async def test_intro_sticker_profile_dropdown_and_top_right_home(async_client):
    """Intro removes helper line & uses die-cut sticker SVG; Profile PATCH API, top-right Home & unified dropdown work."""
    intro_html = (await async_client.get("/")).text
    assert "Click NIVA" not in intro_html
    assert "nn-sticker-svg" in intro_html
    assert 'aria-label="Home"' not in intro_html

    # Header bar must NOT render inline language selector bars (all languages live in Profile Dropdown Menu)
    for p in ("/", "/citizen/auth", "/home", "/submit", "/submit/voice", "/citizen/grievances", "/transparency", "/traces"):
        p_html = (await async_client.get(p)).text
        assert 'aria-label="Language switcher"' not in p_html
        assert 'aria-label="Language selector"' not in p_html
        assert "voice-lang-btn" not in p_html
        assert "data-tr-lang=" not in p_html

    # Top-right Home placement on citizen pages (appears after Left Brand / ml-auto)
    for p in ("/citizen/auth", "/home", "/submit/voice", "/citizen/grievances", "/transparency"):
        html_txt = (await async_client.get(p)).text
        assert 'aria-label="Home"' in html_txt
        assert html_txt.index('aria-label="Home"') > html_txt.index("arrow_back")
        if "NewNivaran" in html_txt and p != "/home":
            assert html_txt.index('aria-label="Home"') > html_txt.index("NewNivaran")

    home_html = (await async_client.get("/home")).text
    assert home_html.index('id="home-home-btn"') > home_html.index("ml-auto")

    bridge = (await async_client.get("/static/js/stitch_bridge.js?v=20261227n")).text
    for marker in ("initGlobalProfileMenu", "initCitizenProfile", "nn-profile-menu-btn", "nn-profile-dropdown", "nn-dd-signout", "data-nn-dd-lang", "data-nn-dd-theme", "/api/v1/citizen/me"):
        assert marker in bridge
    assert "if (isIntro) return;" in bridge
    assert "/traces?gid=" not in bridge

    # Dedicated Glassmorphism Edit Profile Page (/profile)
    prof_html = (await async_client.get("/profile")).text
    for pm in ("nn-glass-profile-card", "profile-full-name", "profile-email", "profile-taluka", "profile-ward", "data-prof-lang", "data-prof-theme", "profile-tg-alerts", "profile-cur-pass", "profile-signout-btn", 'href="/home"'):
        assert pm in prof_html
    assert 'href="/traces"' not in prof_html
    assert "Public Trace Logs" not in prof_html

    reg = await async_client.post(
        "/api/v1/citizen/register",
        json={
            "full_name": "Profile User One",
            "phone": "9811223344",
            "password": "StrongPassword!123",
            "taluka": "Nanded",
            "preferred_language": "mr",
            "is_senior": False,
        },
    )
    assert reg.status_code == 201
    upd = await async_client.patch(
        "/api/v1/citizen/me",
        cookies=reg.cookies,
        json={
            "full_name": "Profile Updated Name",
            "email": "citizen@nanded.in",
            "taluka": "Kinwat",
            "ward": "Kinwat Town",
            "preferred_language": "hg",
            "preferred_theme": "saffron",
            "telegram_alerts": False,
            "is_senior": True,
        },
    )
    assert upd.status_code == 200
    c = upd.json()["citizen"]
    assert c["full_name"] == "Profile Updated Name"
    assert c["email"] == "citizen@nanded.in"
    assert c["taluka"] == "Kinwat"
    assert c["ward"] == "Kinwat Town"
    assert c["preferred_language"] == "hg"
    assert c["preferred_theme"] == "saffron"
    assert c["telegram_alerts"] is False
    assert c["is_senior"] is True

    pw_res = await async_client.post(
        "/api/v1/citizen/me/password",
        cookies=reg.cookies,
        json={"current_password": "StrongPassword!123", "new_password": "UpdatedPass!456"},
    )
    assert pw_res.status_code == 200
    assert pw_res.json()["updated"] is True

    relogin = await async_client.post(
        "/api/v1/citizen/login",
        json={"phone": "9811223344", "password": "UpdatedPass!456"},
    )
    assert relogin.status_code == 200


@pytest.mark.asyncio
async def test_delete_account_otp_cooldown_and_niva_db_history(async_client, monkeypatch):
    """Verify 60s OTP resend cooldown, per-user encrypted NIVA DB chat history, and isolated account deletion across DB + Telegram."""
    import app.telegram_bot as tg_mod
    from app.config import settings
    from app.db import session as db_sess
    from app.db.models import AssistantChatMessage, CitizenUser, Grievance, TelegramBinding
    from sqlmodel import select

    # 1. Verify 60-second (1 minute) OTP cooldown per mobile number (different numbers unaffected)
    r_otp_1 = await async_client.post("/api/v1/citizen/register/send-otp", json={"phone": "9823456799"})
    assert r_otp_1.status_code == 200
    assert r_otp_1.json().get("cooldown_seconds") == 60

    r_otp_2 = await async_client.post("/api/v1/citizen/register/send-otp", json={"phone": "9823456799"})
    assert r_otp_2.status_code == 429
    assert int(r_otp_2.headers.get("retry-after", "0")) >= 1

    r_otp_other = await async_client.post("/api/v1/citizen/register/send-otp", json={"phone": "9823456798"})
    assert r_otp_other.status_code == 200

    auth_html = (await async_client.get("/citizen/auth")).text
    assert 'id="citizen-reg-otp-timer"' in auth_html
    bridge_js = (await async_client.get("/static/js/stitch_bridge.js")).text
    assert "startOtpCooldown" in bridge_js
    assert "profile-delete-account-btn" in bridge_js

    # 2. Mock Telegram so per-user Telegram link + deletion alerts can be inspected without network calls
    tg_sent = []

    async def fake_tg_msg(chat_id, text, reply_markup=None):
        tg_sent.append((str(chat_id), text))
        return True, "ok"

    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "test:token_isolation")
    monkeypatch.setattr(settings, "TELEGRAM_BOT_USERNAME", "Newnivaran_bot")
    monkeypatch.setattr(tg_mod, "send_telegram_message", fake_tg_msg)

    # Register Citizen X (phone 9822990011) and Citizen Y (phone 9822990022)
    async_client.cookies.clear()
    reg_x = await async_client.post(
        "/api/v1/citizen/register",
        json={"full_name": "Citizen X Delete", "phone": "9822990011", "password": "Password@123", "taluka": "Nanded", "preferred_language": "en"},
    )
    assert reg_x.status_code == 201
    cit_x_id = reg_x.json()["citizen"]["citizen_id"]
    x_cookies = dict(async_client.cookies)
    await tg_mod.link_phone_chat_verified("9822990011", "5550011")

    g_x = await async_client.post(
        "/api/grievances?sync=true",
        json={"complaint_text": "Water leak near Vazirabad lane 4", "category_id": "C001", "taluka": "Nanded", "locality": "Vazirabad", "language": "en"},
    )
    assert g_x.status_code in (200, 201)
    gid_x = g_x.json()["grievance_id"]

    ask_x = await async_client.post(
        "/api/v1/assistant/ask",
        json={"question": "How do I track my water leak complaint?", "language": "en", "portal_hint": "citizen", "conversation_id": "CONV-X1"},
    )
    assert ask_x.status_code == 200
    assert ask_x.json()["saved_to_history"] is True

    # Register Citizen Y
    async_client.cookies.clear()
    reg_y = await async_client.post(
        "/api/v1/citizen/register",
        json={"full_name": "Citizen Y Keep", "phone": "9822990022", "password": "Password@123", "taluka": "Kinwat", "preferred_language": "en"},
    )
    assert reg_y.status_code == 201
    cit_y_id = reg_y.json()["citizen"]["citizen_id"]
    y_cookies = dict(async_client.cookies)
    await tg_mod.link_phone_chat_verified("9822990022", "5550022")

    g_y = await async_client.post(
        "/api/grievances?sync=true",
        json={"complaint_text": "Broken culvert near Kinwat bazaar", "category_id": "C001", "taluka": "Kinwat", "locality": "Kinwat Town", "language": "en"},
    )
    assert g_y.status_code in (200, 201)
    gid_y = g_y.json()["grievance_id"]

    ask_y = await async_client.post(
        "/api/v1/assistant/ask",
        json={"question": "Where can I check my Kinwat grievance?", "language": "en", "portal_hint": "citizen", "conversation_id": "CONV-Y1"},
    )
    assert ask_y.status_code == 200
    assert ask_y.json()["saved_to_history"] is True

    # 3. Verify NIVA DB chat history & cross-ticket privacy between Citizen Y, Citizen X, and Guest
    hist_y = (await async_client.get("/api/v1/assistant/history?portal_hint=citizen")).json()
    assert hist_y["authenticated"] is True
    assert len(hist_y["items"]) == 2
    assert all("water leak" not in m["content"].lower() for m in hist_y["items"])

    # Citizen Y cannot query Citizen X's routine ticket via NIVA either
    cross_ask = (
        await async_client.post(
            "/api/v1/assistant/ask",
            json={"question": f"What is the status of {gid_x}?", "language": "en", "portal_hint": "citizen", "save_history": False},
        )
    ).json()
    assert "water leak" not in cross_ask["answer"].lower()
    assert "vazirabad" not in cross_ask["answer"].lower()

    # Guest sees NO saved DB chat history
    async_client.cookies.clear()
    hist_guest = (await async_client.get("/api/v1/assistant/history?portal_hint=citizen")).json()
    assert hist_guest["authenticated"] is False
    assert hist_guest["items"] == []

    # Verify UI exposes History button inside NIVA chat + small Delete button inside Edit Profile page
    widget_js = (await async_client.get("/static/js/assistant_widget.js")).text
    assert 'id="nn-niva-mode-history"' in widget_js
    assert 'id="nn-niva-history-panel"' in widget_js
    prof_html = (await async_client.get("/profile")).text
    assert 'id="profile-delete-account-btn"' in prof_html
    assert 'id="profile-delete-confirm-btn"' in prof_html

    # 4. Citizen X clicks Delete Account -> deletes ONLY Citizen X profile/PII/Telegram/chat & preserves grievances anonymized as Guest history!
    async_client.cookies.clear()
    async_client.cookies.update(x_cookies)
    del_res = await async_client.delete("/api/v1/citizen/me")
    assert del_res.status_code == 200, del_res.text
    del_json = del_res.json()
    assert del_json["deleted"] is True
    assert del_json["preserved_guest_grievances"] >= 1
    assert del_json["telegram_unlinked"] is True
    assert del_json["re_signin_required"] is True

    # Cookie cleared & Citizen X must re-sign in (cannot access /me or login with deleted account)
    assert (await async_client.get("/api/v1/citizen/me")).status_code == 401
    async_client.cookies.update(x_cookies)
    assert (await async_client.get("/api/v1/citizen/me")).status_code == 401
    assert (await async_client.post("/api/v1/citizen/login", json={"phone": "9822990011", "password": "Password@123"})).status_code == 401

    # Verify ONLY Citizen X Telegram DM got account-deleted confirmation, and personal DB tables deleted Citizen X while gid_x stayed anonymized as Guest!
    assert any(cid == "5550011" and "deleted" in txt.lower() for cid, txt in tg_sent)
    assert not any(cid == "5550022" and "deleted" in txt.lower() for cid, txt in tg_sent)

    from app.security.pii_vault import compute_blind_index

    async with db_sess.async_session_factory() as s:
        assert await s.get(CitizenUser, cit_x_id) is None
        gx_preserved = await s.get(Grievance, gid_x)
        assert gx_preserved is not None
        assert gx_preserved.citizen_id is None
        assert gx_preserved.reporter_token == "GUEST-ANONYMOUS"
        assert "9822990011" not in (gx_preserved.complaint_text or "")
        x_msgs = list((await s.execute(select(AssistantChatMessage).where(AssistantChatMessage.owner_id == cit_x_id))).scalars().all())
        assert x_msgs == []
        x_tg = await s.get(TelegramBinding, compute_blind_index("9822990011"))
        assert x_tg is None
        # Verify Citizen Y's DB rows, grievance, NIVA history, and Telegram link remain 100% intact
        assert await s.get(CitizenUser, cit_y_id) is not None
        assert await s.get(Grievance, gid_y) is not None
        y_tg = await s.get(TelegramBinding, compute_blind_index("9822990022"))
        assert y_tg is not None
        y_msgs = list((await s.execute(select(AssistantChatMessage).where(AssistantChatMessage.owner_id == cit_y_id))).scalars().all())
        assert len(y_msgs) == 2

    async_client.cookies.clear()
    async_client.cookies.update(y_cookies)
    y_me = (await async_client.get("/api/v1/citizen/me")).json()
    assert y_me["citizen"]["telegram_linked"] is True
    assert (await async_client.get("/api/v1/assistant/history?portal_hint=citizen")).json()["items"] != []

    # 5. Citizen X re-registers the SAME deleted mobile number via Telegram Bot (must NOT 409; must re-link & issue OTP cleanly!)
    async_client.cookies.clear()
    tg_sent.clear()
    re_otp = await async_client.post("/api/v1/citizen/register/send-otp", json={"phone": "9822990011"})
    assert re_otp.status_code == 200, re_otp.text
    re_otp_json = re_otp.json()
    assert re_otp_json["needs_telegram_link"] is True
    assert re_otp_json["otp_queued_for_telegram"] is True

    re_wh = await async_client.post(
        "/api/v1/telegram/webhook",
        json={
            "message": {
                "from": {"id": 5550011},
                "chat": {"id": 5550011, "type": "private"},
                "contact": {"user_id": 5550011, "phone_number": "+91 9822990011"},
            }
        },
    )
    assert re_wh.status_code == 200 and re_wh.json()["linked"] is True and re_wh.json()["otp_delivered"] is True
    import re as _re2
    re_msgs = [t for cid, t in tg_sent if cid == "5550011" and "NewNivaran Private OTP:" in t]
    assert len(re_msgs) == 1
    m_re = _re2.search(r"NewNivaran Private OTP:\s*(\d{6})", re_msgs[0])
    assert m_re is not None

    re_v = await async_client.post("/api/v1/citizen/register/verify-otp", json={"phone": "9822990011", "otp": m_re.group(1)})
    assert re_v.status_code == 200 and re_v.json()["verified"] is True
    re_reg = await async_client.post(
        "/api/v1/citizen/register",
        json={
            "full_name": "Citizen X Returned",
            "phone": "9822990011",
            "password": "NewPassword!789",
            "taluka": "Nanded",
            "preferred_language": "en",
            "require_otp": True,
            "phone_verification_token": re_v.json()["phone_verification_token"],
        },
    )
    assert re_reg.status_code == 201, re_reg.text
    assert re_reg.json()["citizen"]["citizen_id"] != cit_x_id
    # New re-registered account starts clean while old anonymized grievance stayed in Guest history
    my_after = (await async_client.get("/api/v1/citizen/grievances")).json()
    assert my_after["items"] == []


@pytest.mark.asyncio
async def test_db_media_persistence_cross_portal_visibility_and_clean_staff_nav(async_client):
    """Citizen & Field Worker media persist in DB across disk wipes, stay visible to Citizen/Officer/Field Worker, and staff portals have zero duplicate buttons."""
    from pathlib import Path
    from app.config import settings
    from app.db.models import MediaAsset
    import app.db.session as db_sess

    # Minimal valid PNG & MP4 magic-byte payloads
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    mp4_bytes = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 32

    async_client.cookies.clear()
    reg = await async_client.post(
        "/api/v1/citizen/register",
        json={"full_name": "Media Owner", "phone": "9877665544", "password": "Password@123", "taluka": "Nanded", "preferred_language": "en"},
    )
    assert reg.status_code == 201

    up_img = await async_client.post(
        "/api/v1/uploads/media",
        files={"file": ("citizen_site.png", png_bytes, "image/png")},
        data={"latitude": "19.1602", "longitude": "77.3105", "location_label": "Vazirabad"},
    )
    assert up_img.status_code == 200 and up_img.json()["stored_in_db"] is True
    cit_img_key = up_img.json()["attachment_key"]

    up_vid = await async_client.post(
        "/api/v1/uploads/media",
        files={"file": ("citizen_clip.mp4", mp4_bytes, "video/mp4")},
    )
    assert up_vid.status_code == 200 and up_vid.json()["stored_in_db"] is True
    cit_vid_key = up_vid.json()["attachment_key"]

    sub = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Open drain overflowing near Vazirabad junction",
            "category_id": "C001",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Vazirabad",
            "attachment_keys": [cit_img_key, cit_vid_key],
        },
    )
    assert sub.status_code in (200, 201)
    gid = sub.json()["grievance_id"]
    cit_cookies = dict(async_client.cookies)

    # Sign in as supervisor/officer & ensure Field Worker Work Order sees citizen media + attaches field proof
    async_client.cookies.clear()
    pw_staff = os.environ["OFFICER_BOOTSTRAP_PASSWORD"]
    off_login = await async_client.post("/api/v1/auth/login", json={"email": "Officer1", "password": pw_staff})
    assert off_login.status_code == 200
    off_token = off_login.json()["access_token"]
    off_headers = {"Authorization": f"Bearer {off_token}"}

    # Dispatch work order if not auto-created yet
    case_b = (await async_client.get(f"/api/v1/officer/cases/{gid}", headers=off_headers)).json()
    assert cit_img_key in case_b["grievance"]["attachment_keys"]
    assert cit_vid_key in case_b["grievance"]["attachment_keys"]
    if not case_b["work_orders"]:
        wo_create = await async_client.post(
            "/api/v1/officer/work-orders",
            json={"grievance_id": gid, "department_id": case_b["grievance"]["department_id"] or "D001", "notes": "Inspect site"},
            headers=off_headers,
        )
        assert wo_create.status_code in (200, 201)
        wo_id = wo_create.json()["work_order_id"]
    else:
        wo_id = case_b["work_orders"][0]["work_order_id"]

    # Field Worker logs in, sees citizen media on work order, and uploads direct field image into DB
    fw_login = await async_client.post("/api/v1/auth/login", json={"email": "FW-D001", "password": pw_staff})
    assert fw_login.status_code == 200
    fw_headers = {"Authorization": f"Bearer {fw_login.json()['access_token']}"}
    fw_list = (await async_client.get("/api/v1/field/work-orders", headers=fw_headers)).json()["items"]
    wo_item = next(w for w in fw_list if w["work_order_id"] == wo_id)
    assert cit_img_key in wo_item["attachment_keys"]
    assert cit_vid_key in wo_item["attachment_keys"]

    fw_up = await async_client.post(
        f"/api/v1/field/work-orders/{wo_id}/evidence",
        headers=fw_headers,
        files={"files": ("repaired.png", png_bytes, "image/png")},
        data={"notes": "Repair done and site cleaned", "mark_completed": "true"},
    )
    assert fw_up.status_code == 200
    fw_img_key = fw_up.json()["uploaded_keys"][0]

    # Wipe local disk files (simulating Railway container restart/redeploy) and verify DB-backed serving across all 3 portals!
    upload_dir = settings.UPLOAD_DIR.resolve()
    for k in (cit_img_key, cit_vid_key, fw_img_key):
        for fp in (upload_dir / k, upload_dir / f"{k}.meta.json"):
            if fp.exists():
                fp.unlink()

    async with db_sess.async_session_factory() as s:
        assert await s.get(MediaAsset, cit_img_key) is not None
        assert await s.get(MediaAsset, cit_vid_key) is not None
        assert await s.get(MediaAsset, fw_img_key) is not None

    # Citizen owner sees BOTH citizen media and field worker media
    async_client.cookies.clear()
    async_client.cookies.update(cit_cookies)
    cit_t = (await async_client.get(f"/api/grievances/{gid}")).json()
    assert cit_img_key in cit_t["attachment_keys"] and fw_img_key in cit_t["attachment_keys"]
    assert (await async_client.get(f"/uploads/{cit_img_key}")).status_code == 200
    assert (await async_client.get(f"/uploads/{fw_img_key}")).status_code == 200
    vid_range = await async_client.get(f"/uploads/{cit_vid_key}", headers={"Range": "bytes=0-15"})
    assert vid_range.status_code == 206

    # Officer & Field Worker ALSO retrieve from DB seamlessly
    assert (await async_client.get(f"/uploads/{cit_img_key}", headers=off_headers)).status_code == 200
    assert (await async_client.get(f"/uploads/{fw_img_key}", headers=fw_headers)).status_code == 200
    meta_r = await async_client.get(f"/api/v1/uploads/{cit_img_key}/meta", headers=off_headers)
    assert meta_r.status_code == 200 and meta_r.json()["geo_tag"]["location_label"] == "Vazirabad"

    # Officer and Field Worker portals have zero duplicate/off-portal buttons
    for staff_route in ("/officer/login", "/officer/queue", "/officer/clusters", "/officer/analytics", "/officer/policy", "/officer/settings", "/field/login", "/field", "/field/orders", "/field/progress", "/field/evidence", "/field/history"):
        page = await async_client.get(staff_route)
        assert page.status_code == 200
        assert "nn-desktop-top-right" not in page.text
        assert "Field Worker Sync" not in page.text
        assert "Officer Sync View" not in page.text
        assert "Citizen View" not in page.text
        if staff_route not in ("/officer/login", "/field/login"):
            assert "nn-top-nav-icons" not in page.text
            assert page.text.count("Sign Out") == 0  # Mounted once cleanly by hydrateOfficerSidebar

    bridge_src = (await async_client.get("/static/js/stitch_bridge.js")).text
    assert "isStaffPortal" in bridge_src


