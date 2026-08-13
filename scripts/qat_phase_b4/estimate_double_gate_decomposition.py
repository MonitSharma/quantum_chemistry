#!/usr/bin/env python3
"""Estimate a compact four-qubit mixed-spin double-excitation decomposition.

This is a local transpilation diagnostic only.  It does not submit or cost a
provider job, and its count is not a replacement for a frozen HUGR estimate.
"""
from __future__ import annotations

import json

import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.circuit.library import UnitaryGate
from qiskit.quantum_info import Operator

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/qat_phase_b4_2fe2s/double_gate_decomposition_estimate.json"


def double_rotation(theta: float) -> np.ndarray:
    unitary = np.eye(16, dtype=complex)
    # In little-endian indexing, |1100> and |0011> are indices 3 and 12.
    c, s = np.cos(theta / 2.0), np.sin(theta / 2.0)
    unitary[np.ix_([3, 12], [3, 12])] = np.asarray([[c, -s], [s, c]], dtype=complex)
    return unitary


def structured_circuit(theta: float) -> QuantumCircuit:
    """Implement the two-level rotation with affine Gray-code conjugation."""
    # The active pair is |0011> <-> |1100> in little-endian matrix indexing.
    a = (0, 0, 1, 1)
    b = (1, 1, 0, 0)
    xor = [x ^ y for x, y in zip(a, b)]
    pivot = next(index for index, bit in enumerate(xor) if bit)
    circuit = QuantumCircuit(4)
    for index, bit in enumerate(a):
        if bit:
            circuit.x(index)
    for index, bit in enumerate(xor):
        if bit and index != pivot:
            circuit.cx(pivot, index)
    controls = [index for index in range(4) if index != pivot]
    for index in controls:
        circuit.x(index)
    circuit.mcry(-theta, controls, pivot, mode="noancilla")
    for index in reversed(controls):
        circuit.x(index)
    for index, bit in reversed(list(enumerate(xor))):
        if bit and index != pivot:
            circuit.cx(pivot, index)
    for index, bit in enumerate(a):
        if bit:
            circuit.x(index)
    return circuit


def main() -> int:
    circuit = QuantumCircuit(4)
    circuit.append(UnitaryGate(double_rotation(0.3), label="mixed_double"), range(4))
    decomposed = transpile(circuit, basis_gates=["rz", "sx", "x", "cx"], optimization_level=3)
    structured = structured_circuit(0.3)
    structured_unitary_error = float(np.max(np.abs(Operator(structured).data - double_rotation(0.3))))
    structured_decomposed = transpile(structured, basis_gates=["rz", "sx", "x", "cx"], optimization_level=3)
    payload = {
        "status": "LOCAL_TRANSPILE_ONLY",
        "unitary_dimension": 16,
        "theta": 0.3,
        "operations": decomposed.count_ops(),
        "depth": decomposed.depth(),
        "two_qubit_gate_count": decomposed.count_ops().get("cx", 0),
        "structured_operations": structured_decomposed.count_ops(),
        "structured_depth": structured_decomposed.depth(),
        "structured_two_qubit_gate_count": structured_decomposed.count_ops().get("cx", 0),
        "structured_unitary_max_abs_error": structured_unitary_error,
        "note": "These are exact local four-qubit synthesis estimates; they are not provider-specific HUGR costs or hardware authorization. The structured Gray-code circuit matches the target unitary to numerical precision.",
    }
    OUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(payload, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
