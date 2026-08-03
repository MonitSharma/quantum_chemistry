"""Attach provider job statuses/costs to the emulator ledger."""
from __future__ import annotations
import json
from pathlib import Path


def main() -> int:
    path = Path("results/budget_sqd_2fe2s/emulator_budget_ledger.json"); ledger = json.loads(path.read_text(encoding="utf-8")); import qnexus as qnx
    for event in ledger.get("events", []):
        if event.get("status") == "error": continue
        try:
            job = qnx.jobs.get(id=event["job_ref"]); status = qnx.jobs.status(job); value = float(getattr(status, "cost", 0.0) or 0.0); event.update({"status": "completed" if str(getattr(status, "status", "")) in {"JobStatusEnum.COMPLETED", "COMPLETED"} else event.get("status"), "provider_status": getattr(status, "status", None).value if getattr(status, "status", None) else None, "actual_hqc": value})
        except Exception as exc:
            event["status_lookup_error"] = f"{type(exc).__name__}: {exc}"
    ledger["status"] = "completed_replication"; path.write_text(json.dumps(ledger, indent=2, default=str) + "\n"); print(json.dumps({"events": len(ledger.get("events", [])), "status": ledger["status"], "cumulative_predicted_hqc": ledger.get("cumulative_predicted_hqc")})); return 0


if __name__ == "__main__": raise SystemExit(main())
