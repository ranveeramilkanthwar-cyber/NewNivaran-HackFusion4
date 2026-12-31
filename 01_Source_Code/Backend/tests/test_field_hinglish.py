from __future__ import annotations

import os
import pytest

from app.workers.sse_broker import GLOBAL_WORK_CHANNEL, sse_broker


@pytest.mark.asyncio
async def test_field_worker_officer_realtime_integration_and_privacy(async_client):
    """Officer dispatch auto-assigns Field Worker; Field updates sync Officer, Citizen & SSE."""
    # 1. Create a routine D002 Water Supply grievance
    create_res = await async_client.post(
        "/api/grievances",
        json={
            "complaint_text": "Paani pipeline leak ho rahi hai Bhokar Ward 4 mein since 2 days",
            "language": "hg",
            "broad_location_taluka": "Bhokar",
            "category_id": "C004",
            "confidential": False,
        },
    )
    assert create_res.status_code in (201, 202)
    gid = create_res.json()["grievance_id"]

    # 2. Officer signs in and dispatches Work Order (auto-resolves FW-D002 for D002)
    off_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "supervisor@nanded.demo", "password": os.environ["OFFICER_BOOTSTRAP_PASSWORD"]},
    )
    assert off_login.status_code == 200
    assert off_login.json()["redirect"] == "/officer/queue"
    off_headers = {"Authorization": f"Bearer {off_login.json()['access_token']}"}

    fw_list = await async_client.get("/api/v1/officer/field-workers?department_id=D002", headers=off_headers)
    assert fw_list.status_code == 200
    fw_ids = [w["user_id"] for w in fw_list.json()["items"]]
    assert "FW-D002" in fw_ids

    wo_res = await async_client.post(
        "/api/work-orders",
        headers=off_headers,
        json={"grievance_id": gid, "department_id": "D002", "notes": "Inspect Bhokar valve"},
    )
    assert wo_res.status_code in (200, 201)
    wo_data = wo_res.json()
    wo_id = wo_data["work_order_id"]
    assert wo_data["assigned_worker_id"] == "FW-D002"
    assert wo_data["work_status"] == "ASSIGNED"

    # 3. Field Worker signs in by Employee ID ('FW-D002') and sees auto-assigned Work Order
    fw_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "FW-D002", "password": os.environ["OFFICER_BOOTSTRAP_PASSWORD"]},
    )
    assert fw_login.status_code == 200
    fw_json = fw_login.json()
    assert fw_json["redirect"] == "/field"
    assert fw_json["officer"]["role"] == "FIELD_WORKER"
    assert fw_json["officer"]["can_unmask_pii"] is False
    fw_headers = {"Authorization": f"Bearer {fw_json['access_token']}"}

    fw_orders = await async_client.get("/api/v1/field/work-orders", headers=fw_headers)
    assert fw_orders.status_code == 200
    matched = [w for w in fw_orders.json()["items"] if w["work_order_id"] == wo_id]
    assert len(matched) == 1
    assert matched[0]["grievance_id"] == gid

    # 4. Field Worker updates status -> ON_SITE -> WORK_COMPLETED and adds completion notes
    upd1 = await async_client.patch(
        f"/api/v1/field/work-orders/{wo_id}/status",
        headers=fw_headers,
        json={"work_status": "ON_SITE", "field_notes": "Crew isolating Bhokar main coupling"},
    )
    assert upd1.status_code == 200
    assert upd1.json()["work_status"] == "ON_SITE"

    # Officer Queue & Case Detail immediately show real-time Field Worker status
    q_res = await async_client.get(f"/api/v1/officer/queue?q={gid}", headers=off_headers)
    assert q_res.status_code == 200
    q_row = next(r for r in q_res.json()["items"] if r["grievance_id"] == gid)
    assert q_row["work_status"] == "ON_SITE"
    assert q_row["assigned_worker_id"] == "FW-D002"

    upd2 = await async_client.patch(
        f"/api/v1/field/work-orders/{wo_id}/status",
        headers=fw_headers,
        json={"work_status": "WORK_COMPLETED", "field_notes": "Replaced 4-inch coupling and tested"},
    )
    assert upd2.status_code == 200
    assert upd2.json()["work_status"] == "WORK_COMPLETED"
    assert upd2.json()["grievance_status"] == "Resolved"

    # Citizen Tracker reflects live work_status & Hinglish notification
    track_res = await async_client.get(f"/api/grievances/{gid}")
    assert track_res.status_code == 200
    tr = track_res.json()
    assert tr["status"] == "Resolved"
    assert tr["work_orders"][0]["work_status"] == "WORK_COMPLETED"
    assert any("hogaya" in (n.get("message_preview") or "").lower() or "ho gaya" in (n.get("message_preview") or "").lower() for n in tr["notifications"])

    # Global SSE channel captured real-time broadcast events
    recent_events = sse_broker.get_recent_events(GLOBAL_WORK_CHANNEL)
    ev_types = [e["event"] for e in recent_events]
    assert "work_order_dispatched" in ev_types
    assert "work_order_updated" in ev_types

    # 5. Field Worker must NEVER unmask PII on confidential cases and sensitive cases NEVER auto-resolve
    sens_res = await async_client.post(
        "/api/grievances",
        json={
            "complaint_text": "Confidential harassment report at bus stand",
            "category_id": "C017",
            "broad_location_taluka": "Nanded",
            "confidential": True,
            "identity_hiding": True,
            "reporter_name": "Protected Citizen",
            "reporter_phone": "9999988888",
        },
    )
    assert sens_res.status_code in (201, 202)
    sens_gid = sens_res.json()["grievance_id"]

    # Liaison dispatches work order for inspection; FW-D020 cannot unmask PII
    sens_wo = await async_client.post(
        "/api/work-orders",
        headers=off_headers,
        json={"grievance_id": sens_gid, "department_id": "D020", "notes": "Safety escort check"},
    )
    assert sens_wo.status_code in (200, 201)
    sens_wo_id = sens_wo.json()["work_order_id"]

    fw20_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "FW-D020", "password": os.environ["OFFICER_BOOTSTRAP_PASSWORD"]},
    )
    fw20_headers = {"Authorization": f"Bearer {fw20_login.json()['access_token']}"}
    unmask_attempt = await async_client.post(
        f"/api/v1/officer/cases/{sens_gid}/unmask",
        headers=fw20_headers,
        json={"reason": "Should fail RBAC"},
    )
    assert unmask_attempt.status_code == 403

    sens_comp = await async_client.patch(
        f"/api/v1/field/work-orders/{sens_wo_id}/status",
        headers=fw20_headers,
        json={"work_status": "WORK_COMPLETED", "field_notes": "Site inspected"},
    )
    assert sens_comp.status_code == 200
    # Must NEVER auto-resolve sensitive grievance
    assert sens_comp.json()["grievance_status"] != "Resolved"


