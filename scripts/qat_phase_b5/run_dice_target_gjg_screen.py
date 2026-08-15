"""Screen a target-activity-selected compact canonical G-J-G sampler.

The frozen generation-2 first Givens layer is retained.  The second layer is
chosen from the same generation-2 edge pool by a Dice training-half
occupation-transition score, while the held-out half is used only for
prospective target-hit validation.  Sparse cross-spin Jastrow edges are taken
from the previously frozen held-out-stable correlation graph.  Dice
determinants are never inserted into samples or recovery.

This is a zero-HQC architecture diagnostic.  It tests whether the weak
target-guided Jastrow result was partly caused by using an arbitrary prefix of
the second Gaussian layer rather than a target-activity-ranked compact layer.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import (
    HF,
    NORB,
    apply_givens,
    apply_jastrow,
)
from scripts.qat_phase_b5.run_dice_guided_jastrow_overlap_screen import (
    BASE,
    FCIDUMP,
    GRAPH,
    SUPPORT,
    load_base,
    load_cross_spin_edges,
    load_support,
    sha256,
)
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NELEC = (15, 15)
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_target_gjg_screen.json"


def target_activity_scores(rows: list[dict[str, float | int]], g_edges: list[tuple[int, int]]) -> list[dict]:
    scores = []
    for index, edge in enumerate(g_edges):
        left, right = (int(edge[0]), int(edge[1]))
        if left < NORB <= right or right < NORB <= left:
            # The generation-2 pool is spin-preserving; reject malformed edges.
            continue
        if left >= NORB or right >= NORB:
            spin = 1
            left_orb, right_orb = left - NORB, right - NORB
        else:
            spin = 0
            left_orb, right_orb = left, right
        activity = 0.0
        mass = 0.0
        active_rows = 0
        for row in rows:
            bits = int(row["beta"] if spin else row["alpha"])
            one_occupied = bool((bits >> left_orb) & 1) ^ bool((bits >> right_orb) & 1)
            weight = float(row["coefficient"]) ** 2
            mass += weight
            if one_occupied:
                activity += weight
                active_rows += 1
        scores.append({
            "pool_index": index,
            "edge": [left, right],
            "spin": "beta" if spin else "alpha",
            "target_transition_activity": float(activity),
            "training_coefficient_mass": float(mass),
            "active_training_rows": int(active_rows),
        })
    return sorted(scores, key=lambda row: (-row["target_transition_activity"], row["pool_index"]))


def state_from_target_gjg(
    g1_edges: list[tuple[int, int]],
    g1_angles: list[float],
    g2_ranked: list[dict],
    j_edges: list[list[int]],
    j_angles: list[float],
    g1_count: int,
    g2_count: int,
    max_states: int,
) -> dict[tuple[int, int], complex]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for edge, angle in zip(g1_edges[:g1_count], g1_angles[:g1_count]):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(angle), max_states)
    state = apply_jastrow(state, j_edges, j_angles)
    for row in g2_ranked[:g2_count]:
        edge = row["edge"]
        pool_index = int(row["pool_index"])
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(g1_angles[pool_index]), max_states)
    return state


def analyze(rows: np.ndarray, h1e, eri, ecore, heldout: dict[tuple[int, int], float]) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    if valid:
        canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
        ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC)
    else:
        ordering, ranking = [], {}
    observed = {(det.alpha, det.beta) for det in valid}
    hits = observed & set(heldout)
    fixed = {}
    for k in (100, 500):
        if len(ordering) < k:
            fixed[str(k)] = {"status": "support_shortfall"}
        else:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm), "converged": bool(result.converged)}
    hf = get_hf_determinant(*NELEC)
    return {
        "shots": int(len(rows)),
        "valid_shots": int(len(valid)),
        "invalid_shots": int(len(rows) - len(valid)),
        "particle_valid_rate": float(len(valid) / len(rows)) if len(rows) else 0.0,
        "unique_valid_determinants": int(len(ordering)),
        "mixed_spin_valid_shots": int(sum(det.alpha != hf.alpha and det.beta != hf.beta for det in valid)),
        "heldout_unique_hits": int(len(hits)),
        "heldout_weight_captured": float(sum(heldout[key] ** 2 for key in hits)),
        "fixed_budget_variational": fixed,
        "ranking": ranking,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--jastrow-counts", nargs="+", type=int, default=[8, 16])
    parser.add_argument("--g1-count", type=int, default=16)
    parser.add_argument("--g2-counts", nargs="+", type=int, default=[8, 16])
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--max-states", type=int, default=500_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if min(args.jastrow_counts + args.g2_counts + [args.g1_count, args.shots, args.max_states]) <= 0:
        parser.error("counts, shots, and max-states must be positive")

    support_rows = load_support(SUPPORT)
    training_rows, heldout_rows = support_rows[0::2], support_rows[1::2]
    training = [{"alpha": int(row["alpha"]), "beta": int(row["beta"]), "coefficient": float(row["coefficient"])} for row in training_rows]
    heldout = {(int(row["alpha"]), int(row["beta"])): float(row["coefficient"]) for row in heldout_rows}
    g_edges, g_angles = load_base()
    if args.g1_count > len(g_edges):
        parser.error("g1-count exceeds the frozen generation-2 edge pool")
    ranked_g2 = target_activity_scores(training, g_edges)
    h1e, eri, ecore = load_integrals()
    results, arrays = [], {}
    started_all = time.perf_counter()
    ordinal = 0
    for j_count in args.jastrow_counts:
        j_edges = load_cross_spin_edges(int(j_count))
        j_angles = [0.40 * (-1.0 if index < min(6, j_count) else 1.0) for index in range(j_count)]
        for g2_count in args.g2_counts:
            candidate_id = f"dice_target_gjg_J{j_count}_G1{args.g1_count}_G2{g2_count}"
            started = time.perf_counter()
            row = {"candidate_id": candidate_id, "jastrow_count": int(j_count), "g1_count": int(args.g1_count), "g2_count": int(g2_count), "status": "COMPLETED"}
            try:
                state = state_from_target_gjg(g_edges, g_angles, ranked_g2, j_edges, j_angles, args.g1_count, int(g2_count), args.max_states)
                probabilities = np.asarray([abs(value) ** 2 for value in state.values()], dtype=float)
                probabilities /= probabilities.sum()
                rng = np.random.default_rng(20261001 + ordinal)
                keys = list(state)
                indices = rng.choice(len(keys), size=int(args.shots), replace=True, p=probabilities)
                rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
                arrays[candidate_id] = rows
                row.update({
                    "state_metrics": {"state_count": int(len(state)), "state_norm": float(probabilities.sum()), "max_probability": float(probabilities.max())},
                    "selected_g2_edges": ranked_g2[:g2_count],
                    "resource_metrics": {"logical_qubits": 40, "g1_givens_interactions": int(args.g1_count), "g2_givens_interactions": int(g2_count), "jastrow_phase_interactions": int(j_count), "cross_spin_jastrow_interactions": int(j_count), "logical_two_qubit_interactions": int(args.g1_count + g2_count + j_count)},
                    "analysis": analyze(rows, h1e, eri, ecore, heldout),
                })
            except Exception as exc:
                row.update({"status": "RUNTIME_OR_STATE_LIMIT", "error": f"{type(exc).__name__}: {exc}"})
            row["wall_time_s"] = float(time.perf_counter() - started)
            results.append(row)
            ordinal += 1

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DICE_TARGET_ACTIVITY_GJG_SCREEN",
        "system": "2fe_2s_30e_20o",
        "canonical_fcidump_sha256": sha256(FCIDUMP),
        "fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "support_source": str(SUPPORT.relative_to(ROOT)),
        "support_sha256": sha256(SUPPORT),
        "base_circuit_source": str(BASE.relative_to(ROOT)),
        "base_circuit_sha256": sha256(BASE),
        "graph_source": str(GRAPH.relative_to(ROOT)),
        "graph_sha256": sha256(GRAPH),
        "split": {"training_rows": len(training_rows), "heldout_rows": len(heldout_rows), "policy": "alternating ranked Dice rows; training ranks second-layer Givens by occupation-transition activity and heldout validates target transfer"},
        "selection_policy": "frozen generation-2 first Givens layer; second-layer edges selected from training-half Dice coefficient-weighted occupation-transition activity; cross-spin Jastrow graph frozen before measurement",
        "recovery_policy": "measured valid samples only; no Dice, DMRG, or public determinant is inserted into recovery",
        "shots_per_candidate": int(args.shots),
        "g1_count": int(args.g1_count),
        "g2_counts": [int(value) for value in args.g2_counts],
        "jastrow_counts": [int(value) for value in args.jastrow_counts],
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "raw_sample_archive_sha256": sha256(archive),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": __import__("platform").platform(), "numpy": np.__version__},
        "wall_time_s": float(time.perf_counter() - started_all),
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate_id"], "status": row["status"], "states": row.get("state_metrics", {}).get("state_count"), "unique": row.get("analysis", {}).get("unique_valid_determinants"), "heldout_hits": row.get("analysis", {}).get("heldout_unique_hits"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
