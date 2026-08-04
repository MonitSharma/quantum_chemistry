"""Report the frozen finalist cost gate without creating a provider job."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

OUT = Path("results/budget_sqd_2fe2s")
TARGET = "Helios-1E"
HARD_CAP = 250.0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true", help="deprecated: execution is disabled")
    args = parser.parse_args()
    if args.execute:
        raise RuntimeError(
            "submission disabled: finalist validation is preserved as historical evidence; "
            "no new emulator or hardware job may be created by this task"
        )
    analysis = json.loads((OUT / "helios_1e_analysis.json").read_text(encoding="utf-8"))
    finalists = [row for row in analysis["prospective_finalist_scores"] if row["qualifies_for_validation"]]
    if len(finalists) > 2:
        finalists = sorted(finalists, key=lambda row: -row["prospective_score"])[:2]
    if not finalists:
        raise RuntimeError("no finalist passed the frozen discovery gate")
    ledger = json.loads((OUT / "emulator_budget_ledger.json").read_text(encoding="utf-8"))
    if ledger.get("cumulative_predicted_hqc", 0.0) + 70.0 + 35.0 > HARD_CAP:
        raise RuntimeError("finalist validation plus replication exceeds hard cap")
    print(json.dumps({"status": "costed_not_submitted", "finalists": finalists, "target": TARGET}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
