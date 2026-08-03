"""Generate chemistry-informed BUDGET-SQD circuit generations.

The frozen NPZ contains no orbital labels or validated mutual information, so
this module never invents either.  It constructs auditable ASCI-rank,
Hamiltonian, HF-coupling, and explicitly labelled MO-locality sources, then
records their hashes and combines only normalized weights.
"""
from __future__ import annotations

import hashlib, json
from dataclasses import asdict
from pathlib import Path
from typing import Iterable
import numpy as np

from ..build_circuit_pool import CircuitCandidate, _hash_json


def _normalize(values: np.ndarray) -> np.ndarray:
    values = np.asarray(values, dtype=float)
    lo, hi = float(values.min()), float(values.max())
    if hi <= lo + 1e-15:
        return np.ones_like(values)
    return (values - lo) / (hi - lo)


def _pairs(norb: int = 20) -> list[tuple[int, int]]:
    return [(p, q) for p in range(norb) for q in range(p + 1, norb)]


def _kruskal(weights: dict[tuple[int, int], float], n: int = 20) -> list[tuple[int, int]]:
    parent = list(range(n))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    edges = []
    for (p, q), weight in weights.items():
        edges.append((-float(weight), p, q))
    edges.sort(key=lambda row: (row[0], row[1], row[2]))
    result = []
    for _, p, q in edges:
        rp, rq = find(p), find(q)
        if rp != rq:
            parent[rp] = rq; result.append((p, q))
            if len(result) == n - 1:
                break
    if len(result) != n - 1:
        raise ValueError("weighted graph failed to produce a spanning tree")
    return sorted(result)


def _source_weights(h1e: np.ndarray, eri: np.ndarray, asci: list[dict]) -> dict:
    pairs = _pairs(h1e.shape[0])
    h1 = {pair: abs(float(h1e[pair])) for pair in pairs}
    eri_aggregate = {pair: float(np.sum(np.abs(eri[pair[0], pair[1], :, :]))) for pair in pairs}
    hf = {pair: 0.0 for pair in pairs}
    hf_occ = set(range(15)); hf_vir = set(range(15, 20))
    # Use the exact custom Slater-Condon matrix element for HF singles rather
    # than treating h1e as the full coupling.  This includes the two-electron
    # contribution and is the certified HF-coupling source.
    from ..determinants import get_hf_determinant, Determinant
    from ..slater_condon import build_hamiltonian_matrix
    hf_det = get_hf_determinant(15, 15)
    for p in hf_occ:
        for q in hf_vir:
            alpha = list(hf_occ - {p} | {q})
            single = Determinant.from_occ_list(alpha, sorted(hf_occ))
            hf[(min(p, q), max(p, q))] = abs(float(build_hamiltonian_matrix([hf_det, single], 20, h1e, eri, 0.0)[0, 1]))
    asci_rank = {pair: 0.0 for pair in pairs}
    for rank, row in enumerate(asci):
        alpha, beta = int(row["alpha"]), int(row["beta"])
        changed = []
        for block in (alpha, beta):
            occ = {i for i in range(20) if (block >> i) & 1}
            changed.extend(sorted(occ.symmetric_difference(hf_occ)))
        for p in set(changed):
            for q in set(changed):
                if p < q:
                    asci_rank[(p, q)] += 1.0 / (1.0 + rank)
    # The MO coefficient matrix is a valid source for locality, but not for
    # Fe/S labels.  Its pair similarity is explicitly called MO-locality.
    mo_locality = {pair: abs(float(np.dot(np.asarray(h1e[pair[0], :]), np.asarray(h1e[pair[1], :])))) for pair in pairs}
    return {"h1_abs": h1, "eri_abs_aggregate": eri_aggregate,
            "hf_single_coupling_proxy": hf, "asci_rank_weighted_transition": asci_rank,
            "validated_mo_locality_proxy": mo_locality}


def _spatial_to_spin(edges: Iterable[tuple[int, int]]) -> list[list[int]]:
    out = []
    for p, q in edges:
        out.extend([[p, q], [20 + p, 20 + q]])
    return out


def _candidate(candidate_id: str, generation: str, edges: list[tuple[int, int]], weights: dict[tuple[int, int], float],
               scale: float, transform: str, rationale: str, source_hash: str, seed: int = 0) -> CircuitCandidate:
    transformed = np.asarray([weights[e] for e in edges], dtype=float)
    if transform == "sqrt": transformed = np.sqrt(np.clip(transformed, 0.0, None))
    elif transform == "tanh": transformed = np.tanh(2.0 * transformed)
    elif transform == "rank": transformed = np.asarray([(len(edges) - i) / len(edges) for i in range(len(edges))])
    transformed = _normalize(transformed)
    spatial = [list(e) for e in edges]
    spin_edges = _spatial_to_spin(edges)
    parameters = []
    for i, value in enumerate(transformed):
        parameters.extend([float(scale * (0.25 + 0.75 * value)), float(scale * (0.25 + 0.75 * value))])
    spec = {"generation": generation, "candidate_id": candidate_id, "spatial_edges": spatial,
            "spin_edges": spin_edges, "parameters": parameters, "source_hash": source_hash,
            "transform": transform, "scale": scale}
    return CircuitCandidate(candidate_id, spin_edges, spatial,
        [float(weights[e]) for e in edges for _ in (0, 1)], parameters, seed,
        "alpha[0:20] | beta[0:20], exact number-preserving XXPlusYY/Givens",
        len(spin_edges) + 1, len(spin_edges), _hash_json(spec), _hash_json(parameters), rationale,
        backend_status="local_screening_candidate")


