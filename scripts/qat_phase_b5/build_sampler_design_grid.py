"""Build the prospective B5 correlated-sampler design grid without sampling."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.correlated_sampler import CorrelatedSamplerSpec, resource_metrics

NORB = 20
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
CORRELATIONS = ROOT / "results/qat_phase_b5_2fe2s/correlations/dmrg_partial_correlation_diagnostic.json"
EXTRACTION = ROOT / "results/qat_phase_b5_2fe2s/dmrg/dmrg_reference_extraction.json"
OUT = ROOT / "results/qat_phase_b5_2fe2s/sampler_design/correlated_sampler_design_grid.json"


def covariance_edges() -> list[tuple[int, int]]:
    diagnostic = json.loads(CORRELATIONS.read_text(encoding="utf-8"))
    extraction = json.loads(EXTRACTION.read_text(encoding="utf-8"))
    ordering = [int(value) for value in extraction["ordering_indices"]]
    inverse = {reordered: original for reordered, original in enumerate(ordering)}
    edges = []
    for row in diagnostic["occupation"]["edge_sets"]["64"]:
        edge = tuple(sorted((inverse[int(row["left"])], inverse[int(row["right"])])))
        if edge not in edges:
            edges.append(edge)
    return edges


def make_jastrow_edges(family: str, requested: int, covariance: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if family == "cross_spin":
        candidates = [(i, NORB + i) for i in range(NORB)]
        candidates.extend((left, NORB + right) for left, right in covariance)
        return candidates[:requested]
    if family == "same_spin":
        candidates = []
        for left, right in covariance:
            candidates.extend(((left, right), (NORB + left, NORB + right)))
        return candidates[:requested]
    if family == "combined":
        candidates = [(i, NORB + i) for i in range(NORB)]
        for left, right in covariance:
            candidates.extend(((left, right), (NORB + left, NORB + right)))
            candidates.extend(((left, NORB + right), (right, NORB + left)))
        unique = []
        for edge in candidates:
            edge = tuple(sorted(edge))
            if edge not in unique:
                unique.append(edge)
        return unique[:requested]
    raise ValueError(family)


def main() -> int:
    base_payload = json.loads(BASE.read_text(encoding="utf-8"))
    base = next(row for row in base_payload["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3")
    covariance = covariance_edges()
    g_edges = tuple(tuple(int(x) for x in edge) for edge in base["graph_edges"])
    g_angles = tuple(float(x) for x in base["parameters"])
    rows = []
    for family in ("same_spin", "cross_spin", "combined"):
        for layer_count in (1, 2):
            for requested in (8, 16, 24, 32, 48, 64):
                edges = make_jastrow_edges(family, requested, covariance)
                angles = tuple(0.08 if left // NORB == right // NORB else 0.14 for left, right in edges)
                spec = CorrelatedSamplerSpec(
                    candidate_id=f"b5_{family}_J{requested}_L{layer_count}",
                    g1_edges=g_edges,
                    g1_angles=g_angles,
                    jastrow_edges=tuple(edges),
                    jastrow_angles=angles,
                    g2_edges=g_edges,
                    g2_angles=g_angles,
                    seed=20260813,
                    jastrow_layers=layer_count,
                    source_artifacts=(str(BASE.relative_to(ROOT)), str(CORRELATIONS.relative_to(ROOT))),
                    rationale="Prospective B5 design grid; edges are from partial DMRG density covariance and are not fitted to quantum output.",
                )
                rows.append({
                    "family": family,
                    "requested_jastrow_edges_per_layer": requested,
                    "actual_jastrow_edges_per_layer": len(edges),
                    "correlated_layers": layer_count,
                    "spec": spec.manifest(),
                    "resource_metrics": resource_metrics(spec),
                    "sampled": False,
                    "status": "DESIGN_ONLY_PENDING_LOCAL_RUNTIME",
                })
    payload = {
        "schema_version": 1,
        "status": "PROSPECTIVE_CORRELATED_SAMPLER_GRID_DESIGN_ONLY",
        "system": "2fe_2s_30e_20o",
        "families": ["same_spin", "cross_spin", "combined"],
        "layers": [1, 2],
        "requested_jastrow_edges": [8, 16, 24, 32, 48, 64],
        "candidate_count": len(rows),
        "reference_correlation_source": str(CORRELATIONS.relative_to(ROOT)),
        "base_gaussian_source": str(BASE.relative_to(ROOT)),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "rows": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "candidate_count": len(rows)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
