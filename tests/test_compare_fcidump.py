"""Tests for chemistry/validate/compare_fcidump.py on small synthetic FCIDUMPs."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

SPEC = importlib.util.spec_from_file_location(
    "compare_fcidump",
    Path(__file__).resolve().parents[1] / "chemistry" / "validate" / "compare_fcidump.py",
)
cf = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cf)


def random_hamiltonian(n: int, seed: int = 7):
    rng = np.random.default_rng(seed)
    h1 = rng.normal(size=(n, n))
    h1 = h1 + h1.T
    x = rng.normal(size=(n * n, n * n))
    eri = (x @ x.T).reshape(n, n, n, n)          # symmetric supermatrix
    eri = eri + eri.transpose(1, 0, 2, 3)
    eri = eri + eri.transpose(0, 1, 3, 2)          # 8-fold symmetric
    return h1, eri


def write(path: Path, h1, eri, ecore, fmt="{:.16e}"):
    n = h1.shape[0]
    lines = [f" &FCI NORB={n},NELEC=4,MS2=0,", " ISYM=1,", " &END"]
    for i in range(n):
        for j in range(i + 1):
            for k in range(n):
                for l in range(k + 1):
                    if i * (i + 1) // 2 + j >= k * (k + 1) // 2 + l:
                        lines.append(f"{fmt.format(eri[i, j, k, l])} {i+1} {j+1} {k+1} {l+1}")
    for i in range(n):
        for j in range(i + 1):
            lines.append(f"{fmt.format(h1[i, j])} {i+1} {j+1} 0 0")
    lines.append(f"{fmt.format(ecore)} 0 0 0 0")
    path.write_text("\n".join(lines) + "\n")


@pytest.fixture
def ham():
    return random_hamiltonian(4)


def test_byte_identical(tmp_path, ham):
    write(tmp_path / "a", *ham, -1.5)
    write(tmp_path / "b", *ham, -1.5)
    assert cf.compare(tmp_path / "a", tmp_path / "b", 1e-10)["verdict"] == "BYTE_IDENTICAL"


def test_numerically_identical_reformatted(tmp_path, ham):
    write(tmp_path / "a", *ham, -1.5)
    write(tmp_path / "b", *ham, -1.5, fmt="{:.20E}")
    assert cf.compare(tmp_path / "a", tmp_path / "b", 1e-10)["verdict"] == "NUMERICALLY_IDENTICAL"


def test_permutation_and_signs(tmp_path, ham):
    h1, eri = ham
    perm = np.array([2, 0, 3, 1])
    s = np.array([1, -1, 1, -1])
    h1p = np.einsum("p,pq,q->pq", s, h1[np.ix_(perm, perm)], s)
    erip = np.einsum("p,q,r,t,pqrt->pqrt", s, s, s, s, eri[np.ix_(perm, perm, perm, perm)])
    write(tmp_path / "a", h1p, erip, -1.5)
    write(tmp_path / "b", h1, eri, -1.5)
    report = cf.compare(tmp_path / "a", tmp_path / "b", 1e-10)
    assert report["verdict"] == "PERMUTATION_EQUIVALENT"


def test_general_rotation_only_matches_invariants(tmp_path, ham):
    h1, eri = ham
    u, _ = np.linalg.qr(np.random.default_rng(3).normal(size=(4, 4)))
    h1r = u.T @ h1 @ u
    erir = np.einsum("ap,bq,abcd,cr,ds->pqrs", u, u, eri, u, u)
    write(tmp_path / "a", h1, eri, -1.5)
    write(tmp_path / "b", h1r, erir, -1.5)
    assert cf.compare(tmp_path / "a", tmp_path / "b", 1e-9)["verdict"] == "INVARIANTS_MATCH_ONLY"


def test_ecore_difference_is_different(tmp_path, ham):
    write(tmp_path / "a", *ham, -1.5)
    write(tmp_path / "b", *ham, 0.0)
    assert cf.compare(tmp_path / "a", tmp_path / "b", 1e-10)["verdict"] == "DIFFERENT"
