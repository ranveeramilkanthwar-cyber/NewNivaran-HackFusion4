"""Agent 4 — Semantic + H3 Geo + Time Window Duplicate Clustering (Zero Silent Drops)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
import hashlib
import io
import json
import logging
import math
import re
from typing import Any
import uuid

import h3
import joblib
import numpy as np
from PIL import Image
from sklearn.feature_extraction.text import TfidfVectorizer
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.agents.ml_features import extract_duplicate_pair_features
from app.config import settings
from app.core.json_config import load_json_config
from app.db.cache import cache
from app.db.models import Grievance, IncidentGroup, MediaAsset, WorkOrder, utcnow

DEFAULT_DUPLICATE_RADIUS_M = 250.0
DEFAULT_DUPLICATE_WINDOW_HOURS = 168
_PRECISE_GPS_SOURCES = frozenset({"gps_live", "map_pin", "geo_camera", "exif"})
_DHASH_MEMO: dict[str, int] = {}


@lru_cache(maxsize=1)
def _load_duplicate_model() -> dict[str, Any] | None:
    path = settings.MODEL_ARTIFACT_DIR / "duplicate_pair_model.joblib"
    if not path.exists():
        return None
    try:
        bundle = joblib.load(path)
        if isinstance(bundle, dict) and bundle.get("xgb_model") is not None:
            try:
                bundle["xgb_model"].set_params(device="cpu")
            except Exception:
                pass
        return bundle if isinstance(bundle, dict) else None
    except Exception:
        return None

logger = logging.getLogger(__name__)


def _load_taluka_centroids() -> dict[str, tuple[float, float]]:
    cfg = load_json_config("nanded_talukas.json", {})
    raw = cfg.get("talukas") if isinstance(cfg, dict) else None
    if isinstance(raw, dict) and raw:
        return {k: (float(v["lat"]), float(v["lng"])) for k, v in raw.items() if "lat" in v and "lng" in v}
    return {"Nanded": (19.1383, 77.3210)}


# Real lat/lng centroids loaded cleanly from app/config_data/nanded_talukas.json
TALUKA_CENTROIDS: dict[str, tuple[float, float]] = _load_taluka_centroids()

# Precomputed H3 resolution-7 cells for all 16 talukas using h3 v4 API
TALUKA_H3_CELLS: dict[str, str] = {
    taluka: str(h3.latlng_to_cell(lat, lng, 7))
    for taluka, (lat, lng) in TALUKA_CENTROIDS.items()
}


def get_taluka_coordinates(taluka: str) -> tuple[float, float]:
    """Return canonical (lat, lng) centroid for a Nanded district taluka."""
    clean = (taluka or "Nanded").strip()
    for key, coords in TALUKA_CENTROIDS.items():
        if key.lower() == clean.lower():
            return coords
    return TALUKA_CENTROIDS["Nanded"]


def get_taluka_h3_cell(taluka: str, locality: str = "", resolution: int = 7) -> str:
    """Compute H3 v4 cell index via h3.latlng_to_cell for a taluka (with deterministic locality offset)."""
    base_lat, base_lng = get_taluka_coordinates(taluka)
    loc = (locality or "").strip().lower()
    if loc:
        digest = hashlib.md5(loc.encode("utf-8")).digest()
        lat_offset = ((int.from_bytes(digest[0:2], "big") / 65535.0) - 0.5) * 0.016
        lng_offset = ((int.from_bytes(digest[2:4], "big") / 65535.0) - 0.5) * 0.016
        lat, lng = base_lat + lat_offset, base_lng + lng_offset
    else:
        lat, lng = base_lat, base_lng
    return str(h3.latlng_to_cell(lat, lng, resolution))


_DUP_STOPWORDS = frozenset({
    "a", "an", "the", "in", "on", "at", "of", "to", "for", "is", "are", "was",
    "were", "be", "been", "and", "or", "near", "by", "with", "from", "this",
    "that", "my", "our", "very", "daily", "every", "day", "getting", "causing",
})


def _content_tokens(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z0-9]+", (text or "").lower())
        if len(tok) >= 3 and tok not in _DUP_STOPWORDS
    }


def _pairwise_tf_idf_components(query_text: str, candidate_texts: list[str]) -> tuple[list[float], list[float]]:
    if not query_text.strip() or not candidate_texts:
        return [0.0 for _ in candidate_texts], [0.0 for _ in candidate_texts]

    corpus = [query_text, *candidate_texts]
    try:
        char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        c_mat = char_vec.fit_transform(corpus)
        c_sims = [float(x) for x in (c_mat[1:] @ c_mat[0].T).toarray().ravel()]
    except Exception:
        c_sims = [0.0 for _ in candidate_texts]

    try:
        word_vec = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), lowercase=True, sublinear_tf=True)
        w_mat = word_vec.fit_transform(corpus)
        w_sims = [float(x) for x in (w_mat[1:] @ w_mat[0].T).toarray().ravel()]
    except Exception:
        w_sims = list(c_sims)

    return w_sims, c_sims


def _pairwise_similarity(query_text: str, candidate_texts: list[str]) -> list[float]:
    w_sims, c_sims = _pairwise_tf_idf_components(query_text, candidate_texts)
    q_toks = _content_tokens(query_text)
    scores: list[float] = []
    for w, c, cand_text in zip(w_sims, c_sims, candidate_texts):
        tfidf_blend = float(0.55 * w + 0.45 * c)
        c_toks = _content_tokens(cand_text)
        shared = q_toks & c_toks
        if q_toks and c_toks and len(shared) >= 3:
            overlap = len(shared) / min(len(q_toks), len(c_toks))
            jaccard = len(shared) / len(q_toks | c_toks)
            lex_blend = 0.60 * overlap + 0.40 * jaccard
            combined = max(tfidf_blend, 0.65 * lex_blend + 0.35 * float(c))
        else:
            combined = tfidf_blend
        scores.append(round(float(combined), 4))
    return scores


def _to_utc_aware(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

_AREA_ALIASES: dict[str, str] = {
    "wazirabad": "vazirabad",
    "shivajinagar": "shivaji nagar",
    "taroda bk": "taroda",
    "taroda kh": "taroda",
    "new nanded": "cidco",
    "cidco new nanded": "cidco",
    "visava nagar": "visawa nagar",
    "deglur naka": "degloor naka",
    "deglur": "degloor",
    "kabra nagar": "kabra nagar",
    "bhagya nagar": "bhagya nagar",
    "anand nagar": "anand nagar",
    "shri nagar": "shrinagar",
    "sri nagar": "shrinagar",
    "vaghala": "waghala",
}

# Known Nanded wards & localities across English, Hinglish, Minglish, Marathi & Hindi Devanagari
_KNOWN_AREA_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("vazirabad", ("vazirabad", "wazirabad", "वजिराबाद", "वजीराबाद")),
    ("cidco", ("cidco", "new nanded", "सिडको", "नवीन नांदेड", "नया नांदेड़")),
    ("taroda", ("taroda", "तरोडा", "तरोड़ा")),
    ("shivaji nagar", ("shivaji nagar", "shivajinagar", "शिवाजी नगर", "शिवाजीनगर")),
    ("degloor naka", ("degloor naka", "deglur naka", "देगलूर नाका", "देगलुर नाका")),
    ("workshop corner", ("workshop corner", "workshop", "वर्कशॉप कॉर्नर", "वर्कशॉप")),
    ("anand nagar", ("anand nagar", "anandnagar", "आनंद नगर", "आनंदनगर")),
    ("bhagya nagar", ("bhagya nagar", "bhagyanagar", "भाग्य नगर", "भाग्यनगर")),
    ("kailash nagar", ("kailash nagar", "कैलास नगर", "कैलाश नगर")),
    ("ganesh nagar", ("ganesh nagar", "ganeshnagar", "गणेश नगर", "गणेशनगर")),
    ("hingoli gate", ("hingoli gate", "हिंगोली गेट")),
    ("itwara", ("itwara", "इतवारा")),
    ("mondha", ("mondha", "मोंढा", "मोंडा")),
    ("peer burhan nagar", ("peer burhan", "पीर बुरहान")),
    ("kabra nagar", ("kabra nagar", "काबरा नगर")),
    ("visawa nagar", ("visawa nagar", "visava nagar", "विसावा नगर")),
    ("gokul nagar", ("gokul nagar", "गोकुळ नगर", "गोकुल नगर")),
    ("shrinagar", ("shrinagar", "shri nagar", "sri nagar", "श्रीनगर")),
    ("waghala", ("waghala", "vaghala", "वाघाळा", "वाघाला")),
    ("station road", ("station road", "स्टेशन रोड")),
    ("gurudwara", ("gurudwara", "hazur sahib", "गुरुद्वारा", "हजूर साहिब")),
    ("vip road", ("vip road", "व्हीआयपी रोड", "वीआईपी रोड")),
    ("hudco", ("hudco", "हडको")),
    ("kautha", ("kautha", "कौठा")),
    ("shankar nagar", ("shankar nagar", "शंकर नगर")),
    ("asna", ("asna", "आसना")),
    ("mgm", ("mgm", "एमजीएम")),
]

_AREA_NOISE_RE = re.compile(
    r"\b(?:main\s+road|road|lane|street|chowk|chauk|nagar\s+parishad|area|locality|colony|sector|near|opp|opposite)\b",
    re.IGNORECASE,
)
_WARD_NUM_RE = re.compile(
    r"(?:\bward\s*(?:no\.?|number|#)?|(?:प्रभाग|वॉर्ड|वार्ड)\s*(?:क्र\.?|क्रमांक|नं\.?)?)\s*0*(\d+)\b",
    re.IGNORECASE,
)


def _extract_ward_and_area(raw: str | None) -> tuple[str, str]:
    """Extract normalized (ward_number, area_name) cleanly across English/Marathi/Hindi."""
    text = (raw or "").strip().translate(_DEVANAGARI_DIGITS).lower()
    if not text or text in {"protected", "unknown", "none", "n/a"}:
        return "", ""
    m = _WARD_NUM_RE.search(text)
    ward_num = m.group(1) if m else ""
    for canon, variants in _KNOWN_AREA_PATTERNS:
        for v in variants:
            if v in text:
                return ward_num, canon
    without_ward = _WARD_NUM_RE.sub(" ", text)
    cleaned = re.sub(r"[^a-z0-9]+", " ", without_ward).strip()
    for alias, canon in _AREA_ALIASES.items():
        if cleaned == alias or f" {alias} " in f" {cleaned} ":
            cleaned = cleaned.replace(alias, canon)
    compact = re.sub(r"\s+", " ", _AREA_NOISE_RE.sub(" ", cleaned)).strip()
    return ward_num, (compact or cleaned)


def _infer_effective_area(
    locality: str | None,
    complaint_text: str | None = None,
    translated_text: str | None = None,
) -> tuple[str, str]:
    """Use broad_location_locality first; if missing, infer ward/area from Marathi/Hindi/English text."""
    ward_num, area = _extract_ward_and_area(locality)
    if ward_num and area:
        return ward_num, area
    combined = f"{complaint_text or ''} {translated_text or ''}".translate(_DEVANAGARI_DIGITS).lower()
    if not combined.strip():
        return ward_num, area
    if not ward_num:
        m = _WARD_NUM_RE.search(combined)
        if m:
            ward_num = m.group(1)
    if not area:
        for canon, variants in _KNOWN_AREA_PATTERNS:
            for v in variants:
                if v in combined:
                    area = canon
                    break
            if area:
                break
    return ward_num, area


def _normalize_area(raw: str | None) -> str:
    """Normalize ward/locality text for strict exact-area duplicate matching."""
    ward_num, area = _extract_ward_and_area(raw)
    if ward_num and area:
        return f"ward{ward_num} {area}"
    if ward_num:
        return f"ward{ward_num}"
    return area


def _areas_match_exact_with_text(
    loc_a: str,
    text_a: str,
    trans_a: str,
    h3_a: str,
    loc_b: str,
    text_b: str,
    trans_b: str,
    h3_b: str,
) -> tuple[bool, bool]:
    """Return (matches_area, both_have_named_area) cleanly across English/Marathi/Hindi."""
    wa, aa = _infer_effective_area(loc_a, text_a, trans_a)
    wb, ab = _infer_effective_area(loc_b, text_b, trans_b)

    # Different explicit ward numbers NEVER merge (e.g., Ward 1 vs Ward 2)!
    if wa and wb and wa != wb:
        return False, False

    # If both named a locality/area, require exact or strong substring match
    if aa and ab:
        if aa == ab or (len(aa) >= 4 and len(ab) >= 4 and (aa in ab or ab in aa)):
            return True, True
        return False, False

    # Same explicit ward number (e.g., "Ward 04" and "प्रभाग ४")
    if wa and wb and wa == wb:
        return True, True

    # If one specified a specific ward/area and the other didn't -> require exact H3 cell match
    if wa or wb or aa or ab:
        return bool(h3_a and h3_b and h3_a == h3_b), False

    # Neither specified a locality -> require exact H3 cell match (taluka centroid)
    return bool(h3_a and h3_b and h3_a == h3_b), False


def _areas_match_exact(loc_a: str, loc_b: str, h3_a: str, h3_b: str) -> bool:
    """Return True ONLY when two complaints belong to the exact same area/ward (or exact H3 cell)."""
    matched, _ = _areas_match_exact_with_text(loc_a, "", "", h3_a, loc_b, "", "", h3_b)
    return matched


# ---------------------------------------------------------------------------
# Multi-Factor Spatial, Lane/Landmark, Radius & Visual Photo Duplicate Engine
# ---------------------------------------------------------------------------

_LANE_NUM_RE = re.compile(
    r"(?:\b(?:lane|gali|galli|street|st\.?|road\s+no\.?|sector|sec\.?|cross|plot\s+no\.?|block)\s*(?:no\.?|number|#)?|(?:गल्ली|लेन|रस्ता|मार्ग|सेक्टर)\s*(?:क्र\.?|क्रमांक|नं\.?)?)\s*0*(\d+[a-z]?)\b",
    re.IGNORECASE,
)

_ROAD_LANDMARK_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("station road", ("station road", "railway road", "स्टेशन रोड")),
    ("vip road", ("vip road", "व्हीआयपी रोड", "वीआईपी रोड")),
    ("mg road", ("mg road", "mahatma gandhi road", "एमजी रोड")),
    ("main road", ("main road", "मुख्य रस्ता", "मुख्य मार्ग", "मेन रोड")),
    ("ring road", ("ring road", "रिंग रोड")),
    ("highway", ("highway", "nh-", "sh-", "महामार्ग", "हायवे")),
    ("bus stand", ("bus stand", "bus stop", "बस स्टँड", "बस स्टॉप", "बस स्टैंड")),
    ("hospital", ("hospital", "clinic", "civil hospital", "रुग्णालय", "हॉस्पिटल", "दवाखाना")),
    ("school", ("school", "college", "शाळा", "स्कूल", "कॉलेज", "महाविद्यालय")),
    ("temple", ("temple", "mandir", "मंदिर", "देऊळ")),
    ("mosque", ("mosque", "masjid", "dargah", "मस्जिद", "दर्गा")),
    ("gurudwara", ("gurudwara", "hazur sahib", "गुरुद्वारा")),
    ("chowk", ("chowk", "chauk", "square", "circle", "चौक", "सर्कल")),
    ("naka", ("naka", "नाका")),
    ("bridge", ("bridge", "flyover", "pul", "पूल", "पुलाजवळ", "ओव्हरब्रिज")),
    ("market", ("market", "bazaar", "sabzi mandi", "बाजार", "मार्केट", "मंडी")),
    ("water tank", ("water tank", "overhead tank", "पाण्याची टाकी", "जलकुंभ")),
    ("petrol pump", ("petrol pump", "पेट्रोल पंप")),
    ("signal", ("traffic signal", "signal", "सिग्नल")),
    ("garden", ("garden", "park", "उद्यान", "गार्डन", "पार्क")),
    ("railway", ("railway", "track", "crossing", "रेल्वे", "फाटक")),
]


def haversine_distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in meters between two WGS-84 coordinates."""
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return round(2.0 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a))), 1)


