from __future__ import annotations

import asyncio

import pytest

from app.config import settings
from app.db.cache import HybridCache
from app.security import auth as auth_mod
from app.security.rate_limit import RateLimiterMiddleware
from app.workers.sse_broker import SSEBroker


@pytest.mark.asyncio
async def test_pure_asgi_rate_limiter_bounded_buckets_and_proxy_ip() -> None:
    """Rate limiter must stay bounded in memory across thousands of unique proxy IPs and isolate buckets."""

    async def ok_app(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    rl = RateLimiterMiddleware(ok_app, max_requests_per_minute=2)
    rl.max_buckets = 50  # Force tight cap to validate LRU eviction directly

    async def hit(ip: str, path: str = "/api/v1/public/stats") -> int:
        status_holder = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            if message["type"] == "http.response.start":
                status_holder.append(message["status"])

        scope = {
            "type": "http",
            "method": "GET",
            "path": path,
            "headers": [(b"cf-connecting-ip", ip.encode("latin-1"))],
            "client": ("127.0.0.1", 12345),
        }
        await rl(scope, receive, send)
        return status_holder[0]

    # Flood with 250 distinct Cloudflare client IPs -> memory must remain capped at <= 50
    for idx in range(250):
        code = await hit(f"203.0.113.{idx % 250}-{idx}")
        assert code == 200
    assert len(rl._buckets) <= 50

    # Single abusive IP gets rate-limited cleanly at request #3 without blocking other IPs
    assert await hit("198.51.100.42") == 200
    assert await hit("198.51.100.42") == 200
    assert await hit("198.51.100.42") == 429
    assert await hit("198.51.100.99") == 200


@pytest.mark.asyncio
async def test_hybrid_cache_single_flight_and_bounded_eviction() -> None:
    """Single-flight get_or_set must collapse concurrent misses into 1 backend execution and bound size."""
    local_cache = HybridCache(max_items=64)
    calls = 0

    async def expensive_query() -> dict:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.02)
        return {"ok": True, "count": 42}

    results = await asyncio.gather(
        *(local_cache.get_or_set("hot:stats", expensive_query, ttl_seconds=30) for _ in range(50))
    )
    assert calls == 1
    assert all(r == {"ok": True, "count": 42} for r in results)

    for idx in range(150):
        await local_cache.set(f"k:{idx}", idx, ttl_seconds=60)
    assert len(local_cache._kv) <= 64


@pytest.mark.asyncio
async def test_async_argon2_non_blocking_and_bounded_failed_logins() -> None:
    """Concurrent Argon2 verification offloads cleanly under semaphore while event loop stays responsive."""
    hashed = await auth_mod.async_hash_password("NandedCitizen@2026")
    ticks = 0
    stop = False

    async def heartbeat() -> None:
        nonlocal ticks
        while not stop:
            await asyncio.sleep(0.01)
            ticks += 1

    hb_task = asyncio.create_task(heartbeat())
    checks = await asyncio.gather(
        *(auth_mod.async_verify_password("NandedCitizen@2026", hashed) for _ in range(8))
    )
    stop = True
    await hb_task

    assert all(checks)
    assert ticks >= 2

    # Ensure failed-login tracker cannot grow beyond cap
    try:
        for i in range(60):
            auth_mod.record_failed_login(f"test-throttle-{i}")
        assert len(auth_mod._FAILED_LOGINS) <= auth_mod._MAX_FAILED_LOGIN_KEYS
    finally:
        for i in range(60):
            auth_mod.clear_login_failures(f"test-throttle-{i}")