@pytest.mark.asyncio
async def test_hinglish_intake_citizen_pref_and_ui_autowiring(async_client):
    """Verify full Hinglish support (hg/hl) in intake, citizen registration, notifications, and /ui routes."""
    draft_res = await async_client.post(
        "/api/v1/intake/draft",
        json={
            "text": "Bhokar mein paani nahi aa raha 3 din se, pipeline kharab hai",
            "language": "hl",
            "taluka": "Bhokar",
        },
    )
    assert draft_res.status_code == 200
    dr = draft_res.json()
    assert dr["detected_language"] == "hg"
    assert isinstance(dr["assistant_reply"], str) and len(dr["assistant_reply"]) > 10

    reg_res = await async_client.post(
        "/api/v1/citizen/register",
        json={
            "full_name": "Hinglish Citizen",
            "phone": "9812345678",
            "password": "StrongPassword!123",
            "taluka": "Bhokar",
            "preferred_language": "hl",
            "is_senior": False,
        },
    )
    assert reg_res.status_code == 201
    assert reg_res.json()["citizen"]["preferred_language"] == "hg"

    # Verify /ui/<folder> serves page cleanly without header language bar (moved to profile menu)
    ui_res = await async_client.get("/ui/01_landing_quick_action_hub")
    assert ui_res.status_code == 200
    assert 'aria-label="Language selector"' not in ui_res.text
    assert 'data-lang="hl"' not in ui_res.text
    assert "/static/js/stitch_bridge.js" in ui_res.text
    bridge_hg = (await async_client.get("/static/js/stitch_bridge.js")).text
    assert 'data-nn-dd-lang="hg"' in bridge_hg
    assert 'data-nn-dd-lang="mg"' in bridge_hg


