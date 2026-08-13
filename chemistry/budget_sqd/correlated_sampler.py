"""Sparse number-preserving G-J-G and canonical-LUCJ sampler utilities.

The existing ``local_sampling`` module factorizes alpha and beta sectors and is
therefore exact only for the Gaussian Givens pool.  This module keeps the two
spin sectors joint: a diagonal phase ``exp(-i theta n_p n_q)`` is inserted
between two same-spin Givens layers.  Cross-spin Jastrow edges are represented
explicitly and therefore can change the final computational-basis distribution
after the second G layer.

The local backend is Qiskit Aer MPS when the optional module is present, with a
CUDA-Q `tensornet-mps` fallback in the repository's validated WSL environment.
It is a zero-HQC diagnostic path; it does not upload, cost, or submit a circuit
to Quantinuum.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from typing import Any, Iterable

import numpy as np

NORB = 20
N_QUBITS = 2 * NORB
NELEC = (15, 15)


def _canonical_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _spin(q: int) -> int:
    return int(q) // NORB


def _validate_qubit(q: int) -> None:
    if not isinstance(q, (int, np.integer)) or not 0 <= int(q) < N_QUBITS:
        raise ValueError(f"qubit must be in [0, {N_QUBITS}), got {q!r}")


def _validate_givens_edges(edges: Iterable[tuple[int, int]]) -> tuple[tuple[int, int], ...]:
    result = []
    seen = set()
    for left, right in edges:
        _validate_qubit(left)
        _validate_qubit(right)
        left, right = int(left), int(right)
        if left == right or _spin(left) != _spin(right):
            raise ValueError("Givens edges must connect distinct orbitals within one spin block")
        edge = (min(left, right), max(left, right))
        if edge in seen:
            raise ValueError(f"duplicate Givens edge {edge}")
        seen.add(edge)
        result.append(edge)
    return tuple(result)


def _validate_jastrow_edges(edges: Iterable[tuple[int, int]]) -> tuple[tuple[int, int], ...]:
    result = []
    seen = set()
    for left, right in edges:
        _validate_qubit(left)
        _validate_qubit(right)
        left, right = int(left), int(right)
        if left == right:
            raise ValueError("Jastrow edges must connect distinct qubits")
        edge = (min(left, right), max(left, right))
        if edge in seen:
            raise ValueError(f"duplicate Jastrow edge {edge}")
        seen.add(edge)
        result.append(edge)
    return tuple(result)


@dataclass(frozen=True)
class CorrelatedSamplerSpec:
    """Fully explicit prospective G-J-G circuit specification.

    Angles are radians.  Qubits ``0..19`` are alpha and ``20..39`` beta.
    ``g1`` and ``g2`` use the same real Givens convention as the frozen B4
    circuits.  A Jastrow term is exactly ``CP(-theta)`` and hence implements
    ``exp(-i theta n_left n_right)`` up to no omitted relative phase.
    """

    candidate_id: str
    g1_edges: tuple[tuple[int, int], ...]
    g1_angles: tuple[float, ...]
    jastrow_edges: tuple[tuple[int, int], ...]
    jastrow_angles: tuple[float, ...]
    g2_edges: tuple[tuple[int, int], ...]
    g2_angles: tuple[float, ...]
    seed: int
    jastrow_layers: int = 1
    ordering: str = "g_j_g"
    source_artifacts: tuple[str, ...] = ()
    rationale: str = ""

    def __post_init__(self) -> None:
        for label, edges, angles in (
            ("g1", self.g1_edges, self.g1_angles),
            ("jastrow", self.jastrow_edges, self.jastrow_angles),
            ("g2", self.g2_edges, self.g2_angles),
        ):
            if len(edges) != len(angles):
                raise ValueError(f"{label} edge/angle length mismatch")
            if not all(np.isfinite(float(x)) for x in angles):
                raise ValueError(f"{label} contains a non-finite angle")
        _validate_givens_edges(self.g1_edges)
        _validate_givens_edges(self.g2_edges)
        _validate_jastrow_edges(self.jastrow_edges)
        if not isinstance(self.jastrow_layers, int) or self.jastrow_layers < 1:
            raise ValueError("jastrow_layers must be a positive integer")
        if self.ordering not in {"g_j_g", "lucj_u_j_u_dagger"}:
            raise ValueError("ordering must be 'g_j_g' or 'lucj_u_j_u_dagger'")

    @property
    def same_spin_jastrow_count(self) -> int:
        return sum(_spin(left) == _spin(right) for left, right in self.jastrow_edges)

    @property
    def cross_spin_jastrow_count(self) -> int:
        return sum(_spin(left) != _spin(right) for left, right in self.jastrow_edges)

    def manifest(self) -> dict[str, Any]:
        payload = asdict(self)
        for key in ("g1_edges", "jastrow_edges", "g2_edges"):
            payload[key] = [list(edge) for edge in payload[key]]
        for key in ("g1_angles", "jastrow_angles", "g2_angles"):
            payload[key] = [float(x) for x in payload[key]]
        payload.update(
            {
                "n_qubits": N_QUBITS,
                "nelec": list(NELEC),
                "angle_unit": "radians",
                "qubit_convention": "alpha[0:20] then beta[20:40]",
                "source_hash": _canonical_hash({k: payload[k] for k in ("candidate_id", "g1_edges", "jastrow_edges", "g2_edges", "source_artifacts", "jastrow_layers", "ordering")}),
                "parameter_hash": _canonical_hash({k: payload[k] for k in ("g1_angles", "jastrow_angles", "g2_angles", "jastrow_layers", "ordering")}),
                "jastrow_layers": int(self.jastrow_layers),
            }
        )
        return payload


def _ordered_givens(spec: CorrelatedSamplerSpec) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Return first and final Givens angles for the selected ansatz ordering.

    The historical ``g_j_g`` exploratory baseline applies both rotations in
    their supplied direction. The canonical LUCJ layer is
    ``U exp(iJ) U^dagger`` as an operator, so its circuit order is
    ``U^dagger, J, U``; a real Givens inverse is obtained by negating its
    angle.
    """
    if spec.ordering == "g_j_g":
        return spec.g1_angles, spec.g2_angles
    return tuple(-float(angle) for angle in spec.g1_angles), spec.g2_angles