@pytest.mark.asyncio
async def test_sse_broker_bounded_channels_and_subscriber_cap() -> None:
    """SSEBroker must cap channel history entries and return 503 when max subscribers reached."""
    broker = SSEBroker(max_queue_size=4, history_maxlen=5, max_history_channels=10)
    for idx in range(25):
        broker.publish_nowait(f"GRV-SCALE-{idx}", "status_update", {"i": idx})
    assert len(broker._history) <= 10

    orig_max = settings.MAX_SSE_SUBSCRIBERS
    settings.MAX_SSE_SUBSCRIBERS = 3
    q_list = []
    try:
        for idx in range(3):
            q_list.append(("c", await broker.subscribe("c")))
        with pytest.raises(Exception) as exc_info:
            await broker.subscribe("c")
        assert getattr(exc_info.value, "status_code", None) == 503
    finally:
        for chan, q in q_list:
            broker.unsubscribe(chan, q)
        settings.MAX_SSE_SUBSCRIBERS = orig_max
    assert broker._total_subscribers == 0


@pytest.mark.asyncio
async def test_high_concurrency_public_burst_etag_and_hinglish_intake(async_client) -> None:
    """Burst 80 concurrent requests across pages, cached stats, ETag 304, and Hinglish draft intake."""
    # Warm up + inspect ETag / Cache-Control / 304 Not Modified on landing page
    home_res = await async_client.get("/home")
    assert home_res.status_code == 200
    etag = home_res.headers.get("etag")
    assert etag
    assert "public" in home_res.headers.get("cache-control", "")

    not_mod = await async_client.get("/home", headers={"If-None-Match": etag})
    assert not_mod.status_code == 304

    async def hit_home():
        return await async_client.get("/home")

    async def hit_stats():
        return await async_client.get("/api/v1/public/stats")

    async def hit_cats():
        return await async_client.get("/api/categories")

    async def hit_arch():
        return await async_client.get("/api/v1/public/architecture")

    async def hit_hinglish_draft():
        return await async_client.post(
            "/api/v1/intake/draft",
            json={
                "text": "Vazirabad Nanded mein paani ki pipeline toot gayi hai aur leakage ho raha hai.",
                "language": "hg",
                "taluka": "Nanded",
                "locality": "Vazirabad",
            },
        )

    tasks = []
    for i in range(20):
        tasks.append(hit_home())
        tasks.append(hit_stats())
        tasks.append(hit_cats())
        if i % 2 == 0:
            tasks.append(hit_arch())
        else:
            tasks.append(hit_hinglish_draft())

    responses = await asyncio.gather(*tasks)
    assert len(responses) == 80
    assert all(r.status_code == 200 for r in responses)


