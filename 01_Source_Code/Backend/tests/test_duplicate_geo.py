from __future__ import annotations

from datetime import timedelta
import pytest
from sqlmodel import select

from app.agents.duplicate_agent import detect_and_group_duplicate, get_taluka_h3_cell
from app.db.models import Grievance, IncidentGroup, utcnow


@pytest.mark.asyncio
async def test_h3_geo_duplicate_clustering_preserves_every_grv_id(db_session_fixture):
    """Nearby reports within 72h group under one INC- root while preserving every unique GRV-ID."""
    now = utcnow()
    cell = get_taluka_h3_cell("Nanded", "Vazirabad")
    assert cell and len(cell) >= 10

    g1 = Grievance(
        grievance_id="GRV-90001",
        complaint_text="Water pipeline leaking heavily near Vazirabad main road in Nanded.",
        category_id="C003",
        category="Water Supply",
        subcategory="Pipeline leakage",
        department_id="D002",
        broad_location_taluka="Nanded",
        broad_location_locality="Vazirabad",
        h3_cell_index=cell,
        submission_date=now - timedelta(hours=4),
        status="Submitted",
        priority="HIGH",
        sla_days=3,
    )
    g2 = Grievance(
        grievance_id="GRV-90002",
        complaint_text="Drinking water pipeline leaking heavily near Vazirabad main road Nanded.",
        category_id="C003",
        category="Water Supply",
        subcategory="Pipeline leakage",
        department_id="D002",
        broad_location_taluka="Nanded",
        broad_location_locality="Vazirabad",
        h3_cell_index=cell,
        submission_date=now - timedelta(hours=1),
        status="Submitted",
        priority="HIGH",
        sla_days=3,
    )
    db_session_fixture.add(g1)
    db_session_fixture.add(g2)
    await db_session_fixture.commit()

    res1 = await detect_and_group_duplicate(db_session_fixture, g1)
    await db_session_fixture.commit()
    res2 = await detect_and_group_duplicate(db_session_fixture, g2)
    await db_session_fixture.commit()

    assert res2["is_duplicate"] is True
    assert res2["incident_group_id"] is not None
    assert res2["incident_group_id"].startswith("INC-")
    assert g1.incident_group_id == g2.incident_group_id == res2["incident_group_id"]

    # Zero silent drops: both GRV IDs remain independently queryable in DB
    fetched1 = await db_session_fixture.get(Grievance, "GRV-90001")
    fetched2 = await db_session_fixture.get(Grievance, "GRV-90002")
    assert fetched1 is not None and fetched2 is not None
    assert fetched1.grievance_id != fetched2.grievance_id

    grp = await db_session_fixture.get(IncidentGroup, res2["incident_group_id"])
    assert grp is not None
    assert grp.linked_ticket_count >= 2


@pytest.mark.asyncio
async def test_different_taluka_or_expired_window_does_not_false_merge(db_session_fixture):
    """Tickets in different talukas or >72h apart must NOT falsely cluster together."""
    now = utcnow()
    g_nanded = Grievance(
        grievance_id="GRV-90010",
        complaint_text="Blocked drainage near Vazirabad in Nanded overflowing onto street.",
        category_id="C008",
        department_id="D003",
        broad_location_taluka="Nanded",
        broad_location_locality="Vazirabad",
        submission_date=now - timedelta(hours=100),  # Outside 72h window
        status="Submitted",
        priority="HIGH",
        sla_days=2,
    )
    g_kinwat = Grievance(
        grievance_id="GRV-90011",
        complaint_text="Blocked drainage near Kinwat Town overflowing onto street.",
        category_id="C008",
        department_id="D003",
        broad_location_taluka="Kinwat",
        broad_location_locality="Kinwat Town",
        submission_date=now,
        status="Submitted",
        priority="HIGH",
        sla_days=2,
    )
    db_session_fixture.add(g_nanded)
    db_session_fixture.add(g_kinwat)
    await db_session_fixture.commit()

    await detect_and_group_duplicate(db_session_fixture, g_nanded)
    res_kinwat = await detect_and_group_duplicate(db_session_fixture, g_kinwat)
    await db_session_fixture.commit()

    assert res_kinwat["is_duplicate"] is False
    if g_nanded.incident_group_id and g_kinwat.incident_group_id:
        assert g_nanded.incident_group_id != g_kinwat.incident_group_id

    all_ids = set(
        (await db_session_fixture.exec(select(Grievance.grievance_id).where(Grievance.grievance_id.in_(["GRV-90010", "GRV-90011"])))).all()
    )
    assert all_ids == {"GRV-90010", "GRV-90011"}