@pytest.mark.asyncio
async def test_minglish_fifth_language_intake_voice_ui_and_notifications(async_client):
    """Verify 5th language Minglish (mg/ml = Marathi+English) end-to-end across intake, citizen vault, notifications, and UI."""
    # 1. Conversational draft auto-detects & responds in Minglish
    draft_res = await async_client.post(
        "/api/v1/intake/draft",
        json={
            "text": "Bhokar madhe 3 divas pasun pani yet nahi aahe ani rastyavar khadde padle aahet",
            "language": "mg",
            "taluka": "Bhokar",
        },
    )
    assert draft_res.status_code == 200
    dr = draft_res.json()
    assert dr["detected_language"] == "mg"
    assert "takrar" in dr["assistant_reply"].lower() or "krupaya" in dr["assistant_reply"].lower()

    # 2. Citizen registration normalizes 'ml'/'mg' -> 'mg'
    reg_res = await async_client.post(
        "/api/v1/citizen/register",
        json={
            "full_name": "Minglish Citizen",
            "phone": "9812345679",
            "password": "StrongPassword!123",
            "taluka": "Bhokar",
            "preferred_language": "ml",
            "is_senior": False,
        },
    )
    assert reg_res.status_code == 201
    assert reg_res.json()["citizen"]["preferred_language"] == "mg"

    # 3. Grievance submission in Minglish generates Minglish notifications
    create_res = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Nanded Vazirabad rastyavar mothe khadde padle aahet ani pani yet nahi aahe",
            "category_id": "C001",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Vazirabad",
            "language": "mg",
            "detected_language": "mg",
        },
    )
    assert create_res.status_code == 201
    gid = create_res.json()["grievance_id"]
    tr = (await async_client.get(f"/api/grievances/{gid}")).json()
    assert tr["detected_language"] == "mg"
    assert any(
        "pathavli aahe" in (n.get("message_preview") or "").lower()
        or "tapast aahet" in (n.get("message_preview") or "").lower()
        for n in tr.get("notifications", [])
    )

    # 4. UI pages load unified bridge & expose 5-language Minglish switcher inside the top-right profile menu
    for route in ("/intro", "/home", "/submit", "/submit/voice", "/citizen/auth", "/citizen/grievances", "/transparency"):
        html = (await async_client.get(route)).text
        assert 'aria-label="Language switcher"' not in html
        assert 'aria-label="Language selector"' not in html
        assert "/static/js/stitch_bridge.js" in html
    bridge = (await async_client.get("/static/js/stitch_bridge.js")).text
    assert "Minglish" in bridge
    assert 'data-nn-lang="mg"' in bridge
    assert 'data-nn-dd-lang="mg"' in bridge
    assert 'if (v === "ml" || v === "mg" || v === "minglish") return "mg"' in bridge
    assert "Mazhya Takrari" in bridge


@pytest.mark.asyncio
async def test_field_worker_direct_images_to_citizen_grievance(async_client):
    """Images attached by a Field Worker flow directly to the citizen's grievance (not via officer)."""
    # 1. Citizen registers (cookie stays on client) and submits a routine grievance
    reg = await async_client.post(
        "/api/v1/citizen/register",
        json={
            "full_name": "Direct Evidence Citizen",
            "phone": "9822334455",
            "password": "StrongPassword!123",
            "taluka": "Nanded",
            "preferred_language": "en",
            "is_senior": False,
        },
    )
    assert reg.status_code == 201

    sub = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Deep road pothole near Nanded bus depot causing accidents",
            "category_id": "C001",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Vazirabad",
            "confidential": False,
        },
    )
    assert sub.status_code in (200, 201, 202)
    gid = sub.json()["grievance_id"]

    tr0 = (await async_client.get(f"/api/grievances/{gid}")).json()
    work_orders = tr0.get("work_orders") or []
    if not work_orders:
        off_login = await async_client.post(
            "/api/v1/auth/login",
            json={"email": "supervisor@nanded.demo", "password": os.environ["OFFICER_BOOTSTRAP_PASSWORD"]},
        )
        off_headers = {"Authorization": f"Bearer {off_login.json()['access_token']}"}
        wo_res = await async_client.post(
            "/api/work-orders",
            headers=off_headers,
            json={"grievance_id": gid, "department_id": "D001", "notes": "Dispatch pothole crew"},
        )
        assert wo_res.status_code in (200, 201)
        wo_id = wo_res.json()["work_order_id"]
    else:
        wo_id = work_orders[0]["work_order_id"]

    # 2. Field Worker FW-D001 signs in and uploads 2 site images directly to citizen grievance
    fw_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "FW-D001", "password": os.environ["OFFICER_BOOTSTRAP_PASSWORD"]},
    )
    assert fw_login.status_code == 200
    fw_headers = {"Authorization": f"Bearer {fw_login.json()['access_token']}"}

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    jpg_bytes = b"\xff\xd8\xff\xe0" + b"\x00" * 64
    ev_res = await async_client.post(
        f"/api/v1/field/work-orders/{wo_id}/evidence",
        headers=fw_headers,
        files=[
            ("files", ("site1.png", png_bytes, "image/png")),
            ("files", ("site2.jpg", jpg_bytes, "image/jpeg")),
        ],
        data={"notes": "Patch filled and compacted directly", "mark_completed": "true"},
    )
    assert ev_res.status_code == 200, ev_res.text
    ev_json = ev_res.json()
    assert ev_json["direct_to_citizen"] is True
    assert len(ev_json["uploaded_keys"]) == 2
    assert all(k.startswith("field_") for k in ev_json["uploaded_keys"])
    assert ev_json["work_status"] == "WORK_COMPLETED"
    assert ev_json["grievance_status"] == "Resolved"

    # 3. Citizen Tracker (/api/grievances/{gid}) and My Grievances (/api/v1/citizen/grievances) immediately reflect images
    tr_after = (await async_client.get(f"/api/grievances/{gid}")).json()
    for k in ev_json["uploaded_keys"]:
        assert k in tr_after["attachment_keys"]
    assert len(tr_after["field_evidence"]) == 2
    assert all(
        fe["direct_to_citizen"] is True and fe["worker_id"] == "FW-D001"
        for fe in tr_after["field_evidence"]
    )
    assert any("field worker" in (n.get("message_preview") or "").lower() for n in tr_after["notifications"])

    my_gr = await async_client.get("/api/v1/citizen/grievances")
    assert my_gr.status_code == 200
    card = next(x for x in my_gr.json()["items"] if x["grievance_id"] == gid)
    for k in ev_json["uploaded_keys"]:
        assert k in card["attachment_keys"]
    assert len(card["field_evidence"]) == 2

    # 4. Citizen can download the uploaded image bytes directly & SSE captured field_evidence_uploaded
    dl = await async_client.get(f"/uploads/{ev_json['uploaded_keys'][0]}")
    assert dl.status_code == 200
    assert dl.content == png_bytes

    recent_ev = [e["event"] for e in sse_broker.get_recent_events(gid)]
    assert "field_evidence_uploaded" in recent_ev

    # 5. Audit log proves direct Field Worker attribution & Field UI wires directly to field evidence endpoint
    sup_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "supervisor@nanded.demo", "password": os.environ["OFFICER_BOOTSTRAP_PASSWORD"]},
    )
    assert sup_login.status_code == 200
    sup_headers = {"Authorization": f"Bearer {sup_login.json()['access_token']}"}
    detail_res = await async_client.get(f"/api/v1/officer/cases/{gid}", headers=sup_headers)
    assert detail_res.status_code == 200
    audit_logs = detail_res.json().get("audit_logs") or []
    assert any(
        s.get("actor") == "FIELD_CREW" and s.get("action_type") == "FIELD_DIRECT_CITIZEN_EVIDENCE"
        for s in audit_logs
    )
    pub_traces = await async_client.get("/api/v1/public/traces?limit=25")
    assert pub_traces.status_code == 200

    bridge = (await async_client.get("/static/js/stitch_bridge.js")).text
    assert "/api/v1/field/work-orders/${encodeURIComponent(currentWo.work_order_id)}/evidence" in bridge
    field_ev_page = await async_client.get("/field/evidence")
    assert field_ev_page.status_code == 200
    assert "fw-ev-camera-btn" in field_ev_page.text
    assert "Attach Directly to Citizen Grievance" in field_ev_page.text


