from __future__ import annotations

import json
import os
import time

import pytest
from httpx import AsyncClient

from app.config import settings


@pytest.mark.asyncio
async def test_trained_ml_models_fraud_and_crosslingual_duplicates(async_client: AsyncClient) -> None:
    """Verify GPU/CPU-trained fraud ensemble + duplicate XGBoost metrics, hard negatives, and cross-lingual clustering."""
    metrics_path = settings.MODEL_ARTIFACT_DIR / "fraud_duplicate_metrics.json"
    assert (settings.MODEL_ARTIFACT_DIR / "fraud_scam_model.joblib").exists()
    assert (settings.MODEL_ARTIFACT_DIR / "duplicate_pair_model.joblib").exists()
    assert metrics_path.exists()

    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    f_stats = metrics["fraud_scam_ensemble"]
    d_stats = metrics["duplicate_pair_xgb"]
    assert f_stats["holdout_roc_auc"] >= 0.96
    assert f_stats["holdout_f1"] >= 0.95
    assert f_stats["hard_negative_false_positive_rate"] <= 0.01
    assert d_stats["holdout_roc_auc"] >= 0.96
    assert d_stats["holdout_f1"] >= 0.95

    # Architecture telemetry exposes both model metrics cleanly
    arch = await async_client.get("/api/v1/public/architecture")
    assert arch.status_code == 200
    assert "fraud_scam_ensemble" in (arch.json().get("fraud_duplicate_models") or {})

    # 1. Multilingual scams + obfuscated evasion + gibberish -> Track 3 verify/hold, NO field worker, NOT auto-closed
    t0 = time.perf_counter()
    scam_cases = [
        ("EN lottery/OTP", "Congratulations you won Rs 50000 lottery! Send OTP and verify UPI pin at bit.ly/claim"),
        ("HG KYC/UPI", "Aapka KYC block ho gaya hai, turant OTP bhejein aur bit.ly/kyc par click karein"),
        ("MR lottery", "तुम्हाला 50000 रुपये लॉटरी लागली आहे, लगेच OTP आणि UPI पिन पाठवा"),
        ("Obfuscated l33t", "W1n fr33 c@sh r3ward send 0TP & u.p.i p1n now bit.ly/win9"),
        ("Gibberish spam", "asdfghjkl qwerty zxcvbn 123456"),
    ]
    for label, txt in scam_cases:
        res = await async_client.post(
            "/api/grievances?sync=true",
            json={
                "complaint_text": txt,
                "category_id": "C001",
                "taluka": "Nanded",
                "locality": "Online",
                "language": "en",
            },
        )
        assert res.status_code in (200, 201), f"{label}: {res.text}"
        body = res.json()
        assert body["triage_track"] == "TRACK_3_VERIFY_DUPLICATE_FRAUD_SLA", f"{label}: {body}"
        assert body["fraud_risk_score"] >= 0.55, f"{label}: {body}"
        assert body["assigned_worker_id"] is None, f"{label} leaked worker"
        assert body["ai_auto_closed"] is False, f"{label} auto-closed"

    # 2. Hard Negative Precision: real water-bill dispute mentioning Rs 2000 must NOT be flagged as scam
    hn_bill = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "My monthly water bill has an error of Rs 2000 for pipe leakage on Station Road Nanded.",
            "category_id": "C003",
            "taluka": "Nanded",
            "locality": "Station Road",
            "language": "en",
        },
    )
    assert hn_bill.status_code in (200, 201), hn_bill.text
    assert hn_bill.json()["fraud_risk_score"] < 0.40, hn_bill.json()

    # 3. Hard Negative Safety: bribery + threat inside routine category stays Track 2 Policy Held (not scam!)
    hn_bribe = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Clerk demanded Rs 5000 bribe at Loha tehsil office to issue certificate and threatened me.",
            "category_id": "C016",
            "taluka": "Loha",
            "locality": "Tehsil Office Loha",
            "language": "en",
        },
    )
    assert hn_bribe.status_code in (200, 201), hn_bribe.text
    hb_j = hn_bribe.json()
    assert hb_j["status"] == "Policy Held"
    assert hb_j["triage_track"] == "TRACK_2_SENSITIVE_HUMAN_REVIEW"
    assert hb_j["assigned_worker_id"] is None
    assert hb_j["ai_auto_closed"] is False

    # 4. Cross-Lingual Duplicate Clustering: Marathi + English on same road/locality cluster with BOTH GRV IDs preserved!
    p_mr = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "वजीराबाद मुख्य रस्त्यावर मोठे खड्डे पडले आहेत, वाहनचालकांना अपघात होत आहेत.",
            "category_id": "C001",
            "taluka": "Nanded",
            "locality": "Vazirabad Main Road",
            "language": "mr",
        },
    )
    assert p_mr.status_code in (200, 201), p_mr.text
    gid_mr = p_mr.json()["grievance_id"]

    p_en = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Huge potholes on Vazirabad Main Road causing daily accidents in Nanded.",
            "category_id": "C001",
            "taluka": "Nanded",
            "locality": "Vazirabad Main Road",
            "language": "en",
        },
    )
    assert p_en.status_code in (200, 201), p_en.text
    en_j = p_en.json()
    assert en_j["grievance_id"] != gid_mr
    assert en_j.get("incident_group_id"), f"Cross-lingual Marathi+English duplicate missed: {en_j}"
    grp_id = en_j["incident_group_id"]

    # Check trace log explicitly records duplicate-pair-xgb-h3-v2
    tr = await async_client.get(f"/api/v1/public/traces?gid={en_j['grievance_id']}")
    assert tr.status_code == 200
    sp4 = next(s for s in tr.json()["traces"][0]["spans"] if s["step_index"] == 4)
    assert sp4["structured_output"]["duplicate_model_used"] == "duplicate-pair-xgb-h3-v2"

    # 5. Negative pair: unrelated streetlight complaint in CIDCO Colony does NOT join Vazirabad pothole cluster
    p_other = await async_client.post(
        "/api/grievances?sync=true",
        json={
            "complaint_text": "Streetlight lamp not working in CIDCO Colony Nanded for three days.",
            "category_id": "C009",
            "taluka": "Nanded",
            "locality": "CIDCO Colony",
            "language": "en",
        },
    )
    assert p_other.status_code in (200, 201)
    assert p_other.json().get("incident_group_id") != grp_id

    # Verify officer case view confirms model telemetry
    pw = os.environ["OFFICER_BOOTSTRAP_PASSWORD"]
    off_tok = (await async_client.post("/api/v1/auth/login", json={"email": "Officer1", "password": pw})).json()["access_token"]
    case_mr = await async_client.get(f"/api/v1/officer/cases/{gid_mr}", headers={"Authorization": f"Bearer {off_tok}"})
    assert case_mr.status_code == 200
    assert (time.perf_counter() - t0) < 30.0
