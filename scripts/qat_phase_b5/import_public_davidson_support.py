"""Import and audit the public Davidson top-512 support table.

The public reproduction does not publish the 1.79-GiB full CI vector in its
compact repository, but it does publish the amplitude-ranked 512-determinant
support after coefficient re-diagonalization.  This script keeps that partial
reference separate from the B4 selected-CI proxy and records enough
provenance to make the import reproducible.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import sys
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "results/qat_phase_b5_2fe2s/davidson"
SUPPORT_CSV = OUT_DIR / "top512_support_rediagonalized.csv"
MANIFEST = OUT_DIR / "public_davidson_support_manifest.json"
ANALYSIS = OUT_DIR / "top512_support_analysis.json"
TARGET = ROOT / "results/qat_phase_b4_2fe2s/target_manifold.json"

SOURCE_COMMIT = "22c3ff682752f49159d8c1a9bc305507857ec20c"
SOURCE_URL = (
    "https://raw.githubusercontent.com/Osgood001/2fe2s-variational-benchmark/"
    f"{SOURCE_COMMIT}/data/top512_support_rediagonalized.csv"
)
EXPECTED_CSV_SHA256 = "27f1f47cdfb626060762ccf575b8f99ac81fea0d8de234d89ef48cb56bb1e4a8"
EXPECTED_FCIDUMP_SHA256 = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
EXPECTED_FULL_VECTOR_SHA256 = "45e63bb63cd10e953260b6f5dabb8a1dda5518fbf5959002c23888dacb599945"
EXPECTED_FULL_SPACE_ENERGY_EH = -116.60560912042631
EXPECTED_RETAINED_NORM2 = 0.1913458718218829
NORB = 20
N_ALPHA = 15
N_BETA = 15
HF_ALPHA = (1 << N_ALPHA) - 1
HF_BETA = (1 << N_BETA) - 1


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def fetch_source() -> bytes:
    request = Request(SOURCE_URL, headers={"User-Agent": "budget-sqd-b5-audit/1"})
    with urlopen(request, timeout=30) as response:  # noqa: S310 - pinned public URL
        payload = response.read()
    observed = sha256_bytes(payload)
    if observed != EXPECTED_CSV_SHA256:
        raise RuntimeError(
            f"public Davidson support hash mismatch: expected {EXPECTED_CSV_SHA256}, got {observed}"
        )
    return payload


def bits_to_int(bits: str) -> int:
    if len(bits) != NORB or set(bits) - {"0", "1"}:
        raise ValueError(f"occupation string must contain exactly {NORB} binary characters: {bits!r}")
    if bits.count("1") != N_ALPHA:
        raise ValueError(f"occupation string has the wrong particle count: {bits!r}")
    # The public generator emits orbital 0 first, matching Determinant.to_bool_array.
    return sum((1 << orbital) for orbital, value in enumerate(bits) if value == "1")


def excitation_rank(alpha: int, beta: int) -> int:
    alpha_rank = (alpha ^ HF_ALPHA).bit_count() // 2
    beta_rank = (beta ^ HF_BETA).bit_count() // 2
    if (alpha ^ HF_ALPHA).bit_count() % 2 or (beta ^ HF_BETA).bit_count() % 2:
        raise ValueError("particle-conserving excitation rank is not integral")
    return alpha_rank + beta_rank


def parse_rows(payload: bytes) -> list[dict[str, object]]:
    rows = list(csv.DictReader(io.StringIO(payload.decode("utf-8"))))
    if len(rows) != 512:
        raise ValueError(f"expected 512 support rows, found {len(rows)}")
    result: list[dict[str, object]] = []
    seen: set[tuple[int, int]] = set()
    for index, row in enumerate(rows, start=1):
        if set(row) != {"alpha", "beta", "coefficient"}:
            raise ValueError(f"unexpected columns in public row {index}: {set(row)}")
        alpha_bits = str(row["alpha"])
        beta_bits = str(row["beta"])
        alpha = bits_to_int(alpha_bits)
        beta = bits_to_int(beta_bits)
        key = (alpha, beta)
        if key in seen:
            raise ValueError(f"duplicate determinant in public row {index}: {key}")
        seen.add(key)
        coefficient = float(str(row["coefficient"]))
        if not math.isfinite(coefficient):
            raise ValueError(f"non-finite coefficient in public row {index}")
        result.append(
            {
                "rank_in_public_table": index,
                "alpha_bits": alpha_bits,
                "beta_bits": beta_bits,
                "alpha": alpha,
                "beta": beta,
                "coefficient": coefficient,
                "absolute_coefficient": abs(coefficient),
                "coefficient_weight": coefficient * coefficient,
                "excitation_rank_from_hf": excitation_rank(alpha, beta),
                "mixed_spin_excitation": alpha != HF_ALPHA and beta != HF_BETA,
            }
        )
    return result


def b4_overlap(rows: list[dict[str, object]]) -> dict[str, object]:
    target_rows = json.loads(TARGET.read_text(encoding="utf-8"))["target_determinants"]
    target = {(int(row["alpha"]), int(row["beta"])): row for row in target_rows}
    hits = [row for row in rows if (int(row["alpha"]), int(row["beta"])) in target]
    proxy_total = sum(float(row["absolute_coefficient"]) ** 2 for row in target_rows)
    proxy_hit_mass = sum(float(target[(int(row["alpha"]), int(row["beta"]))]["absolute_coefficient"]) ** 2 for row in hits)
    return {
        "b4_proxy_size": len(target),
        "overlap_count": len(hits),
        "overlap_fraction_of_public_support": len(hits) / len(rows),
        "b4_proxy_coefficient_mass_fraction_in_overlap": proxy_hit_mass / proxy_total,
        "overlap_rank_counts": dict(Counter(str(row["excitation_rank_from_hf"]) for row in hits)),
        "overlap_mixed_spin_count": sum(bool(row["mixed_spin_excitation"]) for row in hits),
    }


def main() -> int:
    payload = fetch_source()
    rows = parse_rows(payload)
    total_weight = sum(float(row["coefficient_weight"]) for row in rows)
    rank_weight = Counter()
    rank_count = Counter()
    for row in rows:
        rank = min(int(row["excitation_rank_from_hf"]), 4)
        rank_count[str(rank)] += 1
        rank_weight[str(rank)] += float(row["coefficient_weight"])
    mixed_weight = sum(
        float(row["coefficient_weight"])
        for row in rows
        if bool(row["mixed_spin_excitation"])
    )
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SUPPORT_CSV.write_bytes(payload)
    manifest = {
        "schema_version": 1,
        "status": "PUBLIC_DAVIDSON_TOP512_SUPPORT_IMPORTED",
        "system": "2fe_2s_30e_20o",
        "source_repository": "https://github.com/Osgood001/2fe2s-variational-benchmark",
        "source_commit": SOURCE_COMMIT,
        "source_url": SOURCE_URL,
        "source_csv_sha256": sha256_bytes(payload),
        "source_csv_rows": len(rows),
        "canonical_fcidump_sha256": EXPECTED_FCIDUMP_SHA256,
        "full_vector_sha256_reported": EXPECTED_FULL_VECTOR_SHA256,
        "full_space_energy_Eh_reported": EXPECTED_FULL_SPACE_ENERGY_EH,
        "full_vector_available_locally": False,
        "support_kind": "amplitude-ranked top-512 support with coefficients re-diagonalized in that support",
        "reported_retained_norm2_before_support_coefficient_reoptimization": EXPECTED_RETAINED_NORM2,
        "orbital_string_convention": "orbital 0 first; matches repository Determinant.to_bool_array",
        "new_hqc": 0,
        "provider_calls": 0,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    analysis = {
        "schema_version": 1,
        "status": "PUBLIC_DAVIDSON_TOP512_SUPPORT_ANALYSIS",
        "source_manifest": str(MANIFEST.relative_to(ROOT)),
        "support_size": len(rows),
        "optimized_support_coefficient_norm2": total_weight,
        "rank_counts": dict(rank_count),
        "rank_coefficient_weight_fraction_within_rediagonalized_support": {
            rank: weight / total_weight for rank, weight in sorted(rank_weight.items())
        },
        "mixed_spin_coefficient_weight_fraction_within_rediagonalized_support": mixed_weight / total_weight,
        "b4_proxy_overlap": b4_overlap(rows),
        "interpretation": (
            "The coefficients are optimized within the public 512-determinant support. "
            "These weights describe the re-diagonalized support state, not the full Davidson "
            "coefficient distribution; they must not be merged with the B4 proxy mass metrics."
        ),
        "new_hqc": 0,
        "provider_calls": 0,
    }
    ANALYSIS.write_text(json.dumps(analysis, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": manifest["status"], "support_size": len(rows), "norm2": total_weight}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
