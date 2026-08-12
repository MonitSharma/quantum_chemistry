"""Submit exactly one gated H2-1 v3 confirmation job.

Default mode is dry-run. Physical submission requires both explicit flags and
is limited to one named 50-shot Nexus job per invocation.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
V3 = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2" / "v3"
PROTOCOL_ID = "h2-physical-transfer-v3-r5-confirmation"
HUGR = "82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b"
CIRCUIT_REFERENCE = "b45f0836-38c4-4a27-9292-91e31d84e588"
CIRCUIT_SHA256 = "82615040f5110c37b3802dee1d001c3fc04e144843815d77ec760f3f6ccf774f"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def git_tree_is_clean():
    """Allow only cross-platform line-ending noise from read-only validators."""
    tracked = subprocess.run(
        ["git", "diff", "--quiet", "--ignore-space-at-eol"],
        cwd=ROOT,
        check=False,
    ).returncode == 0
    staged = subprocess.run(
        ["git", "diff", "--cached", "--quiet"],
        cwd=ROOT,
        check=False,
    ).returncode == 0
    untracked = git("ls-files", "--others", "--exclude-standard") == ""
    return tracked and staged and untracked


def gates(experiment_id):
    protocol = load(V3 / "protocol.json")
    ledger = load(V3 / "hqc_ledger.json")
    costs = [row for row in ledger.get("cost_estimates", []) if row.get("label") == "primary_50" and row.get("fresh") is True and row.get("shots") == 50 and row.get("hugr_sha256") == HUGR]
    errors = []
    if git("branch", "--show-current") != "main":
        errors.append("current branch is not main")
    if not git_tree_is_clean():
        errors.append("working tree is not clean")
    if protocol.get("status") not in {"PROSPECTIVELY_REGISTERED_NO_JOBS_SUBMITTED", "JOB_SUBMITTED_PENDING_ANALYSIS"}:
        errors.append(f"protocol status is not executable: {protocol.get('status')}")
    if protocol.get("protocol_id") != PROTOCOL_ID:
        errors.append("protocol id mismatch")
    if protocol.get("scientific_hugr_sha256") != HUGR:
        errors.append("HUGR mismatch")
    if len([row for row in ledger.get("rows", []) if row.get("role") == "confirmatory"]) >= 3:
        errors.append("three primary jobs already submitted")
    existing_ids = {row.get("experiment_id") for row in ledger.get("rows", [])}
    if experiment_id in existing_ids:
        errors.append(f"experiment already present in local ledger: {experiment_id}")
    intent = V3 / "jobs" / experiment_id / "submission_intent.json"
    submission = V3 / "jobs" / experiment_id / "submission.json"
    if submission.exists():
        errors.append(f"local submission artifact already exists: {experiment_id}")
    if intent.exists():
        intent_payload = load(intent)
        if intent_payload.get("status") not in {"SUBMISSION_FAILED_NO_JOB_CREATED"}:
            errors.append(f"local submission intent is unresolved: {experiment_id}")
    if not costs:
        errors.append("fresh 50-shot primary cost missing")
    elif float(costs[0]["predicted_hqc"]) > 25:
        errors.append("fresh primary estimate exceeds 25-HQC single-job cap")
    if float(ledger.get("v3_incremental_actual_hqc", 0.0)) > 70:
        errors.append("primary HQC cap already exceeded")
    return protocol, ledger, costs[0] if costs else None, errors


def nexus_duplicate_check(qnx, project, name):
    """Query Nexus by the exact prospective job name before submission."""
    matches = qnx.jobs.get_all(name_exact=[name], project=project, page_size=100).list()
    return [{"id": str(getattr(item, "id", item)), "repr": repr(item)} for item in matches]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--experiment-id", required=True, choices=["h2_v3_r5_confirm_01", "h2_v3_r5_confirm_02", "h2_v3_r5_confirm_03"])
    parser.add_argument("--submit-physical", action="store_true")
    parser.add_argument("--acknowledge-hqc-spend", action="store_true")
    args = parser.parse_args()
    protocol, ledger, cost, errors = gates(args.experiment_id)
    name = f"BUDGET-SQD v3 {args.experiment_id}"
    if not args.submit_physical:
        print(json.dumps({"mode": "DRY_RUN", "experiment_id": args.experiment_id, "prospective_name": name, "errors": errors, "cost": cost}, indent=2))
        return
    if not args.acknowledge_hqc_spend:
        errors.append("--acknowledge-hqc-spend is required for physical submission")
    if errors:
        raise SystemExit(json.dumps({"status": "SUBMISSION_BLOCKED", "errors": errors}, indent=2))

    import qnexus as qnx
    project = qnx.projects.get_or_create(name="budget-sqd-2fe2s-physical-h2-v3")
    qnx.context.set_active_project(project)
    duplicates = nexus_duplicate_check(qnx, project, name)
    if duplicates:
        raise SystemExit(json.dumps({"status": "DUPLICATE_PROVIDER_JOB", "name": name, "matches": duplicates}, indent=2))
    cost_summary = load(V3 / "costing" / "v3_cost_summary.json")
    primary_cost_row = next(row for row in cost_summary["rows"] if row["label"] == "primary_50")
    circuit_ref = qnx.circuits.get(id=CIRCUIT_REFERENCE)
    job_dir = V3 / "jobs" / args.experiment_id
    job_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).isoformat()
    intent = {"schema_version": 1, "status": "SUBMISSION_IN_FLIGHT", "protocol": PROTOCOL_ID, "experiment_id": args.experiment_id, "device": "H2-1", "shots": 50, "max_cost_hqc": 25, "prospective_name": name, "hugr_sha256": HUGR, "created_utc": timestamp, "warning": "If the provider call returns a job but local write fails, query Nexus before any retry."}
    (job_dir / "submission_intent.json").write_text(json.dumps(intent, indent=2) + "\n", encoding="utf-8")
    try:
        job = qnx.start_execute_job(programs=[circuit_ref], n_shots=[50], n_qubits=[40], max_cost=[25], backend_config=qnx.QuantinuumConfig(device_name="H2-1"), project=project, name=name, description="BUDGET-SQD H2 v3 confirmatory r5 job; exactly 50 shots, independent job, no batching.")
    except Exception as exc:
        failure = {"schema_version": 1, "experiment_id": args.experiment_id, "prospective_name": name, "attempted_utc": datetime.now(timezone.utc).isoformat(), "provider_job_created": False, "actual_hqc": 0.0, "error_type": type(exc).__name__, "error": str(exc), "retry_policy": "one corrected technical submission is permitted only after exact-name Nexus duplicate check"}
        (job_dir / "provider_error.json").write_text(json.dumps(failure, indent=2) + "\n", encoding="utf-8")
        intent.update({"status": "SUBMISSION_FAILED_NO_JOB_CREATED", "provider_job_created": False, "provider_error_path": str((job_dir / "provider_error.json").relative_to(ROOT)), "retry_count": int(intent.get("retry_count", 0)) + 1})
        (job_dir / "submission_intent.json").write_text(json.dumps(intent, indent=2) + "\n", encoding="utf-8")
        raise
    job_id = str(getattr(job, "id", job))
    submitted = datetime.now(timezone.utc).isoformat()
    submission = {"schema_version": 1, "protocol": PROTOCOL_ID, "experiment_id": args.experiment_id, "role": "confirmatory", "device": "H2-1", "shots": 50, "max_cost_hqc": 25, "predicted_hqc": cost["predicted_hqc"], "confidence_percent": cost["confidence_percent"], "hugr_sha256": HUGR, "circuit_reference": CIRCUIT_REFERENCE, "uploaded_circuit_sha256": CIRCUIT_SHA256, "job_reference": job_id, "prospective_name": name, "provider_status_at_submission": str(getattr(job, "last_status", "SUBMITTED")), "submitted_utc": submitted, "retry_of": None, "pooled": False, "fallback_used": False, "physical_jobs_submitted": 1, "cost_estimate_record": "v3_cost_summary.json#primary_50", "duplicate_check": {"local_ledger": True, "nexus_exact_name_matches": duplicates}}
    (job_dir / "submission.json").write_text(json.dumps(submission, indent=2) + "\n", encoding="utf-8")
    initial_status = {
        "job_reference": job_id,
        "provider_status": str(getattr(job, "last_status", "SUBMITTED")),
        "status_repr": repr(job),
        "actual_hqc": None,
        "observed_provider_cost_hqc": None,
        "cost_is_final": False,
        "captured_utc": submitted,
    }
    (job_dir / "provider_status.json").write_text(json.dumps(initial_status, indent=2) + "\n", encoding="utf-8")
    (job_dir / "provider_status_history.jsonl").write_text(json.dumps(initial_status) + "\n", encoding="utf-8")
    intent.update({"status": "SUBMITTED", "job_reference": job_id, "submitted_utc": submitted})
    (job_dir / "submission_intent.json").write_text(json.dumps(intent, indent=2) + "\n", encoding="utf-8")
    ledger["rows"].append({"protocol": PROTOCOL_ID, "experiment_id": args.experiment_id, "role": "confirmatory", "device": "H2-1", "shots": 50, "predicted_hqc": cost["predicted_hqc"], "max_cost": 25, "actual_hqc": None, "cumulative_hqc": ledger.get("v2_lifetime_actual_hqc_before_v3", 53.98) + ledger.get("v3_incremental_actual_hqc", 0.0), "job_id": job_id, "status": "submitted", "support_gate": "pending", "scientific_result": None, "retry_of": None, "hugr_sha256": HUGR, "fallback_used": False, "pooled": False})
    ledger["jobs_submitted"] = int(ledger.get("jobs_submitted", 0)) + 1
    ledger["primary_jobs_submitted"] = int(ledger.get("primary_jobs_submitted", 0)) + 1
    (V3 / "hqc_ledger.json").write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    protocol.update({"status": "JOB_SUBMITTED_PENDING_ANALYSIS", "last_submitted_experiment_id": args.experiment_id, "last_job_reference": job_id})
    (V3 / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(submission, indent=2))


if __name__ == "__main__":
    main()
