"""E2E tests for Area/Ward-Wise Duplicate Deduplication, Single Main Officer Queue Problem, & Full Cluster Sync."""
from __future__ import annotations

import io

from PIL import Image, ImageDraw
import pytest


def _make_jpg() -> bytes:
    img = Image.new("RGB", (160, 160), (45, 130, 80))
    ImageDraw.Draw(img).rectangle((20, 20, 140, 140), fill=(210, 230, 210))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_area_ward_duplicate_single_officer_problem_and_full_cluster_sync(async_client):
    """Verify:
    1. 3 citizens filing the same water pipeline leak in Ward 01 Vazirabad (D001/C003) group into ONE cluster.
    2. A 4th citizen filing the same issue in Ward 02 CIDCO stays SEPARATE (never merged across wards!).
    3. Officer Queue shows ONLY ONE main problem for Ward 01 Vazirabad with `duplicate_count == 2` (`cluster_total_count == 3`).
    4. Field Worker sees ONLY ONE deduplicated work order for Ward 01 Vazirabad with `duplicate_count == 2`.
    5. SLA change, Officer Work-Order Crew Dispatch, Field Worker Direct Photos, Field Worker Progress (`ON_SITE` -> `WORK_COMPLETED`),
       and Officer Solution/Status ALL automatically sync & appear on EVERY linked duplicate grievance in Ward 01 Vazirabad —
       and NEVER touch the separate Ward 02 CIDCO grievance!
    """
    off_login = await async_client.post(
        "/api/v1/auth/demo-login",
        json={"role": "NODAL_ADMIN", "department_id": "D020"},
    )
    assert off_login.status_code == 200
    off_headers = {"Authorization": f"Bearer {off_login.json()['access_token']}"}

    fw_login = await async_client.post(
        "/api/v1/auth/demo-login",
        json={"role": "FIELD_WORKER", "department_id": "D002"},
    )
    assert fw_login.status_code == 200
    fw_headers = {"Authorization": f"Bearer {fw_login.json()['access_token']}"}

    # 1. Three citizens report the SAME water pipeline leak in Ward 01 Vazirabad (including phonetic spelling 'Wazirabad')
    r1 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Drinking water pipeline leaking heavily near Vazirabad main chowk wasting clean water.",
            "summary": "Water pipeline leaking heavily in Vazirabad",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Ward 01 Vazirabad",
            "category_id": "C003",
            "language": "en",
        },
    )
    assert r1.status_code == 201, r1.text
    g1 = r1.json()["grievance_id"]

    r2 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Main water pipeline burst and leaking on Wazirabad road since morning.",
            "summary": "Water pipeline burst in Wazirabad",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Ward 1 Wazirabad",
            "category_id": "C003",
            "language": "en",
        },
    )
    assert r2.status_code == 201, r2.text
    g2 = r2.json()["grievance_id"]
    grp_id = r2.json()["incident_group_id"]
    assert grp_id, "Expected g2 to group into an IncidentGroup with g1!"

    r3 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Water pipe leakage on Vazirabad main road flooding the street.",
            "summary": "Water pipe leakage Vazirabad",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Vazirabad",
            "category_id": "C003",
            "language": "en",
        },
    )
    assert r3.status_code == 201, r3.text
    g3 = r3.json()["grievance_id"]
    assert r3.json()["incident_group_id"] == grp_id

    # 2. Different ward (Ward 02 CIDCO) MUST stay completely separate!
    r_other = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Drinking water pipeline leaking heavily in Ward 02 CIDCO sector.",
            "summary": "Water pipeline leaking in Ward 02 CIDCO",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Ward 02 CIDCO",
            "category_id": "C003",
            "language": "en",
        },
    )
    assert r_other.status_code == 201, r_other.text
    g_other = r_other.json()["grievance_id"]
    assert r_other.json()["incident_group_id"] != grp_id

    # 3. Officer Queue must collapse g1+g2+g3 into ONLY ONE main problem with duplicate_count == 2!
    q_resp = await async_client.get("/api/v1/officer/queue?limit=50", headers=off_headers)
    assert q_resp.status_code == 200
    q_items = q_resp.json()["items"]
    cluster_rows = [x for x in q_items if x.get("incident_group_id") == grp_id]
    assert len(cluster_rows) == 1, f"Expected ONLY 1 main problem in Officer Queue for cluster {grp_id}, got {len(cluster_rows)}"
    main_row = cluster_rows[0]
    assert main_row["grievance_id"] == g1
    assert main_row["duplicate_count"] == 2
    assert main_row["cluster_total_count"] == 3
    assert set(main_row["linked_grievance_ids"]) == {g1, g2, g3}

    # Separate Ward 02 CIDCO ticket is still its own row in the Officer Queue
    other_rows = [x for x in q_items if x["grievance_id"] == g_other]
    assert len(other_rows) == 1
    assert other_rows[0]["duplicate_count"] == 0

    # 4. Officer updates SLA Days on main problem g1 -> syncs automatically to g2 & g3 (and NOT g_other!)
    sla_resp = await async_client.patch(
        f"/api/v1/officer/cases/{g1}/sla",
        headers=off_headers,
        json={"sla_days": 2, "reason": "Urgent ward-wide water leak"},
    )
    assert sla_resp.status_code == 200, sla_resp.text
    for gid_x in (g1, g2, g3):
        t = (await async_client.get(f"/api/grievances/{gid_x}", headers=off_headers)).json()
        assert t["sla_days"] == 2, f"Expected SLA=2 synced to {gid_x}"
    t_other = (await async_client.get(f"/api/grievances/{g_other}", headers=off_headers)).json()
    assert t_other["sla_days"] != 2

    # 5. Officer assigns Field Crew on main problem g1 -> syncs to g2 & g3 and Field Worker sees ONLY ONE work order!
    wo_disp = await async_client.post(
        "/api/work-orders",
        headers=off_headers,
        json={"grievance_id": g1, "department_id": "D002", "notes": "Dispatch water crew to Ward 01 Vazirabad"},
    )
    assert wo_disp.status_code == 201, wo_disp.text
    wo_id = wo_disp.json()["work_order_id"]
    assert set(wo_disp.json()["synced_duplicate_ids"]) == {g2, g3}

    fw_list = (await async_client.get("/api/v1/field/work-orders?limit=50", headers=fw_headers)).json()["items"]
    fw_cluster_wos = [w for w in fw_list if w.get("incident_group_id") == grp_id]
    assert len(fw_cluster_wos) == 1, f"Expected ONLY 1 Field Worker work order for cluster {grp_id}, got {len(fw_cluster_wos)}"
    assert fw_cluster_wos[0]["duplicate_count"] == 2
    assert fw_cluster_wos[0]["cluster_total_count"] == 3

    # 6. Field Worker uploads direct site photo & marks completed -> photo & Resolved status sync to g1, g2 AND g3!
    ev_up = await async_client.post(
        f"/api/v1/field/work-orders/{wo_id}/evidence",
        headers=fw_headers,
        files={"file": ("site_fix.jpg", _make_jpg(), "image/jpeg")},
        data={"notes": "Replaced broken 6-inch water main joint in Vazirabad.", "mark_completed": "true"},
    )
    assert ev_up.status_code == 200, ev_up.text
    uploaded_key = ev_up.json()["uploaded_keys"][0]
    assert set(ev_up.json()["synced_duplicate_ids"]) == {g2, g3}

    for gid_x in (g1, g2, g3):
        t = (await async_client.get(f"/api/grievances/{gid_x}", headers=off_headers)).json()
        assert t["status"] == "Resolved", f"{gid_x} did not get Resolved from shared Field Worker completion!"
        assert uploaded_key in t["attachment_keys"], f"{gid_x} missing direct Field Worker photo {uploaded_key}!"
        assert any(fe.get("key") == uploaded_key for fe in t["field_evidence"]), f"{gid_x} missing field_evidence entry!"
        assert "Replaced broken 6-inch water main joint" in (t["resolution_text"] or "")

    # Verify separate Ward 02 CIDCO grievance was NOT touched by Ward 01 repair!
    t_other_after = (await async_client.get(f"/api/grievances/{g_other}", headers=off_headers)).json()
    assert t_other_after["status"] != "Resolved"
    assert uploaded_key not in t_other_after["attachment_keys"]


