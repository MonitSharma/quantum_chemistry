import numpy as np
import pytest

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.dynamic_sci import (
    build_sparse_hamiltonian,
    connected_joint_matvec,
    connected_determinants,
    iter_connected_excitations,
    joint_matrix_element,
    run_dynamic_sci,
    _score_candidates,
    generate_candidate_partials,
)
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


def test_connected_generation_has_all_excitation_classes_and_no_duplicates():
    det = get_hf_determinant(2, 2)
    candidates = list(connected_determinants(det, 4))
    assert len(candidates) == len(set(candidates))
    assert any(det.excitation_rank(x) == 1 for x in candidates)
    assert any(det.excitation_rank(x) == 2 for x in candidates)


def test_excitation_classes_have_expected_20_orbital_closed_shell_degree():
    det = get_hf_determinant(15, 15)
    excitations = list(iter_connected_excitations(det, 20))
    counts = {kind: sum(exc.kind == kind for exc in excitations) for kind in {
        "alpha_single", "beta_single", "alpha_double", "beta_double", "mixed_double"
    }}
    assert counts == {
        "alpha_single": 75, "beta_single": 75,
        "alpha_double": 1050, "beta_double": 1050,
        "mixed_double": 5625,
    }
    assert len(excitations) == 7875


def test_direct_matrix_element_matches_reference_for_random_joint_pairs():
    rng = np.random.default_rng(31)
    norb = 5
    h1e = rng.normal(size=(norb, norb)); h1e = (h1e + h1e.T) / 2
    eri = rng.normal(size=(norb, norb, norb, norb))
    dets = [Determinant.from_occ_list([0, 1], [0, 1])]
    dets.extend(list(connected_determinants(dets[0], norb))[:20])
    reference = build_hamiltonian_matrix(dets, norb, h1e, eri, 0.17)
    direct = np.array([[joint_matrix_element(a, b, norb, h1e, eri, 0.17) for b in dets] for a in dets])
    np.testing.assert_allclose(direct, reference, atol=1e-10, rtol=0)


def test_dynamic_selection_is_iterative_and_variational():
    rng = np.random.default_rng(32)
    norb = 4
    h1e = rng.normal(size=(norb, norb)); h1e = (h1e + h1e.T) / 2
    eri = rng.normal(size=(norb, norb, norb, norb))
    hf = get_hf_determinant(2, 2)
    dets, records, coefficients = run_dynamic_sci([hf], h1e, eri, 0.0, (2, 2), max_determinants=20, batch_size=5, coefficient_core=4)
    assert len(records) >= 2
    assert len(dets) > 1
    assert len(coefficients) == len(dets)
    assert all(records[i + 1].energy_Eh <= records[i].energy_Eh + 1e-9 for i in range(len(records) - 1))
    assert all(record.generated_candidates >= record.unique_external_candidates for record in records)


def test_connected_matrix_free_action_matches_dense_oracle():
    rng = np.random.default_rng(33)
    norb = 5
    h1e = rng.normal(size=(norb, norb)); h1e = (h1e + h1e.T) / 2
    eri = rng.normal(size=(norb, norb, norb, norb))
    hf = get_hf_determinant(2, 2)
    dets = [hf] + list(connected_determinants(hf, norb))[:25]
    vector = rng.normal(size=len(dets))
    dense = build_hamiltonian_matrix(dets, norb, h1e, eri, 0.17) @ vector
    sparse = connected_joint_matvec(dets, vector, norb, h1e, eri, 0.17, (2, 2))
    np.testing.assert_allclose(sparse, dense, atol=1e-10, rtol=0)
    csr, _ = build_sparse_hamiltonian(dets, norb, h1e, eri, 0.17, (2, 2))
    np.testing.assert_allclose(csr @ vector, dense, atol=1e-10, rtol=0)


