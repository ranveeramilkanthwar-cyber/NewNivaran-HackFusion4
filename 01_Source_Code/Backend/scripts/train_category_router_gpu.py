"""Train & persist the 30-Class Category & Routing Classifier on RTX 5050 CUDA GPU.

Trains strictly on the HackFusion Dataset Pack:
  - mock_grievance_history.csv (800 grievance records across C001-C030)
  - grievance_category_master.csv (30 canonical categories, SLAs, sensitive/identity_hiding flags)
  - department_directory.csv (20 departments D001-D020)
Outputs:
  - artifacts/category_router_model.joblib (CPU inference-ready)
  - artifacts/category_router_metrics.json
"""

from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import csv
import gc
import json
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import SelectKBest, chi2
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold, StratifiedShuffleSplit
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import LabelEncoder, Normalizer
from sklearn.svm import LinearSVC
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBRegressor

ROOT_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT_DIR.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.config import settings


def _probe_compute_device() -> Tuple[str, str]:
    gpu_name = "cpu"
    try:
        import subprocess

        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        ).strip()
        if out:
            gpu_name = out.splitlines()[0].strip()
    except Exception:
        pass
    try:
        px = np.array([[0.1, 0.2], [0.9, 0.8], [0.2, 0.7], [0.8, 0.3]], dtype=np.float32)
        py = np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 0.0], [0.0, 1.0]], dtype=np.float32)
        probe = XGBRegressor(n_estimators=4, max_depth=2, max_bin=32, tree_method="hist", device="cuda", n_jobs=1)
        probe.fit(px, py)
        del probe
        gc.collect()
        return "cuda", gpu_name or "cuda_gpu"
    except Exception:
        return "cpu", "cpu"


def _load_csv_rows(filename: str) -> List[Dict[str, str]]:
    for base in (REPO_ROOT, ROOT_DIR, ROOT_DIR / "data"):
        p = base / filename
        if p.exists():
            with p.open("r", encoding="utf-8-sig") as fh:
                return list(csv.DictReader(fh))
    return []


def build_category_training_corpus() -> Tuple[List[str], List[str], Dict[str, Any]]:
    history_rows = _load_csv_rows("mock_grievance_history.csv")
    cat_rows = _load_csv_rows("grievance_category_master.csv")
    dept_rows = _load_csv_rows("department_directory.csv")

    cat_map = {str(r["category_id"]).strip(): r for r in cat_rows if r.get("category_id")}
    dept_map = {str(r["department_id"]).strip(): r for r in dept_rows if r.get("department_id")}

    texts: List[str] = []
    labels: List[str] = []

    # Primary training rows from the 800-record Mock Grievance History joined to Category Master & Department Directory
    for row in history_rows:
        cid = str(row.get("category_id") or "").strip()
        txt = str(row.get("complaint_text") or "").strip()
        if not cid or not txt:
            continue
        texts.append(txt)
        labels.append(cid)

    # Canonical master descriptors ensure all 30 categories & 20 departments have clean baseline definitions
    for cid, crow in cat_map.items():
        did = str(crow.get("responsible_department_id") or "").strip()
        drow = dept_map.get(did, {})
        sub = str(crow.get("subcategory") or "").strip()
        cat = str(crow.get("category") or "").strip()
        scope = str(drow.get("service_scope") or "").strip()
        texts.append(f"{sub} - {cat} ({scope})")
        labels.append(cid)

    meta = {
        "history_records_used": len(history_rows),
        "categories_total": len(cat_map),
        "departments_total": len(dept_map),
        "sensitive_categories": sorted([cid for cid, crow in cat_map.items() if str(crow.get("sensitive", "")).strip().lower() == "true"]),
    }
    return texts, labels, meta


def _make_features() -> FeatureUnion:
    return FeatureUnion(
        [
            ("word", TfidfVectorizer(ngram_range=(1, 2), max_features=1800, dtype=np.float32, lowercase=True, sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=2200, dtype=np.float32, lowercase=True, sublinear_tf=True)),
        ]
    )


def _normalize_row_probs(raw_preds: np.ndarray) -> np.ndarray:
    clipped = np.clip(np.asarray(raw_preds, dtype=np.float32), 0.0, 1.0)
    sums = np.sum(clipped, axis=1, keepdims=True)
    return clipped / np.where(sums > 1e-6, sums, 1.0)


def _fit_router_heads(
    x_txt: List[str],
    y_int: np.ndarray,
    num_class: int,
    compute_device: str,
) -> Tuple[FeatureUnion, Pipeline, SelectKBest, CalibratedClassifierCV, XGBRegressor]:
    f_union = _make_features()
    x_sp = f_union.fit_transform(x_txt)
    n_comp = min(64, max(16, min(x_sp.shape) - 1))
    svd = Pipeline([("svd", TruncatedSVD(n_components=n_comp, random_state=42)), ("norm", Normalizer(copy=False))])
    k_best = min(320, max(30, x_sp.shape[1] - 1))
    chi2_sel = SelectKBest(chi2, k=k_best)

    x_dense = np.hstack([
        np.asarray(svd.fit_transform(x_sp), dtype=np.float32),
        chi2_sel.fit_transform(x_sp, y_int).toarray().astype(np.float32),
    ])

    svc = CalibratedClassifierCV(
        LinearSVC(C=1.8, class_weight="balanced", random_state=42),
        cv=3,
        method="sigmoid",
    ).fit(x_sp, y_int)

    y_onehot = np.eye(num_class, dtype=np.float32)[y_int]
    sw = np.asarray(compute_sample_weight("balanced", y_int), dtype=np.float32)
    xgb = XGBRegressor(
        n_estimators=180,
        max_depth=5,
        max_bin=64,
        learning_rate=0.085,
        subsample=0.88,
        colsample_bytree=0.85,
        reg_lambda=1.2,
        reg_alpha=0.1,
        tree_method="hist",
        device=compute_device,
        n_jobs=1,
        random_state=42,
    ).fit(x_dense, y_onehot, sample_weight=sw)
    xgb.set_params(device="cpu")
    return f_union, svd, chi2_sel, svc, xgb