@pytest.mark.asyncio
async def test_multilingual_same_ward_grouping_and_retroactive_reconcile_and_traces_map(async_client):
    """Verify:
    1. Marathi + English complaints about the same issue in the exact same area (Vazirabad / वजिराबाद)
       group cleanly into ONE cluster even when locality is inside text!
    2. Pre-existing ungrouped open live grievances with separate WorkOrders get retroactively grouped
       by `POST /api/v1/clusters/reconcile` into ONE group, ONE Officer Queue row, ONE Field Worker WorkOrder,
       and officer/field updates sync to ALL grouped grievances!
    3. `/api/v1/public/traces` and `/traces` return the simple RAG, API, Database & Pipeline connections map.
    """
    from sqlmodel import select
    from app.db.models import Grievance, WorkOrder
    from app.db.session import async_session_factory

    off_login = await async_client.post(
        "/api/v1/auth/demo-login",
        json={"role": "NODAL_ADMIN", "department_id": "D020"},
    )
    assert off_login.status_code == 200
    off_headers = {"Authorization": f"Bearer {off_login.json()['access_token']}"}

    fw_login = await async_client.post(
        "/api/v1/auth/demo-login",
        json={"role": "FIELD_WORKER", "department_id": "D001"},
    )
    assert fw_login.status_code == 200
    fw_headers = {"Authorization": f"Bearer {fw_login.json()['access_token']}"}

    # 1. Multilingual (Marathi + English) exact-area duplicate in Taroda (even with blank locality on Marathi!)
    r_mr = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "तरोडा भागात मुख्य रस्त्यावर मोठे खड्डे पडले आहेत, गाड्या घसरत आहेत.",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "",
            "category_id": "C001",
            "language": "mr",
        },
    )
    assert r_mr.status_code == 201, r_mr.text
    g_mr = r_mr.json()["grievance_id"]

    r_en = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Deep potholes on main road causing traffic accidents near Taroda.",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Taroda",
            "category_id": "C001",
            "language": "en",
        },
    )
    assert r_en.status_code == 201, r_en.text
    g_en = r_en.json()["grievance_id"]
    assert r_en.json()["incident_group_id"], "Expected Marathi + English Taroda complaints to group automatically!"

    # 2. Simulate TWO pre-existing ungrouped current grievances in Shivaji Nagar with 2 separate active WorkOrders
    p1 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Road surface completely damaged near Shivaji Nagar bus stop.",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Shivaji Nagar",
            "category_id": "C001",
            "language": "en",
        },
    )
    assert p1.status_code == 201
    pg1 = p1.json()["grievance_id"]

    p2 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Broken road asphalt and potholes near Shivaji Nagar chowk.",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Shivaji Nagar",
            "category_id": "C001",
            "language": "en",
        },
    )
    assert p2.status_code == 201
    pg2 = p2.json()["grievance_id"]

    # Force both into a legacy ungrouped state (incident_group_id=None + 2 separate ASSIGNED WorkOrders)
    async with async_session_factory() as db:
        g_row1 = await db.get(Grievance, pg1)
        g_row2 = await db.get(Grievance, pg2)
        g_row1.incident_group_id = None
        g_row2.incident_group_id = None
        db.add(g_row1)
        db.add(g_row2)
        existing_wos = list((await db.execute(select(WorkOrder).where(WorkOrder.grievance_id.in_([pg1, pg2])))).scalars().all())
        for w in existing_wos:
            w.incident_group_id = None
            w.work_status = "ASSIGNED"
            w.assigned_worker_id = "FW-D001"
            db.add(w)
        if not any(w.grievance_id == pg2 for w in existing_wos):
            db.add(
                WorkOrder(
                    work_order_id="WO-LEGACY-DUP2",
                    grievance_id=pg2,
                    department_id="D001",
                    mock_webhook_id="MOCK-WEBHOOK-D001",
                    target_url="mock://MOCK-WEBHOOK-D001",
                    payload_json="{}",
                    delivery_status="DISPATCHED_MOCK",
                    http_status=200,
                    idempotency_key="legacy-dup-2",
                    assigned_worker_id="FW-D001",
                    assigned_worker_name="Field Crew PWD",
                    work_status="ASSIGNED",
                )
            )
        await db.commit()

    # Run retroactive reconciliation endpoint!
    rec = await async_client.post("/api/v1/clusters/reconcile", headers=off_headers)
    assert rec.status_code == 200, rec.text
    rec_data = rec.json()
    assert rec_data["groups_reconciled"] >= 1
    assert rec_data["grievances_grouped"] >= 2

    t1 = (await async_client.get(f"/api/grievances/{pg1}", headers=off_headers)).json()
    t2 = (await async_client.get(f"/api/grievances/{pg2}", headers=off_headers)).json()
    assert t1["incident_group_id"] and t1["incident_group_id"] == t2["incident_group_id"]
    rec_grp = t1["incident_group_id"]

    # Officer Queue shows ONLY 1 main problem for the reconciled Shivaji Nagar group
    q_items = (await async_client.get("/api/v1/officer/queue?limit=60", headers=off_headers)).json()["items"]
    shiv_rows = [x for x in q_items if x.get("incident_group_id") == rec_grp]
    assert len(shiv_rows) == 1
    assert shiv_rows[0]["duplicate_count"] == 1
    assert set(shiv_rows[0]["linked_grievance_ids"]) == {pg1, pg2}

    # Field Worker sees ONLY 1 active WorkOrder for the reconciled group
    fw_items = (await async_client.get("/api/v1/field/work-orders?limit=60", headers=fw_headers)).json()["items"]
    fw_shiv = [w for w in fw_items if w.get("incident_group_id") == rec_grp]
    assert len(fw_shiv) == 1
    assert fw_shiv[0]["duplicate_count"] == 1

    # Officer inspecting duplicate pg2 ALSO sees the shared cluster WorkOrder!
    det2 = (await async_client.get(f"/api/v1/officer/cases/{pg2}", headers=off_headers)).json()
    assert len(det2["work_orders"]) >= 1
    assert det2["work_orders"][0]["work_status"] != "CLUSTER_PENDING_DISPATCH"

    # Officer resolving pg1 syncs Resolved + resolution_text to pg2!
    res_up = await async_client.patch(
        f"/api/grievances/{pg1}/status",
        headers=off_headers,
        json={"status": "Resolved", "resolution_text": "Shivaji Nagar road resurfaced for all residents."},
    )
    assert res_up.status_code == 200, res_up.text
    t2_after = (await async_client.get(f"/api/grievances/{pg2}", headers=off_headers)).json()
    assert t2_after["status"] == "Resolved"
    assert "Shivaji Nagar road resurfaced" in (t2_after["resolution_text"] or "")

    # 3. Verify /api/v1/public/traces?summary_only=true returns zero grievances & /traces shows minimalistic diagrams
    tr_sum = await async_client.get("/api/v1/public/traces?summary_only=true&limit=1")
    assert tr_sum.status_code == 200
    sum_json = tr_sum.json()
    assert sum_json["traces"] == []
    assert sum_json["total_traces"] == 0
    sc = sum_json.get("system_connections") or {}
    assert sc["rag"]["status"] == "ACTIVE"
    assert sc["apis"]["status"] == "ACTIVE"
    assert sc["database"]["status"] == "ACTIVE"
    assert len(sc["pipeline_steps"]) == 6

    tr_html = await async_client.get("/traces")
    assert tr_html.status_code == 200
    assert "Full System Connections" in tr_html.text
    assert "How Tracking Works (Langfuse + SHA-256 Ledger)" in tr_html.text
    assert "How RAG Case Memory Connects (Evidence-Only)" in tr_html.text
    assert "agent_1_intake_verification" in tr_html.text
    assert "agent_2_case_memory_rag" in tr_html.text
    assert "agent_3_policy_master_gate" in tr_html.text
    assert "agent_4_duplicate_geo_clustering" in tr_html.text
    assert "agent_5_predictive_sla_priority" in tr_html.text
    assert "agent_6_action_dispatch" in tr_html.text
    assert "summary_only=true" in tr_html.text
    assert "traces-container" not in tr_html.text
    assert "gid-search" not in tr_html.text


