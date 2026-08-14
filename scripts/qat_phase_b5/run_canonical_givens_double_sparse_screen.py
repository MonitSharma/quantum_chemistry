"""Screen a canonical sparse Givens--double--Givens sampler locally.

This is a zero-HQC secondary correlated family.  The frozen generation-2
Givens graph supplies a bounded same-spin scaffold, while Hamiltonian-ranked
mixed-spin double rotations are selected from the canonical Tracker FCIDUMP.
No public or DMRG determinant is appended to the measured proposal or
recovery space.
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
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import apply_givens, load_fcidump
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import (
    HF,
    NELEC,
    NORB,
    apply_rotation,
    build_mp2_scores,
)

FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_base() -> tuple[list[list[int]], list[float]]:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    row = next(item for item in payload["candidates"] if item["candidate_id"] == "generation_2_hybrid_angle_3")
    return row["graph_edges"], row["parameters"]


def sample_candidate(
    g_edges: list[list[int]],
    g_angles: list[float],
    doubles: list[dict],
    givens_pairs: int,
    double_count: int,
    double_scale: float,
    shots: int,
    seed: int,
    max_states: int,
) -> tuple[np.ndarray, dict]:
    # Keep alpha/beta Givens operations paired; the count is measured in
    # spatial edge pairs, not individual spin-block interactions.
    edge_count = min(2 * int(givens_pairs), len(g_edges))
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for edge, theta in zip(g_edges[:edge_count], g_angles[:edge_count]):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    max_score = float(doubles[0]["score"])
    chosen = doubles[: int(double_count)]
    for record in chosen:
        generator = tuple(int(value) for value in record["generator"])
        angle = float(double_scale * float(record["mp2_amplitude"]) / max_score)
        state = apply_rotation(state, generator, angle, max_states)
    # A second Givens layer closes the sparse G-D-G construction.
    for edge, theta in zip(g_edges[:edge_count], g_angles[:edge_count]):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(int(seed))
    selected = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray(
        [Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in selected],
        dtype=bool,
    )
    return rows, {
        "state_count": len(keys),
        "state_norm": norm,
        "max_probability": float(probabilities.max()),
    }


def analyze(rows: np.ndarray, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    if not valid:
        return {"valid_shots": 0, "unique_valid_determinants": 0, "fixed_budget_variational": {}}
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC)
    hf = get_hf_determinant(*NELEC)
    fixed = {}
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
        "valid_shots": len(valid),
        "unique_valid_determinants": len(ordering),
        "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid),
        "ranking": ranking,
        "fixed_budget_variational": fixed,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--givens-pairs", nargs="+", type=int, default=[0, 4, 8])
    parser.add_argument("--double-counts", nargs="+", type=int, default=[8, 16, 32])
    parser.add_argument("--double-scale", type=float, default=0.30)
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or args.double_scale <= 0:
        parser.error("shots, max-states, and double-scale must be positive")
    if any(value < 0 for value in args.givens_pairs) or any(value <= 0 for value in args.double_counts):
        parser.error("Givens pair counts must be non-negative and double counts must be positive")
    fcidump = FCIDUMP
    h1e, eri, ecore = load_fcidump(fcidump)
    g_edges, g_angles = load_base()
    records, _, _ = build_mp2_scores(h1e, eri)
    results, arrays = [], {}
    started_all = time.perf_counter()
    for givens_pairs in args.givens_pairs:
        for double_count in args.double_counts:
            candidate_id = f"canonical_g{givens_pairs}_d{double_count}_s{args.double_scale:g}"
            started = time.perf_counter()
            row = {
                "candidate_id": candidate_id,
                "givens_pairs": int(givens_pairs),
                "double_count": int(double_count),
                "double_scale": float(args.double_scale),
                "status": "COMPLETED",
            }
            try:
                samples, state_metrics = sample_candidate(
                    g_edges, g_angles, records, givens_pairs, double_count,
                    args.double_scale, args.shots, 20260825 + len(results), args.max_states,
                )
                arrays[candidate_id] = samples
                row["state_metrics"] = state_metrics
                row["analysis"] = analyze(samples, h1e, eri, ecore)
            except Exception as exc:  # record bounded runtime/state failures per candidate
                row["status"] = "RUNTIME_OR_STATE_LIMIT"
                row["error"] = f"{type(exc).__name__}: {exc}"
            row["wall_time_s"] = time.perf_counter() - started
            results.append(row)
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_CANONICAL_GIVENS_DOUBLE_SPARSE_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "givens_source": str(BASE.relative_to(ROOT)),
        "givens_source_sha256": sha256(BASE),
        "selection_policy": "generation-2 Givens scaffold plus canonical-FCIDUMP MP2-ranked mixed-spin doubles; no public or DMRG support used",
        "recovery_policy": "frequency-ranked measured support only; no Hamiltonian-ranked padding",
        "shots_per_candidate": int(args.shots),
        "givens_pairs": [int(value) for value in args.givens_pairs],
        "double_counts": [int(value) for value in args.double_counts],
        "double_scale": float(args.double_scale),
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started_all,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": payload["status"],
        "summary": [
            {"candidate": row["candidate_id"], "status": row["status"], "unique": row.get("analysis", {}).get("unique_valid_determinants"), "K100": row.get("analysis", {}).get("fixed_budget_variational", {}).get("100"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")}
            for row in results
        ],
        "output": str(output.relative_to(ROOT)),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
