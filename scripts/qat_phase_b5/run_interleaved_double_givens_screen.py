"""Screen an interleaved Givens/mixed-double sampler.

Earlier screens placed all selected doubles in one contiguous block between
two Givens layers.  This diagnostic instead interleaves one canonical
FCIDUMP/MP2-ranked mixed-spin double after each Givens operation.  The
noncommuting schedule is the only changed architectural element; support and
recovery remain measured-only and no provider is called.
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
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import HF, NELEC, NORB, apply_rotation, build_mp2_scores

FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/interleaved_double_givens_screen.json"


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


def sample_candidate(g_edges, g_angles, records, givens_pairs: int, double_count: int, angle_scale: float, shots: int, seed: int, max_states: int):
    blocks = min(2 * int(givens_pairs), len(g_edges))
    selected = records[:double_count]
    if len(selected) > blocks:
        raise ValueError("double-count cannot exceed available interleaving blocks")
    max_amp = max(abs(float(row["mp2_amplitude"])) for row in selected) if selected else 1.0
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    schedule = []
    for index, (edge, g_angle) in enumerate(zip(g_edges[:blocks], g_angles[:blocks])):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(g_angle), max_states)
        schedule.append({"kind": "givens", "edge": [int(edge[0]), int(edge[1])], "angle": float(g_angle)})
        if index < len(selected):
            row = selected[index]
            theta = float(angle_scale * row["mp2_amplitude"] / max_amp)
            generator = tuple(int(value) for value in row["generator"])
            state = apply_rotation(state, generator, theta, max_states)
            schedule.append({"kind": "mixed_double", "generator": list(generator), "angle": theta})
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(int(seed))
    selected_indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in selected_indices], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max()), "givens_interactions": blocks, "double_rotations": len(selected), "schedule": schedule}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--givens-pairs", type=int, default=8)
    parser.add_argument("--double-counts", nargs="+", type=int, default=[8, 16])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.15, 0.30])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.givens_pairs <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.double_counts + args.angle_scales):
        parser.error("shots, givens-pairs, counts, scales, and max-states must be positive")
    if any(value > 2 * args.givens_pairs for value in args.double_counts):
        parser.error("double-count cannot exceed twice givens-pairs")
    h1e, eri, ecore = load_fcidump(FCIDUMP)
    g_edges, g_angles = load_base()
    records, _, _ = build_mp2_scores(h1e, eri)
    results, arrays = [], {}
    started_all = time.perf_counter()
    ordinal = 0
    for count in args.double_counts:
        for scale in args.angle_scales:
            candidate_id = f"interleaved_g{args.givens_pairs}_d{count}_s{scale:g}"
            started = time.perf_counter()
            row = {"candidate_id": candidate_id, "givens_pairs": int(args.givens_pairs), "double_count": int(count), "angle_scale": float(scale), "status": "COMPLETED"}
            try:
                samples, metrics = sample_candidate(g_edges, g_angles, records, args.givens_pairs, int(count), float(scale), args.shots, 20261050 + ordinal, args.max_states)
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
        "status": "LOCAL_ZERO_HQC_INTERLEAVED_DOUBLE_GIVENS_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "fcidump_sha256": sha256(FCIDUMP),
        "givens_source": str(BASE.relative_to(ROOT)),
        "givens_source_sha256": sha256(BASE),
        "selection_policy": "canonical-FCIDUMP MP2-ranked mixed-spin doubles; no public, DMRG, or measured support",
        "operator_definition": "one MP2-ranked mixed-spin double rotation interleaved after each frozen generation-2 Givens operation",
        "recovery_policy": "frequency-ranked measured support only; no Hamiltonian-ranked padding",
        "shots_per_candidate": int(args.shots),
        "givens_pairs": int(args.givens_pairs),
        "double_counts": [int(value) for value in args.double_counts],
        "angle_scales": [float(value) for value in args.angle_scales],
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "ranked_double_records": records,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "resource_policy": {"logical_qubits": 40, "native_decomposition_status": "NOT_MEASURED_PROVIDER_NATIVE"},
        "results": results,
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
