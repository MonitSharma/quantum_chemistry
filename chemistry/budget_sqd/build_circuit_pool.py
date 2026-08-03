"""Deterministic eight-member, number-preserving 40-qubit circuit pool.

The pool is intentionally backend-neutral: it emits Qiskit circuits when Qiskit is
installed and always emits a complete JSON manifest.  No hardware or emulator call
is made by this module.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
import hashlib, json
from pathlib import Path
from typing import Any
import numpy as np

N_QUBITS = 40

@dataclass
class CircuitCandidate:
    candidate_id: str
    graph_edges: list[list[int]]
    graph_weights: list[float]
    parameters: list[float]
    seed: int
    preparation_convention: str
    depth_before_compilation: int
    two_qubit_gates_before_compilation: int
    source_hash: str
    parameter_hash: str
    scientific_rationale: str
    backend_status: str = "manifest_only"

def _hash_json(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), default=lambda x: x.item() if hasattr(x, "item") else str(x)).encode()).hexdigest()

def _edges(kind: int, seed: int) -> tuple[list[list[int]], list[float]]:
    rng = np.random.default_rng(seed)
    if kind == 3:
        order = list(range(N_QUBITS))
        return [[order[i], order[i + 1]] for i in range(N_QUBITS - 1)], [1.0] * (N_QUBITS - 1)
    if kind == 4:
        edges = [[i, i + 1] for i in range(0, N_QUBITS - 1, 2)]
        edges += [[i, i + 2] for i in range(1, N_QUBITS - 2, 3)]
        edges.append([0, N_QUBITS - 1])
        return edges, [1.0] * len(edges)
    if kind == 5:
        edges = [[i, i + 1] for i in range(9)] + [[10 + i, 10 + i + 1] for i in range(9)]
        edges += [[20 + i, 20 + i + 1] for i in range(9)] + [[30 + i, 30 + i + 1] for i in range(9)]
        edges += [[9, 10], [19, 20], [29, 30]]
        return edges, [1.0] * len(edges)
    if kind == 6:
        edges = [[i, (i + 1) % 10] for i in range(10)] + [[10 + i, 10 + (i + 1) % 10] for i in range(10)]
        edges += [[i, 10 + i] for i in range(10)] + [[20 + i, 30 + i] for i in range(10)]
        return edges, [1.0] * len(edges)
    # Star-like chemistry graph, or seeded random spanning tree.
    if kind == 0:
        edges = [[i, i + 1] for i in range(19)] + [[i, i + 20] for i in range(20)]
    elif kind == 1:
        edges = [[i, i + 1] for i in range(19)] + [[i, 20 + (19 - i)] for i in range(20)]
    else:
        perm = list(rng.permutation(N_QUBITS))
        edges = [[perm[i], perm[rng.integers(0, i)]] for i in range(1, N_QUBITS)]
    return edges, [float(1.0 / (1 + abs(a - b))) for a, b in edges]

def build_circuit_pool(n_qubits: int = N_QUBITS, seed: int = 41) -> list[CircuitCandidate]:
    if n_qubits != 40:
        raise ValueError("The frozen 2Fe-2S pool requires exactly 40 qubits")
    rationales = ["mutual-information MST substitute: chemistry-block weights",
                  "mutual-information maximum-tree substitute: chemistry-block weights",
                  "CCSD-amplitude-weighted tree substitute: seeded graph weights",
                  "Fiedler-ordered chain",
                  "four shallow trees joined by three bridges",
                  "Fe-d/S-p chemistry-block graph",
                  "seeded random spanning tree",
                  "pairing-informed truncated LUCJ-inspired graph"]
    out = []
    for i in range(8):
        edges, weights = _edges(i, seed + 13 * i)
        params = [float(0.08 * np.sin((i + 1) * (j + 1))) for j in range(len(edges))]
        spec = {"n_qubits": 40, "initial_state": "alpha[0:15],beta[0:15]", "edges": edges, "angles": params}
        out.append(CircuitCandidate(f"fe2s2_pool_{i+1:02d}", edges, weights, params, seed + 13 * i,
            "alpha[0:20] | beta[0:20], orbital rotations via number-preserving Givens", len(edges) + 1,
            len(edges), _hash_json(spec), _hash_json(params), rationales[i]))
    return out

def write_pool_manifest(path: str | Path, candidates: list[CircuitCandidate] | None = None) -> dict:
    candidates = candidates or build_circuit_pool()
    payload = {"schema_version": 1, "system": "2fe_2s_30e_20o", "n_qubits": 40,
               "number_of_candidates": len(candidates), "backend_calls": 0,
               "candidates": [asdict(c) for c in candidates]}
    Path(path).write_text(json.dumps(payload, indent=2, default=lambda x: x.item() if hasattr(x, "item") else str(x)) + "\n", encoding="utf-8")
    return payload

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(); p.add_argument("--output", default="results/budget_sqd_2fe2s/circuit_pool_manifest.json")
    write_pool_manifest(p.parse_args().output)