def extract_lane_and_landmark(text: str | None, locality: str | None = None) -> dict[str, Any]:
    """Extract specific lane/gali number and road/landmark tokens across English/Marathi/Hindi."""
    combined = f"{locality or ''} {text or ''}".translate(_DEVANAGARI_DIGITS).lower()
    m = _LANE_NUM_RE.search(combined)
    lane_num = m.group(1).lstrip("0") or m.group(1) if m else ""
    landmarks: set[str] = set()
    for canon, variants in _ROAD_LANDMARK_PATTERNS:
        for v in variants:
            if v in combined:
                landmarks.add(canon)
                break
    return {
        "lane_num": lane_num,
        "lane_label": f"Lane {lane_num.upper()}" if lane_num else "",
        "landmarks": landmarks,
    }


def _safe_float(val: Any) -> float | None:
    try:
        if val is None or val == "":
            return None
        f = float(val)
        return f if math.isfinite(f) else None
    except Exception:
        return None


def _parse_draft_json(grievance: Grievance) -> dict[str, Any]:
    try:
        sd = json.loads(grievance.structured_draft_json or "{}")
        return sd if isinstance(sd, dict) else {}
    except Exception:
        return {}


def _extract_gps_pair(obj: Any, default_source: str = "") -> tuple[float, float, str] | None:
    if not isinstance(obj, dict):
        return None
    lat = _safe_float(obj.get("lat") if obj.get("lat") is not None else obj.get("latitude"))
    lng = _safe_float(obj.get("lng") if obj.get("lng") is not None else obj.get("longitude"))
    if lat is None or lng is None:
        return None
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        return None
    if abs(lat) < 0.01 and abs(lng) < 0.01:
        return None
    src = str(obj.get("source") or default_source or "map_pin").strip().lower()
    return (lat, lng, src)


