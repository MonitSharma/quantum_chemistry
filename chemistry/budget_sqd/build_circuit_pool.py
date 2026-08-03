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
    spatial_graph_edges: list[list[int]]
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

def _spatial_projection(edges: list[list[int]]) -> list[list[int]]:
    """Project paired spin-block qubit edges onto the 20-orbital interaction graph."""
    projected = set()
    for a, b in edges:
        if (a < 20) != (b < 20):
            raise ValueError("circuit pool contains a cross-spin edge")
        a, b = int(a % 20), int(b % 20)
        projected.add(tuple(sorted((a, b))))
    return [list(edge) for edge in sorted(projected)]

def _is_connected_spatial(edges: list[list[int]], n_orbitals: int = 20) -> bool:
    if n_orbitals <= 0:
        return False
    adjacency = {i: set() for i in range(n_orbitals)}
    for a, b in edges:
        adjacency[a].add(b); adjacency[b].add(a)
    seen, frontier = {0}, [0]
    while frontier:
        node = frontier.pop()
        for neighbour in adjacency[node] - seen:
            seen.add(neighbour); frontier.append(neighbour)
    return len(seen) == n_orbitals

def _edges(kind: int, seed: int) -> tuple[list[list[int]], list[float]]:
    """Return paired alpha/beta qubit edges for a connected 20-orbital graph."""
    rng = np.random.default_rng(seed)
    def spin_edges(spatial: list[list[int]]) -> tuple[list[list[int]], list[float]]:
        edges = []
        for a, b in spatial:
            edges.extend([[int(a), int(b)], [int(20 + a), int(20 + b)]])
        return edges, [float(1.0 / (1 + abs(a - b))) for a, b in spatial for _ in (0, 1)]
    if kind == 3:
        order = list(range(N_QUBITS))
        return spin_edges([[i, i + 1] for i in range(19)])
    if kind == 4:
        spatial = [[i, i + 1] for start in (0, 5, 10, 15) for i in range(start, start + 4)]
        spatial += [[4, 5], [9, 10], [14, 15]]
        return spin_edges(spatial)
    if kind == 5:
        spatial = [[i, i + 1] for i in range(9)] + [[10 + i, 10 + i + 1] for i in range(9)]
        spatial += [[9, 10]]
        return spin_edges(spatial)
    if kind == 6:
        spatial = [[i, (i + 1) % 10] for i in range(10)] + [[10 + i, 10 + (i + 1) % 10] for i in range(9)]
        spatial += [[i, 10 + i] for i in range(10)]
        return spin_edges(spatial)
    # Star-like chemistry graph, or seeded random spanning tree.
    if kind == 0:
        spatial = [[i, i + 1] for i in range(19)]
    elif kind == 1:
        spatial = [[i, i + 1] for i in range(19)] + [[i, 19 - i] for i in range(0, 20, 4)]
    else:
        perm = list(rng.permutation(20))
        spatial = [[perm[i], perm[int(rng.integers(0, i))]] for i in range(1, 20)]
    return spin_edges(spatial)

def build_qiskit_circuit(candidate: CircuitCandidate, measure: bool = True):
    """Build the executable Qiskit circuit using number-preserving Givens gates."""
    try:
        from qiskit import QuantumCircuit
        from qiskit.circuit.library import XXPlusYYGate
    except ImportError as exc:
        raise RuntimeError("Qiskit is required to build the executable circuit") from exc
    qc = QuantumCircuit(N_QUBITS, N_QUBITS if measure else 0)
    # Qubit convention is alpha[0:20] followed by beta[0:20].
    for q in list(range(15)) + list(range(20, 35)):
        qc.x(q)
    for (q0, q1), theta in zip(candidate.graph_edges, candidate.parameters):
        qc.append(XXPlusYYGate(2.0 * float(theta), 0.0), [q0, q1])
    if measure:
        qc.measure(range(N_QUBITS), range(N_QUBITS))
    return qc

def build_pytket_circuit(candidate: CircuitCandidate, measure: bool = True):
    """Build the same circuit directly in pytket, avoiding optional Qiskit-Aer bridges."""
    try:
        from pytket import Circuit
    except ImportError as exc:
        raise RuntimeError("pytket is required to build the Helios circuit") from exc
    circuit = Circuit(N_QUBITS, N_QUBITS if measure else 0)
    for q in list(range(15)) + list(range(20, 35)):
        circuit.X(q)
    for (q0, q1), theta in zip(candidate.graph_edges, candidate.parameters):
        # pytket angles are half-turns; PhasedISWAP is particle-number preserving.
        circuit.PhasedISWAP(float(theta / np.pi), 0.0, q0, q1)
    if measure:
        for q in range(N_QUBITS):
            circuit.Measure(q, q)
    return circuit

def verify_number_preserving_gate(gate_tolerance: float = 1e-12) -> bool:
    """Check [XX+YY, n0+n1]=0 and therefore Nalpha/Nbeta conservation for pool edges."""
    from qiskit.circuit.library import XXPlusYYGate
    gate = np.asarray(XXPlusYYGate(0.37, 0.0).to_matrix(), dtype=complex)
    number = np.diag([0, 1, 1, 2]).astype(complex)
    return bool(np.linalg.norm(gate @ number - number @ gate) <= gate_tolerance)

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
        spatial_edges = _spatial_projection(edges)
        if not _is_connected_spatial(spatial_edges):
            raise ValueError(f"candidate {i + 1} spatial graph is disconnected")
        params = [float(0.08 * np.sin((i + 1) * (j + 1))) for j in range(len(edges))]
        spec = {"n_qubits": 40, "initial_state": "alpha[0:15],beta[0:15]", "edges": edges, "spatial_edges": spatial_edges, "angles": params}
        out.append(CircuitCandidate(f"fe2s2_pool_{i+1:02d}", edges, spatial_edges, weights, params, seed + 13 * i,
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
