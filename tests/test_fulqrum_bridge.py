from __future__ import annotations

import inspect
from pathlib import Path

import numpy as np
import pytest

from chemistry.budget_sqd.determinants import Determinant, hash_determinant_set
from chemistry.fulqrum_bridge.bridge import (
    CORE_HASH,
    HAMILTONIAN_SHA256,
    ORDERED_CORE_HASH,
    build_fulqrum_operator,
    determinant_to_fulqrum_full_string,
    fulqrum_full_string_to_determinant,
    load_frozen_problem,
    nested_arm_a_space,
)
from chemistry.fulqrum_bridge.benchmark import matrix_element_parity, run_point
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def q1_context():
    problem = load_frozen_problem(ROOT)
    _, qop = build_fulqrum_operator(problem)
    parity = matrix_element_parity(problem, qop)
    point = run_point(problem, qop, 1000)
    return problem, qop, parity, point


def test_full_string_bit_order_is_beta_then_alpha_msb_first():
    det = Determinant(alpha=1, beta=1 << 19)
    s = determinant_to_fulqrum_full_string(det, 20)
    assert s == "1" + "0" * 38 + "1"
    assert len(s) == 40


def test_determinant_round_trip_for_frozen_core():
    problem = load_frozen_problem(ROOT)
    for det in problem.core:
        s = determinant_to_fulqrum_full_string(det, problem.norb)
        assert fulqrum_full_string_to_determinant(s, problem.norb, problem.nelec) == det


def test_round_trip_preserves_alpha_electrons():
    det = Determinant(alpha=sum(1 << i for i in (0, 3, 7, 12, 19)), beta=(1 << 15) - 1)
    back = fulqrum_full_string_to_determinant(
        determinant_to_fulqrum_full_string(det, 20), 20, (5, 15)
    )
    assert back.alpha.bit_count() == 5


def test_round_trip_preserves_beta_electrons():
    det = Determinant(alpha=(1 << 15) - 1, beta=sum(1 << i for i in (1, 4, 8, 13, 18)))
    back = fulqrum_full_string_to_determinant(
        determinant_to_fulqrum_full_string(det, 20), 20, (15, 5)
    )
    assert back.beta.bit_count() == 5


def test_full_string_rejects_wrong_width_and_nonbinary_values():
    with pytest.raises(ValueError):
        fulqrum_full_string_to_determinant("0" * 39, 20)
    with pytest.raises(ValueError):
        fulqrum_full_string_to_determinant("0" * 39 + "x", 20)


def test_full_string_rejects_wrong_sector():
    with pytest.raises(ValueError):
        fulqrum_full_string_to_determinant("0" * 40, 20, (15, 15))


def test_frozen_hamiltonian_and_core_hashes_are_unchanged():
    problem = load_frozen_problem(ROOT)
    assert problem.hamiltonian_sha256 == HAMILTONIAN_SHA256
    assert hash_determinant_set(problem.core) == CORE_HASH
    assert ordered_determinant_hash(problem.core) == ORDERED_CORE_HASH
    assert problem.core_coefficients.shape == (1000,)
    assert np.isclose(np.linalg.norm(problem.core_coefficients), 1.0)


def test_matrix_element_parity_diagonal(q1_context):
    assert q1_context[2]["categories"]["diagonal"]["pairs_checked"] >= 8
    assert q1_context[2]["categories"]["diagonal"]["max_abs_error_Eh"] < 1e-10


def test_matrix_element_parity_alpha_single(q1_context):
    assert q1_context[2]["categories"]["alpha_single"]["pairs_checked"] >= 8
    assert q1_context[2]["categories"]["alpha_single"]["max_abs_error_Eh"] < 1e-10


def test_matrix_element_parity_beta_single(q1_context):
    assert q1_context[2]["categories"]["beta_single"]["pairs_checked"] >= 8
    assert q1_context[2]["categories"]["beta_single"]["max_abs_error_Eh"] < 1e-10


def test_matrix_element_parity_same_spin_doubles(q1_context):
    cats = q1_context[2]["categories"]
    assert cats["alpha_double"]["pairs_checked"] >= 8
    assert cats["beta_double"]["pairs_checked"] >= 8
    assert max(cats["alpha_double"]["max_abs_error_Eh"], cats["beta_double"]["max_abs_error_Eh"]) < 1e-10


def test_matrix_element_parity_opposite_spin_double(q1_context):
    c = q1_context[2]["categories"]["opposite_spin_double"]
    assert c["pairs_checked"] >= 8
    assert c["max_abs_error_Eh"] < 1e-10


def test_matrix_element_parity_disconnected_pairs(q1_context):
    c = q1_context[2]["categories"]["disconnected"]
    assert c["pairs_checked"] >= 8
    assert c["max_abs_error_Eh"] < 1e-10


def test_k1000_energy_reproduction_and_residual(q1_context):
    point = q1_context[3]
    assert point["status"] == "PASS"
    assert abs(point["energy_difference_Fulqrum_minus_existing_Eh"]) <= 1e-9
    assert point["existing"]["residual_norm_Eh"] <= 2e-8
    assert point["fulqrum"]["residual_norm_Eh"] <= 2e-8


def test_eigenvector_ordering_and_overlap(q1_context):
    point = q1_context[3]
    assert point["absolute_wavefunction_overlap"] >= 1.0 - 1e-9
    assert point["max_abs_coefficient_difference_after_global_sign"] < 1e-7


def test_support_is_identical_and_nested():
    problem = load_frozen_problem(ROOT)
    spaces = [nested_arm_a_space(problem, k) for k in (1000, 2000, 5000, 10000)]
    assert [len(x) for x in spaces] == [1000, 2000, 5000, 10000]
    assert spaces[0] == problem.core
    assert all(spaces[i] == spaces[i + 1][: len(spaces[i])] for i in range(3))
    assert len({determinant_to_fulqrum_full_string(d, 20) for d in spaces[-1]}) == 10000


def test_no_phase_b_or_full_cas_inputs_in_loader():
    loader_source = inspect.getsource(load_frozen_problem)
    assert "phase_B" not in loader_source
    assert "full_cas" not in loader_source.lower()
    assert "core_manifest.json" in loader_source
    assert "arm_a_top_L.json" in loader_source
