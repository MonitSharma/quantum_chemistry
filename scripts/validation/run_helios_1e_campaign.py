"""Strictly capped Helios-1E smoke/discovery/replication campaign.

Default mode only compiles/uploads/costs the locally promoted candidates.  The
execution path is explicit, target-allowlisted, cost-gated, and records raw
Qsys results before analysis.  It cannot target Helios-1 or Helios-1SC.
"""
from __future__ import annotations

import argparse, hashlib, importlib.metadata, json, math, sys, time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.build_circuit_pool import CircuitCandidate
from chemistry.budget_sqd.compile_helios_metrics import _compile_guppy, _package_bytes, _source_for_candidate
from chemistry.budget_sqd.determinants import Determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.system import CanonicalSystem

OUT = Path("results/budget_sqd_2fe2s")
PROJECT_NAME = "budget-sqd-2fe2s-helios-1e-campaign"
TARGET = "Helios-1E"
HARD_CAP_HQC = 250.0


def _version(name: str) -> str:
    try: return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError: return "unavailable"


def _candidate(row: dict) -> CircuitCandidate:
    return CircuitCandidate(**{key: row[key] for key in CircuitCandidate.__dataclass_fields__})


def _cost_value(value) -> tuple[float, float]:
    prediction, confidence = map(float, value[0])
    return prediction, confidence


def _rows_from_qsys(result, n_qubits: int = 40) -> np.ndarray:
    rows = []
    for shot in getattr(result, "results", result):
        entries = dict(shot.entries)
        rows.append([int(entries.get(f"q{i:02d}", 0)) for i in range(n_qubits)])
    return np.asarray(rows, dtype=np.uint8)


def _qsys_determinants(rows: np.ndarray) -> list[Determinant]:
    # Guppy q0..q19 are alpha orbital 0..19 and q20..q39 are beta.
    return [Determinant.from_bool_array(np.asarray(row, dtype=bool)) for row in rows]


def _promoted_candidates() -> list[CircuitCandidate]:
    generations = json.loads((OUT / "circuit_generations.json").read_text(encoding="utf-8"))
    gates = json.loads((OUT / "local_screening_results.json").read_text(encoding="utf-8"))["promotion_gates"]
    accepted = {gate["candidate_id"] for gate in gates if gate["passed"]}
    return [_candidate(row) for row in generations["candidates"] if row["candidate_id"] in accepted]


def _helios_config(qnx):
    return qnx.models.HeliosConfig(
        system_name=TARGET,
        emulator_config=qnx.models.HeliosEmulatorConfig(
            n_qubits=40,
            # Helios-1E statevector is limited to 32 qubits in this account;
            # the 40-qubit promoted experiment therefore uses the documented
            # MPS simulator with an explicit reproducibility cap.
            simulator=qnx.models.MatrixProductStateSimulator(backend="auto", precision=64, chi=256),
            error_model=qnx.models.QSystemErrorModel(),
        ),
    )


def _cost_one(qnx, ref, project, shots: int) -> dict:
    started = datetime.now(timezone.utc).isoformat()
    try:
        estimate = qnx.hugr.cost_confidence(programs=[ref], n_shots=[shots], project=project, system_name="Helios-1")
        prediction, confidence = _cost_value(estimate)
        return {"status": "ok", "shots": shots, "predicted_hqc": prediction, "confidence": confidence,
                "costing_system": "Helios-1", "timestamp_utc": started}
    except Exception as exc:
        return {"status": "unavailable", "shots": shots, "error": f"{type(exc).__name__}: {exc}",
                "costing_system": "Helios-1", "timestamp_utc": started}


