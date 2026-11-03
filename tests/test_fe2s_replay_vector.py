"""Retained product-space vectors replay under the physical Hamiltonian in a fresh evaluation."""
import pathlib
import sys

import numpy as np
import pytest

pytest.importorskip("numba")
pytest.importorskip("pyscf")
from pyscf.fci import cistring  # noqa: E402
from pyscf.tools import fcidump  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts/server"))
from fe2s_common import load_hamiltonian, rotate, save_vector, solve_product  # noqa: E402
from fe2s_replay_vector import replay  # noqa: E402

N, NE = 8, (4, 4)


@pytest.fixture(scope="module")
def ham(tmp_path_factory):
    rng = np.random.default_rng(7)
    h1 = rng.normal(size=(N, N)); h1 = (h1 + h1.T) / 2
    e = rng.normal(size=(N, N, N, N)) * 0.1
    e = e + e.transpose(1, 0, 2, 3); e = e + e.transpose(0, 1, 3, 2); e = e + e.transpose(2, 3, 0, 1)
    path = tmp_path_factory.mktemp("h") / "rand.fcidump"
    fcidump.from_integrals(str(path), h1, e, N, sum(NE), nuc=1.25)
    return load_hamiltonian(str(path), None)


def _orth(seed):
    q, _ = np.linalg.qr(np.random.default_rng(seed).normal(size=(N, N)))
    return q


def _solve_and_save(H, U, S, tmp_path, s2shift):
    h, g = rotate(H, U)
    _, c, rec = solve_product(h, g, H, S, tol=1e-9, s2shift=s2shift)
    path = str(tmp_path / "v.npz")
    save_vector(path, U, S, c, rec, H)
    return rec, path


def test_penalized_subspace_replays_and_matches_pyscf(ham, tmp_path):
    S = cistring.make_strings(range(N), NE[0])[::2]  # incomplete, not spin-closed
    rec, path = _solve_and_save(ham, _orth(1), S, tmp_path, s2shift=0.05)
    out = replay(path, ham, pyscf_check=True)
    assert abs(out["delta_eh"]) < 1e-10
    assert abs(out["physical_residual"] - rec["physical_residual"]) < 1e-10
    assert abs(out["s2"] - rec["s2"]) < 1e-10
    assert abs(out["pyscf_energy_eh"] - out["replay_energy_eh"]) < 1e-10
    assert abs(out["pyscf_energy_fcidump_basis_eh"] - out["replay_energy_eh"]) < 1e-10
    assert abs(out["pyscf_s2"] - out["s2"]) < 1e-8


def test_unpenalized_full_space_has_small_physical_residual(ham, tmp_path):
    S = cistring.make_strings(range(N), NE[0])
    rec, path = _solve_and_save(ham, np.eye(N), S, tmp_path, s2shift=0.0)
    out = replay(path, ham)
    assert rec["physical_residual"] < 1e-8
    assert out["checks"]["physical_residual"] and out["checks"]["replay"]


def test_rejects_other_hamiltonian(ham, tmp_path):
    S = cistring.make_strings(range(N), NE[0])[:20]
    _, path = _solve_and_save(ham, np.eye(N), S, tmp_path, s2shift=0.0)
    with pytest.raises(SystemExit):
        replay(path, dict(ham, sha256="0" * 64))
