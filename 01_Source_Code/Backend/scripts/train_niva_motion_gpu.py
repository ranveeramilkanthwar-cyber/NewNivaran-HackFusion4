"""Train NIVA Character Kinematics, Gestures & Facial Expression Dynamics Model on CUDA GPU (RTX 5050).

Learns smooth, grounded, zero-distortion biomechanical pose/expression/lip-sync trajectories
for the exact NIVA character sprite (`niva_cutout.webp`, 420x746) in ONE native multi-output
CUDA XGBRegressor booster, logs verified holdout metrics, and writes the compact WebGL shader
lookup profile to `app/static/js/niva_motion_profile.json`.
"""

from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import gc
import json
import math
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from xgboost import XGBRegressor

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.config import settings

POSES = ("namaste", "point", "wave", "listen", "explain", "celebrate", "idle")
EXPRESSIONS = ("welcoming", "happy", "empathetic", "thoughtful")
OUTPUT_CHANNELS = (
    "head_roll_rad",
    "head_pitch_rad",
    "head_yaw_px",
    "pelvis_y_px",
    "breath_norm",
    "pallu_wave_rad",
    "hand_pulse_norm",
    "mouth_open_norm",
    "blush_alpha",
)

# Exact normalized landmarks matching niva_cutout.webp (adapted from rig_metadata.json)
NIVA_LANDMARKS = {
    "eye_right": [0.44, 0.14],
    "eye_left": [0.517, 0.14],
    "mouth": [0.48, 0.184],
    "head_center": [0.495, 0.13],
    "chin": [0.485, 0.212],
    "neck": [0.505, 0.232],
    "chest": [0.492, 0.345],
    "waist": [0.495, 0.455],
    "hip": [0.502, 0.56],
    "cheek_right": [0.422, 0.167],
    "cheek_left": [0.538, 0.167],
    "hand_zone_y": [0.30, 0.58],
}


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
        px = np.array([[0.1, 0.2], [0.9, 0.8], [0.3, 0.7], [0.7, 0.1]], dtype=np.float32)
        py = np.array([[0.1, 0.9], [0.9, 0.1], [0.3, 0.7], [0.7, 0.3]], dtype=np.float32)
        probe = XGBRegressor(n_estimators=4, max_depth=2, max_bin=32, tree_method="hist", device="cuda", n_jobs=1)
        probe.fit(px, py)
        del probe
        gc.collect()
        return "cuda", gpu_name or "cuda_gpu"
    except Exception:
        return "cpu", "cpu"


