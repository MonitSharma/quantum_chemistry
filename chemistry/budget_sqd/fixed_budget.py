"""Fixed-budget BUDGET-SQD support selection and provenance utilities.

The primary quantum ordering is deliberately measurement-only: observed
frequency, then first-seen shot index, then determinant integers.  No
Hamiltonian information is used to rerank the primary quantum support.
"""
from __future__ import annotations

import hashlib
from collections import Counter
from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np

from .determinants import Determinant, hash_determinant_set


@dataclass(frozen=True)
class FixedBudgetAugmentation:
    status: str
    K: int
    r: int
    anchor_size: int
    anchor: tuple[Determinant, ...]
    additions: tuple[Determinant, ...]
    final: tuple[Determinant, ...]
    anchor_hash: str
    additions_hash: str
    final_hash: str
    fallback_used: bool = False
    support_source_is_explicit: bool = True

    @property
    def returned_r(self) -> int:
        return len(self.additions)

    @property
    def final_cardinality(self) -> int:
        return len(self.final)


def ordered_determinant_hash(determinants: Iterable[Determinant]) -> str:
    """Hash an ordered determinant list; set hashes are insufficient for ranking."""
    digest = hashlib.sha256(b"budget-sqd/ordered-determinants/v1\0")
    for determinant in determinants:
        digest.update(f"{determinant.alpha}:{determinant.beta}\n".encode("ascii"))
    return digest.hexdigest()


def _make_result(K: int, r: int, anchor: Sequence[Determinant], additions: Sequence[Determinant], status: str) -> FixedBudgetAugmentation:
    anchor_tuple = tuple(anchor)
    additions_tuple = tuple(additions)
    final_tuple = anchor_tuple + additions_tuple
    return FixedBudgetAugmentation(
        status=status, K=K, r=r, anchor_size=len(anchor_tuple),
        anchor=anchor_tuple, additions=additions_tuple, final=final_tuple,
        anchor_hash=hash_determinant_set(anchor_tuple),
        additions_hash=ordered_determinant_hash(additions_tuple),
        final_hash=hash_determinant_set(final_tuple),
    )


def build_fixed_budget_augmentation(
    *, K: int, r: int, anchor_ordering: Sequence[Determinant],
    proposal_ordering: Sequence[Determinant],
) -> FixedBudgetAugmentation:
    """Build one exact-K augmentation without fallback or silent padding."""
    if not (0 < r < K):
        raise ValueError("fixed-budget augmentation requires 0 < r < K")
    anchor_size = K - r
    seen_anchor: set[Determinant] = set()
    anchor: list[Determinant] = []
    for determinant in anchor_ordering:
        if determinant in seen_anchor:
            continue
        seen_anchor.add(determinant)
        anchor.append(determinant)
        if len(anchor) == anchor_size:
            break
    if len(anchor) != anchor_size:
        return _make_result(K, r, anchor, (), "invalid_anchor")

    additions: list[Determinant] = []
    seen_additions: set[Determinant] = set()
    for determinant in proposal_ordering:
        if determinant in seen_anchor or determinant in seen_additions:
            continue
        seen_additions.add(determinant)
        additions.append(determinant)
        if len(additions) == r:
            break
    if len(additions) != r:
        return _make_result(K, r, anchor, additions, "support_shortfall")
    result = _make_result(K, r, anchor, additions, "ok")
    if result.final_cardinality != K or len(set(result.final)) != K:
        return _make_result(K, r, anchor, additions, "invalid_cardinality")
    return result


def rank_quantum_samples(samples: np.ndarray, *, nelec: tuple[int, int] = (15, 15)) -> tuple[list[Determinant], dict]:
    """Rank valid unique sampled determinants by frozen empirical ordering."""
    array = np.asarray(samples, dtype=bool)
    if array.ndim != 2 or array.shape[0] == 0 or array.shape[1] % 2:
        raise ValueError("samples must be a non-empty 2D determinant stream")
    counts: Counter[Determinant] = Counter()
    first_seen: dict[Determinant, int] = {}
    valid_count = 0
    for shot_index, row in enumerate(array):
        determinant = Determinant.from_bool_array(row)
        if not determinant.is_valid(*nelec):
            continue
        valid_count += 1
        counts[determinant] += 1
        first_seen.setdefault(determinant, shot_index)
    ordering = sorted(counts, key=lambda d: (-counts[d], first_seen[d], d.alpha, d.beta))
    return ordering, {
        "observed_shots": int(len(array)), "valid_shots": int(valid_count),
        "invalid_shots": int(len(array) - valid_count),
        "particle_valid_rate": valid_count / len(array),
        "frequency_ordering": "frequency_descending,first_seen_ascending,alpha_ascending,beta_ascending",
        "frequency": {f"{d.alpha}:{d.beta}": int(counts[d]) for d in ordering},
        "first_seen_shot": {f"{d.alpha}:{d.beta}": int(first_seen[d]) for d in ordering},
    }


def validate_fixed_budget_row(row: dict) -> None:
    """Raise when a purported primary row violates fixed-budget invariants."""
    checks = {
        "anchor_size": int(row["K"]) - int(row["r"]) == int(row["anchor_size"]),
        "returned_r": int(row["returned_r"]) == int(row["r"]),
        "final_cardinality": int(row["final_cardinality"]) == int(row["K"]),
        "unique_final_determinants": int(row.get("unique_final_determinants", row["final_cardinality"])) == int(row["K"]),
        "fallback_used": row.get("fallback_used") is False,
        "support_source_is_explicit": row.get("support_source_is_explicit") is True,
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise ValueError(f"fixed-budget invariant failure: {', '.join(failed)}")
