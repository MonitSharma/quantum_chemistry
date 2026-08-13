#!/usr/bin/env python3
"""Audit frozen historical SQD streams without adding quantum jobs."""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.fixed_budget import rank_quantum_samples

MANIFEST = ROOT / "results/qat_phase_b3_2fe2s/emulator_existing/EXISTING_EMULATOR_MANIFEST.json"
OUT = ROOT / "results/qat_phase_b4_2fe2s/sampler_audit.json"


def audit_row(row: dict) -> dict:
    path = ROOT / row["sample_path"]
    with np.load(path, allow_pickle=False) as data:
        array = np.asarray(data[row.get("array_key", "samples")], dtype=np.uint8)
    ordering, meta = rank_quantum_samples(array)
    rank_counts = Counter()
    from chemistry.budget_sqd.determinants import get_hf_determinant
    hf = get_hf_determinant(15, 15)
    for det in ordering:
        rank_counts[str(det.excitation_rank(hf))] += meta["frequency"][f"{det.alpha}:{det.beta}"]
    return {
        "candidate_id": row.get("candidate_id"),
        "variant_id": row.get("variant_id"),
        "source_manifest": row.get("source_manifest"),
        "sample_path": row["sample_path"],
        "shots": int(array.shape[0]),
        "bits_per_shot": int(array.shape[1]),
        "valid_shots": meta["valid_shots"],
        "invalid_shots": meta["invalid_shots"],
        "particle_valid_rate": meta["particle_valid_rate"],
        "unique_valid_determinants": len(ordering),
        "hf_observed": hf in ordering,
        "excitation_rank_shot_distribution": dict(sorted(rank_counts.items(), key=lambda item: int(item[0]))),
        "support_ordering_rule": meta["frequency_ordering"],
    }


def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows = [audit_row(row) for row in manifest["rows"] if row.get("sample_path")]
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[row["candidate_id"]].append(row)
    group_summary = {}
    for label, values in sorted(grouped.items()):
        group_summary[label] = {
            "streams": len(values),
            "mean_particle_valid_rate": float(np.mean([v["particle_valid_rate"] for v in values])),
            "mean_unique_valid_determinants": float(np.mean([v["unique_valid_determinants"] for v in values])),
            "min_unique_valid_determinants": min(v["unique_valid_determinants"] for v in values),
            "max_unique_valid_determinants": max(v["unique_valid_determinants"] for v in values),
        }
    payload = {
        "schema_version": 1,
        "phase": "B4_MATURE_BACKEND_CALIBRATION",
        "scope": "historical_emulator_only_frozen_streams",
        "source_manifest": str(MANIFEST.relative_to(ROOT)),
        "rows": rows,
        "group_summary": group_summary,
        "interpretation": "The current fixed-budget ranker is deterministic and frequency-first, but the frozen streams have small valid unique support relative to production K. Any future quantum smoke must report support shortfall explicitly and must not silently pad or replace the measured support.",
        "new_hqc": 0,
        "new_physical_jobs": 0,
        "provider_calls": 0,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"streams": len(rows), "groups": sorted(group_summary)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
