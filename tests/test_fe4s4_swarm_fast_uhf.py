"""Unit tests for FastUHF: exact parity vs PySCF direct_uhf FCI, SmallUHF, UHF <S^2>, and fast_pt2_select."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

import os
ROOT = Path(os.environ.get("QCHEM_REPO_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT / "research/4fe4s/hybrid/bs_sqd_zenodo/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "scripts/fe4s4_swarm"))

from pyscf.fci import cistring, direct_uhf  # noqa: E402
from uhf_sci import from_rhf_integrals  # noqa: E402
from uhf_small import SmallUHF  # noqa: E402
import fe_select as fs  # noqa: E402
from fast_uhf import FastUHF, fast_pt2_select, singles_doubles  # noqa: E402


def _random_uhf_system(seed: int = 7, n: int = 7, ne: tuple[int, int] = (4, 3)):
    rng = np.random.default_rng(seed)
    h1 = rng.normal(size=(n, n))
    h1 = 0.5 * (h1 + h1.T)
    a = rng.normal(size=(n, n, n, n)) * 0.1
    e = a + a.transpose(1, 0, 2, 3)
    e = e + e.transpose(0, 1, 3, 2)
    e = e + e.transpose(2, 3, 0, 1)
    Ua = np.linalg.qr(rng.normal(size=(n, n)))[0]
    Ub = np.linalg.qr(rng.normal(size=(n, n)))[0]
    H = from_rhf_integrals(h1, e, Ua, Ub, n, ne, ecore=1.2345)
    return H, Ua, Ub, rng


def test_fast_uhf_matches_fci_and_s2():
    for ne in [(3, 3), (4, 3)]:
        n = 6
        H, Ua, Ub, rng = _random_uhf_system(seed=11 + ne[0], n=n, ne=ne)
        efci, cfci = direct_uhf.kernel((H.h1a, H.h1b), (H.eaa, H.eab, H.ebb), n, ne, ecore=H.ecore, tol=1e-13)
        s2_ref, _ = direct_uhf.spin_square(cfci, n, ne, mo_coeff=(Ua, Ub))

        sa = cistring.make_strings(range(n), ne[0])
        sb = cistring.make_strings(range(n), ne[1])

        F = FastUHF(H)
        e_fast, c_fast, _, res = F.solve(sa, sb, tol_resid=1e-10)
        s2_fast = F.compute_s2(c_fast, Ua, Ub)
        e_rep, r_rep, nrm = F.energy_and_residual(c_fast)

        assert abs(e_fast - efci) < 1e-10, (e_fast, efci)
        assert abs(e_rep - efci) < 1e-10, (e_rep, efci)
        assert abs(nrm - 1.0) < 1e-12
        assert res < 1e-9 and r_rep < 1e-9, (res, r_rep)
        assert abs(s2_fast - s2_ref) < 1e-10, (s2_fast, s2_ref)

        # Subspace parity with SmallUHF
        A = rng.choice(sa, 12, replace=False)
        B = rng.choice(sb, 10, replace=False)
        S = SmallUHF(H, max_dense=1e12)
        e_sm, c_sm, _, _ = S.solve(A, B, tol=1e-20)
        e_fa, c_fa, _, _ = F.solve(A, B, tol_resid=1e-10)
        assert abs(e_fa - e_sm) < 1e-10, (e_fa, e_sm)


def test_fast_pt2_select_matches_fe_select():
    n, ne = 7, (4, 4)
    H, Ua, Ub, rng = _random_uhf_system(seed=42, n=n, ne=ne)
    sa = cistring.make_strings(range(n), ne[0])
    A = sa[:10]
    B = sa[:10]

    S = SmallUHF(H, max_dense=1e12)
    e_s, psi_s, (As, Bs), _ = S.solve(A, B, tol=1e-20)
    F = FastUHF(H)
    e_f, psi_f, (Af, Bf), _ = F.solve(A, B, tol_resid=1e-10)
    assert abs(e_s - e_f) < 1e-10
    # Align global phase
    if np.vdot(psi_s, psi_f) < 0:
        psi_f = -psi_f
    assert np.linalg.norm(psi_s - psi_f) < 1e-5, np.linalg.norm(psi_s - psi_f)

    for spin in ("a", "b"):
        own = As if spin == "a" else Bs
        cand = np.setdiff1d(singles_doubles(int(own[0]), n), own)
        p_ref, tot_ref = fs.pt2_select(S, psi_f, e_f, spin, cand, add=8, nother=6)
        p_fast, tot_fast = fast_pt2_select(F, psi_f, e_f, spin, cand, add=8, nother=6)
        assert list(p_ref) == list(p_fast), (p_ref, p_fast)
        assert abs(tot_ref - tot_fast) < 1e-10, (tot_ref, tot_fast)


if __name__ == "__main__":
    test_fast_uhf_matches_fci_and_s2()
    test_fast_pt2_select_matches_fe_select()
    print("ALL FAST_UHF TESTS PASSED")
