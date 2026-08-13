import numpy as np
import pytest

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix, joint_hamiltonian_matvec


def test_joint_hamiltonian_matvec_matches_dense_projection():
    rng = np.random.default_rng(17)
    norb = 5
    h1e = rng.normal(size=(norb, norb))
    h1e = (h1e + h1e.T) / 2
    eri = rng.normal(size=(norb, norb, norb, norb))
    eri = (eri + eri.transpose(1, 0, 2, 3) + eri.transpose(0, 1, 3, 2) + eri.transpose(2, 3, 0, 1)) / 4
    dets = [
        Determinant.from_occ_list([0, 1], [0, 1]),
        Determinant.from_occ_list([0, 2], [0, 1]),
        Determinant.from_occ_list([0, 1], [0, 2]),
        Determinant.from_occ_list([0, 2], [0, 2]),
        Determinant.from_occ_list([3, 4], [3, 4]),
    ]
    vector = rng.normal(size=len(dets))
    dense = build_hamiltonian_matrix(dets, norb, h1e, eri, 0.13)
    actual = joint_hamiltonian_matvec(dets, vector, norb, h1e, eri, 0.13)
    np.testing.assert_allclose(actual, dense @ vector, atol=1e-10, rtol=0)


def test_lower_level_hamiltonian_apis_reject_mixed_particle_sectors():
    norb = 4
    h1e = np.eye(norb)
    eri = np.zeros((norb, norb, norb, norb))
    same = Determinant.from_occ_list([0, 1], [0, 1])
    mixed = Determinant.from_occ_list([0], [0, 1])
    with pytest.raises(ValueError, match="particle sector"):
        build_hamiltonian_matrix([same, mixed], norb, h1e, eri, 0.0)
    with pytest.raises(ValueError, match="particle sector"):
        joint_hamiltonian_matvec([same, mixed], np.ones(2), norb, h1e, eri, 0.0)
