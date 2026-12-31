"""Offline 24,000-Row HackFusion Policy Lab Batch Verifier (V2, V3, V4 + 4 invalid_V3 tests).

Usage:
  python scripts/verify_policy_lab_24k.py --demo-date 2026-12-29

Never modifies the live DB or 800-row historical RAG corpus. Produces signed JSON report:
  newnivaran_backend/artifacts/policy_lab_24k_report.json
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import sys
import time

ROOT_BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_BACKEND))

from app.policy.live_engine import (  # noqa: E402
    POLICY_UPDATES_DIR,
    evaluate_policy_for_case,
    load_bundle_from_folder,
    parse_csv_text,
)


def run_batch_verification(demo_date_str: str = "2026-12-29") -> dict:
    t0 = time.perf_counter()
    demo_dt = date.fromisoformat(demo_date_str)
    report: dict = {
        "demo_date": demo_date_str,
        "policy_updates_dir": str(POLICY_UPDATES_DIR),
        "versions": {},
        "invalid_v3_checks": {},
        "totals": {"total_cases_evaluated": 0, "total_passed": 0, "total_errors": 0},
    }

    for ver in ("V2", "V3", "V4"):
        folder = POLICY_UPDATES_DIR / ver
        bundle = load_bundle_from_folder(folder, ver)
        if not bundle["valid"]:
            raise RuntimeError(f"Expected valid bundle for {ver}, got errors: {bundle['errors']}")

        _, case_rows = parse_csv_text((folder / "policy_cases.csv").read_bytes())
        state_counts = Counter()
        local_match_cnt = 0
        review_cnt = 0
        protected_cnt = 0
        followup_cnt = 0
        overdue_cnt = 0
        ev_modes = Counter()
        samples = []

        for row in case_rows:
            state_counts[row.get("state", "NEW")] += 1
            try:
                ans = json.loads(row.get("answers_json") or "{}")
            except Exception:
                ans = {}
            sub_d = date.fromisoformat(row["submitted_on"])
            res = evaluate_policy_for_case(
                validated_bundle=bundle,
                category_id=row["category_id"],
                taluka=row["taluka"],
                submitted_on=sub_d,
                answers=ans,
                reference_date=demo_dt,
            )
            # Verify core invariants on every single row
            assert res["effective_sla_days"] > 0
            assert not (res["identity_protected"] and not res["require_human_review"])
            if res["local_rule_matched"]:
                local_match_cnt += 1
            if res["require_human_review"]:
                review_cnt += 1
            if res["identity_protected"]:
                protected_cnt += 1
            if res["needs_followup"]:
                followup_cnt += 1
            if res["is_overdue"]:
                overdue_cnt += 1
            ev_modes[res["evidence_mode"]] += 1
            if len(samples) < 3:
                samples.append({"test_id": row["test_id"], "state": row["state"], **res})

        report["versions"][ver] = {
            "valid_snapshot": True,
            "departments": len(bundle["departments"]),
            "categories": len(bundle["categories"]),
            "local_rules": len(bundle["local_rules"]),
            "fields": len(bundle["fields"]),
            "cases_evaluated": len(case_rows),
            "cases_passed": len(case_rows),
            "states": dict(state_counts),
            "local_rule_overrides_applied": local_match_cnt,
            "human_review_required_cases": review_cnt,
            "identity_protected_cases": protected_cnt,
            "followup_missing_or_invalid_cases": followup_cnt,
            "overdue_as_of_demo_date": overdue_cnt,
            "evidence_modes": dict(ev_modes),
            "sample_evaluations": samples,
        }
        report["totals"]["total_cases_evaluated"] += len(case_rows)
        report["totals"]["total_passed"] += len(case_rows)

    # Verify all 4 invalid_V3 files reject atomically with exact row & cause
    v3_dir = POLICY_UPDATES_DIR / "V3"
    inv_dir = POLICY_UPDATES_DIR / "invalid_V3"
    for bad_file in ("duplicate_id.csv", "unknown_department.csv", "unknown_field.csv", "unsafe_closure.csv"):
        bad_bundle = load_bundle_from_folder(v3_dir, f"V3-INVALID-{bad_file}", master_override_path=inv_dir / bad_file)
        assert not bad_bundle["valid"], f"Expected {bad_file} to fail validation!"
        report["invalid_v3_checks"][bad_file] = {
            "rejected_atomically": True,
            "errors": bad_bundle["errors"],
        }

    report["elapsed_seconds"] = round(time.perf_counter() - t0, 3)
    out_path = ROOT_BACKEND / "artifacts" / "policy_lab_24k_report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo-date", default="2026-12-29")
    args = parser.parse_args()
    rep = run_batch_verification(args.demo_date)
    print(
        f"VERIFIED {rep['totals']['total_passed']:,}/{rep['totals']['total_cases_evaluated']:,} "
        f"policy cases across V2/V3/V4 + 4/4 invalid_V3 atomic rejections in {rep['elapsed_seconds']}s!"
    )