def _layout_map(layout: str) -> dict[int, int]:
    if layout == "canonical":
        return {qubit: qubit for qubit in range(N_QUBITS)}
    if layout == "interleaved_spin":
        # This changes only the simulator's tensor-network ordering.  The
        # classical bit index remains the original qubit index below, so the
        # returned SQD rows are identical to the canonical circuit's rows.
        return {qubit: 2 * (qubit % NORB) + (qubit // NORB) for qubit in range(N_QUBITS)}
    raise ValueError(f"unsupported local simulator layout: {layout!r}")


def build_qiskit_circuit(spec: CorrelatedSamplerSpec, measure: bool = True, layout: str = "canonical"):
    """Build the exact 40-qubit G-J-G circuit with no provider call.

    ``interleaved_spin`` is a local tensor-network ordering optimization. It
    does not alter the logical circuit or its returned classical-bit order.
    """
    try:
        from qiskit import QuantumCircuit
        from qiskit.circuit.library import XXPlusYYGate
    except ImportError as exc:  # pragma: no cover - environment-dependent
        raise RuntimeError("Qiskit is required for correlated sampler circuits") from exc

    qc = QuantumCircuit(N_QUBITS, N_QUBITS if measure else 0)
    mapping = _layout_map(layout)
    for q in list(range(NELEC[0])) + list(range(NORB, NORB + NELEC[1])):
        qc.x(mapping[q])

    def add_givens(edges: tuple[tuple[int, int], ...], angles: tuple[float, ...]) -> None:
        for (left, right), theta in zip(edges, angles):
            qc.append(XXPlusYYGate(2.0 * float(theta), 0.0), [mapping[left], mapping[right]])

    first_angles, final_angles = _ordered_givens(spec)
    add_givens(spec.g1_edges, first_angles)
    for _ in range(spec.jastrow_layers):
        for (left, right), theta in zip(spec.jastrow_edges, spec.jastrow_angles):
            # CP(-theta) = diag(1,1,1,exp(-i theta)) = exp(-i theta n_l n_r).
            qc.cp(-float(theta), mapping[left], mapping[right])
    add_givens(spec.g2_edges, final_angles)
    if measure:
        for q in range(N_QUBITS):
            qc.measure(mapping[q], q)
    return qc


def resource_metrics(spec: CorrelatedSamplerSpec, circuit: Any | None = None) -> dict[str, Any]:
    """Return transparent logical/native planning metrics for a candidate."""
    if circuit is None:
        circuit = build_qiskit_circuit(spec, measure=False)
    counts = dict(circuit.count_ops())
    return {
        "g1_givens_interactions": len(spec.g1_edges),
        "g2_givens_interactions": len(spec.g2_edges),
        "jastrow_layers": int(spec.jastrow_layers),
        "jastrow_phase_interactions_per_layer": len(spec.jastrow_edges),
        "jastrow_phase_interactions": len(spec.jastrow_edges) * spec.jastrow_layers,
        "same_spin_jastrow_interactions": spec.same_spin_jastrow_count * spec.jastrow_layers,
        "cross_spin_jastrow_interactions": spec.cross_spin_jastrow_count * spec.jastrow_layers,
        "logical_two_qubit_interactions": len(spec.g1_edges) + len(spec.g2_edges) + len(spec.jastrow_edges) * spec.jastrow_layers,
        "ansatz_ordering": spec.ordering,
        "native_givens_interaction_proxy": len(spec.g1_edges) + len(spec.g2_edges),
        "native_zzphase_interaction_proxy": len(spec.jastrow_edges) * spec.jastrow_layers,
        "qiskit_operation_counts": {str(k): int(v) for k, v in counts.items()},
        "uncompiled_depth": int(circuit.depth()),
        "compiled_depth_not_yet_measured": True,
        "cost_status": "local_logical_native_proxy_only",
    }


def _rows_from_cudaq_counts(counts: Any, shots: int) -> np.ndarray:
    rows: list[list[int]] = []
    for bitstring, count in counts.items():
        # CUDA-Q count strings are emitted as q_0..q_(n-1) (for example, an
        # X on q0 in a 3-qubit kernel is reported as ``100``). Convert each
        # spin block to SQD's beta-MSB then alpha-MSB convention.
        raw_bits = [int(bit) for bit in str(bitstring)]
        if len(raw_bits) != N_QUBITS:
            raise RuntimeError(f"CUDA-Q returned {len(raw_bits)} bits, expected {N_QUBITS}")
        bits = list(reversed(raw_bits[NORB:])) + list(reversed(raw_bits[:NORB]))
        rows.extend([bits] * int(count))
    if len(rows) != shots:
        raise RuntimeError(f"CUDA-Q returned {len(rows)} rows for {shots} requested shots")
    return np.asarray(rows, dtype=bool)


def sample_with_cudaq_mps(
    spec: CorrelatedSamplerSpec,
    shots: int,
    seed: int = 0,
    max_bond_dimension: int = 256,
) -> np.ndarray:
    """Sample a joint 40-qubit circuit using local CUDA-Q tensor-network MPS."""
    if shots <= 0:
        raise ValueError("shots must be positive")
    try:
        import cudaq
        from qiskit import transpile
        from chemistry.sqd.cudaq_bridge import qiskit_to_cudaq
    except ImportError as exc:  # pragma: no cover - environment-dependent
        raise RuntimeError("CUDA-Q and the Qiskit bridge are required for local MPS sampling") from exc
    circuit = build_qiskit_circuit(spec, measure=True)
    transpiled = transpile(
        circuit,
        basis_gates=["rx", "ry", "rz", "cx", "x", "h"],
        optimization_level=0,
    )
    unsupported = sorted(
        {
            str(inst.operation.name)
            for inst in transpiled.data
            if str(inst.operation.name) not in {"rx", "ry", "rz", "cx", "x", "h", "measure", "barrier"}
        }
    )
    if unsupported:
        raise RuntimeError(f"CUDA-Q bridge received unsupported gates: {unsupported}")
    kernel = qiskit_to_cudaq(transpiled)
    cudaq.set_target("tensornet-mps", max_bond_dimension=int(max_bond_dimension))
    if seed is not None and hasattr(cudaq, "set_random_seed"):
        cudaq.set_random_seed(int(seed))
    counts = cudaq.sample(kernel, shots_count=int(shots))
    return _rows_from_cudaq_counts(counts, shots)


def build_cudaq_direct_kernel(spec: CorrelatedSamplerSpec):
    """Build the G-J-G kernel directly, avoiding Qiskit transpilation.

    The Givens operation is expanded into two commuting ``XX``/``YY`` Pauli
    exponentials so its phase convention matches Qiskit's
    ``XXPlusYYGate(2*theta, 0)``. The controlled phase is decomposed as
    ``RZ(phi/2)-CX-RZ(-phi/2)-CX-RZ(phi/2)`` (up to global phase), which is
    exactly ``CP(phi)``.  The bridge-based path remains the reference path;
    this direct path exists to measure whether transpilation is the runtime
    bottleneck.
    """
    try:
        import cudaq
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("CUDA-Q is required for direct local MPS sampling") from exc
    kernel = cudaq.make_kernel()
    qubits = kernel.qalloc(N_QUBITS)
    for q in list(range(NELEC[0])) + list(range(NORB, NORB + NELEC[1])):
        kernel.x(qubits[q])

    def add_givens(edges, angles):
        for (left, right), theta in zip(edges, angles):
            # Qiskit's XXPlusYYGate(2*theta, 0) is
            # exp[-i*theta*(XX+YY)/2].  CUDA-Q's exp_pauli uses
            # exp[-i*angle*P], so two commuting terms use angle theta/2.
            x_string = ["I"] * N_QUBITS
            y_string = ["I"] * N_QUBITS
            x_string[left] = x_string[right] = "X"
            y_string[left] = y_string[right] = "Y"
            kernel.exp_pauli(-float(theta) / 2.0, qubits, "".join(x_string))
            kernel.exp_pauli(-float(theta) / 2.0, qubits, "".join(y_string))

    first_angles, final_angles = _ordered_givens(spec)
    add_givens(spec.g1_edges, first_angles)
    for _ in range(spec.jastrow_layers):
        for (left, right), theta in zip(spec.jastrow_edges, spec.jastrow_angles):
            phi = -float(theta)
            half = phi / 2.0
            kernel.rz(half, qubits[right])
            kernel.cx(qubits[left], qubits[right])
            kernel.rz(-half, qubits[right])
            kernel.cx(qubits[left], qubits[right])
            kernel.rz(half, qubits[left])
    add_givens(spec.g2_edges, final_angles)
    return kernel


def sample_with_cudaq_direct_mps(
    spec: CorrelatedSamplerSpec,
    shots: int,
    seed: int = 0,
    max_bond_dimension: int = 256,
) -> np.ndarray:
    """Sample the direct CUDA-Q kernel on the local tensor-network target."""
    if shots <= 0:
        raise ValueError("shots must be positive")
    import cudaq
    kernel = build_cudaq_direct_kernel(spec)
    cudaq.set_target("tensornet-mps", max_bond_dimension=int(max_bond_dimension))
    if seed is not None and hasattr(cudaq, "set_random_seed"):
        cudaq.set_random_seed(int(seed))
    counts = cudaq.sample(kernel, shots_count=int(shots))
    return _rows_from_cudaq_counts(counts, shots)


def sample_with_cudaq_direct_tensornet(
    spec: CorrelatedSamplerSpec,
    shots: int,
    seed: int = 0,
) -> np.ndarray:
    """Sample the direct kernel with CUDA-Q's GPU-backed cuTensorNet target.

    This is a local simulator route only.  The target name is intentionally
    explicit because it is materially different from the CPU
    ``tensornet-mps`` fallback and does not imply a Quantinuum execution.
    """
    if shots <= 0:
        raise ValueError("shots must be positive")
    try:
        import cudaq
    except ImportError as exc:  # pragma: no cover - environment-dependent
        raise RuntimeError("CUDA-Q is required for local cuTensorNet sampling") from exc
    kernel = build_cudaq_direct_kernel(spec)
    cudaq.set_target("tensornet")
    if seed is not None and hasattr(cudaq, "set_random_seed"):
        cudaq.set_random_seed(int(seed))
    counts = cudaq.sample(kernel, shots_count=int(shots))
    return _rows_from_cudaq_counts(counts, shots)


def sample_with_aer_mps(
    spec: CorrelatedSamplerSpec,
    shots: int,
    seed: int = 0,
    max_bond_dimension: int = 256,
    layout: str = "canonical",
    truncation_threshold: float = 1e-8,
) -> np.ndarray:
    """Sample locally with Aer MPS or the validated CUDA-Q MPS fallback."""
    if shots <= 0:
        raise ValueError("shots must be positive")
    try:
        from qiskit import transpile
        from qiskit_aer import AerSimulator
    except ImportError:
        return sample_with_cudaq_mps(spec, shots=shots, seed=seed, max_bond_dimension=max_bond_dimension)

    circuit = build_qiskit_circuit(spec, measure=True, layout=layout)
    if truncation_threshold < 0.0 or not np.isfinite(float(truncation_threshold)):
        raise ValueError("truncation_threshold must be finite and non-negative")
    backend = AerSimulator(
        method="matrix_product_state",
        device="CPU",
        matrix_product_state_max_bond_dimension=int(max_bond_dimension),
        matrix_product_state_truncation_threshold=float(truncation_threshold),
    )
    compiled = transpile(circuit, backend, optimization_level=0)
    result = backend.run(compiled, shots=int(shots), seed_simulator=int(seed)).result()
    counts = result.get_counts()
    rows = []
    for key, count in counts.items():
        bits = key.replace(" ", "")
        if len(bits) != N_QUBITS:
            raise RuntimeError(f"Aer returned {len(bits)} classical bits, expected {N_QUBITS}")
        row = np.asarray([character == "1" for character in bits], dtype=bool)
        rows.extend([row] * int(count))
    if len(rows) != shots:
        raise RuntimeError(f"Aer returned {len(rows)} rows for {shots} requested shots")
    return np.asarray(rows, dtype=bool)


def sector_counts(rows: np.ndarray) -> dict[str, int | float]:
    rows = np.asarray(rows, dtype=bool)
    if rows.ndim != 2 or rows.shape[1] != N_QUBITS:
        raise ValueError("rows must have shape (shots, 40)")
    alpha = rows[:, NORB:]
    beta = rows[:, :NORB]
    valid_alpha = np.sum(alpha, axis=1) == NELEC[0]
    valid_beta = np.sum(beta, axis=1) == NELEC[1]
    valid = valid_alpha & valid_beta
    return {
        "shots": int(len(rows)),
        "valid_particle_sector_shots": int(np.sum(valid)),
        "invalid_particle_sector_shots": int(np.sum(~valid)),
        "particle_sector_validity": float(np.mean(valid)) if len(rows) else 0.0,
        "bits_per_shot": int(rows.shape[1]),
    }