@pytest.mark.asyncio
async def test_zero_start_live_stats_home_no_back_themes_voice_and_nanded_map(async_client) -> None:
    """Verify live zero-start counters, Home-only Back removal, 2 light/2 dark themes, voice & Nanded map."""
    # 1. Fresh seeded DB must report 0 live cases (never exposing synthetic demo counts as live KPIs)
    st0 = (await async_client.get("/api/v1/public/stats")).json()
    assert st0["live_total_count"] == 0
    assert st0["live_open_count"] == 0
    assert st0["live_resolved_count"] == 0
    assert st0["live_sensitive_protected_count"] == 0
    assert len(st0["live_taluka_breakdown"]) == 16
    assert all(v["total"] == 0 for v in st0["live_taluka_breakdown"].values())

    # Submitting a real grievance immediately invalidates cache & increments live_total_count 0 -> 1
    sub = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Kinwat bus stand paani pipe leak ho raha hai.",
            "language": "hg",
            "broad_location_taluka": "Kinwat",
            "category_id": "C003",
        },
    )
    assert sub.status_code in (200, 201)
    st1 = (await async_client.get("/api/v1/public/stats")).json()
    assert st1["live_total_count"] == 1
    assert st1["live_taluka_breakdown"]["Kinwat"]["total"] == 1

    # 2. Home page omits Back button while other pages preserve Back navigation
    home_html = (await async_client.get("/home")).text
    assert "window.history.back()" not in home_html
    assert 'id="nn-home-nanded-map"' in home_html
    assert "/static/js/nanded_map.js" in home_html
    assert "/static/js/stitch_bridge.js" in home_html

    submit_html = (await async_client.get("/submit")).text
    assert "window.history.back()" in submit_html
    assert 'id="inline-mic-btn"' in submit_html
    assert 'id="intake-taluka-btn"' in submit_html
    assert 'id="draft-attachments-section"' in submit_html
    assert 'id="draft-attach-btn"' in submit_html

    voice_html = (await async_client.get("/submit/voice")).text
    assert "window.history.back()" in voice_html
    assert 'id="voice-taluka-btn"' in voice_html
    assert 'id="voice-direct-submit-btn"' in voice_html
    assert 'id="voice-draft-panel"' in voice_html
    assert 'id="voice-attach-btn"' in voice_html

    # 2b. Verify image upload attaches cleanly to encrypted citizen draft and persists on retrieval
    reg = await async_client.post(
        "/api/v1/citizen/register",
        json={
            "full_name": "Sunita Shinde",
            "phone": "9876500112",
            "password": "TestCitizen@2026",
            "taluka": "Nanded",
            "preferred_language": "mr",
        },
    )
    assert reg.status_code in (200, 201)
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    up = await async_client.post(
        "/api/v1/uploads/photo",
        files={"file": ("evidence.png", png_bytes, "image/png")},
    )
    assert up.status_code == 200
    att_key = up.json()["attachment_key"]
    draft_save = await async_client.post(
        "/api/v1/citizen/drafts",
        cookies=reg.cookies,
        json={
            "complaint_text": "Vazirabad water leakage photo attached",
            "summary": "AI-Generated: Water leakage in Vazirabad",
            "category_id": "C003",
            "taluka": "Nanded",
            "attachment_keys": [att_key],
        },
    )
    assert draft_save.status_code == 201
    mine = (await async_client.get("/api/v1/citizen/grievances", cookies=reg.cookies)).json()
    assert any(att_key in (d.get("attachment_keys") or []) for d in mine.get("drafts", []))

    transp_html = (await async_client.get("/transparency")).text
    assert 'id="transparency-live-summary"' in transp_html

    # 3. Verify CSS & JS assets expose all 2 light + 2 dark themes + 16 taluka Nanded map
    css = (await async_client.get("/static/css/modern_themes.css")).text
    for theme_name in ("river", "saffron", "midnight", "emerald-night"):
        assert f'data-nn-theme="{theme_name}"' in css
    assert "#nn-motion-canvas" in css

    map_js = (await async_client.get("/static/js/nanded_map.js")).text
    for tal in ("Nanded", "Kinwat", "Mahur", "Degloor", "Mukhed", "Bhokar", "Hadgaon"):
        assert f'"{tal}"' in map_js
    assert "Vazirabad" in map_js and "CIDCO" in map_js


