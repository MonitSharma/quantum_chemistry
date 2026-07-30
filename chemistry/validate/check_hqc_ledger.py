"""Fail-closed validation for the classical-first goal's HQC ledger.

The ledger remains a plain append-only CSV for auditability.  This checker does
not edit it; call it before every paid submission, optionally with the proposed
job cap, and append the planned row only after it passes.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

STARTING_BALANCE_HQC = 182_000.0
GOAL_LIMIT_HQC = 20_000.0
PRESERVED_BALANCE_HQC = 162_000.0
PER_JOB_LIMIT_HQC = 5_000.0


def number(row: dict[str, str], field: str) -> float:
    value = row.get(field, "").strip()
    return float(value) if value else 0.0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ledger",
        type=Path,
        default=Path("results/goal_execution/HQC_LEDGER.csv"),
    )
    parser.add_argument(
        "--proposed-cap",
        type=float,
        default=0.0,
        help="Maximum HQC of the next job; validates without modifying the ledger.",
    )
    args = parser.parse_args()

    if not args.ledger.is_file():
        raise RuntimeError(f"Ledger does not exist: {args.ledger}")
    if not 0.0 <= args.proposed_cap <= PER_JOB_LIMIT_HQC:
        raise RuntimeError(
            f"Proposed cap {args.proposed_cap} is outside [0,{PER_JOB_LIMIT_HQC}]"
        )

    with args.ledger.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    ids = [row["record_id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise RuntimeError("Duplicate record_id in HQC ledger")

    goal_rows = [row for row in rows if row["scope"] == "goal"]
    for row in goal_rows:
        predicted = number(row, "predicted_hqc")
        capped = number(row, "capped_hqc")
        actual = number(row, "actual_hqc")
        if predicted < 0 or capped < 0 or actual < 0:
            raise RuntimeError(f"Negative HQC value in {row['record_id']}")
        if predicted > capped:
            raise RuntimeError(f"Prediction exceeds cap in {row['record_id']}")
        if capped > PER_JOB_LIMIT_HQC:
            raise RuntimeError(f"Per-job cap exceeded in {row['record_id']}")
        if actual > capped:
            raise RuntimeError(f"Actual cost exceeds recorded cap in {row['record_id']}")

    completed_actual = sum(
        number(row, "actual_hqc")
        for row in goal_rows
        if row["status"] in {"completed", "failed", "failed_validation"}
    )
    unresolved_caps = sum(
        number(row, "capped_hqc")
        for row in goal_rows
        if row["status"] in {"planned", "submitting", "submitted", "running"}
    )
    committed = completed_actual + unresolved_caps + args.proposed_cap
    remaining = STARTING_BALANCE_HQC - committed
    passed = committed <= GOAL_LIMIT_HQC and remaining >= PRESERVED_BALANCE_HQC
    report = {
        "ledger": str(args.ledger.resolve()),
        "goal_rows": len(goal_rows),
        "completed_actual_hqc": completed_actual,
        "unresolved_caps_hqc": unresolved_caps,
        "proposed_cap_hqc": args.proposed_cap,
        "committed_if_submitted_hqc": committed,
        "goal_limit_hqc": GOAL_LIMIT_HQC,
        "remaining_if_submitted_hqc": remaining,
        "minimum_preserved_hqc": PRESERVED_BALANCE_HQC,
        "per_job_limit_hqc": PER_JOB_LIMIT_HQC,
        "passed": passed,
    }
    print(json.dumps(report, indent=2))
    if not passed:
        raise RuntimeError("Cumulative HQC budget gate failed")


if __name__ == "__main__":
    main()
