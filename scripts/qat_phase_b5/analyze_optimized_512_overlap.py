"""Compute overlap of frozen local B5 sample archives with guided Davidson support."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant

DAVIDSON_CSV = ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_state.csv"
OUT = ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_local_overlap.json"
EXPECTED_CSV_SHA256 = "1d9314c2c6e48fe82e45c932e8ca97f59d7156ec95ce7c19facad522f502a267"
HF = (1 << 15) - 1


def support() -> dict[tuple[int, int], float]:
    if hashlib.sha256(DAVIDSON_CSV.read_bytes()).hexdigest() != EXPECTED_CSV_SHA256:
        raise RuntimeError("optimized support hash mismatch")
    with DAVIDSON_CSV.open(newline="", encoding="utf-8") as handle:
        return {
            (bits_to_int(row["alpha"]), bits_to_int(row["beta"])): float(row["coefficient"]) ** 2
            for row in csv.DictReader(handle)
        }


def bits_to_int(bits: str) -> int:
    """Interpret the public CSV convention: orbital 0 is the first character."""
    return sum(1 << index for index, value in enumerate(bits) if value == "1")


def main() -> int:
    target = support()
    target_weight = sum(target.values())
    rows = []
    local_dir = ROOT / "results/qat_phase_b5_2fe2s/local_sampling"
    for json_path in sorted(local_dir.glob("correlated_sampler_*.json")):
        if json_path.name == "correlated_sampler_runtime_diagnostic.json":
            continue
        archive_path = json_path.with_suffix(".npz")
        if not archive_path.exists():
            continue
        payload = json.loads(json_path.read_text(encoding="utf-8"))
        with np.load(archive_path, allow_pickle=False) as archive:
            for candidate_id in archive.files:
                determinants = []
                for sample in archive[candidate_id].astype(bool):
                    determinant = Determinant.from_sqd_convention(sample)
                    determinants.append((determinant.alpha, determinant.beta))
                unique = set(determinants)
                hits = unique & set(target)
                rows.append({
                    "source_artifact": str(json_path.relative_to(ROOT)),
                    "raw_sample_archive": str(archive_path.relative_to(ROOT)),
                    "candidate": candidate_id,
                    "shots": len(determinants),
                    "unique_valid_determinants": len(unique),
                    "guided_support_hits_unique": len(hits),
                    "guided_support_weight_fraction": sum(target[key] for key in hits) / target_weight,
                    "guided_support_rank_counts": dict(Counter(str(min(((alpha ^ HF).bit_count() + (beta ^ HF).bit_count()) // 2, 4)) for alpha, beta in hits)),
                    "guided_support_mixed_spin_hits": sum(int(alpha != HF and beta != HF) for alpha, beta in hits),
                    "provider_calls": int(payload.get("provider_calls", 0)),
                    "new_emulator_hqc": int(payload.get("new_emulator_hqc", 0)),
                    "new_physical_hqc": int(payload.get("new_physical_hqc", 0)),
                })
    result = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_OPTIMIZED_DAVIDSON_SUPPORT_OVERLAP",
        "system": "2fe_2s_30e_20o",
        "support_source": str(DAVIDSON_CSV.relative_to(ROOT)),
        "support_source_sha256": EXPECTED_CSV_SHA256,
        "support_size": len(target),
        "support_coefficient_norm2": target_weight,
        "rows": rows,
        "provider_calls": 0,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
    }
    OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "rows": len(rows), "support_size": len(target)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
