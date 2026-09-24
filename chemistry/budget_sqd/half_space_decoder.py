"""Shared deterministic alpha/beta half-space decoder.

Pair generation traverses the monotone frequency-product matrix with a heap,
so it never materializes the unrestricted Cartesian product.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import hashlib
import heapq
import json
import time
from typing import Any, Iterable, Mapping

from .determinants import Determinant, hash_determinant_set
from .half_space import SpinString, combine_spin_strings


@dataclass(frozen=True)
class SpinSampleStream:
    spin: str
    samples: tuple[int, ...]
    seed: int | None
    proposer: str
    metadata: tuple[tuple[str, Any], ...] = ()

    def __post_init__(self) -> None:
        if self.spin not in {"alpha", "beta"}:
            raise ValueError("spin must be alpha or beta")
        if any(not isinstance(x, int) or isinstance(x, bool) or x < 0 for x in self.samples):
            raise ValueError("spin samples must be non-negative integer bitstrings")

    @property
    def sample_count(self) -> int:
        return len(self.samples)

    def frequencies(self, norb: int, nelec: int) -> tuple[tuple[int, int, int], ...]:
        counts: Counter[int] = Counter()
        first: dict[int, int] = {}
        for idx, bits in enumerate(self.samples):
            SpinString(bits).validate(norb, nelec)
            counts[bits] += 1
            first.setdefault(bits, idx)
        return tuple(sorted(((bits, counts[bits], first[bits]) for bits in counts),
                            key=lambda x: (-x[1], x[2], x[0])))

    @property
    def stream_hash(self) -> str:
        payload = {"spin": self.spin, "samples": self.samples, "seed": self.seed,
                   "proposer": self.proposer, "metadata": self.metadata}
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()
        return hashlib.sha256(b"half-space-stream/v1\0" + raw).hexdigest()


@dataclass(frozen=True)
class DecodedJointSupport:
    status: str
    requested_B: int
    returned_B: int
    additions: tuple[Determinant, ...]
    additions_hash: str
    alpha_sample_count: int
    beta_sample_count: int
    unique_alpha: int
    unique_beta: int
    pairs_considered: int
    pairs_generated: int
    pair_candidate_cap: int
    pairing_runtime_seconds: float
    screening_runtime_seconds: float
    decoder_hash: str


def _push(heap: list, visited: set[tuple[int, int]], i: int, j: int,
          alpha: tuple[tuple[int, int, int], ...], beta: tuple[tuple[int, int, int], ...]) -> None:
    if i >= len(alpha) or j >= len(beta) or (i, j) in visited:
        return
    visited.add((i, j))
    abits, acount, afirst = alpha[i]
    bbits, bcount, bfirst = beta[j]
    score = acount * bcount
    heapq.heappush(heap, (-score, afirst, bfirst, abits, bbits, i, j))


def decode_half_space(alpha_stream: SpinSampleStream, beta_stream: SpinSampleStream,
                      core: Iterable[Determinant], *, norb: int, nelec: tuple[int, int],
                      B: int, pair_candidate_cap: int) -> DecodedJointSupport:
    if B < 0 or pair_candidate_cap < 0:
        raise ValueError("B and pair_candidate_cap must be non-negative")
    if alpha_stream.spin != "alpha" or beta_stream.spin != "beta":
        raise ValueError("alpha/beta stream order is required")
    alpha = alpha_stream.frequencies(norb, nelec[0])
    beta = beta_stream.frequencies(norb, nelec[1])
    core_tuple = tuple(core)
    core_set = set(core_tuple)
    for det in core_tuple:
        det.validate(norb, nelec)
    start = time.perf_counter()
    heap: list[tuple] = []
    visited: set[tuple[int, int]] = set()
    _push(heap, visited, 0, 0, alpha, beta)
    additions: list[Determinant] = []
    seen: set[Determinant] = set(core_set)
    pairs = 0
    generated = 0
    screening_s = 0.0
    while heap and pairs < pair_candidate_cap and len(additions) < B:
        _, _, _, abits, bbits, i, j = heapq.heappop(heap)
        pairs += 1
        screen_start = time.perf_counter()
        det = combine_spin_strings(abits, bbits, norb, nelec)
        if det not in seen:
            additions.append(det)
            seen.add(det)
        screening_s += time.perf_counter() - screen_start
        generated += 1
        _push(heap, visited, i + 1, j, alpha, beta)
        _push(heap, visited, i, j + 1, alpha, beta)
    elapsed = time.perf_counter() - start
    status = "ok" if len(additions) == B else "support_shortfall"
    config = {"version": "frequency-product-heap-v1", "B": B,
              "pair_candidate_cap": pair_candidate_cap,
              "pair_score": "alpha_count*beta_count",
              "tie_break": "alpha_first_seen,beta_first_seen,alpha_bits,beta_bits",
              "novelty": "exclude_core_then_deduplicate"}
    dhash = hashlib.sha256(json.dumps(config, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    pairing_s = max(0.0, elapsed - screening_s)
    return DecodedJointSupport(status, B, len(additions), tuple(additions),
                               hash_determinant_set(additions), alpha_stream.sample_count,
                               beta_stream.sample_count, len(alpha), len(beta), pairs,
                               generated, pair_candidate_cap, pairing_s, screening_s, dhash)
