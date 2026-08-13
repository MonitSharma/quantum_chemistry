"""Audit the public guided 512-determinant Davidson support state.

This is deliberately separate from the amplitude-ranked top-512 support and
from the unavailable full Davidson vector.  It is a public classical support
state with independently validated coefficients and energy.
"""
from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DAVIDSON = ROOT / "results/qat_phase_b5_2fe2s/davidson"
CSV_PATH = DAVIDSON / "optimized_512_state.csv"
VALIDATION_PATH = DAVIDSON / "optimized_512_validation.json"
MANIFEST_PATH = DAVIDSON / "optimized_512_support_manifest.json"
ANALYSIS_PATH = DAVIDSON / "optimized_512_support_analysis.json"
EXPECTED_CSV_SHA256 = "1d9314c2c6e48fe82e45c932e8ca97f59d7156ec95ce7c19facad522f502a267"
EXPECTED_FCIDUMP_SHA256 = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
SOURCE_COMMIT = "22c3ff682752f49159d8c1a9bc305507857ec20c"
NORB = 20
N_ELECTRONS = 15
HF = (1 << N_ELECTRONS) - 1


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bits_to_int(bits: str) -> int:
    if len(bits) != NORB or set(bits) - {"0", "1"} or bits.count("1") != N_ELECTRONS:
        raise ValueError(f"invalid occupation string: {bits!r}")
    return sum(1 << index for index, value in enumerate(bits) if value == "1")


def excitation_rank(alpha: int, beta: int) -> int:
    return ((alpha ^ HF).bit_count() + (beta ^ HF).bit_count()) // 2


def main() -> int:
    if sha256(CSV_PATH) != EXPECTED_CSV_SHA256:
        raise RuntimeError("optimized Davidson support CSV hash mismatch")
    validation = json.loads(VALIDATION_PATH.read_text(encoding="utf-8"))
    if validation.get("fcidump_sha256") != EXPECTED_FCIDUMP_SHA256:
        raise RuntimeError("optimized Davidson validation has the wrong FCIDUMP hash")
    if validation.get("wavefunction_sha256") != EXPECTED_CSV_SHA256:
        raise RuntimeError("optimized Davidson validation does not identify the support CSV")
    rows = []
    seen: set[tuple[int, int]] = set()
    with CSV_PATH.open(newline="", encoding="utf-8") as handle:
        for index, row in enumerate(csv.DictReader(handle), start=1):
            if set(row) != {"alpha", "beta", "coefficient"}:
                raise ValueError(f"unexpected columns at row {index}")
            alpha = bits_to_int(str(row["alpha"]))
            beta = bits_to_int(str(row["beta"]))
            key = (alpha, beta)
            if key in seen:
                raise ValueError(f"duplicate determinant at row {index}")
            seen.add(key)
            coefficient = float(row["coefficient"])
            rows.append({"alpha": alpha, "beta": beta, "coefficient": coefficient})
    if len(rows) != 512:
        raise ValueError(f"expected 512 rows, found {len(rows)}")
    total_weight = sum(row["coefficient"] ** 2 for row in rows)
    rank_counts = Counter(str(min(excitation_rank(row["alpha"], row["beta"]), 4)) for row in rows)
    rank_weights = Counter()
    for row in rows:
        rank_weights[str(min(excitation_rank(row["alpha"], row["beta"]), 4))] += row["coefficient"] ** 2
    mixed_weight = sum(row["coefficient"] ** 2 for row in rows if row["alpha"] != HF and row["beta"] != HF)
    keys = {(row["alpha"], row["beta"]) for row in rows}
    manifest = {
        "schema_version": 1,
        "status": "PUBLIC_DAVIDSON_OPTIMIZED_512_SUPPORT_IMPORTED",
        "system": "2fe_2s_30e_20o",
        "source_repository": "https://github.com/Osgood001/2fe2s-variational-benchmark",
        "source_commit": SOURCE_COMMIT,
        "source_url": f"https://raw.githubusercontent.com/Osgood001/2fe2s-variational-benchmark/{SOURCE_COMMIT}/data/optimized_512_state.csv",
        "source_csv_sha256": EXPECTED_CSV_SHA256,
        "source_csv_rows": len(rows),
        "canonical_fcidump_sha256": EXPECTED_FCIDUMP_SHA256,
        "support_kind": "public guided 512-determinant support with coefficients optimized within the support",
        "full_vector_available_locally": False,
        "full_vector_sha256_reported": "45e63bb63cd10e953260b6f5dabb8a1dda5518fbf5959002c23888dacb599945",
        "projected_energy_Eh": validation["energy_clean_room_slater_condon_eh"],
        "full_space_residual_Eh": validation["full_space_residual_eh"],
        "projected_residual_Eh": validation["projected_subspace_residual_eh"],
        "new_hqc": 0,
        "provider_calls": 0,
    }
    analysis = {
        "schema_version": 1,
        "status": "PUBLIC_DAVIDSON_OPTIMIZED_512_SUPPORT_ANALYSIS",
        "source_manifest": str(MANIFEST_PATH.relative_to(ROOT)),
        "support_size": len(rows),
        "optimized_support_coefficient_norm2": total_weight,
        "rank_counts": dict(sorted(rank_counts.items())),
        "rank_coefficient_weight_fraction_within_support": {
            rank: weight / total_weight for rank, weight in sorted(rank_weights.items())
        },
        "mixed_spin_coefficient_weight_fraction_within_support": mixed_weight / total_weight,
        "validation": validation,
        "interpretation": (
            "This guided support is a separate public classical reference. Its projected energy is variational within the 512-determinant support, "
            "but its nonzero full-space residual means it is not the full Davidson state or a QAT submission by itself."
        ),
        "new_hqc": 0,
        "provider_calls": 0,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    ANALYSIS_PATH.write_text(json.dumps(analysis, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": manifest["status"], "support_size": len(keys), "energy_Eh": manifest["projected_energy_Eh"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