def _append_ledger(ledger: dict, event: dict) -> None:
    ledger.setdefault("events", []).append(event)
    ledger["cumulative_predicted_hqc"] = float(sum(float(e.get("predicted_hqc", 0.0)) for e in ledger["events"] if e.get("status") in {"cost_ok", "submitted", "completed", "error"}))
    if ledger["cumulative_predicted_hqc"] > HARD_CAP_HQC:
        raise RuntimeError("projected emulator campaign exceeds 250 HQC hard cap")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true", help="submit the strictly capped Helios-1E campaign")
    parser.add_argument("--system", default="results/fe2s2_classical/fe2s2_40q_rhf_basis.npz")
    args = parser.parse_args()
    if TARGET != "Helios-1E": raise RuntimeError("target allowlist invariant failed")
    candidates = _promoted_candidates()
    if not candidates: raise RuntimeError("no locally promoted candidates; refusing emulator action")
    system = CanonicalSystem.load(args.system)
    import qnexus as qnx
    project = qnx.projects.get_or_create(name=PROJECT_NAME)
    qnx.context.set_active_project(project)
    ledger = {"schema_version": 1, "campaign": "BUDGET-SQD local-promotion Helios-1E",
              "original_emulator_balance_hqc": None,
              "original_balance_status": "not_exposed_by_qnexus_0.46.0_public_api",
              "authorized_soft_cap_hqc": 150.0, "authorized_hard_cap_hqc": HARD_CAP_HQC,
              "target": TARGET, "project": {"name": PROJECT_NAME, "id": str(getattr(project, "id", ""))},
              "events": [], "candidates": {}, "submitted_jobs": 0, "execution_enabled": args.execute,
              "cumulative_predicted_hqc": 0.0,
              "timestamp_utc": datetime.now(timezone.utc).isoformat()}
    records = []
    for candidate in candidates:
        source = _source_for_candidate(candidate)
        source_hash = hashlib.sha256(source.encode()).hexdigest()
        source_path = OUT / "helios_1e_raw_samples" / "generated_programs" / f"{candidate.candidate_id}.py"
        package = _compile_guppy(source, source_path)
        package_bytes, serialization = _package_bytes(package)
        ref = qnx.hugr.upload(hugr_package=package, name=f"{candidate.candidate_id}-helios-1e", project=project)
        record = {"candidate_id": candidate.candidate_id, "generation": candidate.candidate_id.split("_")[0] + "_" + candidate.candidate_id.split("_")[1],
                  "source_sha256": source_hash, "parameter_hash": candidate.parameter_hash,
                  "hugr_sha256": hashlib.sha256(package_bytes).hexdigest(), "hugr_serialization": serialization,
                  "hugr_ref": {"id": str(getattr(ref, "id", "")), "repr": repr(ref)}, "costs": {}}
        for shots in (10, 25, 100):
            record["costs"][str(shots)] = _cost_one(qnx, ref, project, shots)
        if any(value.get("status") != "ok" or value.get("confidence", 0.0) < 95.0 for value in record["costs"].values()):
            raise RuntimeError(f"exact cost/confidence unavailable for {candidate.candidate_id}; no execution permitted")
        ledger["candidates"][candidate.candidate_id] = record
        records.append((candidate, ref, record))
    (OUT / "helios_1e_jobs.json").write_text(json.dumps({"schema_version": 1, "mode": "cost_only" if not args.execute else "execute", "target": TARGET, "project": ledger["project"], "candidates": [r[2] for r in records], "submitted_jobs": 0}, indent=2) + "\n", encoding="utf-8")
    if not args.execute:
        ledger["status"] = "costed_not_submitted"
        (OUT / "emulator_budget_ledger.json").write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": ledger["status"], "candidates": len(records), "target": TARGET, "submitted_jobs": 0}))
        return 0

    backend_config = _helios_config(qnx)
    raw_dir = OUT / "helios_1e_raw_samples"; raw_dir.mkdir(parents=True, exist_ok=True)
    completed = []
    # Smoke best local candidate, then discover both promoted candidates at 25.
    ordered = sorted(records, key=lambda item: item[2]["candidate_id"])
    smoke = ordered[0]
    jobs = [("smoke", smoke, 10)] + [("discovery", item, 25) for item in ordered]
    for label, (candidate, ref, record), shots in jobs:
        cost = record["costs"][str(shots)]
        predicted = float(cost["predicted_hqc"]); max_cost = max(6.0, math.ceil(predicted * 1.15))
        if ledger["cumulative_predicted_hqc"] + predicted > HARD_CAP_HQC: raise RuntimeError("campaign cap exceeded before submission")
        job = qnx.start_execute_job(programs=[ref], backend_config=backend_config, n_shots=[shots], n_qubits=[40], max_cost=[max_cost], project=project, name=f"budget-sqd-{label}-{candidate.candidate_id}-{shots}", description="BUDGET-SQD promoted local candidate; no physical execution")
        job_id = str(getattr(job, "id", job))
        event = {"status": "submitted", "label": label, "candidate_id": candidate.candidate_id, "shots": shots,
                 "predicted_hqc": predicted, "max_cost_hqc": max_cost, "job_ref": job_id,
                 "program_hash": record["hugr_sha256"], "timestamp_utc": datetime.now(timezone.utc).isoformat()}
        _append_ledger(ledger, event); ledger["submitted_jobs"] += 1
        (OUT / "emulator_budget_ledger.json").write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
        try:
            qnx.jobs.wait_for(job); result_refs = qnx.jobs.results(job); result = result_refs[0].download_result()
        except Exception as exc:
            status = qnx.jobs.status(job)
            event.update({"status": "error", "error": f"{type(exc).__name__}: {exc}",
                          "provider_status": getattr(status, "status", None).value if getattr(status, "status", None) else None,
                          "provider_error_detail": getattr(status, "error_detail", None),
                          "actual_hqc": float(getattr(status, "cost", 0.0) or 0.0),
                          "provider_confirmed_zero_charge": float(getattr(status, "cost", 0.0) or 0.0) == 0.0})
            (OUT / "emulator_budget_ledger.json").write_text(json.dumps(ledger, indent=2, default=str) + "\n", encoding="utf-8")
            (OUT / "helios_1e_jobs.json").write_text(json.dumps({"schema_version": 1, "mode": "execute", "target": TARGET, "project": ledger["project"], "candidates": [r[2] for r in records], "failed_event": event, "submitted_jobs": ledger["submitted_jobs"]}, indent=2, default=str) + "\n", encoding="utf-8")
            raise
        rows = _rows_from_qsys(result); raw_path = raw_dir / f"{candidate.candidate_id}_{label}_{shots}_shots.npz"; np.savez_compressed(raw_path, samples=rows)
        dets = _qsys_determinants(rows); valid = [d for d in dets if d.is_valid(*system.nelec)]
        completed.append({"label": label, "candidate_id": candidate.candidate_id, "shots": shots, "job_ref": job_id,
                          "predicted_hqc": predicted, "observed_shots": len(rows), "particle_valid_rate": len(valid) / max(len(rows), 1),
                          "unique_valid": len(set(valid)), "raw_path": str(raw_path), "raw_sha256": hashlib.sha256(raw_path.read_bytes()).hexdigest()})
    ledger["status"] = "completed_smoke_and_discovery"
    ledger["completed_jobs"] = completed
    (OUT / "helios_1e_jobs.json").write_text(json.dumps({"schema_version": 1, "mode": "execute", "target": TARGET, "project": ledger["project"], "candidates": [r[2] for r in records], "completed_jobs": completed, "submitted_jobs": ledger["submitted_jobs"]}, indent=2) + "\n", encoding="utf-8")
    (OUT / "emulator_budget_ledger.json").write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": ledger["status"], "submitted_jobs": ledger["submitted_jobs"], "completed_jobs": len(completed), "target": TARGET}))
    return 0


if __name__ == "__main__": raise SystemExit(main())
