"""Local ideal/noisy sampling for the frozen number-preserving circuit pool.

The pool preserves alpha and beta particle number separately, so the 40-qubit
wavefunction factorizes into two 20-qubit fixed-number sectors.  This module uses
an exact sparse sector simulator for the shallow Givens/PhasedISWAP ensemble; it
does not construct a 2**40 state vector and does not call a cloud backend.
"""
from __future__ import annotations
from collections import defaultdict
import hashlib
import numpy as np
from .build_circuit_pool import CircuitCandidate
from .sample_schema import make_sample_stream

def _apply_givens(state: dict[int, complex], q0: int, q1: int, theta: float) -> dict[int, complex]:
    """Apply the number-preserving real Givens rotation in a sparse bit basis."""
    if q0 == q1:
        raise ValueError("Givens gate requires two distinct qubits")
    if q0 > q1: q0, q1 = q1, q0
    c, s = np.cos(theta / 2.0), np.sin(theta / 2.0)
    out = dict(state)
    seen = set()
    mask0, mask1 = 1 << q0, 1 << q1
    for bits, amp in list(state.items()):
        pair = bits & (mask0 | mask1)
        if pair not in (mask0, mask1) or bits in seen:
            continue
        # Clear only bits that are actually present.  XOR would toggle an
        # unoccupied virtual orbital and silently remove the transition pair.
        other = bits & ~(mask0 | mask1)
        b10, b01 = other | mask0, other | mask1
        a10, a01 = state.get(b10, 0j), state.get(b01, 0j)
        out[b10] = c * a10 - s * a01
        out[b01] = s * a10 + c * a01
        seen.update((b10, b01))
    return {b: a for b, a in out.items() if abs(a) > 1e-14}

def _sector_state(candidate: CircuitCandidate, block: int, norb: int = 20, nocc: int = 15) -> dict[int, complex]:
    state = {sum(1 << i for i in range(nocc)): 1.0 + 0.0j}
    for (q0, q1), theta in zip(candidate.graph_edges, candidate.parameters):
        if q0 // norb != block or q1 // norb != block:
            continue
        a, b = q0 % norb, q1 % norb
        state = _apply_givens(state, a, b, theta)
    norm = np.sqrt(sum(abs(x) ** 2 for x in state.values()))
    if not np.isclose(norm, 1.0, atol=1e-10):
        raise RuntimeError(f"sparse sector simulator lost norm: {norm}")
    return {b: a / norm for b, a in state.items()}

def sample_candidate(candidate: CircuitCandidate, shots: int, seed: int = 0,
                     bit_flip_probability: float = 0.0, system_hash: str = "local") -> dict:
    if shots <= 0: raise ValueError("shots must be positive")
    rng = np.random.default_rng(seed)
    alpha, beta = _sector_state(candidate, 0), _sector_state(candidate, 1)
    ak = np.array(list(alpha), dtype=np.uint32); ap = np.array([abs(alpha[x]) ** 2 for x in ak]); ap /= ap.sum()
    bk = np.array(list(beta), dtype=np.uint32); bp = np.array([abs(beta[x]) ** 2 for x in bk]); bp /= bp.sum()
    rows = []
    for _ in range(shots):
        a, b = int(rng.choice(ak, p=ap)), int(rng.choice(bk, p=bp))
        row = np.array([(b >> i) & 1 for i in range(19, -1, -1)] +
                       [(a >> i) & 1 for i in range(19, -1, -1)], dtype=bool)
        if bit_flip_probability:
            row ^= rng.random(40) < bit_flip_probability
        rows.append(row)
    raw = np.asarray(rows, dtype=bool)
    return make_sample_stream(raw, system_hash=system_hash, circuit_hash=candidate.source_hash,
        backend="local_sparse_givens", backend_type="local_simulation", compiler_version="native-givens-v1",
        seed=seed, bit_order="beta_msb_then_alpha_msb", ideal_noisy_hardware="noisy" if bit_flip_probability else "ideal")

def sample_pool(candidates: list[CircuitCandidate], shots_per_circuit: int = 10, seed: int = 41,
                bit_flip_probability: float = 0.0, system_hash: str = "local") -> list[dict]:
    return [sample_candidate(c, shots_per_circuit, seed + i, bit_flip_probability, system_hash) for i, c in enumerate(candidates)]