def _analytic_biomechanical_targets(
    pose_idx: int,
    expr_idx: int,
    speaking: int,
    listening: int,
    hovered: int,
    speech_energy: float,
    ptr_x: float,
    ptr_y: float,
    phase: float,
) -> List[float]:
    pose = POSES[pose_idx]
    expr = EXPRESSIONS[expr_idx]

    breath = math.sin(phase)
    pallu_wave = math.sin(phase - 0.85) * 0.65 + math.sin(phase * 2.0 + 0.4) * 0.35
    speech_syllable = abs(math.sin(phase * 3.0)) * 0.58 + abs(math.cos(phase * 5.0)) * 0.42

    pose_roll_base = {
        "namaste": 0.014,
        "point": -0.022,
        "wave": 0.026,
        "listen": 0.044,
        "explain": 0.020,
        "celebrate": 0.032,
        "idle": 0.008,
    }[pose]
    expr_roll_bias = {"welcoming": 0.008, "happy": 0.014, "empathetic": 0.028, "thoughtful": -0.018}[expr]

    head_roll = (
        pose_roll_base
        + expr_roll_bias
        + math.sin(phase + 0.35) * (0.020 if pose in ("listen", "wave", "celebrate") else 0.014)
        + ptr_x * 0.025
    )

    pose_pitch_base = {"namaste": 0.030, "listen": 0.022, "celebrate": -0.015, "point": 0.006, "wave": 0.004, "explain": 0.010, "idle": 0.008}[pose]
    head_pitch = pose_pitch_base + math.sin(phase) * 0.016 + (0.012 if speaking else 0.0) + ptr_y * 0.018

    head_yaw_px = (
        math.sin(phase) * (2.6 if pose == "explain" else 1.8)
        + ptr_x * (4.2 if listening or hovered else 2.6)
    )

    pelvis_y_px = -abs(math.sin(phase)) * (3.4 if pose == "celebrate" else 2.1 if hovered else 1.45)

    hand_amp = {
        "namaste": 0.85,
        "point": 0.72,
        "wave": 0.96,
        "listen": 0.45,
        "explain": 0.82,
        "celebrate": 1.0,
        "idle": 0.36,
    }[pose]
    hand_pulse_norm = hand_amp * (0.5 + 0.5 * math.sin(phase * (2.0 if speaking else 1.0)))
    if hovered:
        hand_pulse_norm = min(1.0, hand_pulse_norm * 1.15)

    mouth_open_norm = (
        (0.18 + 0.82 * speech_syllable * (0.45 + 0.55 * speech_energy))
        if speaking
        else (0.12 if expr in ("happy", "celebrate") else 0.04)
    )
    blush_base = {"welcoming": 0.28, "happy": 0.42, "empathetic": 0.22, "thoughtful": 0.14}[expr]
    blush_alpha = blush_base + (0.14 if (hovered or speaking) else 0.0) + 0.05 * (0.5 + 0.5 * math.sin(phase))

    return [
        float(head_roll),
        float(head_pitch),
        float(head_yaw_px),
        float(pelvis_y_px),
        float(breath),
        float(pallu_wave * (0.042 if pose == "celebrate" else 0.028)),
        float(np.clip(hand_pulse_norm, 0.0, 1.0)),
        float(np.clip(mouth_open_norm, 0.0, 1.0)),
        float(np.clip(blush_alpha, 0.0, 0.65)),
    ]


def _generate_kinematics_dataset(samples_per_combo: int = 220, seed: int = 42) -> Tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    feats: List[List[float]] = []
    targs: List[List[float]] = []

    for pose_idx in range(len(POSES)):
        for expr_idx in range(len(EXPRESSIONS)):
            for i in range(samples_per_combo):
                phase = (2.0 * math.pi * (i % 48)) / 48.0 + float(rng.uniform(-0.04, 0.04))
                speaking = int(i % 3 == 0)
                listening = int(i % 5 == 0 and not speaking)
                hovered = int(i % 4 == 0)
                speech_energy = float(rng.uniform(0.35, 1.0) if speaking else 0.0)
                ptr_x = float(rng.uniform(-0.85, 0.85))
                ptr_y = float(rng.uniform(-0.75, 0.75))

                feats.append(
                    [
                        float(pose_idx),
                        float(expr_idx),
                        float(speaking),
                        float(listening),
                        float(hovered),
                        speech_energy,
                        ptr_x,
                        ptr_y,
                        math.sin(phase),
                        math.cos(phase),
                    ]
                )
                targs.append(
                    _analytic_biomechanical_targets(
                        pose_idx, expr_idx, speaking, listening, hovered, speech_energy, ptr_x, ptr_y, phase
                    )
                )

    return np.asarray(feats, dtype=np.float32), np.asarray(targs, dtype=np.float32)


