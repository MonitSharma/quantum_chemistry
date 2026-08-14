"""Run a held-out adaptive Jastrow-angle screen with no provider calls.

The edge set is fixed by the held-out expanded-DMRG covariance graph.  A small
prospectively seeded angle family is screened on independent design shots; the
best candidates are then re-sampled on independent confirmation shots.  No
reference determinant, public support, or measured determinant is inserted
into a circuit or recovery space.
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
    sample_with_aer_mps,
    sample_with_cudaq_mps,
    sample_with_cudaq_direct_mps,
    sample_with_cudaq_direct_tensornet,
    sector_counts,
)
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5 import screen_correlated_samplers as baseline

NORB = 20
NELEC = (15, 15)
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
GRAPH = ROOT / "results/qat_phase_b5_2fe2s/correlations/expanded_dmrg_spin_graph.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/adaptive_jastrow_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def logical_resource_metrics(spec: CorrelatedSamplerSpec) -> dict:
    """Return resource counts without importing Qiskit in the CUDA-Q env."""
    return {
        "g1_givens_interactions": len(spec.g1_edges),
        "g2_givens_interactions": len(spec.g2_edges),
        "jastrow_layers": int(spec.jastrow_layers),
        "jastrow_phase_interactions_per_layer": len(spec.jastrow_edges),
        "jastrow_phase_interactions": len(spec.jastrow_edges) * int(spec.jastrow_layers),
        "same_spin_jastrow_interactions": spec.same_spin_jastrow_count * int(spec.jastrow_layers),
        "cross_spin_jastrow_interactions": spec.cross_spin_jastrow_count * int(spec.jastrow_layers),
        "logical_two_qubit_interactions": len(spec.g1_edges) + len(spec.g2_edges) + len(spec.jastrow_edges) * int(spec.jastrow_layers),
        "cost_status": "logical_counts_only_qiskit_free_runner",
    }


def load_base() -> dict:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    return next(row for row in payload["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3")


def load_edges_and_covariance(count: int) -> tuple[list[tuple[int, int]], np.ndarray, list[dict]]:
    payload = json.loads(GRAPH.read_text(encoding="utf-8"))
    rows = payload["held_out_edge_stability"]["cross_spin"][str(count)]
    edges = [(int(row["left"]), int(row["right"])) for row in rows]
    signed = np.asarray([float(row["validation_covariance"]) for row in rows], dtype=float)
    return edges, signed, rows


def candidate_specs(base: dict, count: int, seed: int) -> list[CorrelatedSamplerSpec]:
    edges, signed, rows = load_edges_and_covariance(count)
    if not np.all(np.isfinite(signed)) or np.max(np.abs(signed)) <= 0.0:
        raise RuntimeError("held-out covariance graph has no finite nonzero edge weights")
    normalized = signed / np.max(np.abs(signed))
    patterns: list[tuple[str, np.ndarray]] = []
    for scale in (0.25, 0.50, 0.75, 1.00):
        patterns.append((f"signed_sqrt_S{scale:g}", 0.40 * scale * np.sign(normalized) * np.sqrt(np.abs(normalized))))
    for scale in (0.50, 1.00, 2.00, 4.00):
        patterns.append((f"signed_linear_S{scale:g}", 0.40 * scale * normalized))
    # The perturbations are fixed before sampling and use only the held-out
    # covariance design values.  They are a small adaptive family, not a
    # post-selected quantum-support injection.
    rng = np.random.default_rng(int(seed))
    base_pattern = 0.40 * np.sign(normalized) * np.sqrt(np.abs(normalized))
    for index in range(4):
        multiplier = rng.uniform(0.55, 1.45, size=len(edges))
        direction = -1.0 if index % 2 else 1.0
        patterns.append((f"heldout_perturbation_{index+1:02d}", direction * base_pattern * multiplier))
    g_edges = tuple(tuple(int(x) for x in edge) for edge in base["graph_edges"])
    g_angles = tuple(float(x) for x in base["parameters"])
    specs = []
    for label, angles in patterns:
        specs.append(
            CorrelatedSamplerSpec(
                candidate_id=f"adaptive_cross_spin_J{count}_{label}",
                g1_edges=g_edges,
                g1_angles=g_angles,
                jastrow_edges=tuple((left, NORB + (right - NORB)) for left, right in edges),
                jastrow_angles=tuple(float(value) for value in angles),
                g2_edges=g_edges,
                g2_angles=g_angles,
                seed=int(seed),
                source_artifacts=(str(BASE.relative_to(ROOT)), str(GRAPH.relative_to(ROOT))),
                rationale=(
                    "held-out expanded-DMRG cross-spin covariance edges; "
                    "prospective validation-covariance angle family"
                ),
            )
        )
    return specs


def analyze(rows: np.ndarray, h1e, eri, ecore) -> dict:
    dets = [Determinant.from_sqd_convention(row) for row in np.asarray(rows, dtype=bool)]
    valid = [det for det in dets if det.is_valid(*NELEC)]
    if valid:
        canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
        ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC)
    else:
        ordering, ranking = [], {}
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
        "sector_metrics": sector_counts(rows),
        "valid_shots": int(len(valid)),
        "unique_valid_determinants": int(len(set(valid))),
        "mixed_spin_valid_shots": int(sum(det.alpha != hf.alpha and det.beta != hf.beta for det in valid)),
        "fixed_budget_variational": fixed,
        "ranking": ranking,
    }


def sample(spec: CorrelatedSamplerSpec, shots: int, seed: int, backend: str, max_bond: int, layout: str) -> np.ndarray:
    if backend == "cudaq_tensornet":
        return sample_with_cudaq_direct_tensornet(spec, shots=shots, seed=seed)
    if backend == "cudaq_direct_mps":
        return sample_with_cudaq_direct_mps(spec, shots=shots, seed=seed, max_bond_dimension=max_bond)
    if backend == "cudaq_mps":
        return sample_with_cudaq_mps(spec, shots=shots, seed=seed, max_bond_dimension=max_bond)
    return sample_with_aer_mps(spec, shots=shots, seed=seed, max_bond_dimension=max_bond, layout=layout)


def energy_key(row: dict) -> float:
    return float(row["analysis"]["fixed_budget_variational"].get("100", {}).get("energy_Eh", 0.0))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--edge-count", type=int, default=8)
    parser.add_argument("--design-shots", type=int, default=250)
    parser.add_argument("--confirmation-shots", type=int, default=1000)
    parser.add_argument("--candidate-limit", type=int, default=12)
    parser.add_argument("--confirm-top", type=int, default=3)
    parser.add_argument("--seed", type=int, default=20260827)
    parser.add_argument("--max-bond", type=int, default=64)
    parser.add_argument("--backend", choices=("cudaq_direct_mps", "cudaq_mps", "cudaq_tensornet", "aer_mps"), default="cudaq_direct_mps")
    parser.add_argument("--layout", choices=("canonical", "interleaved_spin"), default="interleaved_spin")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.edge_count <= 0 or args.design_shots <= 0 or args.confirmation_shots <= 0 or args.confirm_top <= 0 or args.candidate_limit <= 0 or args.max_bond <= 0:
        parser.error("edge-count, shots, candidate-limit, confirm-top, and max-bond must be positive")
    base = load_base()
    specs = candidate_specs(base, args.edge_count, args.seed)[: args.candidate_limit]
    h1e, eri, ecore = baseline.load_integrals()
    rows_by_candidate: dict[str, np.ndarray] = {}
    design_results = []
    for index, spec in enumerate(specs):
        rows = sample(spec, args.design_shots, args.seed + index, args.backend, args.max_bond, args.layout)
        rows_by_candidate[f"design__{spec.candidate_id}"] = rows
        design_results.append({
            "candidate": spec.manifest(),
            "resource_metrics": logical_resource_metrics(spec),
            "analysis": analyze(rows, h1e, eri, ecore),
            "shots": int(args.design_shots),
            "seed": int(args.seed + index),
        })
    ranked = sorted(design_results, key=energy_key)
    selected = ranked[: min(args.confirm_top, len(ranked))]
    confirmation_results = []
    for index, item in enumerate(selected):
        spec = CorrelatedSamplerSpec(**{
            key: tuple(tuple(x) for x in value) if key.endswith("_edges") else tuple(value) if key.endswith("_angles") else value
            for key, value in item["candidate"].items()
            if key in {"candidate_id", "g1_edges", "g1_angles", "jastrow_edges", "jastrow_angles", "g2_edges", "g2_angles", "seed", "jastrow_layers", "ordering", "source_artifacts", "rationale"}
        })
        sample_seed = args.seed + 1000 + index
        rows = sample(spec, args.confirmation_shots, sample_seed, args.backend, args.max_bond, args.layout)
        rows_by_candidate[f"confirmation__{spec.candidate_id}"] = rows
        confirmation_results.append({
            "candidate": spec.manifest(),
            "resource_metrics": logical_resource_metrics(spec),
            "analysis": analyze(rows, h1e, eri, ecore),
            "shots": int(args.confirmation_shots),
            "seed": int(sample_seed),
            "selected_by": "independent design-shot K=100 energy",
        })
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_ADAPTIVE_JASTROW_SCREEN",
        "system": "2fe_2s_30e_20o",
        "edge_count": int(args.edge_count),
        "design_shots": int(args.design_shots),
        "confirmation_shots": int(args.confirmation_shots),
        "confirm_top": int(args.confirm_top),
        "backend": args.backend,
        "layout": args.layout,
        "graph_source": str(GRAPH.relative_to(ROOT)),
        "graph_sha256": sha256(GRAPH),
        "base_source": str(BASE.relative_to(ROOT)),
        "base_sha256": sha256(BASE),
        "selection_policy": "held-out covariance angle family; independent design-shot selection and confirmation shots",
        "recovery_policy": "measured valid samples only; no public, DMRG, or classical determinant injection",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "design_results": design_results,
        "confirmation_results": confirmation_results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": payload["status"],
        "design": [{"candidate": row["candidate"]["candidate_id"], "K100": energy_key(row), "unique": row["analysis"]["unique_valid_determinants"]} for row in ranked],
        "confirmation": [{"candidate": row["candidate"]["candidate_id"], "K100": energy_key(row), "unique": row["analysis"]["unique_valid_determinants"]} for row in confirmation_results],
        "output": str(output.relative_to(ROOT)),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
