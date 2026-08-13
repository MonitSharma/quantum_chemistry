"""Add separate public-Davidson support metrics to completed local screens."""
from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CSV = ROOT / "results/qat_phase_b5_2fe2s/davidson/top512_support_rediagonalized.csv"
EXPECTED_CSV_SHA = "27f1f47cdfb626060762ccf575b8f99ac81fea0d8de234d89ef48cb56bb1e4a8"
HF = (1 << 15) - 1
ARTIFACTS = tuple(
    path for path in sorted((ROOT / "results/qat_phase_b5_2fe2s/local_sampling").glob("correlated_sampler_*.json"))
    if path.name != "correlated_sampler_runtime_diagnostic.json"
)


def bits_to_int(bits: str) -> int:
    return sum(1 << index for index, value in enumerate(bits) if value == "1")


def rank(alpha: int, beta: int) -> int:
    return ((alpha ^ HF).bit_count() + (beta ^ HF).bit_count()) // 2


def load_target() -> dict[tuple[int, int], float]:
    digest = hashlib.sha256(CSV.read_bytes()).hexdigest()
    if digest != EXPECTED_CSV_SHA:
        raise RuntimeError(f"Davidson support hash mismatch: {digest}")
    with CSV.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 512:
        raise RuntimeError(f"expected 512 Davidson support rows, got {len(rows)}")
    return {
        (bits_to_int(row["alpha"]), bits_to_int(row["beta"])): float(row["coefficient"]) ** 2
        for row in rows
    }


def main() -> int:
    target = load_target()
    for artifact in ARTIFACTS:
        sample_path = artifact.with_suffix(".npz")
        samples = np.load(sample_path, allow_pickle=False)
        payload = json.loads(artifact.read_text(encoding="utf-8"))
        by_id = {row["candidate"]["candidate_id"]: row for row in payload["results"]}
        for candidate_id in samples.files:
            rows = samples[candidate_id].astype(bool)
            determinants = []
            for row in rows:
                # SQD row convention is beta-MSB then alpha-MSB.
                beta = int("".join("1" if bit else "0" for bit in row[:20]), 2)
                alpha = int("".join("1" if bit else "0" for bit in row[20:]), 2)
                determinants.append((alpha, beta))
            unique = set(determinants)
            hits = unique & set(target)
            hit_weights = sum(target[key] for key in hits)
            row = by_id[candidate_id]
            row["davidson_top512_support"] = {
                "support_size": 512,
                "target_hits_unique": len(hits),
                "target_coefficient_weight_fraction_within_rediagonalized_support": hit_weights,
                "rank_counts_in_unique_hits": dict(Counter(str(rank(*key)) for key in hits)),
                "mixed_spin_hits": sum(int(key[0] != HF and key[1] != HF) for key in hits),
                "interpretation": "Separate public Davidson top-512 support; not full-vector overlap or B4 proxy mass.",
            }
        payload["davidson_support_analysis"] = {
            "source": "results/qat_phase_b5_2fe2s/davidson/top512_support_rediagonalized.csv",
            "source_sha256": EXPECTED_CSV_SHA,
            "support_size": 512,
            "weights_normalized_within_support": True,
        }
        artifact.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": "DAVIDSON_SUPPORT_METRICS_ADDED"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