@pytest.mark.asyncio
async def test_home_department_carousel_banners_and_preselected_submit(async_client):
    """Verify all 20 dataset departments expose static WebP banners and clicking one preselects it on /submit."""
    depts_res = await async_client.get("/api/departments")
    assert depts_res.status_code == 200
    items = depts_res.json()["items"]
    assert len(items) == 20
    for d in items:
        assert d["banner_url"] == f"/static/img/departments/{d['department_id']}.webp"
        img_res = await async_client.get(d["banner_url"])
        assert img_res.status_code == 200, f"Missing banner {d['banner_url']}"
        assert len(img_res.content) > 1000

    home_html = (await async_client.get("/home")).text
    assert 'id="nn-home-departments"' in home_html
    assert 'id="nn-dept-marquee-viewport"' in home_html
    assert 'id="nn-dept-marquee-track"' in home_html

    submit_html = (await async_client.get("/submit?dept=D002")).text
    assert 'id="submit-dept-banner"' in submit_html
    assert 'id="draft-department"' in submit_html

    # Citizen clicks D002 Water Supply and only describes problem + area
    draft_res = await async_client.post(
        "/api/v1/intake/draft",
        json={
            "text": "problem at main chowk in Vazirabad, Nanded",
            "language": "en",
            "taluka": "Nanded",
            "locality": "Vazirabad",
            "department_id": "D002",
        },
    )
    assert draft_res.status_code == 200
    dr = draft_res.json()
    assert dr["problem_relevant"] is True
    assert dr["responsible_department_id"] == "D002"
    assert dr["ready_for_confirmation"] is True

    # Submitting with department_id="D009" preserves selected department cleanly
    sub_res = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Need anganwadi support center repair in Degloor",
            "department_id": "D009",
            "broad_location_taluka": "Degloor",
            "broad_location_locality": "Degloor Main",
        },
    )
    assert sub_res.status_code == 201
    assert sub_res.json()["department_id"] == "D009"

    bridge = (await async_client.get("/static/js/stitch_bridge.js?v=20261226c")).text
    assert "nn-dept-glass-card" in bridge
    assert "/submit?dept=" in bridge


