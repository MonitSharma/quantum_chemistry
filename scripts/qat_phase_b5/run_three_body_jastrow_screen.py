"""Screen a sparse three-body density-Jastrow G-J3-G sampler.

This zero-HQC diagnostic tests diagonal phases exp(-i theta n_p n_q n_r)
between the frozen Givens layers.  Triples are selected from canonical
FCIDUMP exchange/Coulomb pair strengths and use both alpha-alpha-beta and
beta-beta-alpha spin patterns.  No target determinant, DMRG support, or
measured sample is used to construct the layer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import apply_givens, load_fcidump
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import HF, NELEC, NORB

FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/three_body_jastrow_screen.json"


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


def rank_triples(eri: np.ndarray) -> list[dict]:
    pair_strength = np.zeros((NORB, NORB), dtype=float)
    for p in range(NORB):
        for q in range(p + 1, NORB):
            value = abs(float(eri[p, q, q, p])) + abs(float(eri[p, p, q, q]))
            pair_strength[p, q] = pair_strength[q, p] = value
    records = []
    for p, q, r in combinations(range(NORB), 3):
        score = float(pair_strength[p, q] + pair_strength[p, r] + pair_strength[q, r])
        # Both spin complements are retained as separate diagonal phases.
        records.append({"spatial_triple": [p, q, r], "spin_pattern": "alpha_alpha_beta", "orbitals": [p, q, NORB + r], "score": score})
        records.append({"spatial_triple": [p, q, r], "spin_pattern": "beta_beta_alpha", "orbitals": [NORB + p, NORB + q, r], "score": score})
    records.sort(key=lambda row: (-row["score"], row["orbitals"], row["spin_pattern"]))
    return records


def apply_three_body_jastrow(state: dict[tuple[int, int], complex], records: list[dict], angles: list[float]) -> dict[tuple[int, int], complex]:
    output = dict(state)
    for record, theta in zip(records, angles):
        orbitals = [int(value) for value in record["orbitals"]]
        for (alpha, beta), value in list(output.items()):
            mask = int(alpha) | (int(beta) << NORB)
            if all(mask & (1 << orbital) for orbital in orbitals):
                output[(alpha, beta)] = value * np.exp(-1j * float(theta))
    return output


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


def sample_candidate(g_edges, g_angles, records, givens_edges: int, triple_count: int, angle_scale: float, shots: int, seed: int, max_states: int):
    edges = list(zip(g_edges[:givens_edges], g_angles[:givens_edges]))
    selected = records[:triple_count]
    maximum = max(float(row["score"]) for row in selected) if selected else 1.0
    angles = [float(angle_scale * row["score"] / maximum) for row in selected]
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for edge, theta in edges:
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    state = apply_three_body_jastrow(state, selected, angles)
    for edge, theta in reversed(edges):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(int(seed))
    selected_indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in selected_indices], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max()), "givens_edges": len(edges), "three_body_terms": len(selected), "selected_terms": selected, "angles": angles}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--givens-edges", type=int, default=16)
    parser.add_argument("--triple-counts", nargs="+", type=int, default=[8, 16])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.30, 0.60, 1.00])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.givens_edges <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.triple_counts + args.angle_scales):
        parser.error("shots, givens-edges, counts, scales, and max-states must be positive")
    h1e, eri, ecore = load_fcidump(FCIDUMP)
    g_edges, g_angles = load_base()
    records = rank_triples(eri)
    results, arrays = [], {}
    started_all = time.perf_counter()
    ordinal = 0
    for count in args.triple_counts:
        for scale in args.angle_scales:
            candidate_id = f"three_body_g{args.givens_edges}_t{count}_s{scale:g}"
            started = time.perf_counter()
            row = {"candidate_id": candidate_id, "givens_edges": int(args.givens_edges), "triple_count": int(count), "angle_scale": float(scale), "status": "COMPLETED"}
            try:
                samples, metrics = sample_candidate(g_edges, g_angles, records, args.givens_edges, int(count), float(scale), args.shots, 20261060 + ordinal, args.max_states)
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
        "status": "LOCAL_ZERO_HQC_THREE_BODY_JASTROW_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "fcidump_sha256": sha256(FCIDUMP),
        "givens_source": str(BASE.relative_to(ROOT)),
        "givens_source_sha256": sha256(BASE),
        "selection_policy": "canonical-FCIDUMP pair-strength-ranked spatial triples with alpha-alpha-beta and beta-beta-alpha patterns; no public, DMRG, or measured support",
        "operator_definition": "G exp(-i sum theta_pqr n_p n_q n_r) G with sparse three-body density phases",
        "recovery_policy": "frequency-ranked measured support only; no Hamiltonian-ranked padding",
        "shots_per_candidate": int(args.shots),
        "givens_edges": int(args.givens_edges),
        "triple_counts": [int(value) for value in args.triple_counts],
        "angle_scales": [float(value) for value in args.angle_scales],
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation with diagonal three-body phases",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "ranked_triple_records": records,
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
