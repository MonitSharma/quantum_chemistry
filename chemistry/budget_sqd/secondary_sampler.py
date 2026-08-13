"""Secondary hardware-realistic correlated sampler design.

This module deliberately uses a four-mode fermionic double-excitation unitary
as a transparent reference implementation.  It is a secondary comparator to
the sparse G-J-G family, not a claim that the resulting dense ``UnitaryGate``
is a competitive Quantinuum compilation.  Native decomposition must be
measured before authorization.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from typing import Any, Iterable

import numpy as np
from scipy.linalg import expm


def _annihilation(mode: int, modes: int = 4) -> np.ndarray:
    matrix = np.zeros((1 << modes, 1 << modes), dtype=complex)
    for state in range(1 << modes):
        if not (state & (1 << mode)):
            continue
        target = state ^ (1 << mode)
        sign = -1 if ((state & ((1 << mode) - 1)).bit_count() % 2) else 1
        matrix[target, state] = sign
    return matrix


def _creation(mode: int, modes: int = 4) -> np.ndarray:
    return _annihilation(mode, modes).conj().T


def fermionic_double_unitary(theta: float) -> np.ndarray:
    """Return ``exp(theta(T-T†))`` for modes 0,1 -> 2,3.

    The matrix is a number-preserving four-mode unitary.  Its explicit matrix
    construction makes the sign convention testable and avoids silently
    replacing a double excitation by two unrelated Gaussian rotations.
    """
    annihilators = [_annihilation(mode) for mode in range(4)]
    creators = [operator.conj().T for operator in annihilators]
    transfer = creators[2] @ creators[3] @ annihilators[1] @ annihilators[0]
    generator = transfer - transfer.conj().T
    unitary = expm(float(theta) * generator)
    if not np.allclose(unitary.conj().T @ unitary, np.eye(16), atol=1e-12):
        raise RuntimeError("double-excitation unitary is not unitary")
    return unitary


def _hash_payload(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


@dataclass(frozen=True)
class PairedDoubleSpec:
    candidate_id: str
    operators: tuple[tuple[int, int, int, int], ...]
    angles: tuple[float, ...]
    seed: int
    source_artifacts: tuple[str, ...] = ()
    rationale: str = ""

    def __post_init__(self) -> None:
        if len(self.operators) != len(self.angles):
            raise ValueError("operator/angle length mismatch")
        seen: set[tuple[int, int, int, int]] = set()
        for operator in self.operators:
            if len(operator) != 4 or len(set(operator)) != 4 or any(q < 0 or q >= 40 for q in operator):
                raise ValueError(f"invalid four-mode operator: {operator}")
            normalized = tuple(int(q) for q in operator)
            if normalized in seen:
                raise ValueError(f"duplicate four-mode operator: {operator}")
            seen.add(normalized)
        if not all(np.isfinite(float(angle)) for angle in self.angles):
            raise ValueError("non-finite paired-double angle")

    def manifest(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["operators"] = [list(operator) for operator in self.operators]
        payload["angles"] = [float(angle) for angle in self.angles]
        payload.update({
            "n_qubits": 40,
            "nelec": [15, 15],
            "operator": "exp(theta*(a†_2 a†_3 a_1 a_0 - h.c.)) under explicit four-mode Jordan-Wigner sign convention",
            "source_hash": _hash_payload({"candidate_id": self.candidate_id, "operators": payload["operators"], "source_artifacts": list(self.source_artifacts)}),
            "parameter_hash": _hash_payload({"angles": payload["angles"]}),
        })
        return payload


def build_qiskit_circuit(spec: PairedDoubleSpec, measure: bool = True):
    """Build the exact logical comparator using dense four-qubit unitary gates."""
    try:
        from qiskit import QuantumCircuit
        from qiskit.circuit.library import UnitaryGate
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("Qiskit is required for the paired-double comparator") from exc
    qc = QuantumCircuit(40, 40 if measure else 0)
    for q in list(range(15)) + list(range(20, 35)):
        qc.x(q)
    for operator, angle in zip(spec.operators, spec.angles):
        qc.append(UnitaryGate(fermionic_double_unitary(angle), label="paired_double"), list(operator))
    if measure:
        qc.measure(range(40), range(40))
    return qc


def resource_metrics(spec: PairedDoubleSpec, circuit: Any | None = None) -> dict[str, Any]:
    metrics = {
        "paired_double_operator_count": len(spec.operators),
        "logical_qubits_per_operator": 4,
        "logical_two_qubit_interaction_proxy": 6 * len(spec.operators),
        "native_decomposition_status": "NOT_MEASURED_DENSE_UNITARY_GATE",
        "compiled_depth": None,
        "compiled_two_qubit_gates": None,
        "cost_status": "REJECT_UNTIL_NATIVE_DECOMPOSITION_IS_MEASURED",
    }
    if circuit is not None:
        metrics["uncompiled_depth"] = int(circuit.depth())
        metrics["qiskit_operation_counts"] = {str(key): int(value) for key, value in circuit.count_ops().items()}
    return metrics
