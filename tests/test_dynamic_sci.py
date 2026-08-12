import numpy as np

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.dynamic_sci import (
    build_sparse_hamiltonian,
    connected_determinants,
    joint_matrix_element,
    run_dynamic_sci,
)
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


def test_connected_generation_has_all_excitation_classes_and_no_duplicates():
    det = get_hf_determinant(2, 2)
    candidates = list(connected_determinants(det, 4))
    assert len(candidates) == len(set(candidates))
    assert any(det.excitation_rank(x) == 1 for x in candidates)
    assert any(det.excitation_rank(x) == 2 for x in candidates)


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
