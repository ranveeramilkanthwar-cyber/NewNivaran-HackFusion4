"""End-to-end tests for Gemini Multimodal Image-to-Grievance Verification (70% threshold)."""

from __future__ import annotations

import io
from unittest.mock import patch

from PIL import Image, ImageDraw
import pytest


def _make_jpeg_bytes(color=(180, 40, 200)) -> bytes:
    img = Image.new("RGB", (256, 256), color=color)
    ImageDraw.Draw(img).rectangle((48, 48, 208, 208), fill=(255, 220, 40))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_gemini_image_verifier_fake_attached_and_geotagged_auto_resolves(async_client, monkeypatch):
    """Images scoring < 70% (both regular attached & geo-tagged) auto-resolve and prompt a new grievance."""
    monkeypatch.setattr("app.config.settings.GEMINI_API_KEY", "test-key-present")

    def fake_gemini_low(*, api_key, model_candidates, prompt_text, prepared_images):
        return (
            {
                "match_score": 12,
                "is_related": False,
                "is_fake_or_unrelated": True,
                "detected_subject": "Unrelated abstract graphic / selfie",
                "image_description": "A purple background with a yellow rectangle, unrelated to any road or water issue.",
                "comparison_reason": "The citizen reported a broken water pipeline, but the photo shows an unrelated graphic.",
            },
            "gemini-3.5-flash-lite",
        )

    with patch("app.agents.image_verifier._call_gemini_vision_sync", side_effect=fake_gemini_low):
        # 1. Upload a GEO-TAGGED fake/unrelated image
        up = await async_client.post(
            "/api/v1/uploads/media",
            files={"file": ("geo_fake.jpg", _make_jpeg_bytes(), "image/jpeg")},
            data={
                "latitude": "19.1668",
                "longitude": "77.3119",
                "location_label": "Vazirabad, Nanded",
                "captured_at": "2026-12-30T03:00:00Z",
                "source": "geo_camera",
            },
        )
        assert up.status_code == 200, up.text
        att_key = up.json()["attachment_key"]
        assert up.json()["geo_tag"]["geo_tagged"] is True

        # 2. Live preview endpoint /api/v1/intake/verify-image
        v_live = await async_client.post(
            "/api/v1/intake/verify-image",
            json={
                "attachment_keys": [att_key],
                "complaint_text": "Broken water pipeline leaking heavily on Vazirabad main road.",
                "taluka": "Nanded",
                "language": "en",
            },
        )
        assert v_live.status_code == 200, v_live.text
        v_data = v_live.json()
        assert v_data["checked"] is True
        assert v_data["match_score"] == 12
        assert v_data["passed"] is False
        assert v_data["auto_resolved_fake"] is True
        assert v_data["geo_tagged"] is True

        # 3. Submit grievance synchronously -> must auto-resolve as fake/unrelated image & clear CRITICAL boost
        sub = await async_client.post(
            "/api/grievances?sync=true",
            json={
                "complaint_text": "Broken water pipeline leaking heavily on Vazirabad main road.",
                "summary": "Broken water pipeline on Vazirabad road",
                "broad_location_taluka": "Nanded",
                "broad_location_locality": "Vazirabad",
                "category_id": "C003",
                "attachment_keys": [att_key],
                "language": "en",
            },
        )
        assert sub.status_code == 201, sub.text
        created = sub.json()
        assert created["status"] == "Resolved"
        assert created["resolution_actor"] == "AI_IMAGE_VERIFIER"
        assert created["ai_auto_closed"] is True
        assert created["priority"] == "LOW"
        assert created["structured_draft"].get("geo_verified_proof") is False
        assert created["assigned_worker_id"] is None
        iv = created["image_verification"]
        assert iv["checked"] is True
        assert iv["match_score"] == 12
        assert iv["auto_resolved_fake"] is True
        assert "new grievance" in (created.get("resolution_text") or "").lower()


@pytest.mark.asyncio
async def test_gemini_image_verifier_70pct_pass_keeps_current_workflow(async_client, monkeypatch):
    """Images scoring >= 70% pass verification and keep the exact existing workflow & geo-tag priority."""
    monkeypatch.setattr("app.config.settings.GEMINI_API_KEY", "test-key-present")

    def fake_gemini_pass(*, api_key, model_candidates, prompt_text, prepared_images):
        return (
            {
                "match_score": 88,
                "is_related": True,
                "is_fake_or_unrelated": False,
                "detected_subject": "Severe road pothole with water accumulation",
                "image_description": "Outdoor asphalt street showing a deep damaged pothole filled with muddy water.",
                "comparison_reason": "The geo-tagged photo clearly shows the road pothole described by the citizen in Nanded.",
            },
            "gemini-3.5-flash-lite",
        )

    with patch("app.agents.image_verifier._call_gemini_vision_sync", side_effect=fake_gemini_pass):
        up = await async_client.post(
            "/api/v1/uploads/media",
            files={"file": ("geo_pothole.jpg", _make_jpeg_bytes((80, 80, 80)), "image/jpeg")},
            data={
                "latitude": "19.1520",
                "longitude": "77.3190",
                "location_label": "CIDCO, Nanded",
                "captured_at": "2026-12-30T03:05:00Z",
                "source": "geo_camera",
            },
        )
        assert up.status_code == 200, up.text
        att_key = up.json()["attachment_key"]

        sub = await async_client.post(
            "/api/grievances?sync=true",
            json={
                "complaint_text": "Large deep pothole on CIDCO main road causing traffic accidents.",
                "summary": "Large pothole on CIDCO main road",
                "broad_location_taluka": "Nanded",
                "broad_location_locality": "CIDCO",
                "category_id": "C001",
                "attachment_keys": [att_key],
                "language": "en",
            },
        )
        assert sub.status_code == 201, sub.text
        created = sub.json()
        assert created["status"] == "In Progress"
        assert created["ai_auto_closed"] is False
        assert created["priority"] == "CRITICAL"
        assert created["structured_draft"].get("geo_verified_proof") is True
        iv = created["image_verification"]
        assert iv["checked"] is True
        assert iv["passed"] is True
        assert iv["auto_resolved_fake"] is False
        assert iv["match_score"] == 88
