"""Run the frozen 100-shot finalist validation and one independent replication."""
from __future__ import annotations
import argparse, hashlib, json, math, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant
from scripts.validation.run_helios_1e_campaign import _helios_config, _rows_from_qsys

OUT = Path("results/budget_sqd_2fe2s")
TARGET = "Helios-1E"
HARD_CAP = 250.0


def main() -> int:
    parser = argparse.ArgumentParser(); parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if args.execute:
        raise RuntimeError(
            "submission disabled: finalist validation is preserved as historical evidence; "
            "no new emulator or hardware job may be created by this task"
        )
    jobs = json.loads((OUT / "helios_1e_jobs.json").read_text(encoding="utf-8"))
    analysis = json.loads((OUT / "helios_1e_analysis.json").read_text(encoding="utf-8"))
    finalists = [row for row in analysis["prospective_finalist_scores"] if row["qualifies_for_validation"]]
    if len(finalists) > 2: finalists = sorted(finalists, key=lambda row: -row["prospective_score"])[:2]
    if not finalists: raise RuntimeError("no finalist passed the frozen discovery gate")
    ledger_path = OUT / "emulator_budget_ledger.json"; ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    if ledger.get("cumulative_predicted_hqc", 0.0) + 70.0 + 35.0 > HARD_CAP: raise RuntimeError("finalist validation plus replication exceeds hard cap")
    import qnexus as qnx
    project = qnx.projects.get_or_create(name=ledger["project"]["name"]); qnx.context.set_active_project(project)
    candidate_records = {record["candidate_id"]: record for record in jobs["candidates"]}
    refs = {row["candidate_id"]: qnx.hugr.get(id=candidate_records[row["candidate_id"]]["hugr_ref"]["id"], project=project) for row in finalists}
    costs = {row["candidate_id"]: candidate_records[row["candidate_id"]]["costs"]["100"] for row in finalists}
    if any(c["status"] != "ok" or c["confidence"] < 95.0 for c in costs.values()): raise RuntimeError("finalist exact cost/confidence gate failed")
    print(json.dumps({"status": "costed_not_submitted", "finalists": finalists, "target": TARGET})); return 0
    backend = _helios_config(qnx); raw_dir = OUT / "helios_1e_raw_samples"; raw_dir.mkdir(parents=True, exist_ok=True)
    completed = []
    for row in finalists:
        cid = row["candidate_id"]; ref = refs[cid]; predicted = float(costs[cid]["predicted_hqc"]); max_cost = max(6.0, math.ceil(predicted * 1.15))
        job = qnx.start_execute_job(programs=[ref], backend_config=backend, n_shots=[100], n_qubits=[40], max_cost=[max_cost], project=project, name=f"budget-sqd-finalist-{cid}-100", description="Frozen finalist validation; Helios-1E only")
        event = {"status": "submitted", "label": "finalist_validation", "candidate_id": cid, "shots": 100, "predicted_hqc": predicted, "max_cost_hqc": max_cost, "job_ref": str(getattr(job, "id", job)), "timestamp_utc": datetime.now(timezone.utc).isoformat()}
        ledger.setdefault("events", []).append(event); ledger["submitted_jobs"] = ledger.get("submitted_jobs", 0) + 1; ledger["cumulative_predicted_hqc"] = ledger.get("cumulative_predicted_hqc", 0.0) + predicted; ledger_path.write_text(json.dumps(ledger, indent=2) + "\n")
        try:
            qnx.jobs.wait_for(job); result = qnx.jobs.results(job)[0].download_result(); samples = _rows_from_qsys(result)
        except Exception as exc:
            status = qnx.jobs.status(job); event.update({"status": "error", "error": f"{type(exc).__name__}: {exc}", "provider_error_detail": getattr(status, "error_detail", None), "actual_hqc": float(getattr(status, "cost", 0.0) or 0.0), "provider_confirmed_zero_charge": float(getattr(status, "cost", 0.0) or 0.0) == 0.0}); ledger_path.write_text(json.dumps(ledger, indent=2, default=str) + "\n"); raise
        path = raw_dir / f"{cid}_finalist_validation_100_shots.npz"; np.savez_compressed(path, samples=samples); completed.append({"label": "finalist_validation", "candidate_id": cid, "shots": 100, "job_ref": event["job_ref"], "observed_shots": len(samples), "particle_valid_rate": float(np.mean([(Determinant.from_bool_array(row).is_valid(15,15)) for row in samples])), "raw_path": str(path), "raw_sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    # The highest prospective discovery score is frozen as the replication target.
    selected = max(finalists, key=lambda row: row["prospective_score"]); cid = selected["candidate_id"]; ref = refs[cid]; predicted = float(costs[cid]["predicted_hqc"]); max_cost = max(6.0, math.ceil(predicted * 1.15))
    job = qnx.start_execute_job(programs=[ref], backend_config=backend, n_shots=[100], n_qubits=[40], max_cost=[max_cost], project=project, name=f"budget-sqd-replication-{cid}-100", description="Independent frozen replication; Helios-1E only")
    event = {"status": "submitted", "label": "replication", "candidate_id": cid, "shots": 100, "predicted_hqc": predicted, "max_cost_hqc": max_cost, "job_ref": str(getattr(job, "id", job)), "timestamp_utc": datetime.now(timezone.utc).isoformat()}; ledger.setdefault("events", []).append(event); ledger["submitted_jobs"] += 1; ledger["cumulative_predicted_hqc"] += predicted; ledger_path.write_text(json.dumps(ledger, indent=2) + "\n")
    try:
        qnx.jobs.wait_for(job); result = qnx.jobs.results(job)[0].download_result(); samples = _rows_from_qsys(result)
    except Exception as exc:
        status = qnx.jobs.status(job); event.update({"status": "error", "error": f"{type(exc).__name__}: {exc}", "provider_error_detail": getattr(status, "error_detail", None), "actual_hqc": float(getattr(status, "cost", 0.0) or 0.0), "provider_confirmed_zero_charge": float(getattr(status, "cost", 0.0) or 0.0) == 0.0}); ledger_path.write_text(json.dumps(ledger, indent=2, default=str) + "\n"); raise
    path = raw_dir / f"{cid}_replication_100_shots.npz"; np.savez_compressed(path, samples=samples); completed.append({"label": "replication", "candidate_id": cid, "shots": 100, "job_ref": event["job_ref"], "observed_shots": len(samples), "particle_valid_rate": float(np.mean([(Determinant.from_bool_array(row).is_valid(15,15)) for row in samples])), "raw_path": str(path), "raw_sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    ledger["status"] = "completed_finalist_validation_and_replication"; ledger["completed_jobs"] = ledger.get("completed_jobs", []) + completed; ledger_path.write_text(json.dumps(ledger, indent=2) + "\n")
    (OUT / "emulator_replication.json").write_text(json.dumps({"schema_version": 1, "target": TARGET, "selected_candidate": selected, "completed": completed[-1:], "identical_hugr": True, "retuning": False}, indent=2) + "\n")
    jobs["completed_jobs"] = jobs.get("completed_jobs", []) + completed; jobs["submitted_jobs"] = ledger["submitted_jobs"]; (OUT / "helios_1e_jobs.json").write_text(json.dumps(jobs, indent=2) + "\n")
    print(json.dumps({"status": ledger["status"], "submitted_jobs": ledger["submitted_jobs"], "completed_jobs": len(completed)})); return 0


if __name__ == "__main__": raise SystemExit(main())
