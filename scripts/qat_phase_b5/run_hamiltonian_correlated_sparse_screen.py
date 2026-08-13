"""Combine a held-out-derived natural Givens scaffold with Hamiltonian doubles.

This local-only diagnostic inserts a Hamiltonian-ranked mixed-spin double layer
between the existing natural target-graph Givens/Jastrow layers.  The target
graph supplies only the prospective orbital scaffold; measured samples alone
form the recovery space.  The sparse fixed-sector simulator avoids the costly
40-qubit Pauli expansion used by the earlier double screen.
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
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import (
    HF,
    NELEC,
    NORB,
    apply_action,
    apply_rotation,
    build_mp2_scores,
    load_fcidump,
    sha256,
)

DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_GRAPH = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/natural_target_graph_gjg_angle_sweep.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_correlated_sparse_screen.json"


def one_body_pair(alpha: int, beta: int, left: int, right: int) -> tuple[int, int, int] | None:
    spin_left, orb_left = divmod(left, NORB)
    spin_right, orb_right = divmod(right, NORB)
    if spin_left != spin_right:
        raise ValueError("Givens edge crosses spin blocks")
    return apply_action(alpha, beta, [(spin_left, False, orb_left), (spin_left, True, orb_right)])


def apply_givens(state: dict[tuple[int, int], complex], left: int, right: int, theta: float, max_states: int) -> dict[tuple[int, int], complex]:
    pairs: dict[tuple[tuple[int, int], tuple[int, int]], tuple[tuple[int, int], tuple[int, int], int]] = {}
    for determinant in list(state):
        alpha, beta = determinant
        forward = one_body_pair(alpha, beta, left, right)
        if forward is not None:
            partner = (forward[0], forward[1])
            key = tuple(sorted((determinant, partner)))
            pairs[key] = (determinant, partner, forward[2])
        reverse = one_body_pair(alpha, beta, right, left)
        if reverse is not None:
            source = (reverse[0], reverse[1])
            key = tuple(sorted((source, determinant)))
            pairs[key] = (source, determinant, reverse[2])
    cosine = float(np.cos(theta))
    sine = float(np.sin(theta))
    updated = dict(state)
    for source, target, sign in pairs.values():
        source_value = state.get(source, 0.0 + 0.0j)
        target_value = state.get(target, 0.0 + 0.0j)
        updated[source] = cosine * source_value - sign * sine * target_value
        updated[target] = sign * sine * source_value + cosine * target_value
    if len(updated) > max_states:
        raise RuntimeError(f"sparse state exceeded max_states={max_states} ({len(updated)})")
    return {key: value for key, value in updated.items() if abs(value) > 1e-14}


def apply_jastrow(state: dict[tuple[int, int], complex], edges: list[list[int]], angles: list[float]) -> dict[tuple[int, int], complex]:
    output = dict(state)
    for (left, right), theta in zip(edges, angles):
        left, right = int(left), int(right)
        for (alpha, beta), value in list(output.items()):
            mask = int(alpha) | (int(beta) << NORB)
            if (mask & (1 << left)) and (mask & (1 << right)):
                output[(alpha, beta)] = value * np.exp(-1j * float(theta))
    return output


def load_graph(path: Path, candidate_id: str) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8"))
    for row in payload["results"]:
        if row["candidate"]["candidate_id"] == candidate_id:
            return row["candidate"]
    raise ValueError(f"graph candidate not found: {candidate_id}")


def sample(spec: dict, records: list[dict], generator_count: int, angle_scale: float, shots: int, seed: int, max_states: int) -> tuple[np.ndarray, dict]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for edge, theta in zip(spec["g1_edges"], spec["g1_angles"]):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    state = apply_jastrow(state, spec["jastrow_edges"], spec["jastrow_angles"])
    chosen = records[:generator_count]
    max_score = float(records[0]["score"])
    for record in chosen:
        theta = float(angle_scale * record["mp2_amplitude"] / max_score)
        state = apply_rotation(state, tuple(record["generator"]), theta, max_states)
    for edge, theta in zip(spec["g2_edges"], spec["g2_angles"]):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    probabilities /= norm
    rng = np.random.default_rng(seed)
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max())}


def analyze(rows: np.ndarray, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    ordering, ranking = rank_quantum_samples(np.asarray([det.to_bool_array(NORB) for det in determinants]), nelec=NELEC)
    fixed = {}
    for k in (100, 500):
        if len(ordering) < k:
            fixed[str(k)] = {"status": "support_shortfall"}
        else:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm), "converged": bool(result.converged)}
    hf = get_hf_determinant(*NELEC)
    return {"unique_valid_determinants": len(ordering), "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in determinants), "fixed_budget_variational": fixed, "ranking": ranking}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--graph", type=Path, default=DEFAULT_GRAPH)
    parser.add_argument("--graph-candidate", default="natural_target_graph_g_j_g_J8_G0.48")
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--generator-counts", nargs="+", type=int, default=[8, 16, 32])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.15, 0.30, 0.45])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.generator_counts + args.angle_scales):
        parser.error("shots, generator counts, angle scales, and max-states must be positive")
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    graph_path = args.graph if args.graph.is_absolute() else ROOT / args.graph
    h1e, eri, ecore = load_fcidump(fcidump)
    graph = load_graph(graph_path, args.graph_candidate)
    records, orbital_energies, _ = build_mp2_scores(h1e, eri)
    rows_by_candidate, results = {}, []
    started_all = time.perf_counter()
    for count in args.generator_counts:
        for scale in args.angle_scales:
            candidate_id = f"hamiltonian_correlated_sparse_J{count}_S{scale:g}"
            started = time.perf_counter()
            rows, state_metrics = sample(graph, records, int(count), float(scale), args.shots, 20260820 + len(results), args.max_states)
            rows_by_candidate[candidate_id] = rows
            results.append({"candidate_id": candidate_id, "generator_count": int(count), "angle_scale": float(scale), "state_metrics": state_metrics, "analysis": analyze(rows, h1e, eri, ecore), "wall_time_s": time.perf_counter() - started})
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {"schema_version": 1, "status": "LOCAL_ZERO_HQC_HAMILTONIAN_CORRELATED_SPARSE_SCREEN", "system": "2fe_2s_30e_20o", "fcidump_source": str(fcidump.relative_to(ROOT)), "fcidump_sha256": sha256(fcidump), "graph_source": str(graph_path.relative_to(ROOT)), "graph_candidate": args.graph_candidate, "selection_policy": "Hamiltonian-ranked mixed-spin MP2 doubles; target graph supplies only the Givens/Jastrow scaffold", "recovery_policy": "frequency-ranked measured support only; no public determinant padding", "shots_per_candidate": int(args.shots), "generator_counts": [int(value) for value in args.generator_counts], "angle_scales": [float(value) for value in args.angle_scales], "backend": "exact sparse fixed-sector determinant rotation", "new_emulator_hqc": 0, "new_physical_hqc": 0, "provider_calls": 0, "orbital_energies": [float(value) for value in orbital_energies], "raw_sample_archive": str(archive.relative_to(ROOT)), "results": results, "command": " ".join(sys.argv), "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(), "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__}, "wall_time_s": time.perf_counter() - started_all}
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": r["candidate_id"], "states": r["state_metrics"]["state_count"], "unique": r["analysis"]["unique_valid_determinants"], "mixed": r["analysis"]["mixed_spin_valid_shots"], "K100": r["analysis"]["fixed_budget_variational"].get("100"), "K500": r["analysis"]["fixed_budget_variational"].get("500")} for r in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
