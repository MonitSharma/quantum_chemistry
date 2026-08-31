"""Authorization-gated Helios-1E phase-two runner.

This is deliberately separate from the hardened historical pilot runners.  It
creates only Helios-1E emulator jobs and requires an independent label for every
replication.  Physical targets are rejected unconditionally.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.build_circuit_pool import CircuitCandidate
from chemistry.budget_sqd.phase2_protocol import (
    HARD_CAP_HQC,
    MIN_CONFIDENCE,
    PER_JOB_HARD_CAP_HQC,
    TARGET,
    job_identity,
    load_authorization,
    sha256_bytes,
    validate_cost,
    verify_pilot_ancestry,
)
from scripts.validation.run_helios_1e_campaign import _helios_config, _rows_from_qsys
from chemistry.budget_sqd.compile_helios_metrics import _compile_guppy, _package_bytes, _source_for_candidate

OUT = Path("results/budget_sqd_2fe2s")
PHASE2_OUT = OUT / "helios_1e_phase2_raw_samples"
LEDGER_PATH = OUT / "emulator_budget_ledger_phase2.json"


def _version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "unavailable"


def _candidate(candidate_id: str) -> CircuitCandidate:
    payload = json.loads((OUT / "circuit_generations.json").read_text(encoding="utf-8"))
    for row in payload.get("candidates", []):
        if row.get("candidate_id") == candidate_id:
            fields = CircuitCandidate.__dataclass_fields__
            return CircuitCandidate(**{key: row[key] for key in fields})
    raise RuntimeError(f"candidate is not present in frozen circuit generations: {candidate_id}")


def _load_ledger(auth: dict) -> dict:
    if LEDGER_PATH.is_file():
        return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    ledger = {
        "schema_version": 2,
        "target": TARGET,
        "authorization_file": str(Path("docs/operations/approvals/ALLOW_FE2S2_HELIOS_1E_PHASE2.json")),
        "starting_reported_balance_hqc": auth["starting_reported_balance_hqc"],
        "preferred_campaign_cap_hqc": auth["preferred_campaign_cap_hqc"],
        "hard_campaign_cap_hqc": HARD_CAP_HQC,
        "per_job_hard_cap_hqc": PER_JOB_HARD_CAP_HQC,
        "minimum_cost_confidence_percent": MIN_CONFIDENCE,
        "events": [],
        "jobs": [],
        "cumulative_predicted_hqc": 0.0,
        "cumulative_actual_hqc": 0.0,
        "submitted_jobs": 0,
        "physical_jobs_submitted": 0,
        "created_utc": datetime.now(timezone.utc).isoformat(),
    }
    return ledger


def _save_ledger(ledger: dict) -> None:
    LEDGER_PATH.write_text(json.dumps(ledger, indent=2, default=str) + "\n", encoding="utf-8")


def _run_required_tests() -> None:
    tests = subprocess.run([sys.executable, "-m", "pytest", "-q"], capture_output=True, text=True, check=False)
    if tests.returncode != 0:
        raise RuntimeError("phase-two execution refused because the test suite failed\n" + tests.stdout[-4000:] + tests.stderr[-4000:])
    validator = subprocess.run([sys.executable, "scripts/validation/validate_result_package.py"], capture_output=True, text=True, check=False)
    if validator.returncode != 0:
        raise RuntimeError("phase-two execution refused because the pilot validator failed\n" + validator.stdout[-4000:] + validator.stderr[-4000:])


def _record_event(ledger: dict, event: dict) -> None:
    event["timestamp_utc"] = datetime.now(timezone.utc).isoformat()
    ledger.setdefault("events", []).append(event)
    _save_ledger(ledger)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate-id", required=True)
    parser.add_argument("--purpose", required=True)
    parser.add_argument("--shots", type=int, required=True)
    parser.add_argument("--independent-label", required=True)
    parser.add_argument("--execute", action="store_true", help="submit the authorized Helios-1E emulator job")
    parser.add_argument("--project", default="budget-sqd-2fe2s-phase2-helios-1e")
    args = parser.parse_args()
    if args.shots <= 0:
        raise RuntimeError("shots must be positive")
    auth = load_authorization()
    verify_pilot_ancestry(auth["immutable_pilot_commit"])
    if auth["target"] != TARGET or TARGET != "Helios-1E":
        raise RuntimeError("phase-two target allowlist failed")
    if not args.execute:
        print(json.dumps({"status": "preflight_only", "target": TARGET, "candidate_id": args.candidate_id}))
        return 0
    _run_required_tests()
    candidate = _candidate(args.candidate_id)
    identity = job_identity(candidate.candidate_id, args.purpose, args.shots, args.independent_label)
    ledger = _load_ledger(auth)
    if any(job.get("job_identity") == identity for job in ledger.get("jobs", [])):
        raise RuntimeError("duplicate phase-two job identity; use a new independent label")
    import qnexus as qnx
    project = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(project)
    source = _source_for_candidate(candidate)
    source_hash = hashlib.sha256(source.encode()).hexdigest()
    source_path = PHASE2_OUT / "generated_programs" / f"{candidate.candidate_id}.py"
    source_path.parent.mkdir(parents=True, exist_ok=True)
    source_path.write_text(source, encoding="utf-8")
    package = _compile_guppy(source, source_path)
    package_bytes, serialization = _package_bytes(package)
    hugr_hash = sha256_bytes(package_bytes)
    ref = qnx.hugr.upload(hugr_package=package, name=f"phase2-{candidate.candidate_id}-{args.independent_label}", project=project)
    estimate = qnx.hugr.cost_confidence(programs=[ref], n_shots=[args.shots], project=project, system_name="Helios-1")
    prediction, confidence = map(float, estimate[0])
    _record_event(ledger, {"event": "cost_query", "job_identity": identity, "candidate_id": candidate.candidate_id,
                           "purpose": args.purpose, "shots": args.shots, "independent_label": args.independent_label,
                           "predicted_hqc": prediction, "confidence_percent": confidence,
                           "source_sha256": source_hash, "hugr_sha256": hugr_hash,
                           "hugr_serialization": serialization, "nexus_reference": str(getattr(ref, "id", ref))})
    validate_cost(prediction, confidence, float(ledger.get("cumulative_predicted_hqc", 0.0)))
    backend = _helios_config(qnx)
    max_cost = min(PER_JOB_HARD_CAP_HQC, math.ceil(prediction * 1.15))
    if max_cost > PER_JOB_HARD_CAP_HQC:
        raise RuntimeError("provider max cost exceeds phase-two per-job cap")
    job = qnx.start_execute_job(programs=[ref], backend_config=backend, n_shots=[args.shots], n_qubits=[40],
                                max_cost=[max_cost], project=project,
                                name=f"phase2-{candidate.candidate_id}-{args.independent_label}",
                                description=f"BUDGET-SQD phase-two {args.purpose}; Helios-1E only")
    job_ref = str(getattr(job, "id", job))
    ledger["cumulative_predicted_hqc"] += prediction
    ledger["submitted_jobs"] += 1
    _record_event(ledger, {"event": "submitted", "job_identity": identity, "candidate_id": candidate.candidate_id,
                           "purpose": args.purpose, "shots": args.shots, "independent_label": args.independent_label,
                           "predicted_hqc": prediction, "confidence_percent": confidence, "max_cost_hqc": max_cost,
                           "source_sha256": source_hash, "hugr_sha256": hugr_hash,
                           "nexus_reference": job_ref, "status": "submitted"})
    try:
        qnx.jobs.wait_for(job)
    except Exception as exc:
        # Preserve provider-side failures as first-class ledger evidence.  The
        # submission event is already durable, so a retry cannot silently
        # reuse this independent label or erase a possible charge.
        error_text = str(exc)
        actual = 0.0
        try:
            status = qnx.jobs.status(job)
            actual = float(getattr(status, "cost", 0.0) or 0.0)
        except Exception:
            pass
        ledger["cumulative_actual_hqc"] += actual
        ledger["jobs"].append({
            "job_identity": identity, "candidate_id": candidate.candidate_id,
            "purpose": args.purpose, "shots": args.shots,
            "independent_label": args.independent_label, "nexus_reference": job_ref,
            "predicted_hqc": prediction, "confidence_percent": confidence,
            "actual_hqc": actual, "source_sha256": source_hash,
            "hugr_sha256": hugr_hash, "status": "failed",
            "provider_error": error_text, "provider_confirmed_zero_charge": actual == 0.0,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        })
        _record_event(ledger, {"event": "failed", "job_identity": identity,
                               "nexus_reference": job_ref, "actual_hqc": actual,
                               "provider_error": error_text,
                               "provider_confirmed_zero_charge": actual == 0.0})
        raise
    result = qnx.jobs.results(job)[0].download_result()
    raw_payload = {"repr": repr(result), "results": [getattr(item, "entries", str(item)) for item in getattr(result, "results", [])]}
    raw_bytes = json.dumps(raw_payload, sort_keys=True, default=str).encode()
    raw_path = PHASE2_OUT / f"{identity}_raw_response.json"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_bytes(raw_bytes)
    rows = _rows_from_qsys(result)
    sample_path = PHASE2_OUT / f"{identity}_samples.npz"
    np.savez_compressed(sample_path, samples=rows)
    raw_hash = sha256_bytes(raw_bytes)
    sample_hash = sha256_bytes(sample_path.read_bytes())
    status = qnx.jobs.status(job)
    actual = float(getattr(status, "cost", 0.0) or 0.0)
    ledger["cumulative_actual_hqc"] += actual
    ledger["jobs"].append({"job_identity": identity, "candidate_id": candidate.candidate_id, "purpose": args.purpose,
                           "shots": args.shots, "independent_label": args.independent_label, "nexus_reference": job_ref,
                           "predicted_hqc": prediction, "confidence_percent": confidence, "actual_hqc": actual,
                           "source_sha256": source_hash, "hugr_sha256": hugr_hash, "raw_response_path": str(raw_path),
                           "raw_response_sha256": raw_hash, "sample_path": str(sample_path), "sample_sha256": sample_hash,
                           "status": "completed", "timestamp_utc": datetime.now(timezone.utc).isoformat()})
    _record_event(ledger, {"event": "completed", "job_identity": identity, "nexus_reference": job_ref,
                           "actual_hqc": actual, "raw_response_sha256": raw_hash, "sample_sha256": sample_hash})
    print(json.dumps({"status": "completed", "target": TARGET, "job_identity": identity, "shots": args.shots,
                      "predicted_hqc": prediction, "actual_hqc": actual, "raw_response_sha256": raw_hash,
                      "sample_sha256": sample_hash}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
