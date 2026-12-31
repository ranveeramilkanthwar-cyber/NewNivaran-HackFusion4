"""Hot-reloadable JSON Configuration Registry for NewNivaran v4.0.

Centralizes rules, coordinates, templates, thresholds, escalation configs, and demo scenarios
in clean human-readable JSON files (app/config_data/*.json + app/policy/*.json) cached by file
mtime so editing any JSON file takes effect immediately without restarting the server!
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import BASE_DIR

CONFIG_DATA_DIR = BASE_DIR / "app" / "config_data"
POLICY_DIR = BASE_DIR / "app" / "policy"

_JSON_CACHE: dict[str, tuple[int, Any]] = {}


def _resolve_json_path(name: str) -> Path:
    fname = name if name.endswith(".json") else f"{name}.json"
    for base in (CONFIG_DATA_DIR, POLICY_DIR):
        cand = base / fname
        if cand.exists():
            return cand
    return CONFIG_DATA_DIR / fname


def load_json_config(name: str, default: Any = None) -> Any:
    """Load a JSON config file with automatic mtime-based live hot-reload (zero restart)."""
    path = _resolve_json_path(name)
    if not path.exists():
        return default if default is not None else {}
    try:
        mtime_ns = path.stat().st_mtime_ns
        cached = _JSON_CACHE.get(str(path))
        if cached is not None and cached[0] == mtime_ns:
            return cached[1]
        data = json.loads(path.read_text(encoding="utf-8"))
        _JSON_CACHE[str(path)] = (mtime_ns, data)
        return data
    except Exception:
        return default if default is not None else {}


def clear_json_config_cache() -> int:
    count = len(_JSON_CACHE)
    _JSON_CACHE.clear()
    return count


def list_all_json_configs() -> list[dict[str, Any]]:
    """Catalog all active JSON config & policy manifests for Officer inspection."""
    items: list[dict[str, Any]] = []
    for folder_label, folder in (("config_data", CONFIG_DATA_DIR), ("policy", POLICY_DIR)):
        if not folder.exists():
            continue
        for p in sorted(folder.glob("*.json")):
            data = load_json_config(p.name, {})
            items.append({
                "name": p.name,
                "group": folder_label,
                "relative_path": f"app/{folder_label}/{p.name}",
                "size_bytes": p.stat().st_size,
                "version": data.get("version") or data.get("policy_version") if isinstance(data, dict) else None,
                "top_keys": list(data.keys())[:10] if isinstance(data, dict) else [],
            })
    return items
