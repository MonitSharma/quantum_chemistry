"""Build one deterministic rank/spin-matched random C2 anchor control."""
from __future__ import annotations

import argparse
import itertools
import json
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.qat_phase_b7.b7_common import (
    ANCHOR_SIZE, B6_K10_MANIFEST, NELEC, NORB, canonical_sha256, determinant_dict,
    determinants_from_manifest, excitation_key, overlap_metrics, rank_summary, sha256_path,
)
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash


def spin_rank_pools(base: int, norb: int = NORB) -> dict[int, list[int]]:
    occupied = [index for index in range(norb) if base & (1 << index)]
    virtual = [index for index in range(norb) if not (base & (1 << index))]
    pools: dict[int, list[int]] = {}
    for rank in range(min(len(occupied), len(virtual)) + 1):
        values = []
        for removed in itertools.combinations(occupied, rank):
            for added in itertools.combinations(virtual, rank):
                value = base
                for index in removed:
                    value &= ~(1 << index)
                for index in added:
                    value |= 1 << index
                values.append(value)
        pools[rank] = sorted(values)
    return pools


def build_control(seed: int, g128_anchor: list[Determinant]) -> list[Determinant]:
    hf = get_hf_determinant(*NELEC)
    strata: dict[tuple, int] = {}
    for det in g128_anchor:
        key = excitation_key(det, hf)
        strata[key] = strata.get(key, 0) + 1
    alpha_pools = spin_rank_pools(hf.alpha)
    beta_pools = spin_rank_pools(hf.beta)
    rng = np.random.default_rng(seed)
    result: list[Determinant] = []
    for key in sorted(strata):
        count = strata[key]
        alpha_rank, beta_rank = key[1], key[2]
        alpha_values = alpha_pools[alpha_rank]
        beta_values = beta_pools[beta_rank]
        total = len(alpha_values) * len(beta_values)
        if count > total:
            raise RuntimeError(f"stratum {key} requests {count} determinants but has only {total}")
        selected = rng.choice(total, size=count, replace=False)
        for flat in selected.tolist():
            result.append(Determinant(alpha_values[flat // len(beta_values)], beta_values[flat % len(beta_values)]))
    if len(result) != ANCHOR_SIZE or len(set(result)) != ANCHOR_SIZE:
        raise RuntimeError("random control failed anchor count or uniqueness invariant")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--archive-output", type=Path, required=True)
    args = parser.parse_args()
    if args.seed < 0:
        parser.error("seed must be non-negative")
    output_path = (args.output if args.output.is_absolute() else ROOT / args.output).resolve()
    archive_output = (args.archive_output if args.archive_output.is_absolute() else ROOT / args.archive_output).resolve()
    g128 = determinants_from_manifest(B6_K10_MANIFEST)[:ANCHOR_SIZE]
    anchors = build_control(args.seed, g128)
    hf = get_hf_determinant(*NELEC)
    archive_name = f"C2_RANK_SPIN_MATCHED_RANDOM_seed{args.seed}"
    samples = np.asarray([det.to_sqd_convention(NORB) for det in anchors], dtype=np.uint8)
    archive_output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(archive_output, **{archive_name: samples})
    source = {"b6_k10_manifest": str(B6_K10_MANIFEST.relative_to(B6_K10_MANIFEST.parents[3])), "b6_k10_manifest_sha256": sha256_path(B6_K10_MANIFEST), "seed": args.seed, "stratification": "(total excitation rank, alpha excitation rank, beta excitation rank, mixed-spin, n_alpha, n_beta)", "stratum_counts": {"|".join(map(str, key)): count for key, count in sorted(((excitation_key(det, hf), 0) for det in g128), key=lambda item: item[0])}}
    source["stratum_counts"] = {"|".join(map(str, key)): sum(excitation_key(det, hf) == key for det in g128) for key in sorted({excitation_key(det, hf) for det in g128})}
    payload = {
        "schema_version": 1, "status": "B7_C2_RANDOM_ANCHOR_READY", "control": "C2_RANK_SPIN_MATCHED_RANDOM", "seed": args.seed,
        "system": "2fe_2s_30e_20o", "canonical_fcidump_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
        "anchor_size": ANCHOR_SIZE, "target_size": 10000, "batch_size": 1000, "coefficient_core": 1000, "method": "EN_TOP_B", "workers_policy": "server-controlled; deterministic merge/order",
        "initial_anchor_hash": ordered_determinant_hash(anchors), "g128_anchor_hash": ordered_determinant_hash(g128), "determinants": [determinant_dict(det) for det in anchors],
        "rank_summary": rank_summary(anchors, hf), "source_provenance": source, "source_proposal_hash": canonical_sha256([determinant_dict(det) for det in anchors]),
        "overlap_against_c0_g128": overlap_metrics(anchors, g128, hf), "archive": str(archive_output.relative_to(ROOT)), "archive_candidate": archive_name, "archive_sha256": sha256_path(archive_output),
        "initial_proposal_cost": {"status": "external frozen random-anchor construction", "candidate_evaluations": None},
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip(), "environment": {"python": platform.python_version()},
        "provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
