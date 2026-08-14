"""Compare measured-only anchor policies for higher-rank recovery.

This is a zero-HQC recovery diagnostic.  Every initial determinant is taken
from the frozen measured archive.  The recovery operator and scoring policy
are held fixed; only the 99-determinant measured anchor is changed.  The
farthest-point policy uses excitation-rank/spin strata and determinant
bitstring distance for diversity, never Hamiltonian scores or external target
support.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from collections import Counter, defaultdict, deque
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
from scripts.qat_phase_b5.run_higher_rank_recovery_screen import load_ordering
from scripts.qat_phase_b5.run_incremental_higher_rank_recovery import (
    run_recovery,
    rank_summary,
)
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NELEC = (15, 15)
NORB = 20
DEFAULT_SAMPLES = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_best_10k.npz"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/recovery/diverse_anchor_recovery_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def rank_class(det: Determinant, hf: Determinant) -> str:
    return str(min(int(det.excitation_rank(hf)), 4))


def spin_class(det: Determinant, hf: Determinant) -> str:
    alpha_changed = det.alpha != hf.alpha
    beta_changed = det.beta != hf.beta
    if alpha_changed and beta_changed:
        return "both_spin_blocks_changed"
    if alpha_changed or beta_changed:
        return "one_spin_block_changed"
    return "hf"


def strata_key(det: Determinant, hf: Determinant) -> tuple[str, str]:
    return rank_class(det, hf), spin_class(det, hf)


def bit_distance(left: Determinant, right: Determinant) -> int:
    """Return the number of changed spin-orbital occupations."""
    return (left.alpha ^ right.alpha).bit_count() + (left.beta ^ right.beta).bit_count()


def rank_spin_round_robin(ordering: list[Determinant], target: int, hf: Determinant) -> list[Determinant]:
    """Select measured support cyclically across available rank/spin strata."""
    buckets: dict[tuple[str, str], deque[Determinant]] = defaultdict(deque)
    for det in ordering:
        buckets[strata_key(det, hf)].append(det)
    labels = [(str(rank), spin) for rank in range(5) for spin in (
        "both_spin_blocks_changed", "one_spin_block_changed", "hf"
    )]
    selected: list[Determinant] = []
    while len(selected) < target:
        progressed = False
        for label in labels:
            if buckets[label]:
                selected.append(buckets[label].popleft())
                progressed = True
                if len(selected) == target:
                    break
        if not progressed:
            break
    return selected


def diverse_farthest(ordering: list[Determinant], target: int, hf: Determinant) -> list[Determinant]:
    """Greedily diversify measured support while balancing rank/spin strata.

    The first determinant is the empirical-frequency leader.  Thereafter the
    least represented available stratum is preferred; within tied strata the
    candidate maximizing its minimum bitstring distance to the selected set is
    chosen, with frozen frequency order as the final tie-break.  This policy
    uses only measured support metadata and occupation strings.
    """
    if not ordering or target <= 0:
        return []
    if target > len(ordering):
        raise ValueError("target exceeds measured support")
    selected = [ordering[0]]
    selected_set = {ordering[0]}
    selected_strata = Counter([strata_key(ordering[0], hf)])
    remaining = ordering[1:]
    while len(selected) < target and remaining:
        available = Counter(strata_key(det, hf) for det in remaining)
        min_count = min(selected_strata.get(key, 0) for key in available)
        preferred = {
            key for key in available
            if selected_strata.get(key, 0) == min_count
        }
        candidates = [det for det in remaining if strata_key(det, hf) in preferred]
        best = max(
            candidates,
            key=lambda det: (
                min(bit_distance(det, old) for old in selected),
                sum(bit_distance(det, old) for old in selected),
                -ordering.index(det),
            ),
        )
        selected.append(best)
        selected_set.add(best)
        selected_strata[strata_key(best, hf)] += 1
        remaining = [det for det in remaining if det not in selected_set]
    return selected


def anchor_stats(anchor: list[Determinant], hf: Determinant) -> dict:
    ranks = Counter(rank_class(det, hf) for det in anchor)
    spins = Counter(spin_class(det, hf) for det in anchor)
    distances = [bit_distance(anchor[i], anchor[j]) for i in range(len(anchor)) for j in range(i)]
    return {
        "size": len(anchor),
        "rank_counts": dict(sorted(ranks.items())),
        "spin_class_counts": dict(sorted(spins.items())),
        "mixed_spin_count": int(spins.get("both_spin_blocks_changed", 0)),
        "pairwise_bit_distance_min": int(min(distances)) if distances else 0,
        "pairwise_bit_distance_mean": float(np.mean(distances)) if distances else 0.0,
        "pairwise_bit_distance_max": int(max(distances)) if distances else 0,
        "basis_hash_ordered": ordered_determinant_hash(anchor),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    parser.add_argument("--candidate", default=None)
    parser.add_argument("--anchor-size", type=int, default=99)
    parser.add_argument("--target-size", type=int, default=2500)
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--coefficient-core", type=int, default=500)
    parser.add_argument("--max-iterations", type=int, default=8)
    parser.add_argument("--method", choices=("EN_TOP_B", "ASCI_STYLE_TOP_B", "HCI_TOP_B"), default="EN_TOP_B")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if min(args.anchor_size, args.target_size, args.batch_size, args.coefficient_core, args.max_iterations) <= 0:
        parser.error("all sizes and max-iterations must be positive")
    if args.anchor_size > args.target_size:
        parser.error("anchor-size cannot exceed target-size")
    samples = args.samples if args.samples.is_absolute() else ROOT / args.samples
    output = args.output if args.output.is_absolute() else ROOT / args.output
    ordering, sample_metadata = load_ordering(samples, args.candidate)
    if args.anchor_size > len(ordering):
        parser.error(f"anchor-size {args.anchor_size} exceeds measured support {len(ordering)}")

    hf = get_hf_determinant(*NELEC)
    anchors = {
        "frequency_top_k": ordering[: args.anchor_size],
        "rank_spin_round_robin": rank_spin_round_robin(ordering, args.anchor_size, hf),
        "rank_spin_farthest_point": diverse_farthest(ordering, args.anchor_size, hf),
    }
    if any(len(anchor) != args.anchor_size for anchor in anchors.values()):
        raise RuntimeError("one measured-only anchor policy returned the wrong cardinality")
    if len({tuple(anchor) for anchor in anchors.values()}) != len(anchors):
        raise RuntimeError("anchor policies unexpectedly produced identical ordered anchors")

    h1e, eri, ecore = load_integrals()
    results = []
    for name, anchor in anchors.items():
        started = time.perf_counter()
        basis, records, final_energy, final_residual, iteration_metrics = run_recovery(
            anchor,
            h1e,
            eri,
            ecore,
            method=args.method,
            target_size=args.target_size,
            batch_size=args.batch_size,
            coefficient_core=args.coefficient_core,
            max_iterations=args.max_iterations,
        )
        results.append({
            "anchor_policy": name,
            "anchor": anchor_stats(anchor, hf),
            "method": args.method,
            "target_size": args.target_size,
            "batch_size": args.batch_size,
            "coefficient_core": args.coefficient_core,
            "max_iterations": args.max_iterations,
            "returned_basis_size": len(basis),
            "status": "RECOVERED" if len(basis) >= args.target_size else "SUPPORT_SHORTFALL",
            "final_energy_Eh": float(final_energy),
            "final_residual_norm": float(final_residual),
            "basis_hash_ordered": ordered_determinant_hash(basis),
            "rank_summary": rank_summary(basis, hf),
            "iteration_metrics": iteration_metrics,
            "records": [record.__dict__ for record in records],
            "wall_time_s": float(time.perf_counter() - started),
        })
        print(json.dumps({"anchor_policy": name, "energy_Eh": final_energy, "returned_basis": len(basis), "wall_time_s": results[-1]["wall_time_s"]}, indent=2))

    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DIVERSE_MEASURED_ANCHOR_RECOVERY_SCREEN",
        "system": "2fe_2s_30e_20o",
        "canonical_fcidump_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
        "hamiltonian_source": "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump",
        "sample_source": str(samples.relative_to(ROOT)),
        "sample_sha256": sha256(samples),
        "sample_metadata": sample_metadata,
        "anchor_size": args.anchor_size,
        "proposal_policy": "all anchors are measured determinants from the frozen archive; no public Davidson, DMRG, HF, or Hamiltonian-ranked determinant is appended",
        "recovery_policy": "identical incremental connected singles/doubles EN_TOP_B recovery for every anchor policy",
        "anchor_policies": {
            "frequency_top_k": "frozen empirical frequency/first-seen ordering",
            "rank_spin_round_robin": "cyclic measured-support selection across excitation-rank and spin-change strata",
            "rank_spin_farthest_point": "least-represented measured rank/spin stratum, then maximum minimum occupation-bit distance, then frozen frequency order",
        },
        "interpretation": "zero-HQC diagnostic; a better anchor endpoint would motivate a prospective anchor policy but does not authorize emulator or physical execution",
        "results": results,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "best": min(results, key=lambda row: row["final_energy_Eh"]), "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
