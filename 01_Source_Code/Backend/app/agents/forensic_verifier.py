"""Ext 04 — 6-Signal Pure-Python Forensic Field Verification & Anti-Spoofing Engine.

Uses Pillow + NumPy (zero external heavyweight models) to evaluate repair evidence across 3 fair buckets:
  1. matched[]    — corroborated signals (distinct after scene, matching GPS, valid chronology, sharp frame)
  2. suspicious[] — strong reuse/spoof signals (exact/recompressed dHash/pHash reuse, 3x3 sub-image cropped
                    copy, cross-case recycled photo, >10km GPS mismatch, backdated timestamp)
  3. uncertain[]  — missing timestamp, missing GPS EXIF, or low-clarity/blurry image
                    (explicitly requests more evidence; NEVER accuses someone of cheating!)

Invariant: ai_proves_repair is ALWAYS False — an AI assessment alone never proves a repair happened.
"""
from __future__ import annotations

from datetime import datetime
from functools import lru_cache
import io
import json
import math
from typing import Any

import numpy as np
from PIL import ExifTags, Image

from app.agents.duplicate_agent import get_taluka_coordinates
from app.config import BASE_DIR

_FORENSIC_POLICY_PATH = BASE_DIR / "app" / "policy" / "forensic_policy.json"


