"""Run one independent 100-shot replication for the selected finalist."""
from __future__ import annotations
import argparse, hashlib, json, math
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import sys
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from scripts.validation.run_helios_1e_campaign import _helios_config, _rows_from_qsys

OUT = Path("results/budget_sqd_2fe2s"); TARGET = "Helios-1E"


def main() -> int:
    parser = argparse.ArgumentParser(); parser.add_argument("--candidate-id", default="generation_1_hf_mst"); parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if args.execute:
        raise RuntimeError(
            "submission disabled: replication is preserved as historical evidence; "
            "no new emulator or hardware job may be created by this task"
        )
    jobs_path = OUT / "helios_1e_jobs.json"; jobs = json.loads(jobs_path.read_text(encoding="utf-8")); record = next(x for x in jobs["candidates"] if x["candidate_id"] == args.candidate_id); ledger_path = OUT / "emulator_budget_ledger.json"; ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    if ledger.get("cumulative_predicted_hqc", 0.0) + 35.0 > 250.0: raise RuntimeError("replication exceeds hard cap")
    import qnexus as qnx; project = qnx.projects.get_or_create(name=ledger["project"]["name"]); qnx.context.set_active_project(project); ref = qnx.hugr.get(id=record["hugr_ref"]["id"], project=project); cost = record["costs"]["100"]
    if cost["status"] != "ok" or cost["confidence"] < 95.0: raise RuntimeError("replication cost gate failed")
    print(json.dumps({"status": "costed_not_submitted", "candidate_id": args.candidate_id, "target": TARGET})); return 0
    predicted = float(cost["predicted_hqc"]); max_cost = max(6.0, math.ceil(predicted * 1.15)); backend = _helios_config(qnx); job = qnx.start_execute_job(programs=[ref], backend_config=backend, n_shots=[100], n_qubits=[40], max_cost=[max_cost], project=project, name=f"budget-sqd-replication-{args.candidate_id}-100", description="Independent frozen replication; Helios-1E only"); event = {"status": "submitted", "label": "replication", "candidate_id": args.candidate_id, "shots": 100, "predicted_hqc": predicted, "max_cost_hqc": max_cost, "job_ref": str(getattr(job, "id", job)), "timestamp_utc": datetime.now(timezone.utc).isoformat()}; ledger.setdefault("events", []).append(event); ledger["submitted_jobs"] = ledger.get("submitted_jobs", 0) + 1; ledger["cumulative_predicted_hqc"] = ledger.get("cumulative_predicted_hqc", 0.0) + predicted; ledger_path.write_text(json.dumps(ledger, indent=2) + "\n")
    try:
        qnx.jobs.wait_for(job); result = qnx.jobs.results(job)[0].download_result(); samples = _rows_from_qsys(result)
    except Exception as exc:
        status = qnx.jobs.status(job); event.update({"status": "error", "error": f"{type(exc).__name__}: {exc}", "provider_error_detail": getattr(status, "error_detail", None), "actual_hqc": float(getattr(status, "cost", 0.0) or 0.0), "provider_confirmed_zero_charge": float(getattr(status, "cost", 0.0) or 0.0) == 0.0}); ledger_path.write_text(json.dumps(ledger, indent=2, default=str) + "\n"); raise
    path = OUT / "helios_1e_raw_samples" / f"{args.candidate_id}_replication_100_shots.npz"; np.savez_compressed(path, samples=samples); valid = [sum(int(x) for x in row[:20]) == 15 and sum(int(x) for x in row[20:]) == 15 for row in samples]; completed = {"label": "replication", "candidate_id": args.candidate_id, "shots": 100, "job_ref": event["job_ref"], "observed_shots": len(samples), "particle_valid_rate": sum(valid) / max(len(valid), 1), "unique_valid": len({tuple(row.tolist()) for row, ok in zip(samples, valid) if ok}), "raw_path": str(path), "raw_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}; ledger["status"] = "completed_replication"; ledger.setdefault("completed_jobs", []).append(completed); ledger_path.write_text(json.dumps(ledger, indent=2) + "\n"); (OUT / "emulator_replication.json").write_text(json.dumps({"schema_version": 1, "target": TARGET, "selected_candidate": args.candidate_id, "identical_hugr": True, "retuning": False, "completed": completed}, indent=2) + "\n"); jobs.setdefault("completed_jobs", []).append(completed); jobs["submitted_jobs"] = ledger["submitted_jobs"]; jobs_path.write_text(json.dumps(jobs, indent=2) + "\n"); print(json.dumps(completed)); return 0


if __name__ == "__main__": raise SystemExit(main())
