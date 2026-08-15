"""Zero-HQC local screen for sparse correlated G-J-G samplers.

This script uses the frozen generation-2 Givens graph for the Gaussian layers
and adds explicit DMRG-covariance-selected same-spin/cross-spin Jastrow edges.
It samples the joint 40-qubit circuit with local Aer/CUDA-Q MPS, then applies
the existing measurement-only ranking and exact-joint variational solver.
"""
from __future__ import annotations

import json
import sys
import argparse
import hashlib
import platform
import subprocess
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.correlated_sampler import (
    CorrelatedSamplerSpec,
    build_qiskit_circuit,
    resource_metrics,
    sample_with_aer_mps,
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
CORRELATIONS = ROOT / "results/qat_phase_b5_2fe2s/correlations/dmrg_partial_correlation_diagnostic.json"
TARGET = ROOT / "results/qat_phase_b4_2fe2s/target_manifold.json"
FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_local_screen.json"
SHOTS = 1000


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_base() -> dict:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    return next(row for row in payload["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3")


def covariance_edges() -> list[tuple[int, int]]:
    diagnostic = json.loads(CORRELATIONS.read_text(encoding="utf-8"))
    ordering = [int(value) for value in diagnostic["source_artifacts"].get("ordering_indices", [])]
    # The extraction report stores reordered-space edge labels. The report did
    # not repeat ordering_indices in source_artifacts in older versions; use the
    # explicit inventory ordering when needed.
    if not ordering:
        extraction = json.loads((ROOT / "results/qat_phase_b5_2fe2s/dmrg/dmrg_reference_extraction.json").read_text(encoding="utf-8"))
        ordering = [int(value) for value in extraction["ordering_indices"]]
    inverse = {reordered: original for reordered, original in enumerate(ordering)}
    edges = []
    for row in diagnostic["occupation"]["edge_sets"]["64"]:
        left, right = inverse[int(row["left"])], inverse[int(row["right"])]
        edge = tuple(sorted((left, right)))
        if edge not in edges:
            edges.append(edge)
    return edges


def build_spec(
    base: dict,
    corr: list[tuple[int, int]],
    family: str,
    count: int,
    layer: int = 1,
    jastrow_scale: float = 1.0,
    ordering: str = "g_j_g",
) -> CorrelatedSamplerSpec:
    g_edges = tuple(tuple(int(x) for x in edge) for edge in base["graph_edges"])
    g_angles = tuple(float(x) for x in base["parameters"])
    # Explicit cross-spin interactions: on-site terms first, then covariance
    # edges. This guarantees every screened family includes alpha-beta terms.
    cross_spatial = [(i, i) for i in range(NORB)] + corr
    cross_spatial = cross_spatial[:count]
    j_edges: list[tuple[int, int]] = []
    j_angles: list[float] = []
    for left, right in cross_spatial:
        j_edges.append((int(left), int(NORB + right)))
        strength = (0.12 if left == right else 0.18) * float(jastrow_scale)
        j_angles.append(float(strength))
    if family == "combined":
        # Add same-spin copies of the strongest covariance edges, while keeping
        # the cross-spin component explicit and dominant.
        for left, right in corr[: max(1, count // 2)]:
            j_edges.extend([(int(left), int(right)), (int(NORB + left), int(NORB + right))])
            j_angles.extend([0.08 * float(jastrow_scale), 0.08 * float(jastrow_scale)])
    if family == "same_spin":
        j_edges = []
        j_angles = []
        for left, right in corr[:count]:
            j_edges.extend([(int(left), int(right)), (int(NORB + left), int(NORB + right))])
            j_angles.extend([0.08 * float(jastrow_scale), 0.08 * float(jastrow_scale)])
    scale_suffix = "" if float(jastrow_scale) == 1.0 else f"_S{float(jastrow_scale):g}"
    ordering_suffix = "" if ordering == "g_j_g" else "_LUCJ"
    candidate_id = f"b5_{family}_jastrow_{count}_L{layer}{scale_suffix}{ordering_suffix}"
    return CorrelatedSamplerSpec(
        candidate_id=candidate_id,
        g1_edges=g_edges,
        g1_angles=g_angles,
        jastrow_edges=tuple(j_edges),
        jastrow_angles=tuple(j_angles),
        g2_edges=g_edges,
        g2_angles=tuple(float(layer) * x for x in g_angles),
        seed=20260813,
        jastrow_layers=int(layer),
        ordering=ordering,
        source_artifacts=(str(BASE.relative_to(ROOT)), str(CORRELATIONS.relative_to(ROOT))),
        rationale=f"generation-2 {ordering} local screen; {family} Jastrow edges from partial block2 density covariance",
    )


def target_map() -> tuple[dict[tuple[int, int], float], float]:
    rows = json.loads(TARGET.read_text(encoding="utf-8"))["target_determinants"]
    values = {(int(row["alpha"]), int(row["beta"])): float(row["absolute_coefficient"]) ** 2 for row in rows}
    return values, float(sum(values.values()))


def analyze(spec: CorrelatedSamplerSpec, rows: np.ndarray, target_weights: dict[tuple[int, int], float], target_mass: float, h1e, eri, ecore) -> dict:
    dets = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in dets if det.is_valid(*NELEC)]
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC) if len(valid) else ([], {})
    hf = Determinant((1 << 15) - 1, (1 << 15) - 1)
    target_hits = {(det.alpha, det.beta) for det in valid if (det.alpha, det.beta) in target_weights}
    rank_counts = {str(rank): 0 for rank in range(5)}
    mixed_spin = 0
    for det in valid:
        rank = det.excitation_rank(hf)
        rank_counts[str(min(rank, 4))] += 1
        alpha_changed = det.alpha != hf.alpha
        beta_changed = det.beta != hf.beta
        mixed_spin += int(alpha_changed and beta_changed)
    captured_mass = float(sum(target_weights.get((det.alpha, det.beta), 0.0) for det in set(valid)) / target_mass) if target_mass else 0.0
    result = {
        "candidate": spec.manifest(),
        "resource_metrics": resource_metrics(spec),
        "sector_metrics": sector_counts(rows),
        "unique_valid_determinants": int(len(set(valid))),
        "target_hits_unique": int(len(target_hits)),
        "target_hit_rate_over_valid": float(sum((det.alpha, det.beta) in target_weights for det in valid) / len(valid)) if valid else 0.0,
        "captured_target_coefficient_mass_within_1000_proxy": captured_mass,
        "excitation_rank_counts_over_valid": rank_counts,
        "mixed_spin_valid_shots": int(mixed_spin),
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
    parser = argparse.ArgumentParser(description="Run the zero-HQC local correlated-sampler screen.")
    parser.add_argument("--shots", type=int, default=SHOTS, help="shots per candidate; use 1000 for the planned screen")
    parser.add_argument("--max-bond", type=int, default=256, help="CUDA-Q MPS maximum bond dimension")
    parser.add_argument("--candidate-limit", type=int, default=4, help="number of candidates to run")
    parser.add_argument("--jastrow-scale", type=float, default=1.0, help="scale for Jastrow angles in this bounded screen")
    parser.add_argument("--family", choices=("cross_spin", "same_spin", "combined"), default=None, help="screen one explicit family")
    parser.add_argument("--jastrow-count", type=int, default=None, help="screen one explicit Jastrow-edge count")
    parser.add_argument("--jastrow-layers", type=int, default=1, help="number of Jastrow layers for an explicit candidate")
    parser.add_argument("--ordering", choices=("g_j_g", "lucj_u_j_u_dagger"), default="g_j_g", help="ansatz ordering; canonical LUCJ uses U J U-dagger")
    parser.add_argument("--output", type=Path, default=OUT, help="JSON output path for this bounded screen")
    parser.add_argument(
        "--layout",
        choices=("canonical", "interleaved_spin"),
        default="interleaved_spin",
        help="local tensor-network qubit ordering; logical measurement order is preserved",
    )
    parser.add_argument(
        "--backend",
        choices=("aer_mps", "cudaq_tensornet_direct"),
        default="cudaq_tensornet_direct",
        help="local zero-HQC simulator backend",
    )
    args = parser.parse_args()
    if args.shots <= 0:
        parser.error("--shots must be positive")
    base = load_base()
    corr = covariance_edges()
    target_weights, target_mass = target_map()
    h1e, eri, ecore = load_integrals()
    if args.jastrow_count is not None:
        if args.jastrow_count <= 0 or args.jastrow_layers <= 0:
            parser.error("--jastrow-count and --jastrow-layers must be positive")
        specs = [build_spec(
            base,
            corr,
            args.family or "cross_spin",
            args.jastrow_count,
            layer=args.jastrow_layers,
            jastrow_scale=args.jastrow_scale,
            ordering=args.ordering,
        )]
    else:
        specs = [
            build_spec(base, corr, "cross_spin", 8, jastrow_scale=args.jastrow_scale, ordering=args.ordering),
            build_spec(base, corr, "cross_spin", 16, jastrow_scale=args.jastrow_scale, ordering=args.ordering),
            build_spec(base, corr, "cross_spin", 24, jastrow_scale=args.jastrow_scale, ordering=args.ordering),
            build_spec(base, corr, "combined", 16, jastrow_scale=args.jastrow_scale, ordering=args.ordering),
        ][:args.candidate_limit]
    rows_by_candidate = {}
    results = []
    for index, spec in enumerate(specs):
        if args.backend == "cudaq_tensornet_direct":
            rows = sample_with_cudaq_direct_tensornet(spec, shots=args.shots, seed=20260813 + index)
        else:
            rows = sample_with_aer_mps(
                spec,
                shots=args.shots,
                seed=20260813 + index,
                max_bond_dimension=args.max_bond,
                layout=args.layout,
            )
        rows_by_candidate[spec.candidate_id] = rows
        results.append(analyze(spec, rows, target_weights, target_mass, h1e, eri, ecore))
    output_path = args.output if args.output.is_absolute() else ROOT / args.output
    sample_path = output_path.with_suffix(".npz")
    np.savez_compressed(sample_path, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_CORRELATED_SAMPLER_SCREEN",
        "system": "2fe_2s_30e_20o",
        "source_artifacts": [
            str(BASE.relative_to(ROOT)),
            str(CORRELATIONS.relative_to(ROOT)),
            str(TARGET.relative_to(ROOT)),
        ],
        "source_hashes": {
            str(BASE.relative_to(ROOT)): sha256(BASE),
            str(CORRELATIONS.relative_to(ROOT)): sha256(CORRELATIONS),
            str(TARGET.relative_to(ROOT)): sha256(TARGET),
            str(FCIDUMP.relative_to(ROOT)): sha256(FCIDUMP),
        },
        "canonical_fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "canonical_fcidump_sha256": sha256(FCIDUMP),
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip(),
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "numpy": np.__version__,
        },
        "shots_per_candidate": args.shots,
        "max_bond_dimension": args.max_bond,
        "local_simulator_layout": args.layout,
        "local_simulator_backend": args.backend,
        "jastrow_scale": args.jastrow_scale,
        "ansatz_ordering": args.ordering,
        "target_source": str(TARGET.relative_to(ROOT)),
        "target_definition": "B4 independent selected-CI top-1000 proxy; coefficient mass is normalized within that proxy",
        "reference_correlation_source": str(CORRELATIONS.relative_to(ROOT)),
        "raw_sample_archive": str(sample_path.relative_to(ROOT)),
        "raw_sample_archive_sha256": sha256(sample_path),
        "provider_calls": 0,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "results": results,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    best = sorted(
        results,
        key=lambda row: row["fixed_budget_variational"].get("500", {}).get("energy_Eh", 0.0),
    )[:3]
    print(json.dumps({"status": payload["status"], "candidates": len(results), "best": best}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