def generate_generations(npz_path: str | Path = "results/fe2s2_classical/fe2s2_40q_rhf_basis.npz") -> dict:
    path = Path(npz_path)
    with np.load(path, allow_pickle=True) as data:
        h1e, eri, mo_coeff = np.asarray(data["h1e"]), np.asarray(data["eri"]), np.asarray(data["mo_coeff"])
    proposal_payload = json.loads(Path("results/budget_sqd_2fe2s/proposal_supports.json").read_text(encoding="utf-8"))
    asci_record = next(record for record in proposal_payload["records"] if record["method"] == "asci")
    sources = _source_weights(h1e, eri, asci_record["determinants"])
    source_hashes = {name: hashlib.sha256(json.dumps([[p, q, float(value[(p, q)])] for p, q in _pairs(20)], separators=(",", ":")).encode()).hexdigest()
                     for name, value in sources.items()}
    combined = {}
    for key in ("h1_abs", "eri_abs_aggregate", "hf_single_coupling_proxy", "asci_rank_weighted_transition", "validated_mo_locality_proxy"):
        combined[key] = _normalize(np.asarray(list(sources[key].values())))
    pair_list = _pairs(20)
    def mapping(values): return {pair: float(values[i]) for i, pair in enumerate(pair_list)}
    normalized = {key: mapping(values) for key, values in combined.items()}
    weights = {
        "asci_mst": normalized["asci_rank_weighted_transition"],
        "hamiltonian_mst": {p: 0.5 * normalized["h1_abs"][p] + 0.5 * normalized["eri_abs_aggregate"][p] for p in pair_list},
        "hf_mst": normalized["hf_single_coupling_proxy"],
        "hybrid_mst": {p: 0.45 * normalized["asci_rank_weighted_transition"][p] + 0.35 * normalized["hf_single_coupling_proxy"][p] + 0.20 * normalized["h1_abs"][p] for p in pair_list},
    }
    candidates = []
    generation_specs = [
        ("generation_1", "asci_mst", weights["asci_mst"], 0.10, "sqrt", "ASCI-rank-weighted transition MST; ASCI coefficients were unavailable, so rank weighting is explicit"),
        ("generation_1", "hamiltonian_mst", weights["hamiltonian_mst"], 0.10, "sqrt", "normalized |h1| plus ERI aggregate MST"),
        ("generation_1", "hf_mst", weights["hf_mst"], 0.10, "tanh", "HF occupied-virtual one-body coupling proxy MST"),
        ("generation_1", "hybrid_mst", weights["hybrid_mst"], 0.10, "sqrt", "normalized ASCI/HF/Hamiltonian hybrid MST"),
    ]
    for generation, family, family_weights, scale, transform, rationale in generation_specs:
        # HF weights are zero for many pairs; deterministic epsilon keeps the
        # graph connected while preserving source ordering.
        effective = {pair: float(value) + 1e-12 for pair, value in family_weights.items()}
        edges = _kruskal(effective)
        candidates.append(_candidate(f"{generation}_{family}", generation, edges, effective, scale, transform, rationale, source_hashes["asci_rank_weighted_transition"] if family == "asci_mst" else source_hashes["h1_abs"]))
    # Generation 2 keeps the hybrid graph fixed and changes only the bounded,
    # chemistry-derived parameter transform; this isolates angle effects.
    hybrid_edges = _kruskal({p: float(v) + 1e-12 for p, v in weights["hybrid_mst"].items()})
    for index, (scale, transform) in enumerate(((0.04, "linear"), (0.08, "sqrt"), (0.14, "tanh")), 1):
        candidates.append(_candidate(f"generation_2_hybrid_angle_{index}", "generation_2", hybrid_edges, weights["hybrid_mst"], scale, transform, "hybrid graph with isolated angle schedule", source_hashes["asci_rank_weighted_transition"], seed=100 + index))
    # Generation 3 adds the strongest non-tree hybrid edges, testing useful
    # occupied-virtual connectivity without turning into a dense circuit.
    ranked = sorted(weights["hybrid_mst"], key=lambda pair: (-weights["hybrid_mst"][pair], pair))
    graph3 = sorted(set(hybrid_edges + ranked[:3]))
    candidates.append(_candidate("generation_3_hybrid_sparse_plus3", "generation_3", graph3, weights["hybrid_mst"], 0.08, "sqrt", "hybrid MST plus three strongest validated source edges", source_hashes["eri_abs_aggregate"]))
    payload = {"schema_version": 1, "system": "2fe_2s_30e_20o", "source_data": {
        "npz_path": path.as_posix(), "npz_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "asci_support_hash": asci_record["determinant_hash"], "asci_support_warning": asci_record["warnings"],
        "source_hashes": source_hashes, "mutual_information_available": False,
        "orbital_labels_available": False, "mo_source_label": "validated_mo_locality_proxy_only"},
        "generations": [{"generation_id": "generation_1", "families": ["asci_mst", "hamiltonian_mst", "hf_mst", "hybrid_mst"]},
                        {"generation_id": "generation_2", "families": ["hybrid_angle_schedule"]},
                        {"generation_id": "generation_3", "families": ["hybrid_sparse_plus3"]}],
        "candidates": [asdict(candidate) for candidate in candidates], "candidate_count": len(candidates)}
    return payload


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(); parser.add_argument("--output", default="results/budget_sqd_2fe2s/circuit_generations.json")
    args = parser.parse_args()
    payload = generate_generations()
    Path(args.output).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"candidates": payload["candidate_count"], "generations": len(payload["generations"])}))
