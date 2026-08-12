#!/usr/bin/env python3
"""Inventory reusable historical emulator data without submitting jobs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HIST = ROOT / "results" / "budget_sqd_2fe2s"
OUT = ROOT / "results" / "qat_phase_b3_2fe2s" / "emulator_existing"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def count_jobs(name: str, key: str) -> dict:
    payload = json.loads((HIST / name).read_text(encoding="utf-8"))
    rows = payload[key]
    completed = sum(str(row.get("status", row.get("state", ""))).lower() in {"completed", "complete", "success", "succeeded"} for row in rows)
    failed = sum(str(row.get("status", row.get("state", ""))).lower() in {"failed", "error", "cancelled"} for row in rows)
    return {"manifest": str((HIST / name).relative_to(ROOT)), "rows": len(rows), "completed_or_success": completed, "failed_or_error": failed}


def main() -> int:
    completed_arrays = []
    for directory in ("helios_1e_raw_samples", "helios_1e_phase2_raw_samples", "helios_1e_phase3_raw_samples"):
        for path in sorted((HIST / directory).glob("*.npz")):
            completed_arrays.append({"stratum": directory, "path": str(path.relative_to(ROOT)), "sha256": sha256(path), "bytes": path.stat().st_size})
    payload = {
        "schema_version": 1,
        "scope": "historical_reanalysis_only",
        "physical_execute_count": 0,
        "new_emulator_job_count": 0,
        "reusable_completed_npz_count": len(completed_arrays),
        "completed_arrays": completed_arrays,
        "job_manifests": [
            count_jobs("helios_1e_jobs.json", "completed_jobs"),
            count_jobs("helios_1e_phase2_jobs.json", "jobs"),
            count_jobs("helios_1e_phase3_jobs.json", "jobs"),
        ],
        "separation_rule": "Helios-1E emulator strata are not pooled with physical H2-1 observations.",
        "failed_jobs_are_not_negative_observations": True,
        "source_hash_manifests": [
            str((HIST / "REPRODUCIBILITY_MANIFEST.json").relative_to(ROOT)),
            str((HIST / "emulator_budget_ledger_phase2.json").relative_to(ROOT)),
            str((HIST / "emulator_budget_ledger_phase3.json").relative_to(ROOT)),
        ],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "existing_emulator_reanalysis.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"reusable_completed_npz_count": len(completed_arrays), "new_emulator_job_count": 0}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
