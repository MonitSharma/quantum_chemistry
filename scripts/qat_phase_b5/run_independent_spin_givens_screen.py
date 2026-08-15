"""Screen independent-spin random Givens controls locally.

This is a bounded uniform random-angle baseline, not a proposed production sampler.  It
keeps the frozen generation-2 topology and depth but assigns independent
deterministic random angles to the alpha and beta edges.  The purpose is to
test whether symmetric spin-angle scheduling, rather than Gaussian support
itself, explains the observed support bottleneck.  No target support or
provider is used.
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
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import apply_givens
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/independent_spin_givens_screen.json"
NORB = 20
NELEC = (15, 15)
HF = (1 << 15) - 1


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_base() -> tuple[list[list[int]], list[float]]:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    row = next(item for item in payload["candidates"] if item["candidate_id"] == "generation_2_hybrid_angle_3")
    return row["graph_edges"], row["parameters"]


def analyze(rows: np.ndarray, h1e, eri, ecore) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC) if valid else ([], {})
    fixed = {}
    for k in (100, 500):
        if len(ordering) < k:
            fixed[str(k)] = {"status": "support_shortfall"}
        else:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm), "converged": bool(result.converged)}
    hf = get_hf_determinant(*NELEC)
    return {"shots": len(rows), "valid_shots": len(valid), "unique_valid_determinants": len(ordering), "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid), "ranking": ranking, "fixed_budget_variational": fixed}


def sample_candidate(edges, scale: float, seed: int, shots: int, max_states: int):
    rng = np.random.default_rng(int(seed))
    # The range is frozen per candidate; alpha and beta receive independent draws.
    angles = rng.uniform(-float(scale), float(scale), size=len(edges))
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for edge, angle in zip(edges, angles):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(angle), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    samples = np.random.default_rng(int(seed) + 100000).choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in samples], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max()), "angles": angles.tolist(), "angles_sha256": hashlib.sha256(np.asarray(angles, dtype=np.float64).tobytes()).hexdigest()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--edge-count", type=int, default=16)
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.30, 0.60, 1.00])
    parser.add_argument("--seeds", nargs="+", type=int, default=[20261070, 20261071])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.edge_count <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.angle_scales):
        parser.error("shots, edge-count, scales, and max-states must be positive")
    all_edges, all_angles = load_base()
    edges = all_edges[: args.edge_count]
    h1e, eri, ecore = load_integrals()
    results, arrays = [], {}
    started_all = time.perf_counter()
    ordinal = 0
    for scale in args.angle_scales:
        for seed in args.seeds:
            candidate_id = f"independent_spin_givens_E{args.edge_count}_S{scale:g}_R{seed}"
            started = time.perf_counter()
            row = {"candidate_id": candidate_id, "edge_count": int(args.edge_count), "angle_scale": float(scale), "seed": int(seed), "status": "COMPLETED"}
            try:
                samples, metrics = sample_candidate(edges, float(scale), int(seed), args.shots, args.max_states)
                arrays[candidate_id] = samples
                row["state_metrics"] = metrics
                row["analysis"] = analyze(samples, h1e, eri, ecore)
            except Exception as exc:
                row["status"] = "RUNTIME_OR_STATE_LIMIT"
                row["error"] = f"{type(exc).__name__}: {exc}"
            row["wall_time_s"] = time.perf_counter() - started
            results.append(row)
            ordinal += 1
            print(json.dumps({"candidate_id": candidate_id, "status": row["status"], "states": row.get("state_metrics", {}).get("state_count"), "unique": row.get("analysis", {}).get("unique_valid_determinants"), "K100": row.get("analysis", {}).get("fixed_budget_variational", {}).get("100"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")}, indent=2))
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_INDEPENDENT_SPIN_GIVENS_BASELINE",
        "system": "2fe_2s_30e_20o",
        "source_artifacts": [str(BASE.relative_to(ROOT))],
        "source_hashes": {str(BASE.relative_to(ROOT)): sha256(BASE)},
        "selection_policy": "frozen generation-2 topology with independent pseudo-random alpha/beta Givens angles; baseline only",
        "prospective_status": "uniform random-angle control, not a promoted correlated sampler",
        "shots_per_candidate": int(args.shots),
        "edge_count": int(args.edge_count),
        "angle_scales": [float(value) for value in args.angle_scales],
        "seeds": [int(value) for value in args.seeds],
        "max_states": int(args.max_states),
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "backend": "exact sparse fixed-sector determinant rotation",
        "results": results,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started_all,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "output": str(output.relative_to(ROOT)), "archive": str(archive.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
