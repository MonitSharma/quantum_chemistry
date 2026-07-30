"""Small algebraic checks for orbital-basis transformations."""
from __future__ import annotations

import unittest
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from orbital_basis import (
    compose_dmrg_ordering,
    frozen_core_reduce,
    rotate_spatial_integrals,
)


class OrbitalBasisTests(unittest.TestCase):
    def test_dmrg_permutation_is_composed(self):
        coefficients = compose_dmrg_ordering(np.eye(3), [2, 0, 1])
        expected = np.zeros((3, 3))
        expected[[2, 0, 1], [0, 1, 2]] = 1.0
        np.testing.assert_array_equal(coefficients, expected)

    def test_rotation_round_trip(self):
        rng = np.random.default_rng(7)
        h1 = rng.normal(size=(3, 3))
        h1 = h1 + h1.T
        eri = rng.normal(size=(3, 3, 3, 3))
        q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
        h_rot, eri_rot = rotate_spatial_integrals(h1, eri, q)
        h_back, eri_back = rotate_spatial_integrals(h_rot, eri_rot, q.T)
        np.testing.assert_allclose(h_back, h1, atol=1e-10)
        np.testing.assert_allclose(eri_back, eri, atol=1e-10)

    def test_frozen_core_diagonal_model(self):
        h1 = np.diag([2.0, 3.0])
        eri = np.zeros((2, 2, 2, 2))
        eri[0, 0, 0, 0] = 0.5
        reduced_h1, reduced_eri, reduced_core = frozen_core_reduce(
            h1, eri, 1.0, [0], [1]
        )
        np.testing.assert_array_equal(reduced_h1, [[3.0]])
        np.testing.assert_array_equal(reduced_eri, np.zeros((1, 1, 1, 1)))
        self.assertAlmostEqual(reduced_core, 5.5)


if __name__ == "__main__":
    unittest.main()
