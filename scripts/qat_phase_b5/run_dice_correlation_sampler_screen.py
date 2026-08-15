"""Screen a Dice-derived held-out occupation-covariance G-J-G sampler."""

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
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NORB = 20
NELEC = (15, 15)
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
GRAPH = ROOT / "results/qat_phase_b5_2fe2s/correlations/dice_support_correlation_graph.json"
OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_correlation_sampler_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_base() -> dict:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    return next(row for row in payload["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3")


def build_spec(base: dict, graph: dict, family: str, count: int, layers: int, scale: float, angle_mode: str, graph_path: Path = GRAPH) -> CorrelatedSamplerSpec:
    g_edges = tuple(tuple(int(x) for x in edge) for edge in base["graph_edges"])
    g_angles = tuple(float(x) for x in base["parameters"])
    edges = tuple(tuple(int(x) for x in edge) for edge in graph["edge_sets"][family][str(count)])
    stability = graph["held_out_edge_stability"][family][str(count)]
    covariance = {(int(row["left"]), int(row["right"])): float(row["design_covariance"]) for row in stability}
    maximum = max(abs(covariance[edge]) for edge in edges)
    if angle_mode == "uniform":
        angles = tuple((0.18 if left < NORB <= right else 0.08) * float(scale) for left, right in edges)
    else:
        angles = tuple(0.40 * float(scale) * np.sign(covariance[edge]) * np.sqrt(abs(covariance[edge]) / maximum) for edge in edges)
    return CorrelatedSamplerSpec(
        candidate_id=f"b5_dice_cov_{family}_J{count}_L{layers}_S{scale:g}_{angle_mode}",
        g1_edges=g_edges,
        g1_angles=g_angles,
        jastrow_edges=edges,
        jastrow_angles=angles,
        g2_edges=g_edges,
        g2_angles=g_angles,
        seed=20260917,
        jastrow_layers=int(layers),
        ordering="lucj_u_j_u_dagger",
        source_artifacts=(str(BASE.relative_to(ROOT)), str(graph_path.relative_to(ROOT))),
        rationale="Dice top-10,000 held-out weighted occupation covariance selects Jastrow edges; Dice determinants are not appended to samples or recovery.",
    )


def analyze(spec: CorrelatedSamplerSpec, rows: np.ndarray, h1e, eri, ecore) -> dict:
    dets = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in dets if det.is_valid(*NELEC)]
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC) if len(valid) else ([], {})
    hf = get_hf_determinant(*NELEC)
    rank_counts: dict[str, int] = {}
    mixed = 0
    for det in valid:
        rank = str(det.excitation_rank(hf))
        rank_counts[rank] = rank_counts.get(rank, 0) + 1
        mixed += int(det.alpha != hf.alpha and det.beta != hf.beta)
    fixed = {}
    for k in (100, 500):
        if len(ordering) >= k:
            projection = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {"energy_Eh": float(projection.variational_energy), "residual_norm": float(projection.residual_norm), "converged": bool(projection.converged)}
        else:
            fixed[str(k)] = {"status": "support_shortfall"}
    return {"candidate": spec.manifest(), "resource_metrics": resource_metrics(spec), "sector_metrics": sector_counts(rows), "unique_valid_determinants": len(ordering), "mixed_spin_valid_shots": mixed, "excitation_rank_counts_over_valid": rank_counts, "ranking": ranking, "fixed_budget_variational": fixed}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--backend", choices=("cudaq_mps_direct", "cudaq_tensornet_direct"), default="cudaq_mps_direct")
    parser.add_argument("--max-bond", type=int, default=64)
    parser.add_argument("--family", choices=("cross_spin", "same_spin", "combined"), default="cross_spin")
    parser.add_argument("--counts", nargs="+", type=int, default=[8, 16])
    parser.add_argument("--layers", nargs="+", type=int, default=[1])
    parser.add_argument("--scales", nargs="+", type=float, default=[1.0, 2.0])
    parser.add_argument("--angle-mode", choices=("uniform", "covariance"), default="covariance")
    parser.add_argument("--graph", type=Path, default=GRAPH)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_bond <= 0 or any(value <= 0 for value in args.counts + args.layers + args.scales):
        parser.error("shots, max-bond, counts, layers, and scales must be positive")
    base = load_base()
    graph_path = args.graph if args.graph.is_absolute() else ROOT / args.graph
    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    h1e, eri, ecore = load_integrals()
    rows_by_candidate, results = {}, []
    for index, count in enumerate(args.counts):
        for layers in args.layers:
            for scale in args.scales:
                spec = build_spec(base, graph, args.family, count, layers, scale, args.angle_mode, graph_path)
                if args.backend == "cudaq_mps_direct":
                    rows = sample_with_cudaq_direct_mps(spec, shots=args.shots, seed=20260917 + index, max_bond_dimension=args.max_bond)
                else:
                    rows = sample_with_cudaq_direct_tensornet(spec, shots=args.shots, seed=20260917 + index)
                rows_by_candidate[spec.candidate_id] = rows
                results.append(analyze(spec, rows, h1e, eri, ecore))
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {"schema_version": 1, "status": "LOCAL_ZERO_HQC_DICE_CORRELATION_SAMPLER_SCREEN", "system": "2fe_2s_30e_20o", "shots_per_candidate": args.shots, "backend": args.backend, "max_bond_dimension": args.max_bond, "family": args.family, "counts": args.counts, "layers": args.layers, "scales": args.scales, "angle_mode": args.angle_mode, "graph_source": str(graph_path.relative_to(ROOT)), "graph_sha256": sha256(graph_path), "raw_sample_archive": str(archive.relative_to(ROOT)), "proposal_policy": "measured valid determinant ordering only; Dice support is used for held-out graph design and never appended to samples or recovery bases", "provider_calls": 0, "new_emulator_hqc": 0, "new_physical_hqc": 0, "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(), "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__}, "results": results}
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate"]["candidate_id"], "unique": row["unique_valid_determinants"], "K500": row["fixed_budget_variational"].get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
