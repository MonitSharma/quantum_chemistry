"""Compare deterministic recovery orderings using only measured support.

This is a zero-HQC recovery diagnostic.  Every determinant in every ordering
comes from the frozen 10,000-shot archive; no public Davidson determinant and
no Hamiltonian score is used to construct a basis.  The frequency ordering is
the primary frozen ordering.  The two balanced orderings are deliberately
labelled diagnostics because they test whether the K=500 bottleneck is caused
by recovery order rather than by missing measured support.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from collections import deque
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash, rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NELEC = (15, 15)
NORB = 20
DEFAULT_SAMPLES = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_best_10k.npz"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/recovery/measured_recovery_ordering_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_ordering(path: Path, candidate: str | None) -> tuple[list[Determinant], dict]:
    with np.load(path, allow_pickle=False) as archive:
        names = list(archive.files)
        if candidate is None:
            if len(names) != 1:
                raise ValueError(f"candidate required for archive {names}")
            candidate = names[0]
        samples = np.asarray(archive[candidate], dtype=bool)
    canonical = np.asarray(
        [Determinant.from_sqd_convention(row).to_bool_array(NORB) for row in samples],
        dtype=bool,
    )
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC)
    return ordering, {
        "candidate": candidate,
        "shots": int(len(samples)),
        "sample_shape": list(samples.shape),
        "sample_sha256": sha256(path),
        "ranking": ranking,
        "decoder": "SQD convention decoded to canonical alpha-low-bit/beta-low-bit before frequency ranking",
    }


def rank_of(det: Determinant, hf: Determinant) -> int:
    return int(det.excitation_rank(hf))


def mixed_spin_class(det: Determinant, hf: Determinant) -> str:
    alpha_changed = det.alpha != hf.alpha
    beta_changed = det.beta != hf.beta
    if alpha_changed and beta_changed:
        return "both_spin_blocks_changed"
    if alpha_changed or beta_changed:
        return "one_spin_block_changed"
    return "hf"


def round_robin(buckets: dict[str, list[Determinant]], target: int, labels: list[str]) -> list[Determinant]:
    queues = {label: deque(buckets.get(label, [])) for label in labels}
    selected: list[Determinant] = []
    while len(selected) < target:
        progressed = False
        for label in labels:
            if queues[label]:
                selected.append(queues[label].popleft())
                progressed = True
                if len(selected) == target:
                    break
        if not progressed:
            break
    return selected


def build_orderings(ordering: list[Determinant], target: int, hf: Determinant) -> dict[str, list[Determinant]]:
    if len(ordering) < target:
        raise ValueError(f"measured support has {len(ordering)} unique determinants, need {target}")
    rank_buckets: dict[str, list[Determinant]] = {str(rank): [] for rank in range(5)}
    spin_buckets: dict[str, list[Determinant]] = {
        "both_spin_blocks_changed": [],
        "one_spin_block_changed": [],
        "hf": [],
    }
    for det in ordering:
        rank_buckets.setdefault(str(rank_of(det, hf)), []).append(det)
        spin_buckets[mixed_spin_class(det, hf)].append(det)
    return {
        "frequency_top_k": ordering[:target],
        "excitation_rank_round_robin": round_robin(rank_buckets, target, [str(rank) for rank in range(5)]),
        "spin_sector_round_robin": round_robin(
            spin_buckets, target,
            ["both_spin_blocks_changed", "one_spin_block_changed", "hf"],
        ),
    }


def analyze_ordering(name: str, dets: list[Determinant], h1e, eri, ecore, target: int) -> dict:
    started = time.perf_counter()
    result = solve_exact_joint_subspace(dets, h1e, eri, ecore, NELEC)
    hf = get_hf_determinant(*NELEC)
    rank_counts: dict[str, int] = {}
    spin_counts: dict[str, int] = {}
    for det in dets:
        rank_key = str(rank_of(det, hf))
        spin_key = mixed_spin_class(det, hf)
        rank_counts[rank_key] = rank_counts.get(rank_key, 0) + 1
        spin_counts[spin_key] = spin_counts.get(spin_key, 0) + 1
    return {
        "ordering": name,
        "target_size": target,
        "returned_basis_size": len(dets),
        "status": "RECOVERED" if len(dets) == target else "SUPPORT_SHORTFALL",
        "energy_Eh": float(result.variational_energy),
        "residual_norm": float(result.residual_norm),
        "converged": bool(result.converged),
        "rank_counts": rank_counts,
        "spin_class_counts": spin_counts,
        "basis_hash_ordered": ordered_determinant_hash(dets),
        "wall_time_s": time.perf_counter() - started,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    parser.add_argument("--candidate", default=None)
    parser.add_argument("--target-size", type=int, default=500)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.target_size <= 0:
        parser.error("target-size must be positive")
    samples = args.samples if args.samples.is_absolute() else ROOT / args.samples
    output = args.output if args.output.is_absolute() else ROOT / args.output
    ordering, metadata = load_ordering(samples, args.candidate)
    hf = get_hf_determinant(*NELEC)
    orderings = build_orderings(ordering, args.target_size, hf)
    h1e, eri, ecore = load_integrals()
    results = [
        analyze_ordering(name, dets, h1e, eri, ecore, args.target_size)
        for name, dets in orderings.items()
    ]
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_MEASURED_SUPPORT_RECOVERY_ORDERING_DIAGNOSTIC",
        "system": "2fe_2s_30e_20o",
        "hamiltonian_source": "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump",
        "sample_source": str(samples.relative_to(ROOT)),
        "sample_metadata": metadata,
        "target_size": args.target_size,
        "proposal_policy": "all determinants are drawn from the frozen measured archive; no public Davidson support is appended",
        "recovery_policy": "compare frozen frequency ordering with deterministic measured-only rank and spin-sector round-robin orderings",
        "interpretation": "diagnostic only; balanced orderings were not predeclared primary quantum proposals and cannot by themselves establish QAT",
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "results": results,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    best = min(results, key=lambda row: row["energy_Eh"])
    print(json.dumps({"status": payload["status"], "best": {key: best[key] for key in ("ordering", "energy_Eh", "residual_norm")}, "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
