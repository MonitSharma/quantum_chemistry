"""Recover and persist a completed Helios-1E result after runner interruption."""
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from scripts.validation.run_helios_1e_campaign import _rows_from_qsys


def main() -> int:
    parser = argparse.ArgumentParser(); parser.add_argument("--job-id", required=True); parser.add_argument("--candidate-id", required=True); parser.add_argument("--shots", type=int, default=100)
    args = parser.parse_args(); import qnexus as qnx
    job = qnx.jobs.get(id=args.job_id); qnx.jobs.wait_for(job); result = qnx.jobs.results(job)[0].download_result(); rows = _rows_from_qsys(result)
    out = Path("results/budget_sqd_2fe2s/helios_1e_raw_samples"); out.mkdir(parents=True, exist_ok=True); path = out / f"{args.candidate_id}_finalist_validation_{args.shots}_shots.npz"; np.savez_compressed(path, samples=rows)
    valid = [sum(int(x) for x in row[:20]) == 15 and sum(int(x) for x in row[20:]) == 15 for row in rows]
    record = {"label": "finalist_validation", "candidate_id": args.candidate_id, "shots": args.shots, "job_ref": args.job_id, "observed_shots": len(rows), "particle_valid_rate": sum(valid) / max(len(valid), 1), "unique_valid": len({tuple(row.tolist()) for row, ok in zip(rows, valid) if ok}), "raw_path": str(path), "raw_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    jobs_path = Path("results/budget_sqd_2fe2s/helios_1e_jobs.json"); payload = json.loads(jobs_path.read_text(encoding="utf-8")); payload.setdefault("completed_jobs", []).append(record); payload["submitted_jobs"] = max(int(payload.get("submitted_jobs", 0)), 4); jobs_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record)); return 0


if __name__ == "__main__": raise SystemExit(main())