@pytest.mark.asyncio
async def test_multifactor_gps_radius_lane_conflict_and_officer_split_merge(async_client):
    """Verify:
    1. Two open complaints within 250m GPS radius (even different wording) GROUP with GPS distance factor chip!
    2. Two complaints with identical text > 1 km apart by precise GPS stay SEPARATE!
    3. Explicit Lane 2 vs Lane 7 in same ward stays SEPARATE; Lane 3 vs गल्ली 3 GROUPS!
    4. Officer manual split & manual merge APIs work cleanly with full queue reflection!
    """
    off_login = await async_client.post(
        "/api/v1/auth/demo-login",
        json={"role": "NODAL_ADMIN", "department_id": "D020"},
    )
    assert off_login.status_code == 200
    off_headers = {"Authorization": f"Bearer {off_login.json()['access_token']}"}

    # 1. GPS Radius Match (~55m apart in Nanded)
    g_gps_1 = (await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Open manhole hazard right outside shop.",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Bhagya Nagar",
            "category_id": "C001",
            "latitude": 19.16100,
            "longitude": 77.31100,
            "location_source": "map_pin",
        },
    )).json()["grievance_id"]

    r_gps_2 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Broken slab hole near corner.",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Bhagya Nagar",
            "category_id": "C001",
            "latitude": 19.16140,
            "longitude": 77.31130,
            "location_source": "gps_live",
        },
    )
    assert r_gps_2.status_code == 201
    g_gps_2 = r_gps_2.json()["grievance_id"]
    gps_grp = r_gps_2.json()["incident_group_id"]
    assert gps_grp, "Expected tickets ~55m apart by GPS to group!"

    # 2. Far GPS Guard (~1.4 km apart -> MUST stay separate even with same text & locality!)
    r_gps_far = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Open manhole hazard right outside shop.",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Bhagya Nagar",
            "category_id": "C001",
            "latitude": 19.17400,
            "longitude": 77.31100,
            "location_source": "map_pin",
        },
    )
    assert r_gps_far.status_code == 201
    g_gps_far = r_gps_far.json()["grievance_id"]
    assert r_gps_far.json()["incident_group_id"] != gps_grp, "Tickets ~1.4 km apart MUST NOT group!"

    # 3. Lane 2 vs Lane 7 conflict in same ward -> MUST stay separate!
    r_l2 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Big pothole on Lane 2 inside Anand Nagar.",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Anand Nagar",
            "category_id": "C001",
        },
    )
    g_l2 = r_l2.json()["grievance_id"]
    r_l7 = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Big pothole on Lane 7 inside Anand Nagar.",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Anand Nagar",
            "category_id": "C001",
        },
    )
    g_l7 = r_l7.json()["grievance_id"]
    assert r_l7.json()["incident_group_id"] is None or r_l7.json()["incident_group_id"] != r_l2.json()["incident_group_id"]

    # 4. Lane 3 + Marathi गल्ली ३ in Ganesh Nagar -> MUST group!
    r_l3_en = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Drain water overflowing on Lane 3 near temple.",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Ganesh Nagar",
            "category_id": "C001",
        },
    )
    r_l3_mr = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "गणेश नगर गल्ली ३ मंदिराजवळ रस्ता खराब झाला आहे.",
            "broad_location_taluka": "Nanded",
            "broad_location_locality": "Ganesh Nagar",
            "category_id": "C001",
            "language": "mr",
        },
    )
    assert r_l3_mr.json()["incident_group_id"], "Expected Lane 3 + Marathi गल्ली ३ to group!"

    # Check Officer Queue returns rich duplicate_evidence chips
    q_items = (await async_client.get("/api/v1/officer/queue?limit=80", headers=off_headers)).json()["items"]
    gps_row = next(x for x in q_items if x.get("incident_group_id") == gps_grp)
    ev = gps_row.get("duplicate_evidence") or {}
    assert ev.get("distance_m") is not None and ev["distance_m"] < 100
    assert any("GPS" in f for f in (ev.get("factors") or []))

    # 5. Officer Split g_gps_2 out of gps_grp -> both become independent!
    sp = await async_client.post(f"/api/v1/clusters/{gps_grp}/split/{g_gps_2}", headers=off_headers)
    assert sp.status_code == 200, sp.text
    t2_after_split = (await async_client.get(f"/api/grievances/{g_gps_2}", headers=off_headers)).json()
    assert t2_after_split["incident_group_id"] is None

    # 6. Officer Manual Merge g_l2 + g_l7 back together!
    mg = await async_client.post(
        "/api/v1/clusters/merge",
        headers=off_headers,
        json={"primary_grievance_id": g_l2, "duplicate_grievance_ids": [g_l7]},
    )
    assert mg.status_code == 200, mg.text
    assert mg.json()["linked_ticket_count"] == 2
    assert set(mg.json()["linked_grievance_ids"]) == {g_l2, g_l7}
