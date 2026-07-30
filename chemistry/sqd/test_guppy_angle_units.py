"""Regression tests for Qiskit-radian to Guppy-half-turn translation."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Operator

sys.path.insert(0, str(Path(__file__).resolve().parent))

from guppy_ansatz import _hop_lines, build_hugr
from lucj_to_guppy import _guppy_lines_from_qiskit


def _emitted_angles(source: str) -> np.ndarray:
    return np.asarray(
        [
            float(value)
            for value in re.findall(r"angle\(([-+0-9.eE]+)\)", source)
        ]
    )


def test_qiskit_rotation_angles_round_trip_through_guppy_units() -> None:
    radians = np.asarray([0.3, -0.7, 1.2])
    circuit = QuantumCircuit(1)
    circuit.rx(radians[0], 0)
    circuit.ry(radians[1], 0)
    circuit.rz(radians[2], 0)

    source, n_qubits = _guppy_lines_from_qiskit(circuit)

    assert n_qubits == 1
    assert np.allclose(_emitted_angles(source) * np.pi, radians, atol=1e-14)


def test_emitted_hop_preserves_hamming_weight() -> None:
    theta = 0.173
    values = _emitted_angles("\n".join(_hop_lines(0, 1, theta)))
    assert np.allclose(values * np.pi, [theta, -theta], atol=1e-14)

    circuit = QuantumCircuit(2)
    circuit.cx(0, 1)
    circuit.ry(values[0] * np.pi, 0)
    circuit.cx(1, 0)
    circuit.ry(values[1] * np.pi, 0)
    circuit.cx(1, 0)
    circuit.cx(0, 1)
    unitary = np.asarray(Operator(circuit).data)
    weights = np.asarray([0, 1, 1, 2])
    forbidden = weights[:, None] != weights[None, :]
    assert np.max(np.abs(unitary[forbidden])) < 1e-12


def test_corrected_generated_ansatz_compiles_to_hugr() -> None:
    package, n_parameters, n_qubits = build_hugr(
        2, (1, 1), depth=1, seed=1
    )
    assert type(package).__name__ == "Package"
    assert n_parameters == 2
    assert n_qubits == 4


if __name__ == "__main__":
    test_qiskit_rotation_angles_round_trip_through_guppy_units()
    test_emitted_hop_preserves_hamming_weight()
    test_corrected_generated_ansatz_compiles_to_hugr()
    print("3 angle-unit regression tests passed")
