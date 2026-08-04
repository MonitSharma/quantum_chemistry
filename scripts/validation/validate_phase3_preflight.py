"""Fail-closed preflight for explicitly authorized phase-three work."""
from __future__ import annotations
import json
from pathlib import Path
import subprocess, sys
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.phase3_protocol import HARD_CAP_HQC, TARGET, load_authorization, verify_ancestry

OUT = ROOT / "results" / "budget_sqd_2fe2s"
def main():
    auth = load_authorization(); verify_ancestry()
    fixed = subprocess.run([sys.executable, "scripts/validation/validate_fixed_budget_preflight.py"], capture_output=True, text=True, check=False)
    ledger_path = OUT / "emulator_budget_ledger_phase3.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.is_file() else {"target": TARGET, "physical_jobs_submitted": 0, "cumulative_predicted_hqc": 0.0, "jobs": []}
    errors = []
    if fixed.returncode: errors.append("fixed-budget preflight failed")
    if ledger.get("target") != TARGET: errors.append("phase-three target is not Helios-1E")
    if ledger.get("physical_jobs_submitted", 0) != 0: errors.append("physical job recorded")
    if float(ledger.get("cumulative_predicted_hqc", 0.0)) > HARD_CAP_HQC: errors.append("phase-three cap exceeded")
    result = {"schema_version": 1, "target": auth["target"], "physical_execution_allowed": auth["physical_execution_allowed"], "status": "pass" if not errors else "fail", "errors": errors, "fixed_budget_preflight": fixed.stdout[-2000:], "provider_jobs_submitted": int(ledger.get("submitted_jobs", 0))}
    (OUT / "phase3_preflight.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2)); return 0 if not errors else 1
if __name__ == "__main__": raise SystemExit(main())
