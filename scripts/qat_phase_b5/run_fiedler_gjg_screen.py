"""Screen a Fiedler-ordered G-J-G sampler with DMRG-derived Jastrow edges.

The Fiedler ordering is used only to define a prospective Gaussian scaffold.
The canonical FCIDUMP remains the recovery Hamiltonian, and only measured
valid samples are passed to the fixed-budget analysis.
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
    sample_with_cudaq_direct_tensornet,
    sample_with_cudaq_mps,
)
from scripts.qat_phase_b5 import screen_correlated_samplers as baseline

BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
GRAPH = ROOT / "results/qat_phase_b5_2fe2s/correlations/expanded_dmrg_spin_graph.json"
EXTRACTION = ROOT / "results/qat_phase_b5_2fe2s/dmrg/dmrg_reference_extraction.json"
FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/fiedler_gjg_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fiedler_givens(ordering: list[int], angle: float) -> tuple[tuple[tuple[int, int, int, int], ...], tuple[float, ...]]:
    spatial_pairs = [(ordering[i], ordering[i + 1]) for i in range(len(ordering) - 1)]
    edges = []
    for left, right in spatial_pairs:
        edges.append((left, right, left + 20, right + 20))
    flat_edges = tuple((int(a), int(b)) for row in edges for a, b in ((row[0], row[1]), (row[2], row[3])))
    return tuple(edges), tuple(float(angle) for _ in flat_edges)


def build_spec(graph: dict, ordering: list[int], count: int, scale: float, angle: float, index: int) -> CorrelatedSamplerSpec:
    _, givens = fiedler_givens(ordering, angle)
    spatial_pairs = [(ordering[i], ordering[i + 1]) for i in range(len(ordering) - 1)]
    g_edges = tuple((a, b) for left, right in spatial_pairs for a, b in ((left, right), (left + 20, right + 20)))
    rows = graph["held_out_edge_stability"]["cross_spin"][str(count)]
    j_edges = tuple((int(row["left"]), int(row["right"])) for row in rows)
    maximum = max(float(row["absolute_design_covariance"]) for row in rows)
    j_angles = tuple(
        0.40 * float(scale) * np.sign(float(row["design_covariance"]))
        * np.sqrt(float(row["absolute_design_covariance"]) / maximum)
        for row in rows
    )
    return CorrelatedSamplerSpec(
        candidate_id=f"b5_fiedler_gjg_J{count}_S{scale:g}_A{angle:g}",
        g1_edges=g_edges,
        g1_angles=givens,
        jastrow_edges=j_edges,
        jastrow_angles=j_angles,
        g2_edges=g_edges,
        g2_angles=givens,
        seed=20260816 + index,
        jastrow_layers=1,
        ordering="g_j_g",
        source_artifacts=(str(BASE.relative_to(ROOT)), str(GRAPH.relative_to(ROOT)), str(EXTRACTION.relative_to(ROOT))),
        rationale="prospective Fiedler-chain Gaussian scaffold plus held-out DMRG covariance cross-spin edges; no measured output used in design",
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--counts", nargs="+", type=int, default=[8, 16, 24])
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--givens-angle", type=float, default=0.12)
    parser.add_argument("--backend", choices=("cudaq_tensornet", "cudaq_mps", "aer_mps"), default="cudaq_tensornet")
    parser.add_argument("--max-bond", type=int, default=64)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.scale <= 0 or args.givens_angle <= 0 or args.max_bond <= 0:
        parser.error("shots, scale, givens-angle, and max-bond must be positive")

    graph = json.loads(GRAPH.read_text(encoding="utf-8"))
    extraction = json.loads(EXTRACTION.read_text(encoding="utf-8"))
    ordering = [int(x) for x in extraction["ordering_indices"]]
    if sorted(ordering) != list(range(20)):
        raise ValueError("DMRG ordering is not a 20-orbital permutation")
    target_weights, target_mass = baseline.target_map()
    h1e, eri, ecore = baseline.load_integrals()
    results = []
    archives: dict[str, np.ndarray] = {}
    for index, count in enumerate(args.counts):
        spec = build_spec(graph, ordering, int(count), args.scale, args.givens_angle, index)
        if args.backend == "cudaq_tensornet":
            rows = sample_with_cudaq_direct_tensornet(spec, shots=args.shots, seed=spec.seed)
        elif args.backend == "cudaq_mps":
            rows = sample_with_cudaq_mps(spec, shots=args.shots, seed=spec.seed, max_bond_dimension=args.max_bond)
        else:
            rows = sample_with_aer_mps(spec, shots=args.shots, seed=spec.seed, max_bond_dimension=args.max_bond, layout="interleaved_spin")
        archives[spec.candidate_id] = rows
        result = baseline.analyze(spec, rows, target_weights, target_mass, h1e, eri, ecore)
        result["resource_metrics"] = resource_metrics(spec)
        results.append(result)

    output = args.output if args.output.is_absolute() else ROOT / args.output
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in archives.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_FIEDLER_GJG_SCREEN",
        "system": "2fe_2s_30e_20o",
        "shots_per_candidate": int(args.shots),
        "counts": [int(x) for x in args.counts],
        "jastrow_scale": float(args.scale),
        "givens_angle": float(args.givens_angle),
        "backend": args.backend,
        "max_bond_dimension": int(args.max_bond),
        "ordering_source": str(EXTRACTION.relative_to(ROOT)),
        "ordering_indices_site_to_canonical": ordering,
        "base_source": str(BASE.relative_to(ROOT)),
        "graph_source": str(GRAPH.relative_to(ROOT)),
        "canonical_fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "canonical_fcidump_sha256": sha256(FCIDUMP),
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "raw_sample_archive_sha256": sha256(archive),
        "proposal_policy": "Fiedler chain defines Gaussian edges; DMRG graph defines Jastrow edges; measured valid samples only",
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "results": results,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "output": str(output.relative_to(ROOT)), "archive": str(archive.relative_to(ROOT)), "results": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
