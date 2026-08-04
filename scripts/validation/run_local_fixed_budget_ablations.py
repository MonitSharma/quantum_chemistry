"""Construct and locally screen matched chemistry-circuit ablations."""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.build_circuit_pool import CircuitCandidate, _edges
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_budget import build_fixed_budget_augmentation, rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.local_sampling import sample_candidate
from chemistry.budget_sqd.compile_helios_metrics import _verify_exact_gate, _verify_sector_preservation

OUT = ROOT / "results" / "budget_sqd_2fe2s"
KS = (100, 250, 500, 1000)
RS = (1, 2, 5, 10)
SEEDS = (41, 53, 67, 79, 97)


def _hash(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def _candidate(row):
    return CircuitCandidate(**{key: row[key] for key in CircuitCandidate.__dataclass_fields__})


def _load_primary():
    payload = json.loads((OUT / "circuit_generations.json").read_text(encoding="utf-8"))
    return _candidate(next(row for row in payload["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3"))


def _variant(primary, label, edges, params, rationale):
    weights = [float(1.0 / (1 + abs(a % 20 - b % 20))) for a, b in edges]
    spec = {"n_qubits": 40, "initial_state": "alpha[0:15],beta[0:15]", "edges": edges, "angles": params, "label": label}
    return CircuitCandidate(f"phase3_ablation_{label}", edges, [[min(a, b) % 20, max(a, b) % 20] for a, b in edges], weights, params, primary.seed,
                            primary.preparation_convention, primary.depth_before_compilation, len(edges), _hash(spec), _hash(params), rationale,
                            "phase3_local_manifest")


def _variants(primary):
    n = len(primary.graph_edges)
    uniform = [0.08] * n
    shuffled = list(np.random.default_rng(20260804).permutation(primary.parameters))
    order = np.argsort(np.asarray(primary.graph_weights))
    reversed_mapping = [0.0] * n
    for position, edge_index in enumerate(order):
        reversed_mapping[int(edge_index)] = float(primary.parameters[int(order[-position - 1])])
    random_edges, _ = _edges(2, 90210)
    sorted_angles = sorted(map(float, primary.parameters))
    return [
        _variant(primary, "uniform_angles", primary.graph_edges, uniform, "same graph with uniform nonzero angles"),
        _variant(primary, "shuffled_angles", primary.graph_edges, shuffled, "same graph with shuffled angles"),
        _variant(primary, "reversed_weight_angle_mapping", primary.graph_edges, reversed_mapping, "same graph with reversed graph-weight-to-angle mapping"),
        _variant(primary, "random_matched_spanning_tree", random_edges, [float(x) for x in primary.parameters], "random matched spanning tree with identical edge count"),
        _variant(primary, "random_matched_angle_multiset", random_edges, sorted_angles, "random matched graph with same angle multiset"),
        _variant(primary, "near_zero_angles", primary.graph_edges, [1e-4] * n, "matched-depth near-zero-angle control"),
        _variant(primary, "graph_only_small_angles", primary.graph_edges, [0.01] * n, "primary graph with generic small-angle schedule"),
    ]


def _asci_anchor():
    proposal = json.loads((OUT / "proposal_supports.json").read_text(encoding="utf-8"))
    row = next(row for row in proposal["records"] if row["method"] == "asci")
    return [Determinant(int(item["alpha"]), int(item["beta"])) for item in row["determinants"]]


def _screen(candidate, system, seed, shots, anchor_ordering):
    stream = sample_candidate(candidate, shots, seed=seed, system_hash=system["system_hash"])
    samples = np.asarray(stream["samples"], dtype=bool)
    ordering, meta = rank_quantum_samples(np.asarray([Determinant.from_sqd_convention(row).to_bool_array(20) for row in samples], dtype=bool))
    rows = []
    for K in KS:
        for r in RS:
            augmentation = build_fixed_budget_augmentation(K=K, r=r, anchor_ordering=anchor_ordering, proposal_ordering=ordering)
            record = {"candidate_id": candidate.candidate_id, "seed": seed, "shots": shots, "K": K, "r": r,
                      "particle_valid_rate": meta["particle_valid_rate"], "unique_valid_support": len(ordering), "support_status": augmentation.status,
                      "anchor_size": augmentation.anchor_size, "returned_r": augmentation.returned_r, "final_cardinality": augmentation.final_cardinality,
                      "fallback_used": False, "support_source_is_explicit": True, "anchor_hash": augmentation.anchor_hash,
                      "addition_hash": augmentation.additions_hash, "final_hash": augmentation.final_hash}
            if augmentation.status == "ok":
                base = solve_exact_joint_subspace(augmentation.anchor, system["h1e"], system["eri"], system["ecore"], (15, 15))
                final = solve_exact_joint_subspace(augmentation.final, system["h1e"], system["eri"], system["ecore"], (15, 15))
                record.update({"gain_Eh": float(base.variational_energy - final.variational_energy), "solver_residual": final.residual_norm})
            else:
                record.update({"gain_Eh": None, "solver_residual": None})
            rows.append(record)
    return {"candidate_id": candidate.candidate_id, "seed": seed, "shots": shots, "source_hash": candidate.source_hash,
            "parameter_hash": candidate.parameter_hash, "raw_data_hash": stream["raw_data_hash"], "particle_valid_rate": meta["particle_valid_rate"],
            "rows": rows}


def main():
    primary = _load_primary(); variants = _variants(primary)
    system_path = ROOT / "results" / "fe2s2_classical" / "fe2s2_40q_rhf_basis.npz"; npz = np.load(system_path)
    system = {"system_hash": hashlib.sha256(system_path.read_bytes()).hexdigest(), "h1e": npz["h1e"], "eri": npz["eri"], "ecore": float(npz["ecore"])}
    anchor = _asci_anchor(); manifests = []; local_rows = []
    all_candidates = [primary] + variants
    for candidate in all_candidates:
        manifest = asdict(candidate); manifest.update({"ideal_particle_validity_check": "pending_local_run", "matched_cost_syntax_checker": _verify_exact_gate(candidate), "particle_sector_check": _verify_sector_preservation(candidate)})
        manifests.append(manifest)
        for seed in SEEDS:
            result = _screen(candidate, system, seed, 1000, anchor); local_rows.append(result)
        print(candidate.candidate_id, flush=True)
    promoted = []
    for candidate in all_candidates:
        results = [row for row in local_rows if row["candidate_id"] == candidate.candidate_id]
        gates = {"ideal_particle_validity": all(row["particle_valid_rate"] == 1.0 for row in results),
                 "enough_novel_support_r5": all(any(item["K"] == 100 and item["r"] == 5 and item["support_status"] == "ok" for item in row["rows"]) for row in results),
                 "positive_local_fixed_budget_gain": sum(any((item.get("gain_Eh") or 0.0) > 1e-10 for item in row["rows"] if item["K"] == 100 and item["r"] == 5) for row in results) >= 3,
                 "reproducible_three_seeds": sum(any((item.get("gain_Eh") or 0.0) > 1e-10 for item in row["rows"] if item["K"] == 100 and item["r"] == 5) for row in results) >= 3,
                 "matched_cost_syntax_checker": all(m["candidate_id"] != candidate.candidate_id or m["matched_cost_syntax_checker"]["status"] == "pass" for m in manifests),
                 "hash_consistency": all(row["source_hash"] == candidate.source_hash for row in results)}
        if all(gates.values()) and candidate is not primary and len(promoted) < 4: promoted.append(candidate.candidate_id)
        for manifest in manifests:
            if manifest["candidate_id"] == candidate.candidate_id: manifest["promotion_gates"] = gates; manifest["promoted"] = candidate.candidate_id in promoted
    (OUT / "circuit_ablation_manifest_v2.json").write_text(json.dumps({"schema_version": 2, "primary_candidate": primary.candidate_id, "candidates": manifests, "promoted": promoted, "local_shots_per_seed": 1000, "validation_seeds": SEEDS}, indent=2, default=str) + "\n", encoding="utf-8")
    (OUT / "circuit_ablation_local_results_v2.json").write_text(json.dumps({"schema_version": 2, "rows": local_rows, "promoted": promoted}, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps({"candidates": len(all_candidates), "promoted": promoted, "local_runs": len(local_rows)}))


if __name__ == "__main__":
    main()
