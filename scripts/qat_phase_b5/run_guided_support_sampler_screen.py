"""Screen samplers using a held-out guided-support correlation graph.

The graph selects circuit edges only.  The public guided determinants are
never appended to measured samples or variational recovery spaces.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.correlated_sampler import (
    CorrelatedSamplerSpec,
    resource_metrics,
    sample_with_cudaq_direct_mps,
    sample_with_cudaq_direct_tensornet,
    sector_counts,
)
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NORB = 20
NELEC = (15, 15)
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
GRAPH = ROOT / "results/qat_phase_b5_2fe2s/correlations/guided_support_correlation_graph.json"
B4_TARGET = ROOT / "results/qat_phase_b4_2fe2s/target_manifold.json"
GUIDED = ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_state.csv"
OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/guided_support_sampler_screen.json"
SHOTS = 1000


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_base() -> dict:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    return next(row for row in payload["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3")


def guided_weights() -> dict[tuple[int, int], float]:
    def bits_to_int(bits: str) -> int:
        return sum(1 << index for index, value in enumerate(bits) if value == "1")
    import csv
    with GUIDED.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    return {(bits_to_int(row["alpha"]), bits_to_int(row["beta"])): float(row["coefficient"]) ** 2 for row in rows}


def b4_target() -> dict[tuple[int, int], float]:
    payload = json.loads(B4_TARGET.read_text(encoding="utf-8"))
    return {(int(row["alpha"]), int(row["beta"])): float(row["absolute_coefficient"]) ** 2 for row in payload["target_determinants"]}


def build_spec(base: dict, graph: dict, family: str, count: int, layers: int, jastrow_scale: float, angle_mode: str) -> CorrelatedSamplerSpec:
    g_edges = tuple(tuple(int(x) for x in edge) for edge in base["graph_edges"])
    g_angles = tuple(float(x) for x in base["parameters"])
    j_edges = tuple(tuple(int(x) for x in edge) for edge in graph["edge_sets"][family][str(count)])
    if angle_mode == "uniform":
        j_angles = tuple(
            (0.18 if left < NORB <= right else 0.08) * float(jastrow_scale)
            for left, right in j_edges
        )
    else:
        stability = graph["held_out_edge_stability"][family][str(count)]
        covariance = {(int(row["left"]), int(row["right"])): float(row["design_covariance"]) for row in stability}
        maximum = max(abs(covariance[edge]) for edge in j_edges)
        j_angles = tuple(
            0.40 * float(jastrow_scale) * np.sign(covariance[edge]) * np.sqrt(abs(covariance[edge]) / maximum)
            for edge in j_edges
        )
    candidate_id = f"b5_guided_{family}_J{count}_L{layers}_S{jastrow_scale:g}_LUCJ"
    return CorrelatedSamplerSpec(
        candidate_id=candidate_id,
        g1_edges=g_edges,
        g1_angles=g_angles,
        jastrow_edges=j_edges,
        jastrow_angles=j_angles,
        g2_edges=g_edges,
        g2_angles=g_angles,
        seed=20260814,
        jastrow_layers=layers,
        ordering="lucj_u_j_u_dagger",
        source_artifacts=(str(BASE.relative_to(ROOT)), str(GRAPH.relative_to(ROOT))),
        rationale=f"Held-out coefficient-weighted guided-support covariance graph with {angle_mode} Jastrow angles; public support is used for edge design only.",
    )


def analyze(spec: CorrelatedSamplerSpec, rows: np.ndarray, b4: dict, guided: dict, h1e, eri, ecore) -> dict:
    dets = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in dets if det.is_valid(*NELEC)]
    unique = set((det.alpha, det.beta) for det in valid)
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC) if len(valid) else ([], {})
    b4_mass = sum(b4.values())
    guided_mass = sum(guided.values())
    result = {
        "candidate": spec.manifest(),
        "sector_metrics": sector_counts(rows),
        "unique_valid_determinants": len(unique),
        "b4_target_hits_unique": len(unique & set(b4)),
        "b4_target_mass_fraction": float(sum(b4.get(key, 0.0) for key in unique) / b4_mass),
        "guided_support_hits_unique": len(unique & set(guided)),
        "guided_support_weight_fraction": float(sum(guided.get(key, 0.0) for key in unique) / guided_mass),
        "guided_support_mixed_spin_hits": sum(int(alpha != (1 << 15) - 1 and beta != (1 << 15) - 1) for alpha, beta in unique & set(guided)),
        "ranking": ranking,
        "fixed_budget_variational": {},
    }
    for k in (100, 500):
        if len(ordering) >= k:
            projection = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            result["fixed_budget_variational"][str(k)] = {
                "energy_Eh": float(projection.variational_energy),
                "residual_norm": float(projection.residual_norm),
                "converged": bool(projection.converged),
            }
        else:
            result["fixed_budget_variational"][str(k)] = {"status": "support_shortfall"}
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=SHOTS)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--backend", choices=("cudaq_tensornet_direct", "cudaq_mps_direct"), default="cudaq_mps_direct")
    parser.add_argument("--max-bond", type=int, default=64)
    parser.add_argument("--jastrow-scale", type=float, default=4.0)
    parser.add_argument("--angle-mode", choices=("uniform", "covariance"), default="uniform")
    parser.add_argument("--layers", type=int, default=2)
    parser.add_argument("--family", choices=("cross_spin", "same_spin", "combined"), default="cross_spin")
    parser.add_argument("--counts", nargs="+", type=int, default=[8, 16, 24, 32])
    args = parser.parse_args()
    if args.shots <= 0 or args.layers <= 0 or args.jastrow_scale <= 0:
        parser.error("shots, layers, and jastrow-scale must be positive")
    base = load_base()
    graph = json.loads(GRAPH.read_text(encoding="utf-8"))
    b4 = b4_target()
    guided = guided_weights()
    h1e, eri, ecore = load_integrals()
    rows_by_candidate = {}
    results = []
    for index, count in enumerate(args.counts):
        spec = build_spec(base, graph, args.family, count, args.layers, args.jastrow_scale, args.angle_mode)
        if args.backend == "cudaq_mps_direct":
            rows = sample_with_cudaq_direct_mps(
                spec,
                shots=args.shots,
                seed=20260814 + index,
                max_bond_dimension=args.max_bond,
            )
        else:
            rows = sample_with_cudaq_direct_tensornet(spec, shots=args.shots, seed=20260814 + index)
        rows_by_candidate[spec.candidate_id] = rows
        results.append(analyze(spec, rows, b4, guided, h1e, eri, ecore))
    output = args.output if args.output.is_absolute() else ROOT / args.output
    sample_archive = output.with_suffix(".npz")
    np.savez_compressed(sample_archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_GUIDED_SUPPORT_SAMPLER_SCREEN",
        "system": "2fe_2s_30e_20o",
        "shots_per_candidate": args.shots,
        "backend": args.backend,
        "max_bond_dimension": args.max_bond,
        "ordering": "lucj_u_j_u_dagger",
        "jastrow_scale": args.jastrow_scale,
        "angle_mode": args.angle_mode,
        "jastrow_layers": args.layers,
        "graph_source": str(GRAPH.relative_to(ROOT)),
        "graph_sha256": sha256(GRAPH),
        "raw_sample_archive": str(sample_archive.relative_to(ROOT)),
        "b4_target_source": str(B4_TARGET.relative_to(ROOT)),
        "guided_support_source": str(GUIDED.relative_to(ROOT)),
        "guided_support_sha256": sha256(GUIDED),
        "proposal_policy": "measured valid determinant ordering only; public guided support is used for graph design/diagnostics and is never appended to samples or recovery bases",
        "provider_calls": 0,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "results": results,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    best = min(results, key=lambda row: row["fixed_budget_variational"].get("100", {}).get("energy_Eh", 0.0))
    print(json.dumps({"status": payload["status"], "candidates": len(results), "best_k100": best}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
