"""Unit test for Core-Optimized Orbitals (COO) analytical orbital gradient vs numerical finite difference."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
from scipy.linalg import expm

ROOT = Path(os.environ.get("QCHEM_REPO_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT / "research/4fe4s/hybrid/bs_sqd_zenodo/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "scripts/fe4s4_swarm"))

from pyscf.fci import cistring  # noqa: E402
from uhf_sci import UHFHam  # noqa: E402
from fast_uhf import FastUHF  # noqa: E402
import run_coo_pt2_4fe4s as coo  # noqa: E402


def test_coo_orbital_gradient_matches_finite_difference():
    rng = np.random.default_rng(123)
    n, na, nb = 6, 3, 3
    h1 = rng.normal(size=(n, n))
    h1 = 0.5 * (h1 + h1.T)
    a = rng.normal(size=(n, n, n, n)) * 0.15
    g2 = a + a.transpose(1, 0, 2, 3)
    g2 = g2 + g2.transpose(0, 1, 3, 2)
    g2 = g2 + g2.transpose(2, 3, 0, 1)
    ecore = 0.5

    # Patch module-level NA/NB temporarily for 6-orbital test
    old_na, old_nb = coo.NA, coo.NB
    coo.NA, coo.NB = na, nb
    try:
        strs = cistring.make_strings(range(n), na)
        A = np.asarray(strs[:8], dtype=np.int64)
        B = A.copy()

        H = UHFHam(h1, h1, g2, g2, g2, n, (na, nb), ecore)
        S = FastUHF(H)
        e0, civ, (As, Bs), r0 = S.solve(A, B, tol_resid=1e-11)
        assert r0 < 1e-10

        g_ana, dm1, dm2 = coo.exact_orbital_gradient(h1, g2, ecore, As, Bs, civ)
        # Check RDM energy matches CI energy to < 1e-11
        e_rdm = ecore + np.sum(h1 * dm1) + 0.5 * np.einsum("pqrs,pqrs->", g2, dm2)
        assert abs(e_rdm - e0) < 1e-10, (e_rdm, e0)

        # Check skew-symmetry of g_ana
        assert np.max(np.abs(g_ana + g_ana.T)) < 1e-12

        # Check directional derivatives against central finite differences on random antisymmetric K
        eps = 1e-6
        for p in range(n):
            for q in range(p + 1, n):
                K = np.zeros((n, n))
                K[p, q] = 1.0
                K[q, p] = -1.0
                vals = []
                for sgn in (+1.0, -1.0):
                    U = expm(sgn * eps * K)
                    h1r = U.T @ h1 @ U
                    g2r = np.einsum("pqrs,pa,qb,rc,sd->abcd", g2, U, U, U, U, optimize=True)
                    St = FastUHF(UHFHam(h1r, h1r, g2r, g2r, g2r, n, (na, nb), ecore))
                    St.build(As, Bs)
                    et, _, _ = St.energy_and_residual(civ)
                    vals.append(et)
                fd = (vals[0] - vals[1]) / (2.0 * eps)
                # Note: dE/dt along K = E_{pq} - E_{qp} equals sum_{i,j} (dE/dU_{ij}) K_{ij}
                # Because K has +1 at (p,q) and -1 at (q,p), dE/dt = g_ana[p, q]!
                # Let's check both sign and magnitude!
                assert abs(fd - g_ana[p, q]) < 1e-6, (p, q, fd, g_ana[p, q])
    finally:
        coo.NA, coo.NB = old_na, old_nb


if __name__ == "__main__":
    test_coo_orbital_gradient_matches_finite_difference()
    print("COO ORBITAL GRADIENT TEST PASSED")
