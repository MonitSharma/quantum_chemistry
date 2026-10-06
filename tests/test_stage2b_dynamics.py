import numpy as np
import pytest
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamics_proposer import ProbabilityDistribution
from chemistry.budget_sqd.stage2b import a_rank_diagnostics, hybrid_union, probability_diagnostics, support_overlap


def test_support_overlap_is_exact():
    a = [Determinant(3, 3), Determinant(5, 3), Determinant(9, 9)]
    b = [Determinant(5, 3), Determinant(9, 9), Determinant(6, 6)]
    got = support_overlap(a, b)
    assert got["overlap_count"] == 2
    assert got["jaccard"] == pytest.approx(0.5)


def test_a_rank_diagnostics_uses_one_based_full_order():
    ds = [Determinant(i + 1, i + 1) for i in range(4)]
    rank = {d: i + 1 for i, d in enumerate(ds)}
    got = a_rank_diagnostics([(ds[1], .5), (ds[3], .5)], rank, 2, set(ds[:2]))
    assert got["overlap_A_top_B_count"] == 1
    assert got["median_A_rank"] == 3
    assert got["count_A_rank_gt_B"] == 1
    assert got["count_A_rank_gt_1000"] == 0


def test_hybrid_returns_exact_fixed_unique_budget_and_sources():
    a = [Determinant(1 << i, 1 << i) for i in range(6)]
    c = [a[0], a[2], Determinant(1 << 7, 1 << 7), Determinant(1 << 8, 1 << 8)]
    chosen, origin = hybrid_union(a, c, 4)
    assert len(chosen) == len(set(chosen)) == 4
    assert chosen[:2] == tuple(a[:2])
    assert sum(x.startswith("C") for x in origin) == 2


def test_probability_diagnostics_excludes_core_and_reports_tails():
    core = [Determinant(3, 3)]
    ext = [Determinant(5, 5), Determinant(9, 9)]
    dist = ProbabilityDistribution(tuple(core + ext), np.array([.4, .4, .2]), "toy", {})
    got = probability_diagnostics(dist, core)
    assert got["core_probability_mass"] == pytest.approx(.4)
    assert got["external_probability_mass"] == pytest.approx(.6)
    assert got["external_effective_support"] == pytest.approx(1.8)
    assert got["external_mass_top_100"] == pytest.approx(.6)
