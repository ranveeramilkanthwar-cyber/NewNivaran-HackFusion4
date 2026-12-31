from __future__ import annotations

import pytest
from sqlmodel import select

from app.agents.action_agent import reopen_on_dispute
from app.db.models import AuditLog, Grievance, WorkOrder, utcnow


@pytest.mark.asyncio
async def test_dispute_automatically_reopens_case_and_logs_audit(db_session_fixture):
    """Disputing an auto-resolved ticket MUST reopen status='Disputed', clear ai_auto_closed, and log audit."""
    grievance = Grievance(
        grievance_id="GRV-95001",
        complaint_text="Streetlight not working near Mukhed Town market road.",
        category_id="C009",
        category="Street Lighting and Electricity",
        subcategory="Streetlight not working",
        department_id="D005",
        broad_location_taluka="Mukhed",
        broad_location_locality="Mukhed Town",
        submission_date=utcnow(),
        resolution_date=utcnow(),
        status="Resolved",
        resolution_actor="AI_SYSTEM",
        ai_auto_closed=True,
        priority="MEDIUM",
        sla_days=5,
    )
    db_session_fixture.add(grievance)
    await db_session_fixture.commit()

    result = await reopen_on_dispute(
        db_session_fixture,
        grievance_id="GRV-95001",
        reason="Pole light is still completely dark at night.",
    )
    await db_session_fixture.commit()

    assert result["status"] == "Disputed"
    assert result["ai_auto_closed"] is False
    assert result["resolution_actor"] == "NOT_RESOLVED"

    refreshed = await db_session_fixture.get(Grievance, "GRV-95001")
    assert refreshed is not None
    assert refreshed.status == "Disputed"
    assert refreshed.ai_auto_closed is False
    assert refreshed.resolution_date is None
    assert "still completely dark" in refreshed.citizen_feedback

    audits = (
        await db_session_fixture.exec(
            select(AuditLog).where(AuditLog.grievance_id == "GRV-95001")
        )
    ).all()
    actors = {a.actor for a in audits}
    actions = {a.action_type for a in audits}
    assert "CITIZEN" in actors
    assert "AI_SYSTEM" in actors
    assert "CITIZEN_DISPUTE" in actions
    assert "DISPUTE_ESCALATION_DISPATCH" in actions

    wos = (
        await db_session_fixture.exec(
            select(WorkOrder).where(WorkOrder.grievance_id == "GRV-95001")
        )
    ).all()
    assert len(wos) >= 1


@pytest.mark.asyncio
async def test_api_confirm_and_dispute_loop_e2e(async_client):
    """Full HTTP confirm vs dispute loop via /api/v1/grievances/{id}/confirm and /dispute."""
    create_res = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Garbage has been dumped in an open plot near Ardhapur Town market.",
            "category_id": "C007",
            "broad_location_taluka": "Ardhapur",
            "broad_location_locality": "Ardhapur Town",
            "detected_language": "en",
        },
    )
    assert create_res.status_code in (200, 201)
    gid = create_res.json()["grievance_id"]

    # Confirm with 5 stars
    conf_res = await async_client.post(
        f"/api/v1/grievances/{gid}/confirm",
        json={"rating": 5, "feedback": "Cleaned promptly!"},
    )
    assert conf_res.status_code == 200
    conf_data = conf_res.json()
    assert conf_data["status"] == "Closed"
    assert conf_data["citizen_rating"] == 5

    # Now citizen disputes because dumping resumed
    disp_res = await async_client.post(
        f"/api/v1/grievances/{gid}/dispute",
        json={"reason": "Garbage pile returned after 2 hours."},
    )
    assert disp_res.status_code == 200
    disp_data = disp_res.json()
    assert disp_data["status"] == "Disputed"
    assert disp_data["ai_auto_closed"] is False
