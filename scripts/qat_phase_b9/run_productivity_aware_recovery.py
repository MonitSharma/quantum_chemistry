"""B9 primary: C5 source with a frozen B8 productivity-protected parent core."""
from __future__ import annotations

import csv
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.dynamic_sci import records_to_dict
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
from scripts.qat_phase_b2.run_phase_b2 import load_integrals
from scripts.qat_phase_b5.run_higher_rank_recovery_screen import rank_summary
from scripts.qat_phase_b5.run_incremental_higher_rank_recovery import run_recovery

SOURCE = ROOT / "results/qat_phase_b7_2fe2s/server_results/C5_DICE_TRAINING_ATTRIBUTION_seed0_determinants.json"
PRODUCTIVITY = ROOT / "results/qat_phase_b8_2fe2s/B8_PRODUCTIVE_PARENTS.csv"
OUT = ROOT / "results/qat_phase_b9_2fe2s/B9_C5_PRODUCTIVITY_AWARE_K10.json"
CHECKPOINT = ROOT / "results/qat_phase_b9_2fe2s/B9_C5_PRODUCTIVITY_AWARE_K10.checkpoint.json"
PROTECTED_COUNT = 100


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_determinants(path: Path) -> list[Determinant]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [Determinant(int(x["alpha"]), int(x["beta"])) for x in payload["determinants"]]


def protected_indices() -> list[int]:
    rows = []
    with PRODUCTIVITY.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["source"] == "C5" and int(row["source_index"]) != 0:
                rows.append(row)
    rows.sort(key=lambda row: (-float(row["sum_PT2_like_external"]), int(row["source_index"])))
    return [int(row["source_index"]) for row in rows[:PROTECTED_COUNT]]


def main() -> int:
    anchor = load_determinants(SOURCE)[:500]
    protected = protected_indices()
    h1e, eri, ecore = load_integrals()
    started = time.perf_counter()
    provenance = {
        "schema_version": 1,
        "algorithm": "C5_PRODUCTIVITY_AWARE_PROTECTED_PARENT_MR_CIPSI",
        "source_manifest": str(SOURCE.relative_to(ROOT)),
        "source_manifest_sha256": sha256(SOURCE),
        "productivity_artifact": str(PRODUCTIVITY.relative_to(ROOT)),
        "productivity_artifact_sha256": sha256(PRODUCTIVITY),
        "protected_parent_count": PROTECTED_COUNT,
        "protected_parent_indices": protected,
        "protected_metric": "B8 source-space non-HF sum_PT2_like_external descending, source_index ascending tie-break",
        "anchor_size": 500,
        "target_size": 10000,
        "batch_size": 1000,
        "coefficient_core": 1000,
        "method": "EN_TOP_B",
        "workers": 1,
        "provider_calls": 0,
        "emulator_hqc": 0,
        "physical_hqc": 0,
    }
    dets, records, energy, residual, metrics = run_recovery(
        anchor, h1e, eri, ecore, method="EN_TOP_B", target_size=10000,
        batch_size=1000, coefficient_core=1000, max_iterations=12, workers=1,
        checkpoint=CHECKPOINT, checkpoint_provenance=provenance,
        protected_parent_indices=protected,
    )
    manifest = OUT.with_name(OUT.stem + "_determinants.json")
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps({
        "schema_version": 1, "status": "B9_PRODUCTIVITY_AWARE_DETERMINANT_MANIFEST",
        "determinant_count": len(dets), "determinants": [{"alpha": int(d.alpha), "beta": int(d.beta)} for d in dets],
        "basis_hash_ordered": ordered_determinant_hash(dets), "source_manifest": str(SOURCE.relative_to(ROOT)),
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    payload = {
        "schema_version": 1, "status": "B9_PRODUCTIVITY_AWARE_K10_COMPLETE", "system": "2fe_2s_30e_20o",
        "algorithm": provenance, "final_energy_Eh": energy, "final_residual_norm": residual,
        "returned_basis_size": len(dets), "basis_hash_ordered": ordered_determinant_hash(dets),
        "determinant_manifest": str(manifest.relative_to(ROOT)), "determinant_manifest_sha256": sha256(manifest),
        "iteration_metrics": metrics, "records": records_to_dict(records),
        "rank_summary": rank_summary(dets, get_hf_determinant(15, 15)),
        "provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0,
        "wall_time_s": time.perf_counter() - started, "python": platform.python_version(),
    }
    OUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "energy_Eh": energy, "residual": residual, "wall_time_s": payload["wall_time_s"]}, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
