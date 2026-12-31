"""Idempotent backfill: export all existing live NewNivaran grievance traces (PII-redacted) to Langfuse Cloud."""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import time
import urllib.request
from typing import Any

from dotenv import load_dotenv
from langfuse import Langfuse


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

LIVE_API_URL = os.getenv(
    "NEWNIVARAN_PUBLIC_TRACES_URL",
    "https://newnivaran-web-production.up.railway.app/api/v1/public/traces?limit=100",
)


def _as_type_for_agent(agent_name: str, action_type: str = "") -> str:
    low = f"{agent_name} {action_type}".lower()
    if "rag" in low or "memory" in low or "retriev" in low:
        return "retriever"
    if "policy" in low or "guard" in low or "fraud" in low or "scam" in low or "image" in low or "triage" in low:
        return "guardrail"
    if "sla" in low or "priority" in low or "gemini" in low or "evaluator" in low:
        return "evaluator"
    if "duplicate" in low or "cluster" in low or "action" in low or "dispatch" in low or "work_order" in low:
        return "tool"
    return "span"


def _fetch_live_public_traces(url: str) -> list[dict[str, Any]]:
    req = urllib.request.Request(url, headers={"User-Agent": "NewNivaran-Langfuse-Backfill/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return list(payload.get("traces") or [])


def _count_langfuse_traces(host: str, pk: str, sk: str) -> int:
    tok = base64.b64encode(f"{pk}:{sk}".encode("utf-8")).decode("utf-8")
    req = urllib.request.Request(
        f"{host.rstrip('/')}/api/public/v2/observations?limit=100",
        headers={"Authorization": f"Basic {tok}"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    rows = data.get("data") or []
    return len({x.get("traceId") for x in rows if x.get("traceId")})


def main() -> None:
    pk = (os.getenv("LANGFUSE_PUBLIC_KEY") or "").strip()
    sk = (os.getenv("LANGFUSE_SECRET_KEY") or "").strip()
    host = (os.getenv("LANGFUSE_HOST") or os.getenv("LANGFUSE_BASE_URL") or "https://us.cloud.langfuse.com").strip()
    if not pk or not sk:
        raise SystemExit("LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY must be set in .env")

    traces = _fetch_live_public_traces(LIVE_API_URL)
    print(f"Fetched {len(traces)} existing live grievance trace(s) from production (PII-redacted).")

    lf = Langfuse(public_key=pk, secret_key=sk, host=host, timeout=10)
    if not lf.auth_check():
        raise SystemExit("Langfuse auth_check failed!")

    exported_count = 0
    span_count = 0
    sample_urls: list[str] = []

    for tr in traces:
        gid = str(tr.get("grievance_id") or "").strip()
        if not gid:
            continue
        is_protected = bool(tr.get("sensitive_redacted"))
        trace_id = lf.create_trace_id(seed=gid)
        root_input = {
            "grievance_id": gid,
            "category_id": tr.get("category_id"),
            "department_id": tr.get("department_id"),
            "taluka": tr.get("taluka"),
            "triage_track": tr.get("triage_track"),
            "sensitive_redacted": is_protected,
            "backfilled": True,
        }
        root_output = {
            "status": tr.get("status"),
            "incident_group_id": None if is_protected else tr.get("incident_group_id"),
            "work_order_id": None if is_protected else tr.get("work_order_id"),
            "assigned_worker_id": None if is_protected else tr.get("assigned_worker_id"),
            "sla_risk_label": tr.get("sla_risk_label"),
            "sla_breach_risk": tr.get("sla_breach_risk"),
            "fraud_risk_score": tr.get("fraud_risk_score"),
            "verification_flags": tr.get("verification_flags") or [],
        }

        root = lf.start_observation(
            name="newnivaran_langgraph_pipeline",
            as_type="agent",
            trace_context={"trace_id": trace_id},
            input=root_input,
            output=root_output,
            metadata={
                "grievance_id": gid,
                "scenario_bucket": tr.get("scenario_bucket"),
                "triage_track": tr.get("triage_track"),
                "sensitive_redacted": is_protected,
                "submission_date": tr.get("submission_date"),
                "engine": "langgraph.StateGraph",
                "source": "existing_live_backfill",
                "pii_policy": "redacted_no_cot",
            },
        )

        raw_spans = list(tr.get("spans") or [])
        for sp in raw_spans:
            if not isinstance(sp, dict):
                continue
            sp_name = str(sp.get("agent") or f"step_{sp.get('step_index', 0)}")
            sp_action = str(sp.get("action_result") or "")
            sp_type = _as_type_for_agent(sp_name, sp_action)
            sp_input = {
                "step_index": sp.get("step_index"),
                "handoff": sp.get("handoff"),
                "tool_calls": sp.get("tool_calls") or [],
                "retrieved_case_ids": sp.get("retrieved_case_ids") or [],
            }
            sp_output = {
                "structured_output": sp.get("structured_output") or {},
                "confidence": sp.get("confidence"),
                "policy_gate_outcome": sp.get("policy_gate_outcome"),
                "policy_rule": sp.get("policy_rule"),
                "action_result": sp_action,
                "explanation": sp.get("explanation"),
                "record_hash": sp.get("record_hash"),
                "timestamp": sp.get("timestamp"),
            }
            child = root.start_observation(
                name=sp_name,
                as_type=sp_type,
                input=sp_input,
                output=sp_output,
                metadata={
                    "grievance_id": gid,
                    "policy_rule": sp.get("policy_rule"),
                    "retrieved_case_count": len(sp.get("retrieved_case_ids") or []),
                },
            )
            child.end()
            span_count += 1

        root.end()
        exported_count += 1
        if len(sample_urls) < 5:
            sample_urls.append(str(lf.get_trace_url(trace_id=trace_id) or ""))

    lf.flush()
    print(f"Flushed {exported_count} trace(s) and {span_count} child span(s) to {host}.")

    # Poll briefly so Langfuse Cloud async OTel ingestion reflects the uploaded traces
    total_remote = 0
    for attempt in range(8):
        time.sleep(2.5)
        try:
            total_remote = _count_langfuse_traces(host, pk, sk)
            print(f"[verify {attempt + 1}] Langfuse Cloud total traces = {total_remote}")
            if total_remote >= exported_count:
                break
        except Exception as exc:
            print(f"[verify {attempt + 1}] readback warning: {exc}")

    print("SAMPLE_TRACE_URLS:")
    for u in sample_urls:
        print(" ", u)


if __name__ == "__main__":
    main()
