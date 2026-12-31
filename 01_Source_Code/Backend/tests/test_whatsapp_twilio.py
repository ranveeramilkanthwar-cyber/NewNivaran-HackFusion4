"""Comprehensive tests for Twilio WhatsApp integration (Sandbox + Production + 2-Way Webhook)."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlmodel import select

from app.config import settings
from app.db.media_store import save_media_asset
from app.db.models import CitizenUser, Grievance, WhatsAppBinding, WhatsAppSession
import app.db.session as db_session
from app.security.pii_vault import compute_blind_index
from app.whatsapp_client import (
    build_signed_media_url,
    compute_twilio_signature,
    normalize_whatsapp_address,
    queue_pending_wa_otp,
    send_otp_via_whatsapp,
    sign_media_token,
    verify_media_token,
    verify_twilio_signature,
)


def test_phone_normalization_and_signature():
    assert normalize_whatsapp_address("9876543210") == "whatsapp:+919876543210"
    assert normalize_whatsapp_address("+91 9823456710") == "whatsapp:+919823456710"
    assert normalize_whatsapp_address("whatsapp:+919822334455") == "whatsapp:+919822334455"
    with pytest.raises(ValueError):
        normalize_whatsapp_address("abc")

    token = "test_twilio_auth_token_123"
    url = "https://example.org/api/v1/whatsapp/webhook"
    params = {"From": "whatsapp:+919822334455", "Body": "Water pipe leak near Vazirabad"}
    sig = compute_twilio_signature(token, url, params)
    orig_tok = settings.TWILIO_AUTH_TOKEN
    orig_val = settings.TWILIO_WHATSAPP_VALIDATE_SIGNATURE
    try:
        settings.TWILIO_AUTH_TOKEN = token
        settings.TWILIO_WHATSAPP_VALIDATE_SIGNATURE = True
        assert verify_twilio_signature([url], params, sig) is True
        assert verify_twilio_signature([url], params, "invalid_sig") is False
    finally:
        settings.TWILIO_AUTH_TOKEN = orig_tok
        settings.TWILIO_WHATSAPP_VALIDATE_SIGNATURE = orig_val


def test_signed_media_token_roundtrip():
    tok = sign_media_token("wa_demo_photo.jpg", ttl_seconds=120)
    assert verify_media_token("wa_demo_photo.jpg", tok) is True
    assert verify_media_token("other_photo.jpg", tok) is False
    assert verify_media_token("wa_demo_photo.jpg", tok + "x") is False
    orig_base = settings.PUBLIC_BASE_URL
    try:
        settings.PUBLIC_BASE_URL = "https://newnivaran.example.org"
        url = build_signed_media_url("wa_demo_photo.jpg")
        assert url and url.startswith("https://newnivaran.example.org/api/v1/whatsapp/media/wa_demo_photo.jpg?token=")
    finally:
        settings.PUBLIC_BASE_URL = orig_base


@pytest.mark.asyncio
async def test_whatsapp_status_and_signed_media_proxy(async_client):
    r_status = await async_client.get("/api/v1/whatsapp/status")
    assert r_status.status_code == 200
    data = r_status.json()
    assert data["two_way_enabled"] is True
    assert "mode" in data
    assert "account_sid" not in json.dumps(data).lower()
    assert "auth_token" not in json.dumps(data).lower()

    # Floating WhatsApp dock button temporarily removed from site per user request (test by direct link)
    widget_js = await async_client.get("/static/js/assistant_widget.js?v=20261231e")
    assert widget_js.status_code == 200
    assert 'id="nn-wa-dock-btn"' not in widget_js.text
    assert 'id="nn-niva-icon-btn"' in widget_js.text

    # Save a valid JPEG in persistent MediaAsset DB
    jpeg_bytes = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
    async with db_session.async_session_factory() as session:
        await save_media_asset(
            session,
            attachment_key="wa_test_img.jpg",
            content=jpeg_bytes,
            content_type="image/jpeg",
            media_type="image",
            uploader_role="CITIZEN",
        )
        await session.commit()

    bad = await async_client.get("/api/v1/whatsapp/media/wa_test_img.jpg?token=bad.token1234567890")
    assert bad.status_code == 403

    good_tok = sign_media_token("wa_test_img.jpg", ttl_seconds=300)
    ok = await async_client.get(f"/api/v1/whatsapp/media/wa_test_img.jpg?token={good_tok}")
    assert ok.status_code == 200
    assert ok.content == jpeg_bytes
    assert ok.headers["content-type"].startswith("image/jpeg")


@pytest.mark.asyncio
async def test_otp_sandbox_and_production_template_modes(monkeypatch):
    captured = []

    class FakeResp:
        status_code = 201

        def json(self):
            return {"sid": "SM1234567890"}

    class FakeAsyncClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, data=None, auth=None):
            captured.append({"url": url, "data": dict(data or []), "auth": auth})
            return FakeResp()

    monkeypatch.setattr("app.whatsapp_client.httpx.AsyncClient", FakeAsyncClient)
    monkeypatch.setattr(settings, "TWILIO_ACCOUNT_SID", "ACdemo1234567890")
    monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", "auth_demo_secret")
    monkeypatch.setattr(settings, "TWILIO_API_KEY_SID", "")
    monkeypatch.setattr(settings, "TWILIO_API_KEY_SECRET", "")
    monkeypatch.setattr(settings, "TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")

    # 1. Sandbox mode uses Body
    monkeypatch.setattr(settings, "TWILIO_WHATSAPP_MODE", "sandbox")
    monkeypatch.setattr(settings, "TWILIO_WHATSAPP_OTP_CONTENT_SID", "")
    ok1, reason1 = await send_otp_via_whatsapp("9822001122", "456789")
    assert ok1 is True and reason1 == "delivered"
    assert captured[-1]["data"]["To"] == "whatsapp:+919822001122"
    assert "456789" in captured[-1]["data"]["Body"]
    assert "ContentSid" not in captured[-1]["data"]
    assert captured[-1]["auth"] == ("ACdemo1234567890", "auth_demo_secret")

    # 1b. API Key SID (SK...) + Secret works without Auth Token
    monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", "")
    monkeypatch.setattr(settings, "TWILIO_API_KEY_SID", "SKdemoKeySid001")
    monkeypatch.setattr(settings, "TWILIO_API_KEY_SECRET", "sk_secret_demo")
    ok1b, reason1b = await send_otp_via_whatsapp("9822001122", "112233")
    assert ok1b is True and reason1b == "delivered"
    assert captured[-1]["auth"] == ("SKdemoKeySid001", "sk_secret_demo")

    # 2. Production mode uses approved ContentSid template
    monkeypatch.setattr(settings, "TWILIO_WHATSAPP_MODE", "production")
    monkeypatch.setattr(settings, "TWILIO_WHATSAPP_OTP_CONTENT_SID", "HXotpTemplate001")
    ok2, reason2 = await send_otp_via_whatsapp("9822001122", "654321")
    assert ok2 is True and reason2 == "delivered_template"
    assert captured[-1]["data"]["ContentSid"] == "HXotpTemplate001"
    assert json.loads(captured[-1]["data"]["ContentVariables"]) == {"1": "654321"}


@pytest.mark.asyncio
async def test_webhook_signature_opt_in_otp_intake_and_owner_isolation(async_client, monkeypatch):
    monkeypatch.setattr(settings, "TWILIO_ACCOUNT_SID", "ACdemo1234567890")
    monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", "webhook_test_secret_xyz")
    monkeypatch.setattr(settings, "TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")
    monkeypatch.setattr(settings, "TWILIO_WHATSAPP_MODE", "sandbox")
    monkeypatch.setattr(settings, "TWILIO_WHATSAPP_VALIDATE_SIGNATURE", True)
    monkeypatch.setattr(settings, "PUBLIC_BASE_URL", "https://newnivaran.example.org")

    def sign_form(form_dict):
        return compute_twilio_signature(
            "webhook_test_secret_xyz",
            "https://newnivaran.example.org/api/v1/whatsapp/webhook",
            form_dict,
        )

    # 1. Invalid signature is rejected with 403
    bad_form = {"From": "whatsapp:+919822778899", "Body": "HI"}
    r_bad = await async_client.post(
        "/api/v1/whatsapp/webhook",
        data=bad_form,
        headers={"X-Twilio-Signature": "forged_sig"},
    )
    assert r_bad.status_code == 403

    # 2. Queued OTP flushes on sandbox JOIN / HI reply + shows prescribed menu
    blind_a = compute_blind_index("9822778899")
    import time
    queue_pending_wa_otp(blind_a, "789012", time.time() + 300, "+91 ******8899")
    join_form = {"From": "whatsapp:+919822778899", "Body": "join demo-nanded"}
    r_join = await async_client.post(
        "/api/v1/whatsapp/webhook",
        data=join_form,
        headers={"X-Twilio-Signature": sign_form(join_form)},
    )
    assert r_join.status_code == 200
    assert "789012" in r_join.text
    assert "<Response><Message>" in r_join.text
    assert "NEW" in r_join.text and "TRACK" in r_join.text and "ASK" in r_join.text

    # 2b. otp-status endpoint immediately detects queued WhatsApp OTP delivery
    r_otp_st = await async_client.get("/api/v1/citizen/register/otp-status?phone=9822778899")
    assert r_otp_st.status_code == 200
    st_json = r_otp_st.json()
    assert st_json["otp_sent"] is True
    assert st_json["whatsapp_sent"] is True
    assert st_json["whatsapp_linked"] is True

    # 2c. Multi-language switch (Marathi + Hinglish + Hindi)
    mr_form = {"From": "whatsapp:+919822778899", "Body": "LANG MR"}
    r_mr = await async_client.post(
        "/api/v1/whatsapp/webhook",
        data=mr_form,
        headers={"X-Twilio-Signature": sign_form(mr_form)},
    )
    assert r_mr.status_code == 200
    assert "नवीन तक्रार" in r_mr.text

    hi_form = {"From": "whatsapp:+919822778899", "Body": "LANG HI"}
    r_hi = await async_client.post(
        "/api/v1/whatsapp/webhook",
        data=hi_form,
        headers={"X-Twilio-Signature": sign_form(hi_form)},
    )
    assert r_hi.status_code == 200
    assert "नई शिकायत" in r_hi.text

    en_form = {"From": "whatsapp:+919822778899", "Body": "LANG EN"}
    await async_client.post("/api/v1/whatsapp/webhook", data=en_form, headers={"X-Twilio-Signature": sign_form(en_form)})

    # 3. Interactive Draft -> Update Landmark -> Confirm Submission (exact website draft flow)
    comp_form = {
        "From": "whatsapp:+919822778899",
        "Body": "Major water pipe leak near Vazirabad Nanded road",
        "Latitude": "19.1663",
        "Longitude": "77.3049",
        "ProfileName": "Demo Citizen A",
    }
    r_draft = await async_client.post(
        "/api/v1/whatsapp/webhook",
        data=comp_form,
        headers={"X-Twilio-Signature": sign_form(comp_form)},
    )
    assert r_draft.status_code == 200
    assert "Grievance Draft Ready" in r_draft.text
    assert "Locked from grievance" in r_draft.text
    assert "CRITICAL" in r_draft.text

    # Add landmark detail into saved draft
    lm_form = {"From": "whatsapp:+919822778899", "Body": "LANDMARK Near Old Bus Stand Vazirabad"}
    r_lm = await async_client.post(
        "/api/v1/whatsapp/webhook",
        data=lm_form,
        headers={"X-Twilio-Signature": sign_form(lm_form)},
    )
    assert r_lm.status_code == 200
    assert "CONFIRM" in r_lm.text

    # Confirm and commit to full 6-Agent LangGraph pipeline
    conf_form = {"From": "whatsapp:+919822778899", "Body": "CONFIRM", "ProfileName": "Demo Citizen A"}
    with patch("app.whatsapp_bot.process_grievance_task", new=AsyncMock()):
        r_comp = await async_client.post(
            "/api/v1/whatsapp/webhook",
            data=conf_form,
            headers={"X-Twilio-Signature": sign_form(conf_form)},
        )
    assert r_comp.status_code == 200
    assert "Grievance Submitted" in r_comp.text
    assert "CRITICAL" in r_comp.text

    import re
    m = re.search(r"Ticket ID:\*\s*`?([A-Z0-9-]+)`?", r_comp.text)
    assert m is not None
    tid = m.group(1)

    # 3a. Verify WhatsApp grievance appears cleanly inside Officer Portal Queue with source_channel
    login_off = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "supervisor@nanded.demo", "password": "TestSuiteOfficerPass!2026"},
    )
    assert login_off.status_code == 200
    q_res = await async_client.get("/api/v1/officer/queue?q=whatsapp")
    assert q_res.status_code == 200
    q_ids = {item["grievance_id"]: item for item in q_res.json().get("items", [])}
    assert tid in q_ids
    assert q_ids[tid]["source_channel"] == "whatsapp_twilio"

    # 3a-ii. Verify PIIVault owner lookup resolves unregistered WhatsApp citizen cleanly
    from app.whatsapp_client import _resolve_owner_whatsapp_context
    ctx = await _resolve_owner_whatsapp_context(tid)
    assert ctx["wa_addr"] == "whatsapp:+919822778899"
    assert ctx["name"] == "Demo Citizen A"

    # 3b. MY (Task 2) shows total count & ticket list
    my_form = {"From": "whatsapp:+919822778899", "Body": "2"}
    r_my = await async_client.post("/api/v1/whatsapp/webhook", data=my_form, headers={"X-Twilio-Signature": sign_form(my_form)})
    assert r_my.status_code == 200
    assert "Total *1*" in r_my.text
    assert tid in r_my.text

    # 3c. ASK NIVA (Task 5) & STATS (Task 6) work cleanly
    ask_form = {"From": "whatsapp:+919822778899", "Body": "ASK How many complaints do I have?"}
    r_ask = await async_client.post("/api/v1/whatsapp/webhook", data=ask_form, headers={"X-Twilio-Signature": sign_form(ask_form)})
    assert r_ask.status_code == 200
    assert "NIVA:" in r_ask.text and "1" in r_ask.text

    stats_form = {"From": "whatsapp:+919822778899", "Body": "6"}
    r_stats = await async_client.post("/api/v1/whatsapp/webhook", data=stats_form, headers={"X-Twilio-Signature": sign_form(stats_form)})
    assert r_stats.status_code == 200
    assert "District Live Summary" in r_stats.text

    # 4. Owner can check STATUS <tid> with full timeline updates
    st_ok = {"From": "whatsapp:+919822778899", "Body": f"STATUS {tid}"}
    r_st_ok = await async_client.post(
        "/api/v1/whatsapp/webhook",
        data=st_ok,
        headers={"X-Twilio-Signature": sign_form(st_ok)},
    )
    assert r_st_ok.status_code == 200
    assert f"NewNivaran Ticket: {tid}" in r_st_ok.text
    assert "Recent Timeline:" in r_st_ok.text
    assert "INTAKE_CONFIRMED" in r_st_ok.text

    # 5. Another citizen phone CANNOT read Citizen A's ticket
    st_other = {"From": "whatsapp:+919833445566", "Body": f"STATUS {tid}"}
    r_st_other = await async_client.post(
        "/api/v1/whatsapp/webhook",
        data=st_other,
        headers={"X-Twilio-Signature": sign_form(st_other)},
    )
    assert r_st_other.status_code == 200
    assert "not found under your verified WhatsApp number" in r_st_other.text

    # 5b. Owner confirms resolution via SATISFIED <tid>
    sat_form = {"From": "whatsapp:+919822778899", "Body": f"SATISFIED {tid}"}
    r_sat = await async_client.post("/api/v1/whatsapp/webhook", data=sat_form, headers={"X-Twilio-Signature": sign_form(sat_form)})
    assert r_sat.status_code == 200
    assert "text/xml" in r_sat.headers.get("content-type", "")
    assert "marked *Closed*" in r_sat.text

    # 6. STOP opts user out in DB
    stop_form = {"From": "whatsapp:+919822778899", "Body": "STOP"}
    r_stop = await async_client.post(
        "/api/v1/whatsapp/webhook",
        data=stop_form,
        headers={"X-Twilio-Signature": sign_form(stop_form)},
    )
    assert r_stop.status_code == 200
    assert "opted out" in r_stop.text.lower()
    async with db_session.async_session_factory() as session:
        b_row = await session.get(WhatsAppBinding, blind_a)
        assert b_row is not None and b_row.opted_in is False
        g_row = await session.get(Grievance, tid)
        assert g_row is not None and g_row.priority == "CRITICAL" and g_row.status == "Closed"
        assert await session.get(WhatsAppSession, blind_a) is not None


@pytest.mark.asyncio
async def test_delete_citizen_purges_whatsapp_binding(async_client):
    # Register citizen, create WhatsApp binding, delete account -> binding removed
    phone = "9844001122"
    r_reg = await async_client.post(
        "/api/v1/citizen/register",
        json={
            "full_name": "WA Test Citizen",
            "phone": phone,
            "password": "Password@123",
            "taluka": "Nanded",
            "preferred_language": "en",
        },
    )
    assert r_reg.status_code == 201
    blind = compute_blind_index(phone)

    r_opt = await async_client.post("/api/v1/whatsapp/opt-in", json={"opted_in": True})
    assert r_opt.status_code == 200
    assert r_opt.json()["opted_in"] is True

    async with db_session.async_session_factory() as session:
        assert await session.get(WhatsAppBinding, blind) is not None

    r_del = await async_client.delete("/api/v1/citizen/me")
    assert r_del.status_code == 200

    async with db_session.async_session_factory() as session:
        assert await session.get(WhatsAppBinding, blind) is None
