"""Report the frozen replication cost gate without creating a provider job."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

OUT = Path("results/budget_sqd_2fe2s")
TARGET = "Helios-1E"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate-id", default="generation_1_hf_mst")
    parser.add_argument("--execute", action="store_true", help="deprecated: execution is disabled")
    args = parser.parse_args()
    if args.execute:
        raise RuntimeError(
            "submission disabled: replication is preserved as historical evidence; "
            "no new emulator or hardware job may be created by this task"
        )
    jobs = json.loads((OUT / "helios_1e_jobs.json").read_text(encoding="utf-8"))
    record = next((row for row in jobs["candidates"] if row["candidate_id"] == args.candidate_id), None)
    if record is None:
        raise RuntimeError(f"candidate is not present in frozen jobs: {args.candidate_id}")
    ledger = json.loads((OUT / "emulator_budget_ledger.json").read_text(encoding="utf-8"))
    if ledger.get("cumulative_predicted_hqc", 0.0) + 35.0 > 250.0:
        raise RuntimeError("replication exceeds hard cap")
    cost = record["costs"]["100"]
    if cost["status"] != "ok" or cost["confidence"] < 95.0:
        raise RuntimeError("replication cost gate failed")
    print(json.dumps({"status": "costed_not_submitted", "candidate_id": args.candidate_id, "target": TARGET}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