def extract_precise_gps_from_grievance(
    grievance: Grievance,
    media_geo_map: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """Resolve best (lat, lng, source, is_precise, h3_res9) from grievance draft or attached media EXIF/geo-tag."""
    sd = _parse_draft_json(grievance)
    candidates: list[tuple[float, float, str]] = []

    # 1. Attached photo/video geo-tag from DB MediaAsset (highest physical accuracy)
    if media_geo_map:
        try:
            att_keys = json.loads(grievance.attachment_keys_json or "[]")
        except Exception:
            att_keys = []
        for k in att_keys if isinstance(att_keys, list) else []:
            gmeta = media_geo_map.get(str(k))
            pair = _extract_gps_pair(gmeta, default_source="geo_camera")
            if pair is not None:
                candidates.append(pair)

    # 2. Explicit pinned map/GPS location on the grievance draft
    for field_name in ("map_location", "geo_coords", "geo_tag"):
        pair = _extract_gps_pair(sd.get(field_name), default_source="map_pin")
        if pair is not None:
            candidates.append(pair)

    if not candidates:
        return None

    # Prefer precise live GPS / geo-camera / map pin over text-inferred centroid
    candidates.sort(key=lambda item: (1 if item[2] in _PRECISE_GPS_SOURCES else 0), reverse=True)
    lat, lng, src = candidates[0]
    try:
        h3_res9 = str(h3.latlng_to_cell(lat, lng, 9))
        h3_res7 = str(h3.latlng_to_cell(lat, lng, 7))
    except Exception:
        h3_res9, h3_res7 = "", ""
    return {
        "lat": round(lat, 6),
        "lng": round(lng, 6),
        "source": src,
        "is_precise": src in _PRECISE_GPS_SOURCES,
        "h3_res9": h3_res9,
        "h3_res7": h3_res7,
    }


def _compute_dhash64(raw_bytes: bytes) -> int | None:
    """Fast 64-bit difference hash (dHash) using Pillow for visual duplicate photo detection."""
    if not raw_bytes or len(raw_bytes) < 64:
        return None
    try:
        img = Image.open(io.BytesIO(raw_bytes)).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
        pixels = list(img.getdata())
        bits = 0
        for row in range(8):
            row_start = row * 9
            for col in range(8):
                bits = (bits << 1) | (1 if pixels[row_start + col] < pixels[row_start + col + 1] else 0)
        return bits
    except Exception:
        return None


async def _load_media_signals_for_grievances(
    session: AsyncSession,
    grievances: list[Grievance],
) -> tuple[dict[str, dict[str, Any]], dict[str, list[int]]]:
    """Batch-load MediaAsset geo-tags and 64-bit perceptual dHashes (citizen uploads only)."""
    keys_needed: set[str] = set()
    g_att_map: dict[str, list[str]] = {}
    for g in grievances:
        try:
            atts = json.loads(g.attachment_keys_json or "[]")
            citizen_atts = [
                str(k) for k in (atts if isinstance(atts, list) else [])
                if k and not str(k).startswith(("field_", "after_"))
            ]
        except Exception:
            citizen_atts = []
        g_att_map[g.grievance_id] = citizen_atts
        keys_needed.update(citizen_atts)

    media_geo_map: dict[str, dict[str, Any]] = {}
    dhash_by_key: dict[str, int] = {}
    if keys_needed:
        try:
            rows = (
                await session.execute(
                    select(
                        MediaAsset.attachment_key,
                        MediaAsset.media_type,
                        MediaAsset.geo_tag_json,
                        MediaAsset.content_bytes,
                    ).where(MediaAsset.attachment_key.in_(list(keys_needed)))
                )
            ).all()
            for akey, mtype, gjson, cbytes in rows:
                sk = str(akey)
                if gjson:
                    try:
                        parsed = json.loads(gjson)
                        if isinstance(parsed, dict):
                            media_geo_map[sk] = parsed
                    except Exception:
                        pass
                if str(mtype or "").lower() == "image" and cbytes:
                    if sk in _DHASH_MEMO:
                        dhash_by_key[sk] = _DHASH_MEMO[sk]
                    else:
                        dh = _compute_dhash64(cbytes)
                        if dh is not None:
                            _DHASH_MEMO[sk] = dh
                            dhash_by_key[sk] = dh
        except Exception as exc:
            logger.debug("Media signal preload skipped: %s", exc)

    g_dhashes: dict[str, list[int]] = {}
    for gid, klist in g_att_map.items():
        hashes = [dhash_by_key[k] for k in klist if k in dhash_by_key]
        if hashes:
            g_dhashes[gid] = hashes
    return media_geo_map, g_dhashes


def _min_dhash_distance(hashes_a: list[int], hashes_b: list[int]) -> int | None:
    if not hashes_a or not hashes_b:
        return None
    best: int | None = None
    for a in hashes_a:
        for b in hashes_b:
            dist = (a ^ b).bit_count()
            if best is None or dist < best:
                best = dist
    return best


def evaluate_duplicate_pair_factors(
    g_a: Grievance,
    g_b: Grievance,
    *,
    radius_m: float = DEFAULT_DUPLICATE_RADIUS_M,
    window_hours: int = DEFAULT_DUPLICATE_WINDOW_HOURS,
    media_geo_map: dict[str, dict[str, Any]] | None = None,
    dhash_map: dict[str, list[int]] | None = None,
) -> dict[str, Any]:
    """Evaluate 8 spatial, lane/landmark, geo-tag, photo, semantic & temporal factors between two grievances."""
    eff_radius = max(50.0, min(2000.0, float(radius_m or DEFAULT_DUPLICATE_RADIUS_M)))
    t_a = _to_utc_aware(g_a.submission_date)
    t_b = _to_utc_aware(g_b.submission_date)
    hours_apart = round(abs((t_a - t_b).total_seconds()) / 3600.0, 2)

    gps_a = extract_precise_gps_from_grievance(g_a, media_geo_map)
    gps_b = extract_precise_gps_from_grievance(g_b, media_geo_map)
    distance_m: float | None = None
    both_precise_gps = bool(gps_a and gps_b and gps_a["is_precise"] and gps_b["is_precise"])
    h3_res9_match = False
    if gps_a and gps_b:
        distance_m = haversine_distance_m(gps_a["lat"], gps_a["lng"], gps_b["lat"], gps_b["lng"])
        h3_res9_match = bool(gps_a["h3_res9"] and gps_a["h3_res9"] == gps_b["h3_res9"])

    lane_a = extract_lane_and_landmark(g_a.complaint_text or g_a.translated_english_text, g_a.broad_location_locality)
    lane_b = extract_lane_and_landmark(g_b.complaint_text or g_b.translated_english_text, g_b.broad_location_locality)
    la_num, lb_num = lane_a["lane_num"], lane_b["lane_num"]
    lane_conflict = bool(la_num and lb_num and la_num != lb_num)
    shared_lane = lane_a["lane_label"] if (la_num and lb_num and la_num == lb_num) else ""
    shared_landmarks = sorted(lane_a["landmarks"] & lane_b["landmarks"])

    same_ward_area, both_named_area = _areas_match_exact_with_text(
        g_a.broad_location_locality or "",
        g_a.complaint_text or "",
        g_a.translated_english_text or "",
        g_a.h3_cell_index or "",
        g_b.broad_location_locality or "",
        g_b.complaint_text or "",
        g_b.translated_english_text or "",
        g_b.h3_cell_index or "",
    )
    h3_res7_match = bool(g_a.h3_cell_index and g_b.h3_cell_index and g_a.h3_cell_index == g_b.h3_cell_index)

    text_a = (g_a.translated_english_text or g_a.complaint_text or "").strip()
    text_b = (g_b.translated_english_text or g_b.complaint_text or "").strip()
    text_sim = _pairwise_similarity(text_a, [text_b])[0] if (text_a and text_b) else 0.0

    photo_dist = _min_dhash_distance(
        (dhash_map or {}).get(g_a.grievance_id, []),
        (dhash_map or {}).get(g_b.grievance_id, []),
    )
    photo_match = photo_dist is not None and photo_dist <= 6

    factors: list[str] = []
    # Hard safety guards FIRST
    if g_a.sensitive or g_a.identity_hiding or g_b.sensitive or g_b.identity_hiding:
        return {
            "is_match": False, "score": 0.0, "distance_m": distance_m,
            "h3_res9_match": h3_res9_match, "h3_res7_match": h3_res7_match,
            "same_ward_area": same_ward_area, "lane_conflict": lane_conflict,
            "shared_lane": shared_lane, "shared_landmarks": shared_landmarks,
            "photo_match": photo_match, "photo_distance": photo_dist,
            "text_similarity": text_sim, "hours_apart": hours_apart,
            "factors": [], "blocked_reason": "Sensitive/identity-hiding case isolated",
        }
    if hours_apart > float(window_hours):
        return {
            "is_match": False, "score": 0.0, "distance_m": distance_m,
            "h3_res9_match": h3_res9_match, "h3_res7_match": h3_res7_match,
            "same_ward_area": same_ward_area, "lane_conflict": lane_conflict,
            "shared_lane": shared_lane, "shared_landmarks": shared_landmarks,
            "photo_match": photo_match, "photo_distance": photo_dist,
            "text_similarity": text_sim, "hours_apart": hours_apart,
            "factors": [], "blocked_reason": f"Time gap {hours_apart:.1f}h > {window_hours}h window",
        }

    # Explicit opposite-side GPS guard: if both have REAL precise GPS and are far apart, NEVER merge!
    far_cutoff_m = max(eff_radius * 1.5, 500.0)
    if both_precise_gps and distance_m is not None and distance_m > far_cutoff_m:
        return {
            "is_match": False, "score": 0.12, "distance_m": distance_m,
            "h3_res9_match": False, "h3_res7_match": h3_res7_match,
            "same_ward_area": same_ward_area, "lane_conflict": lane_conflict,
            "shared_lane": shared_lane, "shared_landmarks": shared_landmarks,
            "photo_match": photo_match, "photo_distance": photo_dist,
            "text_similarity": text_sim, "hours_apart": hours_apart,
            "factors": [], "blocked_reason": f"GPS distance {int(round(distance_m))}m > {int(round(far_cutoff_m))}m limit",
        }

    # Explicit different Lane / Gali guard (unless real GPS proves they are < 60m apart at same corner)
    if lane_conflict and not (both_precise_gps and distance_m is not None and distance_m <= 60.0):
        return {
            "is_match": False, "score": 0.18, "distance_m": distance_m,
            "h3_res9_match": h3_res9_match, "h3_res7_match": h3_res7_match,
            "same_ward_area": same_ward_area, "lane_conflict": True,
            "shared_lane": "", "shared_landmarks": shared_landmarks,
            "photo_match": photo_match, "photo_distance": photo_dist,
            "text_similarity": text_sim, "hours_apart": hours_apart,
            "factors": [], "blocked_reason": f"{lane_a['lane_label']} != {lane_b['lane_label']}",
        }

    # Ward / Area guard (CIDCO != Vazirabad, Ward 1 != Ward 2) unless exact GPS proves <= radius_m
    gps_within_radius = both_precise_gps and distance_m is not None and distance_m <= eff_radius
    if not same_ward_area and not gps_within_radius:
        return {
            "is_match": False, "score": 0.15, "distance_m": distance_m,
            "h3_res9_match": h3_res9_match, "h3_res7_match": h3_res7_match,
            "same_ward_area": False, "lane_conflict": lane_conflict,
            "shared_lane": shared_lane, "shared_landmarks": shared_landmarks,
            "photo_match": photo_match, "photo_distance": photo_dist,
            "text_similarity": text_sim, "hours_apart": hours_apart,
            "factors": [], "blocked_reason": "Different ward/area",
        }

    # Compute transparent composite score & human-readable factor chips
    score = 0.0
    if gps_within_radius and distance_m is not None:
        if distance_m <= 60.0:
            score += 0.50
            factors.append(f"GPS {int(round(distance_m))}m (same spot)")
        else:
            score += 0.36
            factors.append(f"GPS {int(round(distance_m))}m (≤ {int(round(eff_radius))}m)")
    elif both_precise_gps and distance_m is not None:
        score += 0.14
        factors.append(f"GPS {int(round(distance_m))}m")

    if h3_res9_match and both_precise_gps:
        score += 0.10
        factors.append("H3-9 micro-zone")
    elif h3_res7_match:
        score += 0.06
        factors.append("Same H3 zone")

    if shared_lane:
        score += 0.25
        factors.append(f"{shared_lane} match")
    if shared_landmarks:
        score += min(0.18, 0.10 * len(shared_landmarks))
        factors.append("Landmark: " + "/".join(lm.title() for lm in shared_landmarks[:2]))

    if both_named_area:
        score += 0.42
        wa, aa = _infer_effective_area(g_a.broad_location_locality, g_a.complaint_text, g_a.translated_english_text)
        area_lbl = f"Ward {wa} {aa.title()}".strip() if wa else (aa.title() or g_a.broad_location_locality or "Same Ward")
        factors.append(area_lbl)

    if photo_match:
        score += 0.26
        factors.append(f"Matching photo (dHash {photo_dist})")

    if text_sim >= 0.25:
        score += min(0.32, text_sim * 0.45)
        factors.append(f"Text {int(round(text_sim * 100))}%")

    # Same dept & category boost when paired with valid spatial match
    same_cat_dept = bool(
        g_a.category_id and g_b.category_id == g_a.category_id
        and (not g_a.department_id or g_b.department_id == g_a.department_id)
    )
    if same_cat_dept and (gps_within_radius or both_named_area or shared_lane or photo_match):
        score = max(score, 0.88 if (gps_within_radius or both_named_area or shared_lane) else 0.78)
        if not any("Text" in f for f in factors):
            factors.append("Same dept & issue")

    factors.append(f"{hours_apart:.1f}h apart" if hours_apart < 24 else f"{hours_apart / 24.0:.1f}d apart")
    final_score = round(min(0.99, score), 4)
    threshold = float(settings.DUPLICATE_SIMILARITY_THRESHOLD)
    return {
        "is_match": final_score >= threshold,
        "score": final_score,
        "distance_m": distance_m,
        "h3_res9_match": h3_res9_match,
        "h3_res7_match": h3_res7_match,
        "same_ward_area": same_ward_area,
        "lane_conflict": False,
        "shared_lane": shared_lane,
        "shared_landmarks": shared_landmarks,
        "photo_match": photo_match,
        "photo_distance": photo_dist,
        "text_similarity": text_sim,
        "hours_apart": hours_apart,
        "radius_m": eff_radius,
        "window_hours": window_hours,
        "factors": factors,
        "blocked_reason": "" if final_score >= threshold else f"Score {final_score:.2f} < {threshold:.2f}",
    }


async def detect_and_group_duplicate(
    session: AsyncSession,
    grievance: Grievance,
    *,
    radius_m: float = DEFAULT_DUPLICATE_RADIUS_M,
) -> dict[str, Any]:
    """Detect semantic + GPS radius + H3 Res-9/7 + Lane/Landmark + Photo dHash duplicates under an IncidentGroup.

    CRITICAL INVARIANT: Every citizen ticket retains its own unique grievance_id and
    individual notification/status lifecycle (zero silent merges or drops).
    """
    taluka = (grievance.broad_location_taluka or "Nanded").strip() or "Nanded"
    locality = (grievance.broad_location_locality or "").strip()
    inferred_ward, inferred_area = _infer_effective_area(
        locality, grievance.complaint_text, grievance.translated_english_text
    )
    effective_loc_for_h3 = locality or (f"ward {inferred_ward} {inferred_area}".strip() if (inferred_ward or inferred_area) else "")
    cat_key = (grievance.category_id or "UNKNOWN").strip()

    h3_cell = grievance.h3_cell_index or get_taluka_h3_cell(taluka, effective_loc_for_h3, resolution=7)
    taluka_cell = get_taluka_h3_cell(taluka, "", resolution=7)
    grievance.h3_cell_index = h3_cell

    ref_time = _to_utc_aware(grievance.submission_date)
    effective_window_hours = max(int(settings.DUPLICATE_WINDOW_HOURS), DEFAULT_DUPLICATE_WINDOW_HOURS)
    window_start = ref_time - timedelta(hours=effective_window_hours)
    now_ts = ref_time.timestamp()

    # Step 1: O(1) H3 Redis/Memory temporal pre-filter (EXACT same H3 cell only — never cross-ward!)
    cached_ids: list[str] = []
    try:
        search_cells = [h3_cell] if effective_loc_for_h3 else list(dict.fromkeys([h3_cell, taluka_cell]))
        for cell in search_cells:
            ids_cell = await cache.h3_recent_tickets(
                cell,
                cat_key,
                window_hours=effective_window_hours,
                now_ts=now_ts,
            )
            for gid in ids_cell:
                if gid not in cached_ids:
                    cached_ids.append(gid)
    except Exception as exc:
        logger.debug("H3 cache pre-filter skipped: %s", exc)

    cached_ids = [gid for gid in cached_ids if gid != grievance.grievance_id]

    # Sensitive or identity-hiding cases must NEVER be cross-clustered with other reporters
    if grievance.sensitive or grievance.identity_hiding:
        return {
            "is_duplicate": False,
            "incident_group": None,
            "incident_group_id": None,
            "linked_ticket_count": 1,
            "matched_grievance_ids": [],
            "similarity_score": 0.0,
            "h3_cell_index": h3_cell,
            "reason": "Protected sensitive/identity-hiding report isolated from cross-citizen clustering.",
        }

    # Step 2: Query DB candidates within same taluka + same department + same category + open window
    stmt = select(Grievance).where(
        Grievance.grievance_id != grievance.grievance_id,
        Grievance.sensitive == False,  # noqa: E712
        Grievance.identity_hiding == False,  # noqa: E712
        func.lower(Grievance.broad_location_taluka) == taluka.lower(),
        Grievance.submission_date >= window_start,
        Grievance.status.notin_(["Resolved", "Closed"]),
    )
    if grievance.category_id:
        stmt = stmt.where(Grievance.category_id == grievance.category_id)
    if grievance.department_id:
        stmt = stmt.where(Grievance.department_id == grievance.department_id)

    db_candidates = list((await session.exec(stmt)).all())
    candidate_map: dict[str, Grievance] = {c.grievance_id: c for c in db_candidates}

    for gid in cached_ids:
        if gid not in candidate_map:
            row = await session.get(Grievance, gid)
            if (
                row is not None
                and not row.sensitive
                and not row.identity_hiding
                and row.status not in {"Resolved", "Closed"}
                and (not grievance.category_id or row.category_id == grievance.category_id)
                and (not grievance.department_id or row.department_id == grievance.department_id)
                and (row.submission_date is None or _to_utc_aware(row.submission_date) >= window_start)
            ):
                candidate_map[gid] = row

    # Preload attached photo geo-tags & 64-bit dHashes once for all candidates
    all_for_media = [grievance, *candidate_map.values()]
    media_geo_map, dhash_map = await _load_media_signals_for_grievances(session, all_for_media)

    # Register current ticket into H3 temporal cache regardless of match outcome
    try:
        await cache.h3_add_ticket(h3_cell, cat_key, grievance.grievance_id, ts=ref_time)
        if not effective_loc_for_h3 and taluka_cell != h3_cell:
            await cache.h3_add_ticket(taluka_cell, cat_key, grievance.grievance_id, ts=ref_time)
    except Exception as exc:
        logger.debug("H3 cache registration skipped: %s", exc)

    # Evaluate all 8 physical, lane/landmark, GPS radius, photo, semantic & temporal factors!
    eval_by_gid: dict[str, dict[str, Any]] = {}
    candidates: list[Grievance] = []
    for c in candidate_map.values():
        ev = evaluate_duplicate_pair_factors(
            grievance,
            c,
            radius_m=radius_m,
            window_hours=effective_window_hours,
            media_geo_map=media_geo_map,
            dhash_map=dhash_map,
        )
        eval_by_gid[c.grievance_id] = ev
        if not ev.get("blocked_reason") or ev.get("is_match"):
            candidates.append(c)

    if not candidates:
        return {
            "is_duplicate": False,
            "incident_group": None,
            "incident_group_id": None,
            "linked_ticket_count": 1,
            "matched_grievance_ids": [],
            "similarity_score": 0.0,
            "h3_cell_index": h3_cell,
            "reason": f"No recent open duplicates within {int(round(radius_m))}m / same lane & ward in {taluka} ({effective_window_hours}h).",
        }

    query_text = (grievance.translated_english_text or grievance.complaint_text or "").strip()
    cand_texts = [(c.translated_english_text or c.complaint_text or "").strip() for c in candidates]
    dup_bundle = _load_duplicate_model()
    dup_threshold = float(settings.DUPLICATE_SIMILARITY_THRESHOLD)
    model_used = "multifactor-geo-lane-dhash-v3"
    scored_candidates: list[tuple[float, Grievance]] = []

    xgb_probs: list[float] | None = None
    if dup_bundle is not None:
        try:
            w_sims, c_sims = _pairwise_tf_idf_components(query_text, cand_texts)
            X_pairs = np.vstack([
                extract_duplicate_pair_features(
                    query_text,
                    cand_texts[i],
                    word_cos=w_sims[i],
                    char_cos=c_sims[i],
                    cat_a=grievance.category_id or "",
                    cat_b=cand.category_id or "",
                    taluka_a=taluka,
                    taluka_b=cand.broad_location_taluka or "",
                    loc_a=effective_loc_for_h3,
                    loc_b=cand.broad_location_locality or "",
                    h3_a=h3_cell,
                    h3_b=cand.h3_cell_index or "",
                    hours_apart=abs((ref_time - _to_utc_aware(cand.submission_date)).total_seconds()) / 3600.0,
                )
                for i, cand in enumerate(candidates)
            ])
            xgb_probs = [float(p) for p in dup_bundle["xgb_model"].predict_proba(X_pairs)[:, 1]]
            model_used = f"{dup_bundle.get('version') or 'duplicate-pair-xgb-h3-v2'}+geo-lane-dhash"
            dup_threshold = min(float(dup_bundle.get("threshold", settings.DUPLICATE_SIMILARITY_THRESHOLD)), float(settings.DUPLICATE_SIMILARITY_THRESHOLD))
        except Exception as exc:
            logger.debug("Duplicate XGBoost inference fallback: %s", exc)
            xgb_probs = None

    for idx, cand in enumerate(candidates):
        ev = eval_by_gid[cand.grievance_id]
        base_score = float(ev["score"])
        if xgb_probs is not None:
            combined = round(min(0.99, max(base_score, xgb_probs[idx] if ev["same_ward_area"] or (ev["distance_m"] is not None and ev["distance_m"] <= radius_m) else 0.0)), 4)
        else:
            combined = base_score
        ev["score"] = combined
        scored_candidates.append((combined, cand))

    scored_candidates.sort(key=lambda pair: pair[0], reverse=True)
    best_score, best_cand = scored_candidates[0]
    best_ev = eval_by_gid[best_cand.grievance_id]

    if best_score < dup_threshold:
        return {
            "is_duplicate": False,
            "incident_group": None,
            "incident_group_id": None,
            "linked_ticket_count": 1,
            "matched_grievance_ids": [],
            "similarity_score": best_score,
            "h3_cell_index": h3_cell,
            "model_used": model_used,
            "reason": (
                f"Checked {len(candidates)} candidate(s) in {taluka}; top similarity {best_score:.2f} "
                f"is below threshold {dup_threshold:.2f}."
            ),
        }

    # Step 3: Join existing IncidentGroup or create a new IncidentGroup (preserving ALL GRV-IDs)
    incident_group: IncidentGroup | None = None
    if best_cand.incident_group_id:
        incident_group = await session.get(IncidentGroup, best_cand.incident_group_id)

    is_protected = bool(grievance.sensitive or grievance.identity_hiding or best_cand.sensitive or best_cand.identity_hiding)
    if incident_group is None:
        group_id = f"INC-{uuid.uuid4().hex[:8].upper()}"
        sub_label = grievance.subcategory or grievance.category or "Civic Incident"
        if is_protected:
            summary = f"Clustered protected report in {taluka} ({cat_key}) — individual identities masked"
        else:
            area = locality or taluka
            summary = f"Clustered {sub_label} reports near {area}, {taluka}"

        incident_group = IncidentGroup(
            incident_group_id=group_id,
            category_id=grievance.category_id,
            department_id=grievance.department_id,
            broad_location_taluka=taluka,
            h3_cell_index=h3_cell,
            canonical_summary=summary,
            cluster_status="OPEN",
            linked_ticket_count=2,
            holistic_priority_score=float(grievance.holistic_priority_score or 0.0),
            severity_score=0.75 if grievance.priority in ("HIGH", "CRITICAL") else 0.55,
            urgency_score=0.75 if grievance.sla_days <= 3 else 0.55,
            estimated_affected_population=100,
            created_at=min(_to_utc_aware(best_cand.submission_date), ref_time),
            window_expires_at=ref_time + timedelta(hours=int(settings.DUPLICATE_WINDOW_HOURS)),
        )
        session.add(incident_group)
        await session.flush()
        best_cand.incident_group_id = group_id
        session.add(best_cand)
        grievance.incident_group_id = group_id
    else:
        grievance.incident_group_id = incident_group.incident_group_id
        with session.no_autoflush:
            existing_members = list(
                (
                    await session.exec(
                        select(Grievance.grievance_id).where(
                            Grievance.incident_group_id == incident_group.incident_group_id
                        )
                    )
                ).all()
            )
        member_set = set(existing_members) | {grievance.grievance_id, best_cand.grievance_id}
        incident_group.linked_ticket_count = len(member_set)
        incident_group.estimated_affected_population = max(
            incident_group.estimated_affected_population,
            50 * incident_group.linked_ticket_count,
        )
        incident_group.window_expires_at = ref_time + timedelta(hours=int(settings.DUPLICATE_WINDOW_HOURS))
        session.add(incident_group)

    matched_ids = [cand.grievance_id for score, cand in scored_candidates if score >= dup_threshold]
    # Ensure canonical primary is the earliest ticket in the cluster
    with session.no_autoflush:
        earliest_member = (
            await session.exec(
                select(Grievance.grievance_id)
                .where(Grievance.incident_group_id == incident_group.incident_group_id)
                .order_by(Grievance.submission_date.asc())
            )
        ).first()
    primary_gid = earliest_member or best_cand.grievance_id
    evidence_payload = {
        "score": best_score,
        "distance_m": best_ev.get("distance_m"),
        "h3_res9_match": bool(best_ev.get("h3_res9_match")),
        "h3_res7_match": bool(best_ev.get("h3_res7_match")),
        "same_ward_area": bool(best_ev.get("same_ward_area")),
        "shared_lane": best_ev.get("shared_lane") or "",
        "shared_landmarks": list(best_ev.get("shared_landmarks") or []),
        "photo_match": bool(best_ev.get("photo_match")),
        "text_similarity": best_ev.get("text_similarity", 0.0),
        "hours_apart": best_ev.get("hours_apart", 0.0),
        "radius_m": float(radius_m),
        "factors": list(best_ev.get("factors") or []),
        "matched_with": best_cand.grievance_id,
    }
    sd_g = _parse_draft_json(grievance)
    sd_g["duplicate_match_evidence"] = evidence_payload
    grievance.structured_draft_json = json.dumps(sd_g, ensure_ascii=False)
    session.add(grievance)

    factor_summary = ", ".join(best_ev.get("factors") or ["ward/text match"])
    return {
        "is_duplicate": True,
        "incident_group": incident_group,
        "incident_group_id": incident_group.incident_group_id,
        "primary_grievance_id": primary_gid,
        "linked_ticket_count": incident_group.linked_ticket_count,
        "matched_grievance_ids": matched_ids,
        "similarity_score": best_score,
        "h3_cell_index": h3_cell,
        "duplicate_evidence": evidence_payload,
        "model_used": model_used,
        "reason": (
            f"Linked to cluster {incident_group.incident_group_id} "
            f"(primary {primary_gid}, matched {best_cand.grievance_id}, score={best_score:.2f}, "
            f"factors=[{factor_summary}], total linked={incident_group.linked_ticket_count}). "
            "Individual ticket ID preserved; solutions & field updates sync automatically."
        ),
    }


_HIDDEN_WO_STATUSES = frozenset(
    {"HELD_SENSITIVE_REVIEW", "HELD_FRAUD_REVIEW", "CLUSTER_PENDING_DISPATCH", "REJECTED_FRAUD"}
)


def _wo_rank_key(wo: WorkOrder) -> tuple[int, int, float]:
    ws = str(getattr(wo, "work_status", "") or "").upper()
    is_active = 1 if (ws and ws not in _HIDDEN_WO_STATUSES) else 0
    has_worker = 1 if getattr(wo, "assigned_worker_id", None) else 0
    ts = (wo.updated_at or wo.created_at or utcnow()).timestamp()
    return (is_active, has_worker, ts)


async def reconcile_live_duplicate_clusters(
    session: AsyncSession,
    *,
    radius_m: float = DEFAULT_DUPLICATE_RADIUS_M,
    window_hours: int | None = None,
) -> dict[str, Any]:
    """Retroactively group all current open live duplicates using 8-factor spatial/lane/radius/photo matching.

    Safe & idempotent:
    - Configurable `radius_m` (50m–2000m, default 250m) and `window_hours` (default 168h / 7d).
    - Respects explicit GPS far-distance separation, explicit Lane/Gali conflicts, and Ward 1 != Ward 2.
    - Preserves every individual citizen's unique `grievance_id` and records transparent `duplicate_match_evidence`.
    - Consolidates redundant duplicate WorkOrders so Field Workers see ONLY 1 active WorkOrder per group.
    """
    eff_radius = max(50.0, min(2000.0, float(radius_m or DEFAULT_DUPLICATE_RADIUS_M)))
    eff_window = max(6, min(720, int(window_hours or max(int(settings.DUPLICATE_WINDOW_HOURS), DEFAULT_DUPLICATE_WINDOW_HOURS))))

    rows = list(
        (
            await session.execute(
                select(Grievance)
                .where(
                    Grievance.data_origin == "LIVE_SUBMISSION",
                    Grievance.sensitive == False,  # noqa: E712
                    Grievance.identity_hiding == False,  # noqa: E712
                    Grievance.status.notin_(["Resolved", "Closed"]),
                )
                .order_by(Grievance.submission_date.asc())
            )
        )
        .scalars()
        .all()
    )
    if len(rows) < 2:
        return {
            "groups_reconciled": 0,
            "grievances_grouped": 0,
            "redundant_work_orders_merged": 0,
            "radius_m": eff_radius,
            "window_hours": eff_window,
            "group_ids": [],
        }

    media_geo_map, dhash_map = await _load_media_signals_for_grievances(session, rows)

    # Bucket strictly by (taluka, department_id, category_id) first
    buckets: dict[tuple[str, str, str], list[Grievance]] = {}
    for g in rows:
        key = (
            (g.broad_location_taluka or "Nanded").strip().lower(),
            (g.department_id or "").strip(),
            (g.category_id or "").strip(),
        )
        if not key[1] or not key[2]:
            continue
        buckets.setdefault(key, []).append(g)

    groups_reconciled = 0
    grievances_grouped = 0
    redundant_wo_merged = 0
    touched_group_ids: list[str] = []
    dirty = False

    for (_tal_l, dept_id, cat_id), members_in_bucket in buckets.items():
        if len(members_in_bucket) < 2:
            continue

        clusters: list[list[Grievance]] = []
        evidence_by_gid: dict[str, dict[str, Any]] = {}
        for g in members_in_bucket:
            g_loc = (g.broad_location_locality or "").strip()
            g_w, g_a = _infer_effective_area(g_loc, g.complaint_text, g.translated_english_text)
            g_eff_loc = g_loc or (f"ward {g_w} {g_a}".strip() if (g_w or g_a) else "")
            if not g.h3_cell_index:
                g.h3_cell_index = get_taluka_h3_cell(g.broad_location_taluka or "Nanded", g_eff_loc, resolution=7)
                session.add(g)
                dirty = True

            placed = False
            for cl in clusters:
                anchor = cl[0]
                ev = evaluate_duplicate_pair_factors(
                    g,
                    anchor,
                    radius_m=eff_radius,
                    window_hours=eff_window,
                    media_geo_map=media_geo_map,
                    dhash_map=dhash_map,
                )
                if ev["is_match"] or (
                    g.incident_group_id
                    and anchor.incident_group_id
                    and g.incident_group_id == anchor.incident_group_id
                    and not ev.get("lane_conflict")
                ):
                    cl.append(g)
                    evidence_by_gid[g.grievance_id] = {
                        "score": ev["score"],
                        "distance_m": ev["distance_m"],
                        "h3_res9_match": ev["h3_res9_match"],
                        "h3_res7_match": ev["h3_res7_match"],
                        "same_ward_area": ev["same_ward_area"],
                        "shared_lane": ev["shared_lane"],
                        "shared_landmarks": ev["shared_landmarks"],
                        "photo_match": ev["photo_match"],
                        "text_similarity": ev["text_similarity"],
                        "hours_apart": ev["hours_apart"],
                        "radius_m": eff_radius,
                        "window_hours": eff_window,
                        "factors": ev["factors"] or ["Existing cluster link"],
                        "matched_with": anchor.grievance_id,
                    }
                    placed = True
                    break
            if not placed:
                clusters.append([g])

        for cl in clusters:
            if len(cl) < 2:
                continue
            cl.sort(key=lambda m: _to_utc_aware(m.submission_date))
            primary = cl[0]

            # Reuse an existing IncidentGroup if any member already has one
            existing_grp: IncidentGroup | None = None
            for m in cl:
                if m.incident_group_id:
                    cand_grp = await session.get(IncidentGroup, m.incident_group_id)
                    if cand_grp is not None:
                        existing_grp = cand_grp
                        break

            if existing_grp is None:
                grp_id = f"INC-{uuid.uuid4().hex[:8].upper()}"
                sub_lbl = primary.subcategory or primary.category or "Civic Incident"
                pw, pa = _infer_effective_area(
                    primary.broad_location_locality, primary.complaint_text, primary.translated_english_text
                )
                area_disp = primary.broad_location_locality or (
                    f"Ward {pw} {pa.title()}".strip() if pw else (pa.title() if pa else primary.broad_location_taluka)
                )
                existing_grp = IncidentGroup(
                    incident_group_id=grp_id,
                    category_id=cat_id,
                    department_id=dept_id,
                    broad_location_taluka=primary.broad_location_taluka or "Nanded",
                    h3_cell_index=primary.h3_cell_index or get_taluka_h3_cell(primary.broad_location_taluka or "Nanded", area_disp, 7),
                    canonical_summary=f"Clustered {sub_lbl} reports near {area_disp}, {primary.broad_location_taluka or 'Nanded'}",
                    cluster_status="OPEN",
                    linked_ticket_count=len(cl),
                    holistic_priority_score=max(float(m.holistic_priority_score or 0.0) for m in cl),
                    severity_score=0.75 if any(m.priority in ("HIGH", "CRITICAL") for m in cl) else 0.55,
                    urgency_score=0.75 if any((m.sla_days or 5) <= 3 for m in cl) else 0.55,
                    estimated_affected_population=50 * len(cl),
                    created_at=_to_utc_aware(primary.submission_date),
                    window_expires_at=_to_utc_aware(cl[-1].submission_date) + timedelta(hours=eff_window),
                )
                session.add(existing_grp)
                await session.flush()
                dirty = True
            else:
                grp_id = existing_grp.incident_group_id
                existing_grp.linked_ticket_count = max(len(cl), int(existing_grp.linked_ticket_count or 0))
                existing_grp.estimated_affected_population = max(
                    int(existing_grp.estimated_affected_population or 0),
                    50 * len(cl),
                )
                existing_grp.holistic_priority_score = max(
                    float(existing_grp.holistic_priority_score or 0.0),
                    max(float(m.holistic_priority_score or 0.0) for m in cl),
                )
                session.add(existing_grp)

            member_changed = False
            for m in cl:
                if m.incident_group_id != grp_id:
                    m.incident_group_id = grp_id
                    session.add(m)
                    member_changed = True
                    dirty = True

            # Consolidate WorkOrders for this group into ONE active shared WorkOrder
            cl_gids = [m.grievance_id for m in cl]
            wo_rows = list(
                (
                    await session.execute(
                        select(WorkOrder).where(
                            (WorkOrder.grievance_id.in_(cl_gids)) | (WorkOrder.incident_group_id == grp_id)
                        )
                    )
                )
                .scalars()
                .all()
            )
            primary_wo: WorkOrder | None = None
            if wo_rows:
                wo_rows.sort(key=_wo_rank_key, reverse=True)
                primary_wo = wo_rows[0]
                if primary_wo.incident_group_id != grp_id:
                    primary_wo.incident_group_id = grp_id
                    dirty = True
                for dup_wo in wo_rows[1:]:
                    if dup_wo.incident_group_id != grp_id:
                        dup_wo.incident_group_id = grp_id
                        dirty = True
                    if dup_wo.assigned_worker_id is not None or (dup_wo.work_status or "").upper() != "CLUSTER_PENDING_DISPATCH":
                        dup_wo.assigned_worker_id = None
                        dup_wo.assigned_worker_name = None
                        dup_wo.work_status = "CLUSTER_PENDING_DISPATCH"
                        session.add(dup_wo)
                        redundant_wo_merged += 1
                        dirty = True
                primary_wo.updated_at = utcnow()
                session.add(primary_wo)
                if primary_wo.assigned_worker_id and existing_grp.cluster_status != "DISPATCHED":
                    existing_grp.cluster_status = "DISPATCHED"
                    session.add(existing_grp)

            # Collect union of direct field photos & any explicit SLA override across the group
            merged_fe: dict[str, dict[str, Any]] = {}
            merged_field_keys: list[str] = []
            best_after_hint: str | None = None
            sla_override_days: int | None = None
            for m in cl:
                if m.after_image_hint and not best_after_hint:
                    best_after_hint = m.after_image_hint
                try:
                    sd_m = json.loads(m.structured_draft_json or "{}")
                    if not isinstance(sd_m, dict):
                        sd_m = {}
                except Exception:
                    sd_m = {}
                if isinstance(sd_m.get("sla_override"), dict) and sd_m["sla_override"].get("sla_days"):
                    sla_override_days = int(sd_m["sla_override"]["sla_days"])
                for fe_item in sd_m.get("field_evidence") or []:
                    if isinstance(fe_item, dict) and fe_item.get("key"):
                        fk = str(fe_item["key"])
                        if fk not in merged_fe:
                            merged_fe[fk] = fe_item
                            merged_field_keys.append(fk)

            # Sync primary WorkOrder, field photos & SLA cleanly onto every member
            for m in cl:
                m_dirty = False
                try:
                    sd_m = json.loads(m.structured_draft_json or "{}")
                    if not isinstance(sd_m, dict):
                        sd_m = {}
                except Exception:
                    sd_m = {}
                if primary_wo is not None:
                    p_ws = getattr(primary_wo, "work_status", "ASSIGNED") or "ASSIGNED"
                    if (
                        sd_m.get("work_order_id") != primary_wo.work_order_id
                        or sd_m.get("work_status") != p_ws
                        or sd_m.get("assigned_worker_id") != primary_wo.assigned_worker_id
                    ):
                        sd_m["work_order_id"] = primary_wo.work_order_id
                        sd_m["work_status"] = p_ws
                        sd_m["assigned_worker_id"] = primary_wo.assigned_worker_id
                        sd_m["assigned_worker_name"] = primary_wo.assigned_worker_name
                        m_dirty = True
                    if primary_wo.assigned_worker_id and m.status == "Submitted":
                        m.status = "In Progress"
                        m_dirty = True
                if merged_field_keys:
                    try:
                        att_m = json.loads(m.attachment_keys_json or "[]")
                        if not isinstance(att_m, list):
                            att_m = []
                    except Exception:
                        att_m = []
                    att_changed = False
                    for fk in merged_field_keys:
                        if fk not in att_m:
                            att_m.append(fk)
                            att_changed = True
                    if att_changed:
                        m.attachment_keys_json = json.dumps(att_m)
                        m_dirty = True
                    cur_fe = sd_m.get("field_evidence")
                    cur_fe_keys = {str(x.get("key")) for x in (cur_fe or []) if isinstance(x, dict) and x.get("key")}
                    if not set(merged_field_keys).issubset(cur_fe_keys):
                        sd_m["field_evidence"] = list(merged_fe.values())
                        m_dirty = True
                if best_after_hint and not m.after_image_hint:
                    m.after_image_hint = best_after_hint
                    m_dirty = True
                if sla_override_days is not None and int(m.sla_days or 5) != sla_override_days:
                    m.sla_days = sla_override_days
                    if m.submission_date:
                        m.sla_due_at = m.submission_date + timedelta(days=sla_override_days)
                    m_dirty = True
                if m.grievance_id in evidence_by_gid:
                    sd_m["duplicate_match_evidence"] = evidence_by_gid[m.grievance_id]
                    m_dirty = True
                if m_dirty:
                    m.structured_draft_json = json.dumps(sd_m, ensure_ascii=False)
                    session.add(m)
                    dirty = True

            if member_changed or redundant_wo_merged > 0 or grp_id not in touched_group_ids:
                groups_reconciled += 1
                grievances_grouped += len(cl)
                touched_group_ids.append(grp_id)

    if dirty:
        await session.commit()

    return {
        "groups_reconciled": groups_reconciled,
        "grievances_grouped": grievances_grouped,
        "redundant_work_orders_merged": redundant_wo_merged,
        "radius_m": eff_radius,
        "window_hours": eff_window,
        "group_ids": touched_group_ids,
    }


async def split_grievance_from_cluster(
    session: AsyncSession,
    incident_group_id: str,
    grievance_id: str,
) -> dict[str, Any]:
    """Officer manual override: detach one grievance from its group cleanly without losing any data."""
    target = await session.get(Grievance, grievance_id)
    if target is None or target.incident_group_id != incident_group_id:
        raise ValueError(f"Grievance '{grievance_id}' is not part of group '{incident_group_id}'.")

    target.incident_group_id = None
    sd = _parse_draft_json(target)
    sd.pop("duplicate_match_evidence", None)
    sd["manually_split_from"] = incident_group_id
    target.structured_draft_json = json.dumps(sd, ensure_ascii=False)
    session.add(target)

    # Restore any work order owned directly by this split ticket so it isn't left hidden
    split_wos = list(
        (await session.execute(select(WorkOrder).where(WorkOrder.grievance_id == grievance_id))).scalars().all()
    )
    for wo in split_wos:
        if wo.incident_group_id == incident_group_id:
            wo.incident_group_id = None
        if (wo.work_status or "").upper() == "CLUSTER_PENDING_DISPATCH":
            wo.work_status = "ASSIGNED"
        wo.updated_at = utcnow()
        session.add(wo)

    remaining = list(
        (
            await session.execute(
                select(Grievance)
                .where(Grievance.incident_group_id == incident_group_id)
                .order_by(Grievance.submission_date.asc())
            )
        )
        .scalars()
        .all()
    )
    grp = await session.get(IncidentGroup, incident_group_id)
    if len(remaining) <= 1:
        for rem in remaining:
            rem.incident_group_id = None
            rsd = _parse_draft_json(rem)
            rsd.pop("duplicate_match_evidence", None)
            rem.structured_draft_json = json.dumps(rsd, ensure_ascii=False)
            session.add(rem)
        if grp is not None:
            grp.linked_ticket_count = len(remaining)
            grp.cluster_status = "SPLIT"
            session.add(grp)
    elif grp is not None:
        grp.linked_ticket_count = len(remaining)
        grp.estimated_affected_population = max(50, 50 * len(remaining))
        session.add(grp)

    await session.commit()
    return {
        "split_grievance_id": grievance_id,
        "incident_group_id": incident_group_id,
        "remaining_count": len(remaining),
        "remaining_grievance_ids": [r.grievance_id for r in remaining],
    }


async def manual_merge_grievances(
    session: AsyncSession,
    primary_grievance_id: str,
    duplicate_grievance_ids: list[str],
) -> dict[str, Any]:
    """Officer manual override: merge 2+ non-sensitive open same-department grievances into one shared group."""
    primary = await session.get(Grievance, primary_grievance_id)
    if primary is None:
        raise ValueError(f"Primary grievance '{primary_grievance_id}' not found.")
    if primary.sensitive or primary.identity_hiding:
        raise ValueError("Sensitive or identity-hiding grievances cannot be merged.")

    dup_clean = [d.strip() for d in duplicate_grievance_ids if d and d.strip() != primary_grievance_id]
    if not dup_clean:
        raise ValueError("Provide at least one other grievance ID to merge.")

    members: list[Grievance] = [primary]
    for did in dict.fromkeys(dup_clean):
        row = await session.get(Grievance, did)
        if row is None:
            raise ValueError(f"Grievance '{did}' not found.")
        if row.sensitive or row.identity_hiding:
            raise ValueError(f"Sensitive grievance '{did}' cannot be merged.")
        if primary.department_id and row.department_id and primary.department_id != row.department_id:
            raise ValueError(
                f"Cannot merge across different departments ({primary.department_id} vs {row.department_id})."
            )
        members.append(row)

    grp: IncidentGroup | None = await session.get(IncidentGroup, primary.incident_group_id) if primary.incident_group_id else None
    if grp is None:
        grp_id = f"INC-{uuid.uuid4().hex[:8].upper()}"
        grp = IncidentGroup(
            incident_group_id=grp_id,
            category_id=primary.category_id,
            department_id=primary.department_id,
            broad_location_taluka=primary.broad_location_taluka or "Nanded",
            h3_cell_index=primary.h3_cell_index or get_taluka_h3_cell(primary.broad_location_taluka or "Nanded", primary.broad_location_locality or "", 7),
            canonical_summary=f"Officer-merged {primary.subcategory or primary.category or 'Civic'} group in {primary.broad_location_locality or primary.broad_location_taluka}",
            cluster_status="OPEN",
            linked_ticket_count=len(members),
            holistic_priority_score=max(float(m.holistic_priority_score or 0.0) for m in members),
            severity_score=0.7,
            urgency_score=0.7,
            estimated_affected_population=50 * len(members),
            created_at=_to_utc_aware(primary.submission_date),
            window_expires_at=utcnow() + timedelta(hours=DEFAULT_DUPLICATE_WINDOW_HOURS),
        )
        session.add(grp)
        await session.flush()
    else:
        grp_id = grp.incident_group_id

    for m in members:
        m.incident_group_id = grp_id
        sd_m = _parse_draft_json(m)
        if m.grievance_id != primary.grievance_id:
            sd_m["duplicate_match_evidence"] = {
                "score": 1.0,
                "distance_m": None,
                "factors": ["Manual Officer Merge"],
                "matched_with": primary.grievance_id,
            }
        m.structured_draft_json = json.dumps(sd_m, ensure_ascii=False)
        session.add(m)

    # Recompute exact group count & consolidate work orders
    all_members = list(
        (await session.execute(select(Grievance).where(Grievance.incident_group_id == grp_id))).scalars().all()
    )
    grp.linked_ticket_count = len(all_members)
    grp.estimated_affected_population = max(50, 50 * len(all_members))
    session.add(grp)

    m_gids = [m.grievance_id for m in all_members]
    wo_rows = list(
        (await session.execute(select(WorkOrder).where((WorkOrder.grievance_id.in_(m_gids)) | (WorkOrder.incident_group_id == grp_id)))).scalars().all()
    )
    redundant_merged = 0
    if wo_rows:
        wo_rows.sort(key=_wo_rank_key, reverse=True)
        primary_wo = wo_rows[0]
        primary_wo.incident_group_id = grp_id
        session.add(primary_wo)
        for dup_wo in wo_rows[1:]:
            dup_wo.incident_group_id = grp_id
            dup_wo.assigned_worker_id = None
            dup_wo.assigned_worker_name = None
            dup_wo.work_status = "CLUSTER_PENDING_DISPATCH"
            dup_wo.updated_at = utcnow()
            session.add(dup_wo)
            redundant_merged += 1

    await session.commit()
    return {
        "incident_group_id": grp_id,
        "primary_grievance_id": primary.grievance_id,
        "linked_grievance_ids": m_gids,
        "linked_ticket_count": len(m_gids),
        "redundant_work_orders_merged": redundant_merged,
    }