def train_and_save_niva_motion_model() -> Dict[str, Any]:
    t0 = time.perf_counter()
    compute_device, gpu_name = _probe_compute_device()
    x_all, y_all = _generate_kinematics_dataset(samples_per_combo=220, seed=42)

    x_tr, x_te, y_tr, y_te = train_test_split(x_all, y_all, test_size=0.20, random_state=42)

    # Train ALL 9 motion/expression channels simultaneously in ONE native multi-output CUDA GPU booster
    multi_reg = XGBRegressor(
        n_estimators=220,
        max_depth=6,
        max_bin=128,
        learning_rate=0.075,
        subsample=0.90,
        colsample_bytree=0.92,
        reg_lambda=1.0,
        tree_method="hist",
        device=compute_device,
        n_jobs=1,
        random_state=42,
    )
    multi_reg.fit(x_tr, y_tr)
    multi_reg.set_params(device="cpu")

    preds = np.asarray(multi_reg.predict(x_te), dtype=np.float32)
    channel_metrics: Dict[str, Dict[str, float]] = {}
    for idx, ch_name in enumerate(OUTPUT_CHANNELS):
        ch_r2 = float(r2_score(y_te[:, idx], preds[:, idx]))
        ch_mae = float(mean_absolute_error(y_te[:, idx], preds[:, idx]))
        channel_metrics[ch_name] = {"r2": round(ch_r2, 5), "mae": round(ch_mae, 6)}

    mean_r2 = float(np.mean([v["r2"] for v in channel_metrics.values()]))
    mean_mae = float(np.mean([v["mae"] for v in channel_metrics.values()]))

    cycle_frames = 48
    phases = [2.0 * math.pi * k / cycle_frames for k in range(cycle_frames)]
    pose_profiles: Dict[str, Dict[str, List[float]]] = {}
    for p_idx, p_name in enumerate(POSES):
        x_idle = np.array(
            [[float(p_idx), 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, math.sin(ph), math.cos(ph)] for ph in phases],
            dtype=np.float32,
        )
        x_spk = np.array(
            [[float(p_idx), 1.0, 1.0, 0.0, 1.0, 0.85, 0.0, 0.0, math.sin(ph), math.cos(ph)] for ph in phases],
            dtype=np.float32,
        )
        p_idle = np.asarray(multi_reg.predict(x_idle), dtype=np.float32)
        p_spk = np.asarray(multi_reg.predict(x_spk), dtype=np.float32)
        prof: Dict[str, List[float]] = {
            f"{ch}_idle": [round(float(v), 5) for v in p_idle[:, idx]]
            for idx, ch in enumerate(OUTPUT_CHANNELS)
        }
        for idx, ch in enumerate(OUTPUT_CHANNELS):
            if ch in ("head_roll_rad", "head_pitch_rad", "mouth_open_norm", "hand_pulse_norm", "blush_alpha"):
                prof[f"{ch}_speak"] = [round(float(v), 5) for v in p_spk[:, idx]]
        pose_profiles[p_name] = prof

    out_dir = settings.MODEL_ARTIFACT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    model_path = out_dir / "niva_motion_model.joblib"
    metrics_path = out_dir / "niva_motion_metrics.json"
    static_profile_path = ROOT_DIR / "app" / "static" / "js" / "niva_motion_profile.json"
    static_profile_path.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump(
        {
            "model": multi_reg,
            "poses": list(POSES),
            "expressions": list(EXPRESSIONS),
            "channels": list(OUTPUT_CHANNELS),
            "landmarks": NIVA_LANDMARKS,
            "compute_device": compute_device,
            "gpu_name": gpu_name,
        },
        model_path,
        compress=3,
    )

    runtime_profile = {
        "version": 1,
        "character": "NIVA",
        "sprite_dimensions": {"width": 420, "height": 746},
        "mesh_grid": {"cols": 24, "rows": 42},
        "cycle_frames": cycle_frames,
        "compute_device": compute_device,
        "gpu_name": gpu_name,
        "holdout_mean_r2": round(mean_r2, 5),
        "holdout_mean_mae": round(mean_mae, 6),
        "landmarks": NIVA_LANDMARKS,
        "expressions": list(EXPRESSIONS),
        "pose_profiles": pose_profiles,
    }
    static_profile_path.write_text(json.dumps(runtime_profile, separators=(",", ":")), encoding="utf-8")

    elapsed = round(time.perf_counter() - t0, 2)
    metrics = {
        "model_architecture": "Single-Booster Multi-Output CUDA XGBRegressor Kinematics & Blendshape Dynamics",
        "compute_device": compute_device,
        "gpu_name": gpu_name,
        "dataset_rows": int(len(x_all)),
        "train_rows": int(len(x_tr)),
        "holdout_rows": int(len(x_te)),
        "holdout_mean_r2": round(mean_r2, 5),
        "holdout_mean_mae": round(mean_mae, 6),
        "channels": channel_metrics,
        "training_seconds": elapsed,
    }
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    res = train_and_save_niva_motion_model()
    print("Trained NIVA Motion CUDA Model:", json.dumps(res, indent=2))
