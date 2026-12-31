"""Leak-free scikit-learn structural SLA feature transformer for NewNivaran."""

from __future__ import annotations

import re
from typing import Any, Iterable, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

_PRIORITY_ORD = {"LOW": 1.0, "MEDIUM": 2.0, "HIGH": 3.0, "CRITICAL": 4.0}
_URGENCY_RE = re.compile(
    r"\b(urgent|emergency|critical|collapse|spark|shock|flood|hospital|school|danger|hazard|severe|threat|outage|burst|overflow|broken|child)\b",
    re.IGNORECASE,
)


class SLAStructuralTransformer(BaseEstimator, TransformerMixin):
    """Transforms submission-time SLA & complaint inputs into leak-free numeric/interaction features."""

    def fit(self, X: pd.DataFrame, y: Optional[Iterable[float]] = None) -> "SLAStructuralTransformer":
        return self

    def transform(self, X: pd.DataFrame) -> np.ndarray:
        n = len(X)
        sla_days = pd.to_numeric(X.get("sla_days", pd.Series([5.0] * n)), errors="coerce").fillna(5.0).to_numpy(dtype=np.float32)
        sla_days = np.maximum(1.0, sla_days)
        sensitive = pd.to_numeric(X.get("sensitive", pd.Series([0] * n)), errors="coerce").fillna(0.0).to_numpy(dtype=np.float32)
        month = pd.to_numeric(X.get("submission_month", pd.Series([6] * n)), errors="coerce").fillna(6.0).to_numpy(dtype=np.float32)
        dow = pd.to_numeric(X.get("submission_dayofweek", pd.Series([2] * n)), errors="coerce").fillna(2.0).to_numpy(dtype=np.float32)
        prio = [str(v or "MEDIUM").strip().upper() for v in X.get("priority", ["MEDIUM"] * n)]

        prio_ord = np.array([_PRIORITY_ORD.get(p, 2.0) for p in prio], dtype=np.float32)
        inv_sla = 1.0 / sla_days
        log_sla = np.log1p(sla_days)
        is_short = (sla_days <= 2.0).astype(np.float32)
        is_weekend = (dow >= 5.0).astype(np.float32)
        month_sin = np.sin(2.0 * np.pi * month / 12.0).astype(np.float32)
        month_cos = np.cos(2.0 * np.pi * month / 12.0).astype(np.float32)
        sens_pressure = sensitive * inv_sla
        prio_pressure = prio_ord * inv_sla

        texts = X.get("complaint_text", pd.Series([""] * n))
        urg_hits = np.array([float(len(_URGENCY_RE.findall(str(t or "")))) for t in texts], dtype=np.float32)

        cols: Tuple[np.ndarray, ...] = (
            sla_days,
            log_sla,
            inv_sla,
            sensitive,
            prio_ord,
            is_short,
            is_weekend,
            month_sin,
            month_cos,
            sens_pressure,
            prio_pressure,
            urg_hits,
        )
        return np.column_stack(cols).astype(np.float32)
