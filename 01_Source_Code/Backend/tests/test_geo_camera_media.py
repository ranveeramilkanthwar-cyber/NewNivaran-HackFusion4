from __future__ import annotations

import io
import pytest
from httpx import AsyncClient
from PIL import Image


@pytest.mark.asyncio
async def test_geo_tagged_photo_upload_and_meta(async_client: AsyncClient) -> None:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(180, 120, 60)).save(buf, format="JPEG")
    jpg_bytes = buf.getvalue()

    res = await async_client.post(
        "/api/v1/uploads/media",
        files={"file": ("geotag_test.jpg", jpg_bytes, "image/jpeg")},
        data={
            "latitude": "19.13831",
            "longitude": "77.32104",
            "accuracy_m": "12.5",
            "captured_at": "2026-12-23T10:15:00+00:00",
            "location_label": "Nanded — Vazirabad",
            "source": "geo_camera",
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["media_type"] == "image"
    assert body["content_type"] == "image/jpeg"
    assert body["geo_tag"]["latitude"] == pytest.approx(19.13831, abs=1e-5)
    assert body["geo_tag"]["longitude"] == pytest.approx(77.32104, abs=1e-5)
    assert body["geo_tag"]["location_label"] == "Nanded — Vazirabad"
    assert body["geo_tag"]["source"] == "geo_camera"

    meta_res = await async_client.get(f"/api/v1/uploads/{body['attachment_key']}/meta")
    assert meta_res.status_code == 200, meta_res.text
    assert meta_res.json()["geo_tag"]["latitude"] == pytest.approx(19.13831, abs=1e-5)


@pytest.mark.asyncio
async def test_geo_tagged_webm_video_upload_and_serve(async_client: AsyncClient) -> None:
    # Minimal valid EBML/WebM magic header + payload
    webm_bytes = b"\x1a\x45\xdf\xa3" + b"\x93\x42\x82\x84webm" + b"\x00" * 64
    res = await async_client.post(
        "/api/v1/uploads/media",
        files={"file": ("geotag_video.webm", webm_bytes, "video/webm")},
        data={
            "latitude": "19.6220",
            "longitude": "78.2030",
            "captured_at": "2026-12-23T10:20:00+00:00",
            "location_label": "Kinwat",
            "source": "geo_camera",
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["media_type"] == "video"
    assert body["content_type"] == "video/webm"
    assert body["attachment_key"].endswith(".webm")

    vid_res = await async_client.get(f"/uploads/{body['attachment_key']}")
    assert vid_res.status_code == 200
    assert "video/webm" in vid_res.headers.get("content-type", "")


@pytest.mark.asyncio
async def test_invalid_media_rejected_and_camera_headers_enabled(async_client: AsyncClient) -> None:
    bad = await async_client.post(
        "/api/v1/uploads/media",
        files={"file": ("bad.txt", b"not-a-media-file", "text/plain")},
    )
    assert bad.status_code == 400

    page = await async_client.get("/submit")
    assert page.status_code == 200
    pp = page.headers.get("permissions-policy", "")
    csp = page.headers.get("content-security-policy", "")
    assert "camera=(self)" in pp
    assert "geolocation=(self)" in pp
    assert "media-src 'self' blob: data:" in csp
    assert "geo_camera.js?v=" in page.text
    assert "draft-camera-btn" in page.text
    assert "intake-camera-btn" in page.text