@pytest.mark.asyncio
async def test_track_ui_simplification_confidential_masking_and_ps_gaps(async_client):
    """Verify track UI removes timeline/SLA jargon, hides confidential IDs from public/citizens, and closes RBAC/feedback gaps."""
    import json
    import os

    # 1. Track page HTML must NOT show Live Redressal Timeline or SLA Countdown
    track_html = (await async_client.get("/track")).text
    assert "Live Redressal Timeline" not in track_html
    assert 'id="track-timeline"' not in track_html
    assert "SLA Countdown" not in track_html
    assert "Resolution Status" in track_html
    assert "Assessment &amp; Attached Evidence" in track_html

    bridge_js = (await async_client.get("/static/js/stitch_bridge.js")).text
    assert "Resolved (SLA " not in bridge_js
    assert "window.filterDepts" in bridge_js
    assert "senior-signin-check" in bridge_js
    assert "Allowed (Conf ≥ 0.78)" in bridge_js

    # 2. Confidential case: zero ANON-* / reporter_token leakage on public/citizen APIs, isolated from clustering & history
    post_sens = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Anonymous stalking and threat near Vazirabad bus stop, call 9876543210",
            "category_id": "C017",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Vazirabad",
            "confidential": True,
            "identity_hiding": True,
            "reporter_name": "Confidential Reporter",
            "reporter_phone": "9876543210",
        },
    )
    assert post_sens.status_code == 201
    post_data = post_sens.json()
    sens_gid = post_data["grievance_id"]
    assert "reporter_token" not in post_data
    assert "ANON-" not in json.dumps(post_data)
    assert post_data["status"] == "Policy Held"
    assert post_data["broad_location_locality"] == "PROTECTED"
    assert post_data["h3_cell_index"] is None

    # Second confidential submission in same taluka/category MUST NOT cross-cluster
    post_sens_2 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Anonymous harassment complaint near Vazirabad bus stop",
            "category_id": "C017",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Vazirabad",
            "confidential": True,
            "identity_hiding": True,
            "reporter_name": "Another Reporter",
            "reporter_phone": "9876543211",
        },
    )
    assert post_sens_2.status_code == 201
    assert post_sens_2.json().get("incident_group_id") is None

    pub_bundle = (await async_client.get(f"/api/grievances/{sens_gid}")).json()
    assert "reporter_token" not in pub_bundle
    assert "ANON-" not in json.dumps(pub_bundle)
    assert pub_bundle["incident_group"] is None
    for n in pub_bundle.get("notifications", []):
        assert not str(n.get("recipient_masked") or "").startswith("ANON-")

    # Live sensitive case excluded from public /history & unauthenticated /audit-logs
    hist_items = (await async_client.get("/api/grievances/history?q=" + sens_gid)).json().get("items", [])
    assert all(item["grievance_id"] != sens_gid for item in hist_items)
    pub_aud = (await async_client.get(f"/api/audit-logs?grievance_id={sens_gid}")).json().get("items", [])
    assert all(item.get("grievance_id") != sens_gid for item in pub_aud)

    # Policy-held sensitive grievance cannot be confirmed closed prematurely by citizen
    premature_confirm = await async_client.post(
        f"/api/v1/grievances/{sens_gid}/confirm",
        json={"rating": 5, "feedback": "premature"},
    )
    assert premature_confirm.status_code == 400

    # 3. Officer STILL retains internal ANON-* token and audit logs when authenticated
    sup_login = await async_client.post("/api/v1/auth/demo-login", json={"role": "SUPERVISOR"})
    assert sup_login.status_code == 200
    sup_headers = {"Authorization": f"Bearer {sup_login.json()['access_token']}"}
    off_case = (await async_client.get(f"/api/v1/officer/cases/{sens_gid}", headers=sup_headers)).json()
    assert str(off_case["grievance"].get("reporter_token") or "").startswith("ANON-")

    # 4. FIELD_WORKER must get 403 on Officer-only /assign and /status routes
    fw_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "FW-D002", "password": os.environ["OFFICER_BOOTSTRAP_PASSWORD"]},
    )
    assert fw_login.status_code == 200
    fw_headers = {"Authorization": f"Bearer {fw_login.json()['access_token']}"}
    assert (
        await async_client.patch(
            f"/api/grievances/{sens_gid}/status",
            headers=fw_headers,
            json={"status": "Resolved"},
        )
    ).status_code == 403

    # 5. Reclassifying a routine grievance to sensitive C017 via feedback must re-hold it as Policy Held
    post_routine = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Streetlight broken near market square",
            "category_id": "C006",
            "broad_location_taluka": "Bhokar",
            "broad_location_locality": "Market Square",
        },
    )
    assert post_routine.status_code == 201
    r_gid = post_routine.json()["grievance_id"]
    fb = await async_client.post(
        f"/api/v1/officer/cases/{r_gid}/feedback",
        headers=sup_headers,
        json={"corrected_category_id": "C017", "feedback_note": "Actually a safety/harassment report"},
    )
    assert fb.status_code == 200
    held_check = (await async_client.get(f"/api/grievances/{r_gid}", headers=sup_headers)).json()
    assert held_check["sensitive"] is True
    assert held_check["status"] == "Policy Held"
    assert "reporter_token" not in held_check