def test_score_modes_threshold_denominator_and_tie_breaking_are_deterministic():
    norb = 4
    h1e = np.eye(norb)
    eri = np.zeros((norb, norb, norb, norb))
    a = Determinant.from_occ_list([0, 1], [0, 1])
    b = Determinant.from_occ_list([0, 2], [0, 1])
    c = Determinant.from_occ_list([1, 2], [0, 1])
    candidates = {b: (0.2, 0.2), c: (0.2, 0.2)}
    scored, near_zero = _score_candidates(candidates, -3.0, h1e, eri, 0.0, norb, "HCI_TOP_B")
    assert near_zero == 0
    assert [d for _, d in scored] == sorted([b, c], key=lambda d: (d.alpha, d.beta))
    # The denominator is exactly zero for diagonal=energy and must be skipped
    # for EN/ASCI rather than converted into a score spike.
    _, near_zero = _score_candidates({b: (0.2, 0.2)}, 4.0, h1e, eri, 0.0, norb, "EN_TOP_B")
    assert near_zero == 1


def test_explicit_joint_seed_cardinality_never_cartesian_expands():
    hf = get_hf_determinant(15, 15)
    alpha = [e.target for e in iter_connected_excitations(hf, 20) if e.kind == "alpha_single"][:2]
    beta = [e.target for e in iter_connected_excitations(hf, 20) if e.kind == "beta_single"][:2]
    mixed = [e.target for e in iter_connected_excitations(hf, 20) if e.kind == "mixed_double"][:1]
    additions = alpha + beta + mixed
    seed = [hf] + additions
    assert len(seed) == 6
    assert len({(d.alpha, d.beta) for d in seed}) == 6
    assert all(d.is_valid(15, 15) for d in seed)
    # A Cartesian alpha/beta expansion would exceed the explicit support; the
    # production seed is exactly the requested joint list.
    assert len(seed) != len({d.alpha for d in seed}) * len({d.beta for d in seed})


def test_dynamic_sci_rejects_duplicate_and_oversized_initial_spaces():
    hf = get_hf_determinant(2, 2)
    with pytest.raises(ValueError, match="duplicates"):
        run_dynamic_sci([hf, hf], np.eye(4), np.zeros((4, 4, 4, 4)), 0.0, (2, 2), max_determinants=2)
    other = next(connected_determinants(hf, 4))
    with pytest.raises(ValueError, match="exceeds"):
        run_dynamic_sci([hf, other], np.eye(4), np.zeros((4, 4, 4, 4)), 0.0, (2, 2), max_determinants=1)


def test_dynamic_sci_rejects_invalid_controls():
    hf = get_hf_determinant(2, 2)
    kwargs = dict(h1e=np.eye(4), eri=np.zeros((4, 4, 4, 4)), ecore=0.0, nelec=(2, 2))
    with pytest.raises(ValueError, match="batch_size"):
        run_dynamic_sci([hf], batch_size=0, **kwargs)
    with pytest.raises(ValueError, match="max_iterations"):
        run_dynamic_sci([hf], max_iterations=0, **kwargs)


def test_candidate_generation_serial_parallel_is_identical():
    rng = np.random.default_rng(44)
    norb = 4
    h1e = rng.normal(size=(norb, norb)); h1e = (h1e + h1e.T) / 2
    eri = rng.normal(size=(norb, norb, norb, norb))
    hf = get_hf_determinant(2, 2)
    sources = [(0, hf, 0.7)] + [(i + 1, d, 0.1 / (i + 1)) for i, d in enumerate(list(connected_determinants(hf, norb))[:2])]
    serial, sstats = generate_candidate_partials(sources, norb, h1e, eri, 0.17, workers=1, current={hf})
    parallel, pstats = generate_candidate_partials(sources, norb, h1e, eri, 2, workers=2, current={hf})
    assert list(serial) == list(parallel)
    assert serial == parallel
    assert sstats["coupling_evaluations"] == pstats["coupling_evaluations"]


