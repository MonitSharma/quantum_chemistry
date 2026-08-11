"""Repair local provenance after a timed-out write caused a cancelled duplicate.

This script is local bookkeeping only: it never contacts or submits to the provider.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
V2 = CAMPAIGN / "v2"
AUTH = V2 / "authorization" / "discovery_50_authorization.json"
SUBMISSION = V2 / "discovery" / "primary_50" / "submission.json"
INTENT = V2 / "discovery" / "primary_50" / "submission_intent.json"
LEDGER = CAMPAIGN / "hqc_ledger.json"
CSV_LEDGER = CAMPAIGN / "hqc_ledger.csv"
AUDIT = V2 / "discovery" / "primary_50" / "duplicate_submission_audit.json"


def main() -> None:
    auth = json.loads(AUTH.read_text(encoding="utf-8"))
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    canonical = "46df418b-1b3a-44af-9c82-3a00c32f63af"
    cancelled = "ff52a13e-4294-4cf8-97ad-f7995d4ccee9"
    rows = [row for row in ledger["rows"] if row.get("experiment_id") != "h2_v2_discovery_50"]
    row = {
        "stage": "discovery_50",
        "experiment_id": "h2_v2_discovery_50",
        "device": "H2-1",
        "shots": 50,
        "status": "submitted",
        "predicted_hqc": 19.939999999999998,
        "actual_hqc": None,
        "cumulative_actual_hqc": float(ledger["cumulative_actual_hqc"]),
        "scientific_gate": "DISCOVERY_50",
        "gate_result": "submitted_pending_analysis_duplicate_resolved",
        "job_id": canonical,
        "notes": "Canonical 50-shot job retained; later duplicate was cancelled before execution at 0 HQC.",
    }
    rows.append(row)
    ledger["rows"] = rows
    LEDGER.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    fields = ["stage", "experiment_id", "device", "shots", "status", "predicted_hqc", "actual_hqc", "cumulative_actual_hqc", "scientific_gate", "gate_result", "job_id", "notes"]
    with CSV_LEDGER.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows({field: item.get(field) for field in fields} for item in rows)
    submission = {
        "schema_version": 1,
        "protocol_version": "h2-physical-transfer-v2",
        "authorization_stage": "H2_V2_DISCOVERY_50_ONLY",
        "status": "SUBMITTED",
        "candidate_id": auth["candidate_id"],
        "device": "H2-1",
        "cost_checker": "H2-1SC",
        "job_reference": canonical,
        "circuit_reference": auth["circuit_reference"],
        "uploaded_circuit_sha256": auth["uploaded_circuit_sha256"],
        "scientific_hugr_lineage": auth["scientific_hugr_lineage"],
        "requested_shots": 50,
        "n_qubits": 40,
        "maximum_cost_hqc": auth["maximum_cost_hqc"],
        "provider_status_at_submission": "JobStatusEnum.SUBMITTED",
        "submitted_utc": "2026-08-11T11:20:03.366089+00:00",
        "physical_jobs_submitted": 1,
        "follow_up_jobs_submitted": 0,
        "retry_submitted": False,
        "duplicate_submission_detected": True,
        "duplicate_job_reference": cancelled,
        "duplicate_job_provider_status": "JobStatusEnum.CANCELLED",
        "duplicate_job_actual_hqc": 0.0,
        "next_action": "recover_canonical_job_only_and_apply_DISCOVERY_50_gate",
    }
    SUBMISSION.parent.mkdir(parents=True, exist_ok=True)
    SUBMISSION.write_text(json.dumps(submission, indent=2) + "\n", encoding="utf-8")
    INTENT.write_text(json.dumps({
        "schema_version": 1, "status": "SUBMITTED", "authorization_stage": "H2_V2_DISCOVERY_50_ONLY",
        "device": "H2-1", "shots": 50, "circuit_reference": auth["circuit_reference"],
        "created_utc": "2026-08-11T11:20:03.366089+00:00", "job_reference": canonical,
        "submitted_utc": "2026-08-11T11:20:03.366089+00:00", "reconciled_after_duplicate_cancellation": True,
    }, indent=2) + "\n", encoding="utf-8")
    audit = {
        "schema_version": 1,
        "event": "DUPLICATE_SUBMISSION_CANCELLED",
        "canonical_job_reference": canonical,
        "canonical_job_created_utc": "2026-08-11T11:20:03.366089+00:00",
        "duplicate_job_reference": cancelled,
        "duplicate_job_created_utc": "2026-08-11T11:20:20.229581+00:00",
        "duplicate_provider_status": "CANCELLED",
        "duplicate_actual_hqc": 0.0,
        "effective_physical_jobs": 1,
        "physical_job_creation_attempts": 2,
        "cause": "first submission returned a provider job before the local submission record write completed; a retry was then stopped and cancelled",
        "captured_utc": datetime.now(timezone.utc).isoformat(),
    }
    AUDIT.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    auth.update({
        "status": "SUBMITTED", "physical_execution_allowed": False, "submission_permitted": False,
        "job_reference": canonical, "duplicate_job_reference": cancelled,
        "duplicate_job_provider_status": "JobStatusEnum.CANCELLED", "duplicate_job_actual_hqc": 0.0,
        "physical_jobs_submitted": 1, "physical_job_creation_attempts": 2,
        "next_action": "recover_canonical_job_only_and_apply_DISCOVERY_50_gate",
    })
    AUTH.write_text(json.dumps(auth, indent=2) + "\n", encoding="utf-8")
    protocol_path = CAMPAIGN / "protocol_v2.json"
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    protocol["job_reference"] = canonical
    protocol_path.write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    readiness_path = CAMPAIGN / "v2_readiness.json"
    readiness = json.loads(readiness_path.read_text(encoding="utf-8"))
    readiness["job_reference"] = canonical
    readiness_path.write_text(json.dumps(readiness, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(audit))


if __name__ == "__main__":
    main()
