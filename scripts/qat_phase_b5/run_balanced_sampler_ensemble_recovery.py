"""Evaluate a balanced three-stratum measured-only sampler ensemble.

Each input contributes the same number of frozen measured rows.  The strata
are deliberately complementary local sampler families; this diagnostic tests
whether balanced support pooling helps the fixed-budget recovery.  No public,
DMRG, HF, or Hamiltonian-ranked determinant is added after ranking.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from scripts.qat_phase_b5.run_sampler_ensemble_recovery import recover
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NELEC = (15, 15)
NORB = 20
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/recovery/balanced_sampler_ensemble_recovery.json"
DEFAULT_SOURCES = [
    ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_best_10k.npz",
    ROOT / "results/qat_phase_b5_2fe2s/local_sampling/ccsd_seeded_double_sparse_J64_S0p6_10k.npz",
    ROOT / "results/qat_phase_b5_2fe2s/local_sampling/sampler_utility_optimization_g16_20k.npz",
]
DEFAULT_CANDIDATES = ["b5_cross_spin_jastrow_8_L1", "ccsd_double_sparse_J64_S0.6", "optimized"]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_prefix(path: Path, candidate: str, shots: int) -> tuple[np.ndarray, dict]:
    with np.load(path, allow_pickle=False) as archive:
        if candidate not in archive:
            raise KeyError(f"candidate {candidate!r} not in {list(archive.files)}")
        raw = np.asarray(archive[candidate], dtype=bool)
    if raw.ndim != 2 or raw.shape[1] != 40 or raw.shape[0] < shots:
        raise ValueError(f"source {path} candidate {candidate} has shape {raw.shape}, need at least {shots}x40")
    prefix = raw[:shots]
    canonical = np.asarray(
        [Determinant.from_sqd_convention(row).to_bool_array(NORB) for row in prefix],
        dtype=bool,
    )
    return canonical, {
        "path": str(path.relative_to(ROOT)),
        "sha256": sha256(path),
        "candidate": candidate,
        "available_shots": int(raw.shape[0]),
        "selected_shots": int(shots),
        "shape": list(prefix.shape),
        "prefix_policy": "deterministic first selected_shots rows from the frozen archive",
        "bit_convention": "SQD beta-MSB/alpha-MSB decoded to canonical alpha-low-bit/beta-low-bit",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots-per-source", type=int, default=5000)
    parser.add_argument("--source", action="append", type=Path)
    parser.add_argument("--candidate", action="append")
    parser.add_argument("--target", type=int, default=2500)
    parser.add_argument("--anchor-size", type=int, default=99)
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--coefficient-core", type=int, default=99)
    parser.add_argument("--max-iterations", type=int, default=8)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    sources = args.source or DEFAULT_SOURCES
    candidates = args.candidate or DEFAULT_CANDIDATES
    if len(sources) != len(candidates) or len(sources) < 2:
        parser.error("supply one candidate per source and at least two strata")
    if args.shots_per_source <= 0 or args.target <= 0 or args.anchor_size <= 0 or args.batch_size <= 0 or args.coefficient_core <= 0 or args.max_iterations <= 0:
        parser.error("shots, target, anchor, batch, core, and iteration values must be positive")
    if args.anchor_size > args.target:
        parser.error("anchor-size cannot exceed target")

    started = time.perf_counter()
    arrays: list[np.ndarray] = []
    source_records: list[dict] = []
    for raw_path, candidate in zip(sources, candidates):
        path = raw_path if raw_path.is_absolute() else ROOT / raw_path
        array, record = load_prefix(path, candidate, args.shots_per_source)
        arrays.append(array)
        source_records.append(record)
    combined = np.concatenate(arrays, axis=0)
    ordering, ranking = rank_quantum_samples(combined, nelec=NELEC)
    if len(ordering) < args.anchor_size:
        raise RuntimeError(f"combined measured support has only {len(ordering)} determinants; anchor requires {args.anchor_size}")
    h1e, eri, ecore = load_integrals()
    initial = ordering[: args.anchor_size]
    result = recover(
        initial,
        h1e,
        eri,
        ecore,
        args.target,
        method="EN_TOP_B",
        batch_size=args.batch_size,
        coefficient_core=args.coefficient_core,
        max_iterations=args.max_iterations,
    )

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, canonical_rows=combined.astype(np.uint8))
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_BALANCED_THREE_STRATUM_ENSEMBLE_RECOVERY",
        "system": "2fe_2s_30e_20o",
        "source_policy": "equal selected-shot allocation across frozen primary, CCSD-seeded sparse-double, and utility-optimized local sampler strata",
        "no_classical_support_injection": True,
        "shots_per_source": int(args.shots_per_source),
        "source_archives": source_records,
        "combined_shots": int(len(combined)),
        "combined_unique_valid_determinants": int(len(ordering)),
        "combined_ranking": ranking,
        "combined_canonical_archive": str(archive.relative_to(ROOT)),
        "anchor_size": int(args.anchor_size),
        "recovery_policy": "frequency-ranked measured union followed by EN_TOP_B connected singles/doubles recovery",
        "result": result,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": payload["status"],
        "combined_unique": payload["combined_unique_valid_determinants"],
        "energy_Eh": result["final_energy_Eh"],
        "residual": result["final_residual_norm"],
        "returned_basis": result["returned_basis_size"],
        "output": str(output.relative_to(ROOT)),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
