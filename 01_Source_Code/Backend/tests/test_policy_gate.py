from __future__ import annotations

import csv
import pytest
from sqlmodel import select

from app.agents.policy_agent import evaluate_policy_gate
from app.config import settings
from app.db.models import Category, Grievance


SENSITIVE_CATEGORY_IDS = ("C010", "C017", "C018", "C026", "C030")


@pytest.mark.asyncio
async def test_all_five_sensitive_categories_never_auto_close(db_session_fixture):
    """All 5 sensitive categories from Category Master MUST hold in human queue even at 0.99 confidence."""
    for cid in SENSITIVE_CATEGORY_IDS:
        cat = await db_session_fixture.get(Category, cid)
        assert cat is not None, f"Missing category {cid}"
        assert cat.sensitive is True
        assert cat.identity_hiding is True
        assert cat.auto_resolution_allowed is False

        decision = evaluate_policy_gate(
            category_row=cat,
            ai_confidence=0.99,
            user_requested_confidential=False,
            prompt_flags=[],
        )
        assert decision["decision"] == "HUMAN_QUEUE"
        assert decision["auto_close_allowed"] is False
        assert decision["mask_identity"] is True
        assert decision["sensitive"] is True
        assert decision["identity_hiding"] is True
        assert decision["target_status"] == "Policy Held"
        assert decision["rule"] == "RULE_SENSITIVE_MANDATORY_HUMAN"


@pytest.mark.asyncio
async def test_routine_category_with_confidential_toggle_holds_for_human(db_session_fixture):
    """Even a routine category (C003) MUST hold and mask PII when citizen requests confidentiality."""
    cat = await db_session_fixture.get(Category, "C003")
    assert cat is not None
    assert cat.sensitive is False
    assert cat.auto_resolution_allowed is True

    decision = evaluate_policy_gate(
        category_row=cat,
        ai_confidence=0.95,
        user_requested_confidential=True,
        prompt_flags=[],
    )
    assert decision["decision"] == "HUMAN_QUEUE"
    assert decision["auto_close_allowed"] is False
    assert decision["mask_identity"] is True
    assert decision["identity_hiding"] is True
    assert decision["rule"] == "RULE_IDENTITY_HIDING_HUMAN"


@pytest.mark.asyncio
async def test_low_confidence_and_unknown_category_hold_in_human_queue(db_session_fixture):
    """Low confidence (<0.78) and unknown categories must never auto-route or auto-close."""
    cat = await db_session_fixture.get(Category, "C001")
    low_conf = evaluate_policy_gate(
        category_row=cat,
        ai_confidence=0.52,
        user_requested_confidential=False,
    )
    assert low_conf["decision"] == "HUMAN_QUEUE"
    assert low_conf["auto_close_allowed"] is False
    assert low_conf["rule"] == "RULE_LOW_CONFIDENCE"

    unknown = evaluate_policy_gate(
        category_row=None,
        ai_confidence=0.98,
        user_requested_confidential=False,
    )
    assert unknown["decision"] == "HUMAN_QUEUE"
    assert unknown["auto_close_allowed"] is False
    assert unknown["rule"] == "RULE_UNKNOWN_CATEGORY"


@pytest.mark.asyncio
async def test_routine_high_confidence_routes_cleanly(db_session_fixture):
    """Routine category with confidence >= threshold and no flags allows auto-route."""
    cat = await db_session_fixture.get(Category, "C003")
    decision = evaluate_policy_gate(
        category_row=cat,
        ai_confidence=0.92,
        user_requested_confidential=False,
        prompt_flags=[],
    )
    assert decision["decision"] == "AUTO_ROUTE"
    assert decision["auto_close_allowed"] is True
    assert decision["mask_identity"] is False
    assert decision["rule"] == "RULE_ROUTINE_CONFIDENT"


@pytest.mark.asyncio
async def test_seeded_history_has_zero_sensitive_auto_closed(db_session_fixture):
    """Verify provided mock_grievance_history.csv & seeded DB contain zero sensitive auto-closed rows."""
    stmt = select(Grievance).where(Grievance.sensitive == True, Grievance.ai_auto_closed == True)  # noqa: E712
    bad_rows = (await db_session_fixture.exec(stmt)).all()
    assert len(bad_rows) == 0

    with settings.HISTORY_CSV.open("r", encoding="utf-8-sig") as fh:
        csv_bad = [
            r
            for r in csv.DictReader(fh)
            if str(r.get("sensitive", "")).strip().lower() == "true"
            and str(r.get("ai_auto_closed", "")).strip().lower() == "true"
        ]
    assert len(csv_bad) == 0
