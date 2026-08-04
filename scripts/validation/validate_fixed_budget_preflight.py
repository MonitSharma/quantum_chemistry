"""Fail-closed zero-HQC validation of corrected fixed-budget evidence."""
from __future__ import annotations
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.fixed_budget import validate_fixed_budget_row

OUT = ROOT / "results" / "budget_sqd_2fe2s"

def main():
    payload = json.loads((OUT / "fixed_budget_quantum_reanalysis.json").read_text(encoding="utf-8"))
    errors = []
    for row in payload["rows"]:
        if row.get("primary_valid") is True:
            try: validate_fixed_budget_row(row)
            except Exception as exc: errors.append(f"{row.get('independent_job_label')}:{row.get('anchor_family')}:{row.get('K')}:{row.get('r')}: {exc}")
            if row.get("frequency_ordering") not in (None, "frequency_descending,first_seen_ascending,alpha_ascending,beta_ascending"):
                errors.append("invalid quantum ordering")
    result = {"schema_version": 1, "status": "pass" if not errors else "fail", "errors": errors, "rows": len(payload["rows"]), "primary_valid_rows": sum(row.get("primary_valid") is True for row in payload["rows"]), "new_jobs_submitted": 0}
    (OUT / "fixed_budget_preflight.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2)); return 0 if not errors else 1
if __name__ == "__main__": raise SystemExit(main())
