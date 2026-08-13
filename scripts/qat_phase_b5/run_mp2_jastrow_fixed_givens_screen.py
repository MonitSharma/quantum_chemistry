"""Screen MP2-derived Jastrow angles with the frozen generation-2 Givens pool.

This keeps the hardware-oriented sparse Givens scaffold used by the B5 local
sampler, but replaces hand-scaled Jastrow angles with the cross-spin diagonal
Coulomb factors obtained from a deterministic active-space MP2 t2
factorization.  It is a zero-HQC local screen; no target determinants are
inserted into the sample or recovery basis.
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

from chemistry.budget_sqd.correlated_sampler import CorrelatedSamplerSpec, resource_metrics, sample_with_cudaq_direct_tensornet, sector_counts
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NORB = 20
NOCC = 15
NVIRT = 5
NELEC = (15, 15)
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
GRAPH = ROOT / "results/qat_phase_b5_2fe2s/correlations/guided_support_correlation_graph.json"
OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/mp2_jastrow_fixed_givens_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mp2_factor(h1e: np.ndarray, eri: np.ndarray, pairs: list[tuple[int, int]], reps: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    import ffsim

    fock = np.asarray(h1e, dtype=float).copy()
    for p in range(NORB):
        for q in range(NORB):
            fock[p, q] += sum(2.0 * eri[p, q, i, i] - eri[p, i, i, q] for i in range(NOCC))
    eps = np.diag(fock).copy()
    t2 = np.zeros((NOCC, NOCC, NVIRT, NVIRT), dtype=float)
    for i in range(NOCC):
        for j in range(NOCC):
            for a in range(NVIRT):
                for b in range(NVIRT):
                    aa, bb = NOCC + a, NOCC + b
                    denominator = eps[i] + eps[j] - eps[aa] - eps[bb]
                    t2[i, j, a, b] = (2.0 * eri[i, aa, j, bb] - eri[i, bb, j, aa]) / denominator
    op = ffsim.UCJOpSpinBalanced.from_t_amplitudes(
        t2, n_reps=reps, interaction_pairs=([], pairs), tol=1e-3, optimize=False
    )
    return t2, op.diag_coulomb_mats[:, 1].copy(), eps


def load_base() -> dict:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    return next(row for row in payload["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3")


def build_candidates(base: dict, factors: np.ndarray, scale: float) -> list[CorrelatedSamplerSpec]:
    g_edges = tuple(tuple(int(x) for x in edge) for edge in base["graph_edges"])
    g_angles = tuple(float(x) for x in base["parameters"])
    candidates = []
    for layer in range(factors.shape[0]):
        pairs = [(i, j) for i in range(NORB) for j in range(NORB) if abs(float(factors[layer, i, j])) > 1e-12]
        # ffsim's UCJ layer uses time=-1, so its cross-spin CPhase angle is
        # +Z[i,j].  CorrelatedSamplerSpec encodes CP(-theta), hence theta=-Z.
        edges = tuple((i, NORB + j) for i, j in pairs)
        angles = tuple(-scale * float(factors[layer, i, j]) for i, j in pairs)
        candidates.append(CorrelatedSamplerSpec(
            candidate_id=f"b5_mp2_jastrow_layer_{layer + 1}_S{scale:g}_fixed_givens",
            g1_edges=g_edges,
            g1_angles=g_angles,
            jastrow_edges=edges,
            jastrow_angles=angles,
            g2_edges=g_edges,
            g2_angles=g_angles,
            seed=20260816 + layer,
            jastrow_layers=1,
            ordering="lucj_u_j_u_dagger",
            source_artifacts=(str(BASE.relative_to(ROOT)), str(GRAPH.relative_to(ROOT))),
            rationale="MP2 t2 double-factorization cross-spin diagonal factors with frozen generation-2 Givens scaffold; public support used only for graph provenance",
        ))
    return candidates


def analyze(spec: CorrelatedSamplerSpec, rows: np.ndarray, h1e, eri, ecore) -> dict:
    dets = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in dets if det.is_valid(*NELEC)]
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC) if valid else ([], {})
    fixed = {}
    for k in (100, 500):
        if len(ordering) >= k:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm), "converged": bool(result.converged)}
        else:
            fixed[str(k)] = {"status": "support_shortfall"}
    return {"candidate": spec.manifest(), "resource_metrics": resource_metrics(spec), "sector_metrics": sector_counts(rows), "unique_valid_determinants": len(ordering), "ranking": ranking, "fixed_budget_variational": fixed}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--reps", type=int, default=2)
    parser.add_argument("--scale", type=float, default=10.0)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.reps <= 0 or args.scale <= 0:
        parser.error("shots, reps, and scale must be positive")
    h1e, eri, ecore = load_integrals()
    # Retain only unique upper-triangular spatial pairs from the frozen J8
    # graph, including its diagonal; ffsim accepts these for alpha-beta terms.
    graph = json.loads(GRAPH.read_text(encoding="utf-8"))
    pairs = sorted({(min(int(a), int(b) - NORB), max(int(a), int(b) - NORB)) for a, b in graph["edge_sets"]["cross_spin"]["8"]})
    t2, factors, orbital_energies = mp2_factor(h1e, eri, pairs, args.reps)
    base = load_base()
    started = time.perf_counter()
    rows_by_candidate = {}
    results = []
    for index, spec in enumerate(build_candidates(base, factors, args.scale)):
        rows = sample_with_cudaq_direct_tensornet(spec, shots=args.shots, seed=20260816 + index)
        rows_by_candidate[spec.candidate_id] = rows
        results.append(analyze(spec, rows, h1e, eri, ecore))
    output = args.output if args.output.is_absolute() else ROOT / args.output
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_MP2_DERIVED_JASTROW_SCREEN",
        "system": "2fe_2s_30e_20o",
        "shots_per_candidate": args.shots,
        "repetitions": args.reps,
        "angle_scale": args.scale,
        "backend": "cudaq_tensornet_direct",
        "proposal_policy": "samples are generated only by the frozen Givens scaffold plus MP2-derived Jastrow phases; no public determinant is appended",
        "recovery_policy": "frequency-ranked measured support with exact joint variational K=100/K=500 projection; no Hamiltonian-ranked padding",
        "cross_spin_pairs": [list(pair) for pair in pairs],
        "t2_shape": list(t2.shape),
        "t2_frobenius_norm": float(np.linalg.norm(t2)),
        "t2_max_abs": float(np.max(np.abs(t2))),
        "t2_sha256": hashlib.sha256(t2.tobytes()).hexdigest(),
        "factor_sha256": hashlib.sha256(factors.tobytes()).hexdigest(),
        "orbital_energies": [float(x) for x in orbital_energies],
        "source_artifacts": [str(BASE.relative_to(ROOT)), str(GRAPH.relative_to(ROOT)), "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_rhf.npz"],
        "source_hashes": {str(BASE.relative_to(ROOT)): sha256(BASE), str(GRAPH.relative_to(ROOT)): sha256(GRAPH)},
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary = [{"candidate": row["candidate"]["candidate_id"], "unique": row["unique_valid_determinants"], "K100": row["fixed_budget_variational"]["100"]} for row in results]
    print(json.dumps({"status": payload["status"], "results": summary, "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
