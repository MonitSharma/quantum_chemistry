"""Analysis helpers for the exploratory K_C=1000 Stage 2b panel."""
from __future__ import annotations
from typing import Sequence
import math
import numpy as np
from .determinants import Determinant
from .dynamics_proposer import ProbabilityDistribution


def support_overlap(left: Sequence[Determinant], right: Sequence[Determinant]) -> dict:
    a, b = set(left), set(right)
    inter = len(a & b)
    union = len(a | b)
    return {"overlap_count": inter, "jaccard": inter / union if union else 1.0,
            "overlap_fraction_left": inter / len(a) if a else 0.0,
            "overlap_fraction_right": inter / len(b) if b else 0.0}


def a_rank_diagnostics(selected: Sequence[tuple[Determinant, float]], a_rank: dict[Determinant, int],
                       budget: int, a_top_b: set[Determinant]) -> dict:
    ranks = [a_rank[d] for d, _ in selected if d in a_rank]
    if len(ranks) != len(selected):
        raise ValueError("selected dynamic determinant absent from full A rank map")
    n = len(selected)
    overlap = len(set(d for d, _ in selected) & a_top_b)
    return {"overlap_A_top_B_count": overlap,
            "overlap_A_top_B_fraction": overlap / n if n else 0.0,
            "median_A_rank": float(np.median(ranks)) if ranks else None,
            "mean_A_rank": float(np.mean(ranks)) if ranks else None,
            "max_A_rank": max(ranks) if ranks else None,
            "count_A_rank_gt_B": sum(r > budget for r in ranks),
            "fraction_A_rank_gt_B": sum(r > budget for r in ranks) / n if n else 0.0,
            "count_A_rank_gt_1000": sum(r > 1000 for r in ranks),
            "fraction_A_rank_gt_1000": sum(r > 1000 for r in ranks) / n if n else 0.0,
            "count_A_rank_gt_5000": sum(r > 5000 for r in ranks),
            "fraction_A_rank_gt_5000": sum(r > 5000 for r in ranks) / n if n else 0.0}


def hybrid_union(a_order: Sequence[Determinant], c_order: Sequence[Determinant], budget: int):
    """Deterministic fixed-budget 50/50 union, with C then A filling overlap."""
    if budget < 1:
        raise ValueError("budget must be positive")
    n_a, n_c = math.ceil(budget / 2), math.floor(budget / 2)
    chosen: list[Determinant] = []
    origins: list[str] = []
    seen: set[Determinant] = set()
    for d in a_order:
        if d not in seen:
            chosen.append(d); origins.append("A_seed"); seen.add(d)
            if len(chosen) == n_a: break
    if len(chosen) != n_a:
        raise ValueError("A ranking too short for hybrid seed")
    c_added = 0
    for d in c_order:
        if d not in seen:
            chosen.append(d); origins.append("C"); seen.add(d); c_added += 1
            if c_added == n_c: break
    if len(chosen) < budget:
        for d in c_order:
            if d not in seen:
                chosen.append(d); origins.append("C_fill"); seen.add(d)
                if len(chosen) == budget: break
    if len(chosen) < budget:
        for d in a_order:
            if d not in seen:
                chosen.append(d); origins.append("A_fill"); seen.add(d)
                if len(chosen) == budget: break
    if len(chosen) != budget or len(set(chosen)) != budget:
        raise ValueError("hybrid could not produce exactly B unique novel determinants")
    return tuple(chosen), tuple(origins)


def probability_diagnostics(dist: ProbabilityDistribution, core: Sequence[Determinant]) -> dict:
    core_set = set(core)
    ext = [(d, float(p)) for d, p in zip(dist.determinants, dist.probabilities) if d not in core_set]
    core_mass = float(sum(float(p) for d, p in zip(dist.determinants, dist.probabilities) if d in core_set))
    ext_mass = float(sum(p for _, p in ext))
    if ext_mass > 0:
        q = np.asarray([p / ext_mass for _, p in ext], dtype=float)
        positive = q[q > 0]
        entropy = float(-np.sum(positive * np.log(positive)))
        effective = float(1.0 / np.dot(q, q))
        ordered = sorted((p for _, p in ext), reverse=True)
    else:
        entropy, effective, ordered = 0.0, 0.0, []
    row = {"core_probability_mass": core_mass, "external_probability_mass": ext_mass,
           "external_shannon_entropy_nats": entropy, "external_effective_support": effective}
    for k in (100, 250, 500, 1000):
        row[f"external_mass_top_{k}"] = float(sum(ordered[:k]))
    return row
