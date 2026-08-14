"""Screen G-J-G/LUCJ circuits using the expanded-DMRG spin graph.

The graph is used only as a prospective orbital-edge design source.  Measured
local samples are the sole input to the fixed-budget recovery analysis.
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
    sample_with_aer_mps,
    sample_with_cudaq_mps,
    sample_with_cudaq_direct_tensornet,
)
from scripts.qat_phase_b5 import screen_correlated_samplers as baseline

GRAPH = ROOT / "results/qat_phase_b5_2fe2s/correlations/expanded_dmrg_spin_graph.json"
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/expanded_dmrg_spin_graph_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_spec(base: dict, graph: dict, count: int, scale: float, angle_mode: str, ordering: str) -> CorrelatedSamplerSpec:
    g_edges = tuple(tuple(int(x) for x in edge) for edge in base["graph_edges"])
    g_angles = tuple(float(x) for x in base["parameters"])
    edge_rows = graph["held_out_edge_stability"]["cross_spin"][str(count)]
    j_edges = tuple((int(row["left"]), int(row["right"])) for row in edge_rows)
    if angle_mode == "uniform":
        j_angles = tuple(0.18 * float(scale) for _ in j_edges)
    else:
        maximum = max(float(row["absolute_design_covariance"]) for row in edge_rows)
        j_angles = tuple(
            0.40 * float(scale) * np.sign(float(row["design_covariance"]))
            * np.sqrt(float(row["absolute_design_covariance"]) / maximum)
            for row in edge_rows
        )
    candidate_id = f"b5_expanded_dmrg_cross_spin_J{count}_S{scale:g}_{angle_mode}_{ordering}"
    return CorrelatedSamplerSpec(
        candidate_id=candidate_id,
        g1_edges=g_edges,
        g1_angles=g_angles,
        jastrow_edges=j_edges,
        jastrow_angles=j_angles,
        g2_edges=g_edges,
        g2_angles=g_angles,
        seed=20260814,
        jastrow_layers=1,
        ordering=ordering,
        source_artifacts=(str(BASE.relative_to(ROOT)), str(GRAPH.relative_to(ROOT))),
        rationale="expanded partial-DMRG SU(2)->Sz probability covariance graph; graph-only design, measured support-only recovery",
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--counts", nargs="+", type=int, default=[8, 16, 24, 32])
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--angle-mode", choices=("uniform", "signed_covariance"), default="signed_covariance")
    parser.add_argument("--ordering", choices=("g_j_g", "lucj_u_j_u_dagger"), default="g_j_g")
    parser.add_argument("--backend", choices=("cudaq_tensornet", "cudaq_mps", "aer_mps"), default="cudaq_mps")
    parser.add_argument("--max-bond", type=int, default=64)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.scale <= 0 or args.max_bond <= 0 or any(count <= 0 for count in args.counts):
        parser.error("shots, scale, max-bond, and counts must be positive")
    graph = json.loads(GRAPH.read_text(encoding="utf-8"))
    base = baseline.load_base()
    target_weights, target_mass = baseline.target_map()
    h1e, eri, ecore = baseline.load_integrals()
    rows_by_candidate = {}
    results = []
    for index, count in enumerate(args.counts):
        spec = build_spec(base, graph, count, args.scale, args.angle_mode, args.ordering)
        if args.backend == "cudaq_tensornet":
            rows = sample_with_cudaq_direct_tensornet(spec, shots=args.shots, seed=20260814 + index)
        elif args.backend == "cudaq_mps":
            rows = sample_with_cudaq_mps(spec, shots=args.shots, seed=20260814 + index, max_bond_dimension=args.max_bond)
        else:
            rows = sample_with_aer_mps(spec, shots=args.shots, seed=20260814 + index, max_bond_dimension=args.max_bond, layout="interleaved_spin")
        rows_by_candidate[spec.candidate_id] = rows
        result = baseline.analyze(spec, rows, target_weights, target_mass, h1e, eri, ecore)
        result["resource_metrics"] = resource_metrics(spec)
        results.append(result)
    output = args.output if args.output.is_absolute() else ROOT / args.output
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_EXPANDED_DMRG_SPIN_GRAPH_SCREEN",
        "system": "2fe_2s_30e_20o",
        "shots_per_candidate": int(args.shots),
        "angle_mode": args.angle_mode,
        "jastrow_scale": float(args.scale),
        "ordering": args.ordering,
        "backend": args.backend,
        "max_bond_dimension": int(args.max_bond),
        "counts": [int(count) for count in args.counts],
        "graph_source": str(GRAPH.relative_to(ROOT)),
        "graph_sha256": sha256(GRAPH),
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "proposal_policy": "expanded-DMRG graph determines edges only; measured valid ordering is the only recovery input",
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "results": results,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary = []
    for row in results:
        k100 = row["fixed_budget_variational"].get("100", {})
        k500 = row["fixed_budget_variational"].get("500", {})
        summary.append({"candidate": row["candidate"]["candidate_id"], "unique": row["unique_valid_determinants"], "mixed": row["mixed_spin_valid_shots"], "K100": k100, "K500": k500})
    print(json.dumps({"status": payload["status"], "summary": summary, "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
