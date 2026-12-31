"""Agent 5 — Proactive SLA Breach Risk Predictor & Holistic Priority Scoring."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import json
import logging
import math
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.config import settings
from app.core.json_config import load_json_config
from app.db.models import Category, Grievance, utcnow

logger = logging.getLogger(__name__)

_CACHED_MODEL: Any = None
_CACHED_MODEL_MTIME: float | None = None
_CACHED_STATS: dict[str, Any] | None = None
_CACHED_STATS_MTIME: float | None = None


def _load_priority_rules() -> dict[str, Any]:
    return load_json_config("policy_safety_keywords.json", {})


def _set_inference_cpu_device(loaded: Any) -> None:
    """Switch CUDA-trained XGBoost estimators to CPU for fast single-row API inference."""
    candidates = loaded.values() if isinstance(loaded, dict) else [loaded]
    for obj in candidates:
        est = getattr(obj, "named_steps", {}).get("model", obj)
        if hasattr(est, "set_params"):
            try:
                est.set_params(device="cpu")
            except Exception:
                pass
        if hasattr(est, "get_booster"):
            try:
                est.get_booster().set_param({"device": "cpu"})
            except Exception:
                pass


def _load_sla_model() -> Any | None:
    global _CACHED_MODEL, _CACHED_MODEL_MTIME
    model_path: Path = settings.MODEL_ARTIFACT_DIR / "sla_predictor.joblib"
    if not model_path.exists():
        return None
    try:
        mtime = model_path.stat().st_mtime
        if _CACHED_MODEL is None or _CACHED_MODEL_MTIME != mtime:
            loaded = joblib.load(model_path)
            _set_inference_cpu_device(loaded)
            _CACHED_MODEL = loaded
            _CACHED_MODEL_MTIME = mtime
        return _CACHED_MODEL
    except Exception as exc:
        logger.warning("Could not load SLA predictor model (%s): %s", model_path, exc)
        return None


def _compute_csv_stats_fallback() -> dict[str, Any]:
    """Compute historical department/category breach statistics directly from HISTORY_CSV."""
    if not settings.HISTORY_CSV.exists():
        return {"by_department": {}, "by_category": {}, "by_taluka_cat": {}, "overall_breach_rate": 0.62}

    dept_acc: dict[str, dict[str, Any]] = {}
    cat_acc: dict[str, dict[str, Any]] = {}
    tc_acc: dict[str, int] = {}
    total_res = 0
    total_breach = 0

    with settings.HISTORY_CSV.open("r", encoding="utf-8-sig") as fh:
        for raw_row in csv.DictReader(fh):
            row = {str(k).lstrip("\ufeff"): v for k, v in raw_row.items()}
            cid = (row.get("category_id") or "").strip()
            tal = (row.get("broad_location_taluka") or "").strip().lower()
            if tal and cid:
                tc_key = f"{tal}:{cid}"
                tc_acc[tc_key] = tc_acc.get(tc_key, 0) + 1
            res_str = (row.get("resolution_date") or "").strip()
            sub_str = (row.get("submission_date") or "").strip()
            if not res_str or not sub_str:
                continue
            try:
                sub_dt = datetime.strptime(sub_str[:10], "%Y-%m-%d")
                res_dt = datetime.strptime(res_str[:10], "%Y-%m-%d")
                sla_days = int(row.get("sla_days") or 5)
            except Exception:
                continue
            actual_days = max(0, (res_dt - sub_dt).days)
            breached = 1 if actual_days > sla_days else 0
            total_res += 1
            total_breach += breached

            did = (row.get("department_id") or "").strip()
            if did:
                d_entry = dept_acc.setdefault(
                    did, {"total_resolved": 0, "breached_count": 0, "days_sum": 0, "sla_sum": 0}
                )
                d_entry["total_resolved"] += 1
                d_entry["breached_count"] += breached
                d_entry["days_sum"] += actual_days
                d_entry["sla_sum"] += sla_days

            if cid:
                c_entry = cat_acc.setdefault(
                    cid, {"total_resolved": 0, "breached_count": 0, "days_sum": 0, "sla_days": sla_days}
                )
                c_entry["total_resolved"] += 1
                c_entry["breached_count"] += breached
                c_entry["days_sum"] += actual_days

    by_department = {
        did: {
            "total_resolved": d["total_resolved"],
            "breached_count": d["breached_count"],
            "breach_rate": round(d["breached_count"] / max(1, d["total_resolved"]), 4),
            "avg_resolution_days": round(d["days_sum"] / max(1, d["total_resolved"]), 2),
            "avg_sla_days": round(d["sla_sum"] / max(1, d["total_resolved"]), 2),
        }
        for did, d in dept_acc.items()
    }
    by_category = {
        cid: {
            "total_resolved": c["total_resolved"],
            "breached_count": c["breached_count"],
            "breach_rate": round(c["breached_count"] / max(1, c["total_resolved"]), 4),
            "avg_resolution_days": round(c["days_sum"] / max(1, c["total_resolved"]), 2),
            "sla_days": c["sla_days"],
        }
        for cid, c in cat_acc.items()
    }
    return {
        "overall_breach_rate": round(total_breach / max(1, total_res), 4),
        "by_department": by_department,
        "by_category": by_category,
        "by_taluka_cat": tc_acc,
    }


def _load_dept_sla_stats() -> dict[str, Any]:
    global _CACHED_STATS, _CACHED_STATS_MTIME
    stats_path: Path = settings.MODEL_ARTIFACT_DIR / "dept_sla_stats.json"
    if stats_path.exists():
        try:
            mtime = stats_path.stat().st_mtime
            if _CACHED_STATS is None or _CACHED_STATS_MTIME != mtime:
                _CACHED_STATS = json.loads(stats_path.read_text(encoding="utf-8"))
                _CACHED_STATS_MTIME = mtime
            return _CACHED_STATS
        except Exception as exc:
            logger.warning("Could not parse dept_sla_stats.json: %s", exc)

    if _CACHED_STATS is None:
        _CACHED_STATS = _compute_csv_stats_fallback()
    return _CACHED_STATS


def _to_utc_aware(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def predict_sla_risk_and_priority(
    grievance: Grievance,
    category: Category | None,
    linked_count: int = 1,
) -> dict[str, Any]:
    """Predict SLA breach probability and compute holistic priority (severity x urgency x affected_pop)."""
    stats = _load_dept_sla_stats()
    model = _load_sla_model()

    dept_id = (
        grievance.department_id
        or (category.responsible_department_id if category else None)
        or "D020"
    )
    cat_id = grievance.category_id or (category.category_id if category else "C028")
    taluka = (grievance.broad_location_taluka or "Nanded").strip() or "Nanded"
    priority = (
        grievance.priority
        or (category.default_priority if category else "MEDIUM")
        or "MEDIUM"
    ).strip().upper()
    sla_days = int(grievance.sla_days or (category.sla_days if category else 5) or 5)
    is_sensitive = bool(grievance.sensitive or (category.sensitive if category else False))
    sub_dt = _to_utc_aware(grievance.submission_date)
    now_dt = datetime.now(timezone.utc)

    dept_info = (stats.get("by_department") or {}).get(dept_id, {})
    cat_info = (stats.get("by_category") or {}).get(cat_id, {})
    overall_rate = float(stats.get("overall_breach_rate", 0.60))
    dept_breach_rate = float(dept_info.get("breach_rate", overall_rate))
    cat_breach_rate = float(cat_info.get("breach_rate", dept_breach_rate))
    avg_res_days = float(cat_info.get("avg_resolution_days") or dept_info.get("avg_resolution_days") or sla_days)

    model_used = "calibrated_dept_sla_heuristic"
    raw_risk: float | None = None
    estimated_hours: float = round(avg_res_days * 24.0, 1)

    if model is not None:
        try:
            row_df = pd.DataFrame(
                [
                    {
                        "department_id": dept_id,
                        "category_id": cat_id,
                        "broad_location_taluka": taluka,
                        "priority": priority,
                        "sla_days": sla_days,
                        "sensitive": 1 if is_sensitive else 0,
                        "submission_month": int(sub_dt.month),
                        "submission_dayofweek": int(sub_dt.weekday()),
                    }
                ]
            )
            if isinstance(model, dict):
                clf = model.get("breach_classifier")
                reg = model.get("hours_regressor")
                dev = model.get("compute_device", "cpu")
                if clf is not None and hasattr(clf, "predict_proba"):
                    raw_risk = float(clf.predict_proba(row_df)[0][1])
                    model_used = f"xgboost_sla_ensemble_{dev}"
                if reg is not None and hasattr(reg, "predict"):
                    estimated_hours = round(max(1.0, float(reg.predict(row_df)[0])), 1)
            elif hasattr(model, "predict_proba"):
                raw_risk = float(model.predict_proba(row_df)[0][1])
                model_used = "sklearn_gradient_boosting_sla_predictor"
        except Exception as exc:
            logger.debug("SLA model inference fallback triggered: %s", exc)
            raw_risk = None

    if raw_risk is None:
        # Calibrated dataset-grounded heuristic combining historical dept/cat breach rates + SLA tightness
        tightness = 0.22 if sla_days <= 1 else (0.14 if sla_days <= 3 else (0.06 if sla_days <= 5 else -0.08))
        sens_adj = 0.10 if is_sensitive else 0.0
        raw_risk = (0.45 * dept_breach_rate) + (0.40 * cat_breach_rate) + tightness + sens_adj

    # Adjust gently for cluster load & elapsed SLA time
    cluster_extra = 0.04 * min(3, max(0, linked_count - 1))
    elapsed_days = max(0.0, (now_dt - sub_dt).total_seconds() / 86400.0)
    elapsed_ratio = elapsed_days / max(1.0, float(sla_days))
    elapsed_boost = 0.15 if elapsed_ratio >= 0.80 else (0.07 if elapsed_ratio >= 0.50 else 0.0)

    sla_breach_risk = round(max(0.05, min(0.99, raw_risk + cluster_extra + elapsed_boost)), 4)

    if sla_breach_risk >= float(settings.SLA_ALERT_RISK_THRESHOLD):
        sla_risk_label = "HIGH"
    elif sla_breach_risk >= 0.40:
        sla_risk_label = "MEDIUM"
    else:
        sla_risk_label = "LOW"

    escalation_alert = sla_breach_risk >= float(settings.SLA_ALERT_RISK_THRESHOLD)

    # Holistic Priority = severity * urgency * affected_pop_factor (JSON-driven weights & geo boost)
    rules_cfg = _load_priority_rules()
    geo_cfg = rules_cfg.get("geo_verified_proof_rules") or {}
    sev_map = rules_cfg.get("priority_severity_weights") or {"CRITICAL": 1.0, "HIGH": 0.80, "MEDIUM": 0.56, "LOW": 0.34}
    urg_kws = tuple(rules_cfg.get("urgency_boost_keywords") or ())
    comm_cats = set(rules_cfg.get("community_impact_categories") or ())

    geo_verified_proof = False
    try:
        sd = json.loads(grievance.structured_draft_json or "{}")
        geo_verified_proof = bool(isinstance(sd, dict) and sd.get("geo_verified_proof"))
    except Exception:
        geo_verified_proof = False

    if geo_verified_proof:
        priority = str(geo_cfg.get("force_priority") or "CRITICAL")
        grievance.priority = priority

    severity = float(sev_map.get(priority, 0.56))
    if is_sensitive or geo_verified_proof:
        severity = max(severity, 0.98 if geo_verified_proof else 0.96)

    text_lower = f"{grievance.complaint_text or ''} {grievance.translated_english_text or ''}".lower()
    if any(kw in text_lower for kw in urg_kws):
        severity = min(1.0, severity + 0.08)

    if sla_days <= 1:
        urgency = 1.0
    elif sla_days <= 2:
        urgency = 0.88
    elif sla_days <= 3:
        urgency = 0.78
    elif sla_days <= 5:
        urgency = 0.62
    elif sla_days <= 7:
        urgency = 0.48
    else:
        urgency = 0.36
    if elapsed_ratio >= 0.75:
        urgency = min(1.0, urgency + 0.12)

    # Logarithmic scaling ensures high-volume spam on low-severity tickets cannot outrank safety hazards
    taluka_recurrence = int((stats.get("by_taluka_cat") or {}).get(f"{taluka.lower()}:{cat_id}", 0))
    recurrence_boost = 1.0 + min(0.15, taluka_recurrence * 0.012)
    cluster_log_factor = 1.0 + 0.18 * math.log1p(max(0, linked_count - 1))
    community_multiplier = 1.18 if cat_id in comm_cats else 1.0
    affected_pop_factor = round(min(1.75, cluster_log_factor * community_multiplier * recurrence_boost), 4)

    geo_bonus = float(geo_cfg.get("score_bonus", 22.0)) if geo_verified_proof else 0.0
    holistic_priority_score = round(
        min(100.0, severity * urgency * affected_pop_factor * 72.0 + geo_bonus),
        2,
    )
    if geo_verified_proof:
        holistic_priority_score = max(float(geo_cfg.get("min_holistic_score", 96.0)), holistic_priority_score)

    alert_prefix = "Proactive SLA alert raised — " if escalation_alert else ""
    geo_phrase = " Geo-tagged field photo/video verified -> Elevated to HIGHEST priority (CRITICAL)." if geo_verified_proof else ""
    cluster_phrase = f" {linked_count} linked citizen report(s) in cluster." if linked_count > 1 else ""
    rec_phrase = f" Historical {taluka} recurrence: {taluka_recurrence} prior {cat_id} case(s)." if taluka_recurrence > 0 else ""
    bottleneck_note = (
        f"AI-Generated • Unverified: {alert_prefix}"
        f"Historical {dept_id} ({cat_id}) cases averaged {avg_res_days:.1f}d vs {sla_days}d configured SLA "
        f"({dept_breach_rate * 100:.0f}% historical breach rate). "
        f"Estimated breach risk: {sla_breach_risk * 100:.0f}% ({sla_risk_label}).{geo_phrase}{cluster_phrase}{rec_phrase}"
    )

    return {
        "sla_breach_risk": sla_breach_risk,
        "sla_risk_label": sla_risk_label,
        "escalation_alert": escalation_alert,
        "holistic_priority_score": holistic_priority_score,
        "severity_score": round(severity, 4),
        "urgency_score": round(urgency, 4),
        "affected_pop_factor": affected_pop_factor,
        "estimated_affected_population": int(50 * max(1, linked_count) * (1.5 if cat_id in comm_cats else 1.0)),
        "dept_historical_breach_rate": round(dept_breach_rate, 4),
        "avg_historical_resolution_days": round(avg_res_days, 2),
        "estimated_resolution_hours": estimated_hours,
        "bottleneck_note": bottleneck_note,
        "model_used": model_used,
    }
