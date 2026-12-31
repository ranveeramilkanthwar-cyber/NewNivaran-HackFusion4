"""E2E tests for Officer Portal Live No-Code SLA Days Editor & Leaflet Removal from Officer/Field Portals."""
from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_officer_live_sla_syncs_everywhere_and_no_leaflet_in_officer_field(async_client):
    # 1. Login as Nodal Officer (full scope)
    off_login = await async_client.post(
        "/api/v1/auth/demo-login",
        json={"role": "NODAL_ADMIN", "department_id": "D020"},
    )
    assert off_login.status_code == 200, off_login.text
    off_token = off_login.json()["access_token"]
    off_headers = {"Authorization": f"Bearer {off_token}"}

    # 2. Verify Officer & Field HTML pages do NOT load Leaflet scripts/styles, while Case Detail has live SLA controls
    off_queue_html = await async_client.get("/officer/queue", cookies=off_login.cookies)
    assert off_queue_html.status_code == 200
    assert "leaflet_live_map.js" not in off_queue_html.text
    assert "leaflet-global.js" not in off_queue_html.text

    off_case_html = await async_client.get("/officer/cases", cookies=off_login.cookies)
    assert off_case_html.status_code == 200
    assert "leaflet_live_map.js" not in off_case_html.text
    assert 'id="case-sla-days-input"' in off_case_html.text
    assert 'id="case-sla-save-btn"' in off_case_html.text

    fw_login = await async_client.post(
        "/api/v1/auth/demo-login",
        json={"role": "FIELD_WORKER", "department_id": "D001"},
    )
    assert fw_login.status_code == 200, fw_login.text
    fw_headers = {"Authorization": f"Bearer {fw_login.json()['access_token']}"}

    fw_dash_html = await async_client.get("/field", cookies=fw_login.cookies)
    assert fw_dash_html.status_code == 200
    assert "leaflet_live_map.js" not in fw_dash_html.text
    assert "leaflet-global.js" not in fw_dash_html.text

    # 3. Create two live grievances in C001 (D001) synchronously
    r1 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Deep road pothole near Vazirabad Chowk causing daily accidents in Nanded.",
            "summary": "Deep road pothole near Vazirabad Chowk",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Vazirabad",
            "category_id": "C001",
            "language": "en",
        },
    )
    assert r1.status_code in (200, 201), r1.text
    gid1 = r1.json()["grievance_id"]

    r2 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Broken culvert asphalt road crater in Degloor Naka main lane Nanded.",
            "summary": "Broken culvert asphalt road crater in Degloor Naka",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Degloor Naka",
            "category_id": "C001",
            "language": "en",
        },
    )
    assert r2.status_code in (200, 201), r2.text
    gid2 = r2.json()["grievance_id"]

    # Ensure work order is dispatched for gid1 so Field Worker portal has it linked
    wo_resp = await async_client.post(
        "/api/work-orders",
        headers=off_headers,
        json={"grievance_id": gid1, "department_id": "D001", "notes": "Crew dispatch for pothole"},
    )
    assert wo_resp.status_code in (200, 201), wo_resp.text

    # 4. Field worker MUST NOT be allowed to change SLA days (403)
    fw_denied = await async_client.patch(
        f"/api/v1/officer/cases/{gid1}/sla",
        headers=fw_headers,
        json={"sla_days": 2},
    )
    assert fw_denied.status_code == 403

    # 5. Officer updates single grievance gid1 SLA -> 2 days without code changes
    sla_upd = await async_client.patch(
        f"/api/v1/officer/cases/{gid1}/sla",
        headers=off_headers,
        json={"sla_days": 2, "reason": "Urgent monsoon repair required"},
    )
    assert sla_upd.status_code == 200, sla_upd.text
    upd_data = sla_upd.json()
    assert upd_data["updated"] is True
    assert upd_data["grievance"]["sla_days"] == 2
    assert upd_data["sla_update"]["sla_days"] == 2
    assert upd_data["sla_update"]["work_orders_synced"] >= 1

    # Verify synced across Officer Case Detail, Officer Queue, Citizen Tracker, and Field Worker Portal!
    case_bundle = (await async_client.get(f"/api/v1/officer/cases/{gid1}", headers=off_headers)).json()
    assert case_bundle["grievance"]["sla_days"] == 2
    assert any(a["action_type"] == "OFFICER_SLA_UPDATED" for a in case_bundle["audit_logs"])

    queue_res = (await async_client.get("/api/v1/officer/queue?limit=50", headers=off_headers)).json()
    q_match = next(x for x in queue_res["items"] if x["grievance_id"] == gid1)
    assert q_match["sla_days"] == 2

    track_res = (await async_client.get(f"/api/grievances/{gid1}", headers=off_headers)).json()
    assert track_res["sla_days"] == 2
    assert track_res["sla_due_at"] == upd_data["sla_update"]["sla_due_at"]

    fw_orders = (await async_client.get("/api/v1/field/work-orders?limit=50", headers=fw_headers)).json()
    fw_match = next(x for x in fw_orders["items"] if x["grievance_id"] == gid1)
    assert fw_match["sla_days"] == 2
    assert fw_match["sla_due_at"] == upd_data["sla_update"]["sla_due_at"]

    # 6. Officer updates SLA with apply_to_category_policy=True -> propagates to Category Master & sibling open gid2!
    cat_prop = await async_client.patch(
        f"/api/v1/officer/cases/{gid1}/sla",
        headers=off_headers,
        json={"sla_days": 3, "apply_to_category_policy": True, "reason": "Tighten C001 SLA to 3 days"},
    )
    assert cat_prop.status_code == 200, cat_prop.text
    cp_data = cat_prop.json()
    assert cp_data["category_policy_updated"] is True
    assert gid2 in cp_data["propagated_ids"]

    cats_now = (await async_client.get("/api/categories")).json()["items"]
    c001 = next(c for c in cats_now if c["category_id"] == "C001")
    assert c001["sla_days"] == 3

    g2_now = (await async_client.get(f"/api/grievances/{gid2}", headers=off_headers)).json()
    assert g2_now["sla_days"] == 3

    # 7. Officer updates Category Master SLA directly via /api/v1/policy/live/categories/{id}/sla -> 4 days!
    cat_direct = await async_client.patch(
        "/api/v1/policy/live/categories/C001/sla",
        headers=off_headers,
        json={"sla_days": 4, "reevaluate_open_cases": True},
    )
    assert cat_direct.status_code == 200, cat_direct.text
    cd_data = cat_direct.json()
    assert cd_data["sla_days"] == 4
    assert cd_data["affected_open_cases"] >= 2

    cats_after = (await async_client.get("/api/categories")).json()["items"]
    assert next(c for c in cats_after if c["category_id"] == "C001")["sla_days"] == 4
    assert (await async_client.get(f"/api/grievances/{gid1}", headers=off_headers)).json()["sla_days"] == 4
    assert (await async_client.get(f"/api/grievances/{gid2}", headers=off_headers)).json()["sla_days"] == 4
    fw_after = (await async_client.get("/api/v1/field/work-orders?limit=50", headers=fw_headers)).json()
    assert next(x for x in fw_after["items"] if x["grievance_id"] == gid1)["sla_days"] == 4