@lru_cache(maxsize=1)
def load_forensic_policy() -> dict[str, Any]:
    try:
        return json.loads(_FORENSIC_POLICY_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {
            "dhash_duplicate_max_hamming": 6,
            "phash_duplicate_max_hamming": 8,
            "crop_tile_grid": 3,
            "crop_tile_match_threshold": 0.88,
            "gps_match_max_km": 3.5,
            "gps_suspicious_min_km": 10.0,
            "min_laplacian_sharpness": 38.0,
        }


def compute_dhash64(img: Image.Image) -> str:
    """64-bit difference hash resilient to JPEG recompression, scaling, and brightness shifts."""
    gray = np.asarray(img.convert("L").resize((9, 8), Image.Resampling.LANCZOS), dtype=np.int16)
    bits = (gray[:, 1:] > gray[:, :-1]).flatten()
    val = 0
    for b in bits:
        val = (val << 1) | int(b)
    return f"{val:016x}"


def compute_phash64(img: Image.Image) -> str:
    """64-bit DCT perceptual hash via pure NumPy orthonormal 2D cosine transform."""
    arr = np.asarray(img.convert("L").resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float64)
    n = 32
    k = np.arange(n)[:, None]
    i = np.arange(n)[None, :]
    dct_mat = np.cos(np.pi * (2 * i + 1) * k / (2 * n))
    dct_mat[0, :] *= 1.0 / np.sqrt(2.0)
    dct_mat *= np.sqrt(2.0 / n)
    freq = dct_mat @ arr @ dct_mat.T
    low = freq[:8, :8].flatten()
    med = float(np.median(low[1:]))
    val = 0
    for x in low:
        val = (val << 1) | int(x > med)
    return f"{val:016x}"


def hamming_hex64(h1: str, h2: str) -> int:
    if not h1 or not h2:
        return 64
    return (int(h1, 16) ^ int(h2, 16)).bit_count()


def compute_tile_hashes(img: Image.Image, grid: int = 3) -> list[str]:
    """Compute perceptual hashes for a 3x3 grid + center crop for sub-image reuse detection."""
    w, h = img.size
    hashes: list[str] = []
    for r in range(grid):
        for c in range(grid):
            x0, x1 = int(c * w / grid), int((c + 1) * w / grid)
            y0, y1 = int(r * h / grid), int((r + 1) * h / grid)
            if x1 - x0 >= 16 and y1 - y0 >= 16:
                hashes.append(compute_dhash64(img.crop((x0, y0, x1, y1))))
    # Also include 70% center crop hash
    cx0, cy0, cx1, cy1 = int(w * 0.15), int(h * 0.15), int(w * 0.85), int(h * 0.85)
    if cx1 - cx0 >= 16 and cy1 - cy0 >= 16:
        hashes.append(compute_dhash64(img.crop((cx0, cy0, cx1, cy1))))
    return hashes


def detect_cropped_copy_similarity(before_img: Image.Image, after_img: Image.Image) -> float:
    """Detect if after_img is a cropped & resized subset of before_img (or vice-versa).

    Uses normalized cross-correlation / sliding sub-window search on grayscale thumbnails
    plus tile-hash similarity so cropping 15%–40% off a photo is caught reliably.
    """
    b_tiles = compute_tile_hashes(before_img)
    a_tiles = compute_tile_hashes(after_img)
    best_tile_sim = 0.0
    for ah in a_tiles:
        for bh in b_tiles:
            sim = 1.0 - (hamming_hex64(ah, bh) / 64.0)
            if sim > best_tile_sim:
                best_tile_sim = sim

    # Multi-scale template sliding search: check if after_img matches a cropped region of before_img
    b_small = np.asarray(before_img.convert("L").resize((64, 64), Image.Resampling.LANCZOS), dtype=np.float32)
    best_ncc = 0.0
    for scale in (0.60, 0.70, 0.80, 0.90):
        sz = max(16, int(round(64 * scale)))
        tpl = np.asarray(after_img.convert("L").resize((sz, sz), Image.Resampling.LANCZOS), dtype=np.float32)
        t_norm = tpl - tpl.mean()
        t_denom = float(np.linalg.norm(t_norm))
        if t_denom < 1e-5:
            continue
        step = max(2, (64 - sz) // 6)
        for y in range(0, 64 - sz + 1, step):
            for x in range(0, 64 - sz + 1, step):
                patch = b_small[y : y + sz, x : x + sz]
                p_norm = patch - patch.mean()
                p_denom = float(np.linalg.norm(p_norm))
                if p_denom < 1e-5:
                    continue
                corr = float(np.sum(t_norm * p_norm) / (t_denom * p_denom))
                if corr > best_ncc:
                    best_ncc = corr

    return round(max(best_tile_sim, best_ncc), 4)


def compute_laplacian_sharpness(img: Image.Image) -> float:
    """Measure image focus clarity via variance of discrete 2D Laplacian."""
    arr = np.asarray(img.convert("L").resize((256, 256), Image.Resampling.LANCZOS), dtype=np.float64)
    lap = (
        arr[:-2, 1:-1] + arr[2:, 1:-1] + arr[1:-1, :-2] + arr[1:-1, 2:]
        - 4.0 * arr[1:-1, 1:-1]
    )
    return round(float(np.var(lap)), 2)


def _dms_to_decimal(dms: Any, ref: str) -> float | None:
    try:
        d, m, s = [float(x) for x in dms]
        dec = d + m / 60.0 + s / 3600.0
        if str(ref).upper() in {"S", "W"}:
            dec = -dec
        return round(dec, 6)
    except Exception:
        return None


def extract_exif_metadata(img: Image.Image, geo_tag_sidecar: dict[str, Any] | None = None) -> dict[str, Any]:
    """Extract GPS lat/lng and capture timestamp from JPEG EXIF or Geo-Camera sidecar JSON."""
    lat: float | None = None
    lng: float | None = None
    ts_str: str | None = None
    source = "none"

    try:
        exif = img.getexif()
        if exif:
            for tag_id, val in exif.items():
                name = ExifTags.TAGS.get(tag_id, "")
                if name in {"DateTimeOriginal", "DateTime", "DateTimeDigitized"} and val and not ts_str:
                    ts_str = str(val).strip()
            gps_ifd = exif.get_ifd(0x8825) if hasattr(exif, "get_ifd") else None
            if gps_ifd:
                gps_named = {ExifTags.GPSTAGS.get(k, k): v for k, v in gps_ifd.items()}
                if "GPSLatitude" in gps_named and "GPSLongitude" in gps_named:
                    lat = _dms_to_decimal(gps_named["GPSLatitude"], gps_named.get("GPSLatitudeRef", "N"))
                    lng = _dms_to_decimal(gps_named["GPSLongitude"], gps_named.get("GPSLongitudeRef", "E"))
                    if lat is not None and lng is not None:
                        source = "exif"
    except Exception:
        pass

    if isinstance(geo_tag_sidecar, dict):
        if lat is None and geo_tag_sidecar.get("lat") is not None and geo_tag_sidecar.get("lng") is not None:
            try:
                lat = float(geo_tag_sidecar["lat"])
                lng = float(geo_tag_sidecar["lng"])
                source = "geo_camera_sidecar"
            except Exception:
                pass
        if not ts_str and (geo_tag_sidecar.get("captured_at") or geo_tag_sidecar.get("timestamp_ist")):
            ts_str = str(geo_tag_sidecar.get("captured_at") or geo_tag_sidecar.get("timestamp_ist")).strip()

    return {"lat": lat, "lng": lng, "timestamp": ts_str, "metadata_source": source}


def _parse_any_ts(raw: str | None) -> datetime | None:
    if not raw:
        return None
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(raw[:19], fmt)
        except ValueError:
            continue
    return None


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(min(1.0, math.sqrt(a))), 3)


def analyze_repair_evidence(
    *,
    after_bytes: bytes,
    before_bytes: bytes | None = None,
    complaint_text: str = "",
    taluka: str = "Nanded",
    submission_date: datetime | None = None,
    after_geo_sidecar: dict[str, Any] | None = None,
    corpus_records: list[dict[str, Any]] | None = None,
    current_grievance_id: str = "",
) -> dict[str, Any]:
    """Run all 6 forensic checks and return fair, explainable Tri-Bucket JSON report."""
    pol = load_forensic_policy()
    matched: list[dict[str, Any]] = []
    suspicious: list[dict[str, Any]] = []
    uncertain: list[dict[str, Any]] = []

    try:
        after_img = Image.open(io.BytesIO(after_bytes)).convert("RGB")
    except Exception:
        import hashlib

        a_sha = hashlib.sha256(after_bytes).hexdigest()[:16]
        b_sha = hashlib.sha256(before_bytes).hexdigest()[:16] if before_bytes else ""
        if before_bytes and a_sha == b_sha:
            suspicious.append({
                "signal": "REUSED_BEFORE_PHOTO",
                "detail": "Uploaded after-photo byte stream is identical to the citizen before-photo.",
            })
        else:
            uncertain.append({
                "signal": "UNREADABLE_IMAGE_METADATA",
                "detail": "Uploaded image stream could not be decoded for EXIF/perceptual inspection; request a standard camera photo.",
            })
        verdict = "HUMAN_FORENSIC_REVIEW" if suspicious else "REQUEST_MORE_EVIDENCE"
        return {
            "verdict": verdict,
            "ai_proves_repair": False,
            "needs_human_review": True,
            "disclaimer": "Advisory forensic assessment only — an AI assessment alone never proves a repair happened.",
            "summary": "Fallback byte-level check completed; request standard geo-tagged photo for full perceptual analysis.",
            "complaint_context": (complaint_text or "")[:180],
            "matched": matched,
            "suspicious": suspicious,
            "uncertain": uncertain,
            "metrics": {"dhash64": a_sha, "phash64": a_sha, "tile_hashes": [], "sharpness": 0.0, "metadata": {}},
        }

    a_dhash = compute_dhash64(after_img)
    a_phash = compute_phash64(after_img)
    a_tiles = compute_tile_hashes(after_img, grid=int(pol.get("crop_tile_grid", 3)))
    sharpness = compute_laplacian_sharpness(after_img)
    mean_luma = round(float(np.asarray(after_img.convert("L"), dtype=np.float32).mean()), 1)
    meta = extract_exif_metadata(after_img, after_geo_sidecar)

    # Signal 1 & 2: Compare against citizen before-photo (exact, recompressed, or cropped copy)
    crop_sim = 0.0
    before_dhash_dist = None
    if before_bytes:
        try:
            before_img = Image.open(io.BytesIO(before_bytes)).convert("RGB")
        except Exception:
            before_img = None
    else:
        before_img = None

    if before_img is not None:
        b_dhash = compute_dhash64(before_img)
        b_phash = compute_phash64(before_img)
        d_dist = hamming_hex64(a_dhash, b_dhash)
        p_dist = hamming_hex64(a_phash, b_phash)
        before_dhash_dist = d_dist
        crop_sim = detect_cropped_copy_similarity(before_img, after_img)

        if d_dist <= int(pol.get("dhash_duplicate_max_hamming", 6)) or p_dist <= int(pol.get("phash_duplicate_max_hamming", 8)):
            suspicious.append({
                "signal": "REUSED_BEFORE_PHOTO",
                "detail": f"After-photo perceptually matches the original citizen before-photo (dHash distance {d_dist}/64, pHash {p_dist}/64).",
            })
        elif sharpness >= float(pol.get("min_laplacian_sharpness", 38.0)) and crop_sim >= float(pol.get("crop_tile_match_threshold", 0.88)):
            suspicious.append({
                "signal": "CROPPED_COPY_DETECTED",
                "detail": f"After-photo appears to be a cropped/re-framed copy of the before-photo (sub-region correlation {round(crop_sim * 100, 1)}%).",
            })
        elif sharpness < float(pol.get("min_laplacian_sharpness", 38.0)):
            uncertain.append({
                "signal": "BEFORE_AFTER_BLUR_UNCERTAIN",
                "detail": "Image is too blurry to compare reliably against the before-photo; ask for a sharper daytime retake.",
            })
        else:
            matched.append({
                "signal": "VISIBLE_SCENE_CHANGE",
                "detail": f"After-photo differs substantially from before-photo (dHash distance {d_dist}/64, crop correlation {round(crop_sim * 100, 1)}%), consistent with physical site work.",
            })
    else:
        uncertain.append({
            "signal": "NO_BEFORE_BASELINE",
            "detail": "No citizen before-photo was attached; visual before/after change cannot be verified automatically.",
        })

    # Signal 2B: Cross-case corpus photo recycling check
    for rec in corpus_records or []:
        if rec.get("grievance_id") == current_grievance_id:
            continue
        dist = hamming_hex64(a_dhash, rec.get("dhash64", ""))
        if dist <= int(pol.get("dhash_duplicate_max_hamming", 6)):
            suspicious.append({
                "signal": "CROSS_CASE_REUSED_PHOTO",
                "detail": f"After-photo perceptually matches an earlier image from grievance {rec.get('grievance_id')} (dHash distance {dist}/64).",
                "matched_grievance_id": rec.get("grievance_id"),
            })
            break

    # Signal 3: Spatial GPS proximity check (Missing GPS => UNCERTAIN, NEVER suspicious!)
    exp_lat, exp_lng = get_taluka_coordinates(taluka)
    dist_km: float | None = None
    if meta["lat"] is not None and meta["lng"] is not None:
        dist_km = haversine_km(meta["lat"], meta["lng"], exp_lat, exp_lng)
        if dist_km <= float(pol.get("gps_match_max_km", 3.5)):
            matched.append({
                "signal": "GPS_LOCATION_MATCH",
                "detail": f"Photo GPS ({meta['lat']:.4f}, {meta['lng']:.4f}) is within {dist_km:.2f} km of {taluka} complaint zone.",
            })
        elif dist_km >= float(pol.get("gps_suspicious_min_km", 10.0)):
            suspicious.append({
                "signal": "LOCATION_MISMATCH",
                "detail": f"Photo GPS ({meta['lat']:.4f}, {meta['lng']:.4f}) is {dist_km:.2f} km away from {taluka} — likely taken at a different site.",
            })
        else:
            uncertain.append({
                "signal": "GPS_BORDERLINE_OFFSET",
                "detail": f"Photo GPS is {dist_km:.2f} km from {taluka} centroid (possible taluka boundary offset; verify ward manually).",
            })
    else:
        uncertain.append({
            "signal": "MISSING_GPS_METADATA",
            "detail": "GPS coordinates are missing from photo EXIF/sidecar. Request a geo-tagged retake — missing GPS does NOT prove cheating.",
        })

    # Signal 4: Chronology check (Missing timestamp => UNCERTAIN, NEVER suspicious!)
    parsed_ts = _parse_any_ts(meta["timestamp"])
    if parsed_ts is None:
        uncertain.append({
            "signal": "MISSING_TIMESTAMP",
            "detail": "Capture timestamp is missing from photo metadata. Ask for a timestamped retake — missing time does NOT prove cheating.",
        })
    else:
        sub_naive = submission_date.replace(tzinfo=None) if (submission_date and submission_date.tzinfo) else submission_date
        if sub_naive is not None and parsed_ts < sub_naive:
            suspicious.append({
                "signal": "BACKDATED_TIMESTAMP",
                "detail": f"Photo timestamp ({parsed_ts.isoformat()}) precedes original grievance submission ({sub_naive.isoformat()}).",
            })
        else:
            matched.append({
                "signal": "VALID_CHRONOLOGY",
                "detail": f"Photo capture time ({meta['timestamp']}) is chronologically after complaint submission.",
            })

    # Signal 5: Clarity / blur / exposure check (Unclear image => UNCERTAIN, ask for retake!)
    if sharpness < float(pol.get("min_laplacian_sharpness", 38.0)):
        uncertain.append({
            "signal": "UNCLEAR_OR_BLURRY_IMAGE",
            "detail": f"Image clarity is low (sharpness={sharpness}). Request a sharper daytime photo; blur does NOT prove tampering.",
        })
    elif mean_luma < 22.0 or mean_luma > 245.0:
        uncertain.append({
            "signal": "POOR_LIGHTING",
            "detail": f"Extreme dark/overexposed exposure (luminance={mean_luma}). Request clearer lighting.",
        })
    else:
        matched.append({
            "signal": "CLEAR_IMAGE_QUALITY",
            "detail": f"Sharp, well-exposed repair photo (sharpness={sharpness}, luminance={mean_luma}).",
        })

    # Final fair Tri-Bucket verdict (AI alone NEVER proves repair!)
    if suspicious:
        verdict = "HUMAN_FORENSIC_REVIEW"
        needs_human_review = True
        summary = (
            f"Doubtful evidence flagged for human forensic review ({len(suspicious)} suspicious signal(s), "
            f"{len(matched)} matched, {len(uncertain)} uncertain)."
        )
    elif uncertain:
        verdict = "REQUEST_MORE_EVIDENCE"
        needs_human_review = True
        summary = (
            f"No spoofing indicators found, but {len(uncertain)} detail(s) remain uncertain "
            "(missing metadata or unclear shot). Ask officer for clearer geo-tagged evidence — does not imply misconduct."
        )
    else:
        verdict = "PLAUSIBLE_REPAIR_PENDING_HUMAN_SIGNOFF"
        needs_human_review = True
        summary = (
            f"Plausible repair evidence ({len(matched)} matched checks, 0 suspicious, 0 uncertain). "
            "Human officer confirmation is still required — AI assessment alone cannot prove a repair occurred."
        )

    return {
        "verdict": verdict,
        "ai_proves_repair": False,
        "needs_human_review": needs_human_review,
        "disclaimer": "Advisory forensic assessment only — an AI assessment alone never proves a repair happened.",
        "summary": summary,
        "complaint_context": (complaint_text or "")[:180],
        "matched": matched,
        "suspicious": suspicious,
        "uncertain": uncertain,
        "metrics": {
            "dhash64": a_dhash,
            "phash64": a_phash,
            "tile_hashes": a_tiles,
            "before_dhash_distance": before_dhash_dist,
            "crop_similarity": crop_sim,
            "gps_distance_km": dist_km,
            "sharpness": sharpness,
            "luminance": mean_luma,
            "metadata": meta,
        },
    }