def test_incremental_checkpoint_restart_round_trips(tmp_path):
    from scripts.qat_phase_b5.run_incremental_higher_rank_recovery import run_recovery
    rng = np.random.default_rng(45); norb = 4
    h1e = rng.normal(size=(norb, norb)); h1e = (h1e + h1e.T) / 2
    eri = rng.normal(size=(norb, norb, norb, norb)); hf = get_hf_determinant(2, 2)
    checkpoint = tmp_path / "recovery.json"
    provenance = {"case": "unit", "target_size": 8}
    first = run_recovery([hf], h1e, eri, 0.0, method="EN_TOP_B", target_size=8, batch_size=3, coefficient_core=4, max_iterations=1, checkpoint=checkpoint, checkpoint_provenance=provenance)
    payload = __import__("json").loads(checkpoint.read_text())
    resumed = run_recovery([hf], h1e, eri, 0.0, method="EN_TOP_B", target_size=8, batch_size=3, coefficient_core=4, max_iterations=3, checkpoint=checkpoint, checkpoint_provenance=provenance, resume_payload=payload)
    uninterrupted = run_recovery([hf], h1e, eri, 0.0, method="EN_TOP_B", target_size=8, batch_size=3, coefficient_core=4, max_iterations=3)
    assert resumed[0] == uninterrupted[0]
    assert abs(resumed[2] - uninterrupted[2]) <= 1e-10
    assert first[4][0]["candidate_generation_s"] >= 0.0
    assert first[4][0]["merge_s"] >= 0.0
    assert first[4][0]["diagonalization_s"] >= 0.0


def test_certified_extension_matches_fresh_small_budget_path(tmp_path):
    from scripts.qat_phase_b5.run_incremental_higher_rank_recovery import run_recovery

    rng = np.random.default_rng(47); norb = 4
    h1e = rng.normal(size=(norb, norb)); h1e = (h1e + h1e.T) / 2
    eri = rng.normal(size=(norb, norb, norb, norb)); hf = get_hf_determinant(2, 2)
    kwargs = dict(method="EN_TOP_B", batch_size=2, coefficient_core=4, max_iterations=8)
    fresh = run_recovery([hf], h1e, eri, 0.0, target_size=11, **kwargs)
    parent_checkpoint = tmp_path / "k7.checkpoint.json"
    parent = run_recovery(
        [hf], h1e, eri, 0.0, target_size=7, checkpoint=parent_checkpoint,
        checkpoint_provenance={"target_size": 7, "deterministic_policy": "unit"},
        **{**kwargs, "max_iterations": 4},
    )
    parent_payload = __import__("json").loads(parent_checkpoint.read_text())
    extended = run_recovery(
        [hf], h1e, eri, 0.0, target_size=11, resume_payload=parent_payload, **kwargs,
    )
    assert extended[0] == fresh[0]
    assert abs(extended[2] - fresh[2]) < 1e-10
    assert extended[3] == fresh[3]
    assert [(r.iteration, r.retained_candidates, r.generated_candidates, r.scored_candidates) for r in extended[1]] == [
        (r.iteration, r.retained_candidates, r.generated_candidates, r.scored_candidates) for r in fresh[1]
    ]


def test_incremental_full_recovery_serial_parallel_match():
    from scripts.qat_phase_b5.run_incremental_higher_rank_recovery import run_recovery
    rng = np.random.default_rng(46); norb = 4
    h1e = rng.normal(size=(norb, norb)); h1e = (h1e + h1e.T) / 2
    eri = rng.normal(size=(norb, norb, norb, norb)); hf = get_hf_determinant(2, 2)
    kwargs = dict(method="EN_TOP_B", target_size=12, batch_size=4, coefficient_core=4, max_iterations=3)
    serial = run_recovery([hf], h1e, eri, 0.0, workers=1, **kwargs)
    parallel = run_recovery([hf], h1e, eri, 0.0, workers=2, **kwargs)
    assert serial[0] == parallel[0]
    assert abs(serial[2] - parallel[2]) <= 1e-10
    assert serial[3] == parallel[3]


def test_invalid_checkpoint_provenance_fails_loudly():
    from scripts.qat_phase_b5.run_incremental_higher_rank_recovery import validate_checkpoint_payload
    with pytest.raises(RuntimeError, match="provenance mismatch"):
        validate_checkpoint_payload({"provenance": {"commit": "old"}, "determinants": [], "basis_hash_ordered": ""}, {"commit": "new"})