def _predict_router_probs(
    x_txt: List[str],
    f_union: FeatureUnion,
    svd: Pipeline,
    chi2_sel: SelectKBest,
    svc: CalibratedClassifierCV,
    xgb: XGBRegressor,
    w_xgb: float,
    w_svc: float,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    x_sp = f_union.transform(x_txt)
    x_dense = np.hstack([
        np.asarray(svd.transform(x_sp), dtype=np.float32),
        chi2_sel.transform(x_sp).toarray().astype(np.float32),
    ])
    p_svc = np.asarray(svc.predict_proba(x_sp), dtype=np.float32)
    p_xgb = _normalize_row_probs(xgb.predict(x_dense))
    p_blend = (w_xgb * p_xgb + w_svc * p_svc) / max(1e-6, w_xgb + w_svc)
    return p_xgb, p_svc, p_blend


def train_and_save_category_router() -> Dict[str, Any]:
    t0 = time.perf_counter()
    compute_device, gpu_name = _probe_compute_device()
    texts, labels, meta = build_category_training_corpus()

    label_enc = LabelEncoder()
    y_all = label_enc.fit_transform(labels)
    num_class = len(label_enc.classes_)

    min_count = min(int(np.sum(y_all == c)) for c in range(num_class))
    n_splits = min(5, max(2, min_count))
    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
    w_xgb, w_svc = 0.30, 0.70

    oof_svc = np.zeros((len(texts), num_class), dtype=np.float32)
    oof_xgb = np.zeros((len(texts), num_class), dtype=np.float32)
    for tr_idx, va_idx in cv.split(texts, y_all):
        f_f, s_f, c_f, svc_f, xgb_f = _fit_router_heads(
            [texts[i] for i in tr_idx], y_all[tr_idx], num_class, compute_device
        )
        p_x, p_s, _ = _predict_router_probs(
            [texts[i] for i in va_idx], f_f, s_f, c_f, svc_f, xgb_f, w_xgb, w_svc
        )
        oof_xgb[va_idx] = p_x
        oof_svc[va_idx] = p_s
        del f_f, s_f, c_f, svc_f, xgb_f
        gc.collect()

    oof_blend = w_xgb * oof_xgb + w_svc * oof_svc
    cv_xgb_acc = float(accuracy_score(y_all, np.argmax(oof_xgb, axis=1)))
    cv_svc_acc = float(accuracy_score(y_all, np.argmax(oof_svc, axis=1)))
    cv_accuracy = float(accuracy_score(y_all, np.argmax(oof_blend, axis=1)))
    cv_macro_f1 = float(f1_score(y_all, np.argmax(oof_blend, axis=1), average="macro"))

    sss = StratifiedShuffleSplit(n_splits=1, test_size=0.20, random_state=77)
    tr_h, te_h = next(sss.split(texts, y_all))
    f_h, s_h, c_h, svc_h, xgb_h = _fit_router_heads(
        [texts[i] for i in tr_h], y_all[tr_h], num_class, compute_device
    )
    _, _, h_blend = _predict_router_probs(
        [texts[i] for i in te_h], f_h, s_h, c_h, svc_h, xgb_h, w_xgb, w_svc
    )
    holdout_accuracy = float(accuracy_score(y_all[te_h], np.argmax(h_blend, axis=1)))
    del f_h, s_h, c_h, svc_h, xgb_h
    gc.collect()

    f_full, s_full, c_full, svc_full, xgb_full = _fit_router_heads(texts, y_all, num_class, compute_device)

    out_dir = settings.MODEL_ARTIFACT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    model_path = out_dir / "category_router_model.joblib"
    metrics_path = out_dir / "category_router_metrics.json"

    joblib.dump(
        {
            "feature_union": f_full,
            "svd_projector": s_full,
            "chi2_selector": c_full,
            "svc_classifier": svc_full,
            "xgb_classifier": xgb_full,
            "blend_weights": {"xgb": w_xgb, "svc": w_svc},
            "classes": [str(c) for c in label_enc.classes_],
            "compute_device": compute_device,
            "gpu_name": gpu_name,
        },
        model_path,
        compress=3,
    )

    elapsed = round(time.perf_counter() - t0, 2)
    metrics = {
        "model_architecture": "30-Class Hybrid CUDA XGBoost (SVD-64 + Chi2-320) + Calibrated LinearSVC",
        "compute_device": compute_device,
        "gpu_name": gpu_name,
        "training_corpus_size": len(texts),
        "history_records_used": meta["history_records_used"],
        "num_categories": num_class,
        "departments_total": meta["departments_total"],
        "cv_folds": n_splits,
        "cv_xgb_cuda_accuracy": round(cv_xgb_acc, 4),
        "cv_svc_accuracy": round(cv_svc_acc, 4),
        "cv_accuracy": round(cv_accuracy, 4),
        "cv_macro_f1": round(cv_macro_f1, 4),
        "holdout_accuracy": round(holdout_accuracy, 4),
        "training_seconds": elapsed,
    }
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    res = train_and_save_category_router()
    print("Trained NewNivaran 30-Class Category Router CUDA Model:", json.dumps(res, indent=2))
