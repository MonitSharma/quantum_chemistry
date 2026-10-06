"""Product-space CI solver parity against PySCF (small random Hamiltonian)."""
import importlib.util
import pathlib

import numpy as np
import pytest

pytest.importorskip("numba")
pytest.importorskip("pyscf")
from pyscf import fci  # noqa: E402
from pyscf.fci import cistring, selected_ci  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "psci", pathlib.Path(__file__).resolve().parents[1] / "scripts/product_space_sci/psci.py")
psci = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(psci)


def _ham(n=8, seed=1):
    rng = np.random.default_rng(seed)
    h1 = rng.normal(size=(n, n)); h1 = (h1 + h1.T) / 2
    e = rng.normal(size=(n, n, n, n)) * 0.1
    e = e + e.transpose(1, 0, 2, 3); e = e + e.transpose(0, 1, 3, 2); e = e + e.transpose(2, 3, 0, 1)
    return h1, e


def test_full_space_matches_fci():
    n, ne = 8, (4, 4)
    h1, e = _ham(n)
    e0, _ = fci.direct_spin1.kernel(h1, e, n, ne)
    strs = cistring.make_strings(range(n), 4)
    P = psci.ProductSpace(h1, e, n, ne, strs, strs)
    E, c, _ = P.davidson(tol=1e-8, verbose=False)
    assert abs(E - e0) < 1e-8
    assert abs(P.s2(c)) < 1e-8


def test_subspace_matches_pyscf_selected_ci():
    n, ne = 8, (4, 4)
    h1, e = _ham(n)
    rng = np.random.default_rng(2)
    sub = np.sort(rng.choice(cistring.make_strings(range(n), 4), 40, replace=False))
    e1, c1 = selected_ci.kernel_fixed_space(selected_ci.SCI(), h1, e, n, ne, (sub, sub))
    P = psci.ProductSpace(h1, e, n, ne, sub, sub)
    E, c, _ = P.davidson(tol=1e-9, verbose=False)
    assert abs(E - e1) < 1e-7
    assert abs(P.s2(c) - selected_ci.spin_square(c1, n, ne)[0]) < 1e-4
