"""Restore monotone per-row cumulative HQC values after idempotent reanalysis."""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
LEDGER = CAMPAIGN / "hqc_ledger.json"
CSV_LEDGER = CAMPAIGN / "hqc_ledger.csv"


def main() -> None:
    payload = json.loads(LEDGER.read_text(encoding="utf-8"))
    running = 0.0
    for row in payload["rows"]:
        actual = row.get("actual_hqc")
        if actual not in (None, ""):
            running += float(actual)
        row["cumulative_actual_hqc"] = running
    payload["cumulative_actual_hqc"] = running
    LEDGER.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    fields = ["stage", "experiment_id", "device", "shots", "status", "predicted_hqc", "actual_hqc", "cumulative_actual_hqc", "scientific_gate", "gate_result", "job_id", "notes"]
    with CSV_LEDGER.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows({field: row.get(field) for field in fields} for row in payload["rows"])
    print(json.dumps({"status": "LEDGER_CUMULATIVES_REPAIRED", "cumulative_actual_hqc": running, "rows": len(payload["rows"])}))


if __name__ == "__main__":
    main()
