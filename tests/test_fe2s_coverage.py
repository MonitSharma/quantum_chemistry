"""Ideal-sampling coverage uses the joint (alpha, beta) distribution of each shot."""
import pathlib
import sys

import numpy as np
import pytest

pytest.importorskip("numba")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts/server"))
from fe2s_common import coverage  # noqa: E402


def _correlated(n=12, seed=3):
    rng = np.random.default_rng(seed)
    c = rng.normal(size=(n, n)) * np.exp(-0.4 * np.arange(n))[:, None] * np.exp(-0.4 * np.arange(n))[None, :]
    c += 3.0 * np.diag(rng.random(n))  # strong alpha = beta correlation
    return c


def test_matches_monte_carlo():
    c = _correlated()
    P = c ** 2 / (c ** 2).sum()
    rng = np.random.default_rng(0)
    T, reps = 7, 20000
    draws = rng.choice(P.size, size=(reps, T), p=P.ravel())
    a, b = np.divmod(draws, P.shape[1])
    seen = np.zeros((reps, P.shape[0]), bool)
    for t in range(T):
        seen[np.arange(reps), a[:, t]] = True
        seen[np.arange(reps), b[:, t]] = True
    got = coverage(c, ranks=(), shots=(T,))["expected_distinct_vs_shots"][str(T)]
    assert abs(got - seen.sum(1).mean()) < 0.03


def test_differs_from_independent_marginal_model():
    c = _correlated()
    P = c ** 2 / (c ** 2).sum()
    q = (P.sum(1) + P.sum(0)) / 2
    old = float((1 - (1 - q) ** (2 * 5)).sum())
    new = coverage(c, ranks=(), shots=(5,))["expected_distinct_vs_shots"]["5"]
    assert new < old - 0.1  # alpha = beta shots add one string, not two


def test_set_coverage_needs_more_shots_than_single_string():
    rec = coverage(_correlated(), ranks=(4,), shots=())["per_rank"]["4"]
    assert rec["set_shots_95pct"] >= rec["shots_95pct"]


def test_rejects_marginal():
    with pytest.raises(ValueError):
        coverage(np.ones(5))
