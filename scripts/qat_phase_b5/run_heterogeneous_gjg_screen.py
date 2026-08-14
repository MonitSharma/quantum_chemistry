"""Screen heterogeneous, hardware-realistic G--J--G samplers locally.

The frozen generation-2 scaffold used the same ordered Givens layer on both
sides of the Jastrow phase.  This diagnostic keeps the same number of
number-preserving rotations, but changes the second-layer ordering/angle
schedule so that the diagonal cross-spin phase can create genuinely different
interference.  Jastrow edges are selected only from the frozen occupation
covariance diagnostic; no target determinant is inserted into samples or
recovery.  The simulator is exact sparse fixed-sector arithmetic and makes no
provider calls.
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

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash, rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b2.run_phase_b2 import load_integrals
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import apply_givens, apply_jastrow

NORB = 20
NELEC = (15, 15)
HF = get_hf_determinant(*NELEC)
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
COVARIANCE = ROOT / "results/qat_phase_b5_2fe2s/correlations/dmrg_partial_correlation_diagnostic.json"
OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/heterogeneous_gjg_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_scaffold() -> tuple[list[tuple[int, int]], list[float]]:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    candidate = next(row for row in payload["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3")
    return [tuple(int(x) for x in edge) for edge in candidate["graph_edges"]], [float(x) for x in candidate["parameters"]]


def truncate_scaffold(edges: list[tuple[int, int]], angles: list[float], spatial_pairs: int) -> tuple[list[tuple[int, int]], list[float]]:
    """Keep the first spatial graph pairs, including both spin copies."""
    alpha_indices = [index for index, (left, right) in enumerate(edges) if left < NORB and right < NORB]
    selected = alpha_indices[:spatial_pairs]
    if len(selected) < spatial_pairs:
        raise ValueError(f"scaffold contains only {len(alpha_indices)} alpha spatial pairs")
    indices = []
    for index in selected:
        left, right = edges[index]
        indices.append(index)
        beta_index = next(
            candidate
            for candidate, (beta_left, beta_right) in enumerate(edges)
            if beta_left == left + NORB and beta_right == right + NORB
        )
        indices.append(beta_index)
    indices.sort()
    return [edges[index] for index in indices], [angles[index] for index in indices]


def covariance_edges(count: int) -> tuple[list[tuple[int, int]], list[float]]:
    payload = json.loads(COVARIANCE.read_text(encoding="utf-8"))
    covariance = np.asarray(payload["occupation"]["density_covariance"], dtype=float)
    if covariance.shape != (NORB, NORB):
        raise ValueError(f"expected spatial 20x20 covariance, got {covariance.shape}")
    # The available diagnostic is spatial rather than spin-resolved.  Map its
    # validated spatial edge ranking to explicit alpha-left/beta-right edges;
    # the mapping is recorded and does not claim that the source measured an
    # alpha-beta covariance directly.
    candidates = [
        (abs(float(covariance[left, right])), float(covariance[left, right]), left, right)
        for left in range(NORB)
        for right in range(NORB)
        if left != right
    ]
    candidates.sort(key=lambda row: (-row[0], row[2], row[3]))
    chosen = candidates[:count]
    scale = max((abs(value) for _, value, _, _ in chosen), default=1.0)
    edges = [(left, NORB + right) for _, _, left, right in chosen]
    # Preserve the covariance sign in the phase schedule.  This is an
    # observable-derived parameterization, not a determinant-target fit.
    angles = [float(-0.24 * value / scale) for _, value, _, _ in chosen]
    return edges, angles


def second_layer(edges: list[tuple[int, int]], angles: list[float], mode: str) -> tuple[list[tuple[int, int]], list[float]]:
    if mode == "reverse_order":
        return list(reversed(edges)), list(reversed(angles))
    if mode == "blocked_spin_order":
        order = sorted(range(len(edges)), key=lambda index: (edges[index][0] >= NORB, edges[index][0], edges[index][1]))
        return [edges[index] for index in order], [angles[index] for index in order]
    if mode == "rolled_angle_schedule":
        return list(edges), list(np.roll(np.asarray(angles, dtype=float), 3))
    raise ValueError(mode)


def sample_candidate(
    g1_edges: list[tuple[int, int]],
    g1_angles: list[float],
    g2_edges: list[tuple[int, int]],
    g2_angles: list[float],
    j_edges: list[tuple[int, int]],
    j_angles: list[float],
    shots: int,
    seed: int,
    max_states: int,
) -> tuple[np.ndarray, dict]:
    state: dict[tuple[int, int], complex] = {(int(HF.alpha), int(HF.beta)): 1.0 + 0.0j}
    for edge, angle in zip(g1_edges, g1_angles):
        state = apply_givens(state, edge[0], edge[1], angle, max_states)
    state = apply_jastrow(state, [list(edge) for edge in j_edges], j_angles)
    for edge, angle in zip(g2_edges, g2_angles):
        state = apply_givens(state, edge[0], edge[1], angle, max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("invalid sparse state norm")
    probabilities /= norm
    rng = np.random.default_rng(seed)
    selected = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray(
        [Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in selected],
        dtype=bool,
    )
    return rows, {
        "state_count": int(len(keys)),
        "state_norm": norm,
        "max_probability": float(probabilities.max()),
    }


def analyze(rows: np.ndarray, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    if valid:
        ordering, ranking = rank_quantum_samples(np.asarray([det.to_bool_array(NORB) for det in valid]), nelec=NELEC)
    else:
        ordering, ranking = [], {}
    fixed: dict[str, dict] = {}
    for k in (100, 500):
        if len(ordering) < k:
            fixed[str(k)] = {"status": "support_shortfall"}
        else:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {
                "energy_Eh": float(result.variational_energy),
                "residual_norm": float(result.residual_norm),
                "converged": bool(result.converged),
            }
    return {
        "shots": int(len(rows)),
        "valid_shots": int(len(valid)),
        "unique_valid_determinants": int(len(ordering)),
        "mixed_spin_valid_shots": int(sum(det.alpha != HF.alpha and det.beta != HF.beta for det in valid)),
        "fixed_budget_variational": fixed,
        "ordering_hash": ordered_determinant_hash(ordering) if ordering else None,
        "ranking": ranking,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--jastrow-count", type=int, default=8)
    parser.add_argument("--g1-scale", type=float, default=1.0)
    parser.add_argument("--g2-scale", type=float, default=1.0)
    parser.add_argument("--g1-beta-factor", type=float, default=1.0)
    parser.add_argument("--g2-beta-factor", type=float, default=1.0)
    parser.add_argument("--jastrow-scale", type=float, default=1.0)
    parser.add_argument("--spatial-pairs", type=int, default=8)
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    if min(args.shots, args.jastrow_count, args.spatial_pairs, args.max_states) <= 0 or min(args.g1_scale, args.g2_scale, args.jastrow_scale) <= 0:
        parser.error("shots, jastrow-count, max-states, and scales must be positive")

    scaffold_edges, scaffold_angles = truncate_scaffold(*load_scaffold(), args.spatial_pairs)
    j_edges, j_covariance_angles = covariance_edges(args.jastrow_count)
    h1e, eri, ecore = load_integrals()
    results = []
    rows_by_candidate: dict[str, np.ndarray] = {}
    modes = ("reverse_order", "blocked_spin_order", "rolled_angle_schedule")
    for index, mode in enumerate(modes):
        g1_angles = [
            args.g1_scale * value * (args.g1_beta_factor if edge[0] >= NORB else 1.0)
            for edge, value in zip(scaffold_edges, scaffold_angles)
        ]
        raw_g2_edges, raw_g2_angles = second_layer(scaffold_edges, scaffold_angles, mode)
        g2_angles = [
            args.g2_scale * value * (args.g2_beta_factor if edge[0] >= NORB else 1.0)
            for edge, value in zip(raw_g2_edges, raw_g2_angles)
        ]
        j_angles = [args.jastrow_scale * value for value in j_covariance_angles]
        candidate_id = f"heterogeneous_gjg_{mode}_J{args.jastrow_count}_G{args.g1_scale:g}_{args.g2_scale:g}_B{args.g1_beta_factor:g}_{args.g2_beta_factor:g}_S{args.jastrow_scale:g}"
        started = time.perf_counter()
        try:
            rows, state_metrics = sample_candidate(scaffold_edges, g1_angles, raw_g2_edges, g2_angles, j_edges, j_angles, args.shots, 20260830 + index, args.max_states)
            analysis = analyze(rows, h1e, eri, ecore)
            rows_by_candidate[candidate_id] = rows
            status = "COMPLETED"
        except RuntimeError as exc:
            rows = np.empty((0, 2 * NORB), dtype=bool)
            state_metrics = {"status": "runtime_bound", "error": str(exc)}
            analysis = {"status": "runtime_bound"}
            status = "RUNTIME_BOUND"
        results.append({
            "candidate_id": candidate_id,
            "status": status,
            "second_layer_mode": mode,
            "g1_scale": float(args.g1_scale),
            "g2_scale": float(args.g2_scale),
            "g1_beta_factor": float(args.g1_beta_factor),
            "g2_beta_factor": float(args.g2_beta_factor),
            "jastrow_scale": float(args.jastrow_scale),
            "g1_edges": [list(edge) for edge in scaffold_edges],
            "g2_edges": [list(edge) for edge in raw_g2_edges],
            "g1_angles": g1_angles,
            "g2_angles": g2_angles,
            "jastrow_edges": [list(edge) for edge in j_edges],
            "jastrow_angles": j_angles,
            "state_metrics": state_metrics,
            "analysis": analysis,
            "wall_time_s": float(time.perf_counter() - started),
        })

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_HETEROGENEOUS_GJG_SCREEN",
        "system": "2fe_2s_30e_20o",
        "hamiltonian_source": "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_rhf.npz",
        "fcidump_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
        "scaffold_source": str(BASE.relative_to(ROOT)),
        "scaffold_sha256": sha256(BASE),
        "covariance_source": str(COVARIANCE.relative_to(ROOT)),
        "covariance_sha256": sha256(COVARIANCE),
        "architecture_policy": "same generation-2 Givens count, heterogeneous second-layer ordering/angles, covariance-ranked cross-spin Jastrow; no determinant-target injection",
        "literature_reference": "Matsuzawa and Kurashige, A Jastrow-type decomposition in quantum chemistry for low-depth quantum circuits, arXiv:1909.12410",
        "backend": "exact sparse fixed-sector determinant rotation",
        "shots_per_candidate": int(args.shots),
        "jastrow_count": int(args.jastrow_count),
        "spatial_pairs_per_spin": int(args.spatial_pairs),
        "max_states": int(args.max_states),
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "results": results,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": payload["status"],
        "summary": [
            {
                "candidate": row["candidate_id"],
                "status": row["status"],
                "states": row["state_metrics"].get("state_count"),
                "unique": row["analysis"].get("unique_valid_determinants"),
                "K100": row["analysis"].get("fixed_budget_variational", {}).get("100"),
                "K500": row["analysis"].get("fixed_budget_variational", {}).get("500"),
            }
            for row in results
        ],
        "output": str(output.relative_to(ROOT)),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
