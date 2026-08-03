"""Local CUDA-Q sampling for the frozen BUDGET-SQD circuit pool.

This module deliberately keeps CUDA-Q evidence separate from the portable CPU
sampler.  It transpiles the executable Qiskit circuit to a small supported gate
set, samples locally, and returns canonical bit ordering plus provenance.
"""
from __future__ import annotations

import hashlib
import platform
import time
from typing import Any

import numpy as np

from .build_circuit_pool import CircuitCandidate, build_qiskit_circuit


def _hash_samples(samples: np.ndarray) -> str:
    return hashlib.sha256(np.asarray(samples, dtype=np.uint8).tobytes()).hexdigest()


def sample_candidate_cudaq(
    candidate: CircuitCandidate,
    shots: int = 10,
    target: str = "tensornet-mps",
    seed: int | None = None,
) -> dict[str, Any]:
    """Sample one frozen candidate with CUDA-Q; never contacts a cloud backend."""
    if shots <= 0:
        raise ValueError("shots must be positive")
    import cudaq
    from qiskit import transpile

    circuit = build_qiskit_circuit(candidate, measure=False)
    transpiled = transpile(
        circuit,
        basis_gates=["rx", "ry", "rz", "cx", "x", "h"],
        optimization_level=0,
    )
    unsupported = sorted({str(inst.operation.name) for inst in transpiled.data
                          if str(inst.operation.name) not in {"rx", "ry", "rz", "cx", "x", "h", "barrier"}})
    if unsupported:
        raise RuntimeError(f"CUDA-Q bridge received unsupported gates: {unsupported}")

    kernel = cudaq.make_kernel()
    qubits = kernel.qalloc(candidate_graph_qubits(candidate))
    for inst in transpiled.data:
        name = str(inst.operation.name)
        if name == "barrier":
            continue
        qargs = [transpiled.find_bit(qbit).index for qbit in inst.qubits]
        params = [float(value) for value in inst.operation.params]
        if name == "rx":
            kernel.rx(params[0], qubits[qargs[0]])
        elif name == "ry":
            kernel.ry(params[0], qubits[qargs[0]])
        elif name == "rz":
            kernel.rz(params[0], qubits[qargs[0]])
        elif name == "cx":
            kernel.cx(qubits[qargs[0]], qubits[qargs[1]])
        elif name == "x":
            kernel.x(qubits[qargs[0]])
        elif name == "h":
            kernel.h(qubits[qargs[0]])

    cudaq.set_target(target)
    if seed is not None:
        set_seed = getattr(cudaq, "set_random_seed", None)
        if set_seed is None:
            raise RuntimeError("installed CUDA-Q does not expose set_random_seed")
        set_seed(int(seed))
    started = time.perf_counter()
    counts = cudaq.sample(kernel, shots_count=int(shots))
    elapsed = time.perf_counter() - started
    rows: list[list[int]] = []
    for bitstring, count in counts.items():
        # CUDA-Q prints the highest-index qubit first.  First recover q0..q39
        # (alpha LSB-first then beta LSB-first), then emit the SQD convention
        # [beta_19..beta_0 | alpha_19..alpha_0].
        raw_bits = [int(bit) for bit in reversed(str(bitstring))]
        bits = list(reversed(raw_bits[20:40])) + list(reversed(raw_bits[0:20]))
        rows.extend([bits] * int(count))
    samples = np.asarray(rows, dtype=np.uint8)
    if samples.shape != (shots, candidate_graph_qubits(candidate)):
        raise RuntimeError(f"CUDA-Q returned unexpected sample shape {samples.shape}")
    return {
        "backend": "cudaq",
        "backend_type": "local_gpu",
        "target": target,
        "shots": int(shots),
        "seed": seed,
        "n_qubits": int(candidate_graph_qubits(candidate)),
        "candidate_id": candidate.candidate_id,
        "circuit_source_hash": candidate.source_hash,
        "transpiled_operation_count": len(transpiled.data),
        "compiler": "qiskit.transpile/optimization_level=0",
        "cudaq_version": getattr(cudaq, "__version__", "unknown"),
        "platform": platform.platform(),
        "wall_time_seconds": elapsed,
        "raw_data_hash": _hash_samples(samples),
        "samples": samples.tolist(),
    }


def candidate_graph_qubits(candidate: CircuitCandidate) -> int:
    """Return the frozen pool width while checking graph indices."""
    max_index = max(max(edge) for edge in candidate.graph_edges)
    if max_index >= 40 or min(min(edge) for edge in candidate.graph_edges) < 0:
        raise ValueError("candidate graph contains an out-of-range qubit")
    return 40
