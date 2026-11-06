"""Teacher packages for the quantum programme (research/QUANTUM_PROGRAMME_PLAN.md, WP0.1).

A teacher is a retained classical wavefunction plus everything needed to reuse it without
guessing: the Hamiltonian it belongs to, the orbital rotation, the determinant encoding and the
physical diagnostics it must reproduce. Large coefficient arrays are not copied. The manifest
(JSON) points at the source array file and pins its SHA-256.

Encoding (fixed for every teacher)
  * Orbitals are those of ``fcidump`` rotated by ``U`` (``h' = U^T h U``); ``U`` is stored.
  * A spin string is an int whose bit p is set when spatial orbital p is occupied (PySCF convention).
  * Qubit order for circuits: alpha orbital p -> qubit p, beta orbital p -> qubit norb + p.
  * Coefficients form a grid ``C[i, j]`` over ``alpha_strings[i]`` and ``beta_strings[j]``, both sorted
    ascending, with Nalpha = Nbeta (Ms = 0). Signs are those of PySCF determinant ordering
    (all alpha creators to the left of all beta creators, each in ascending orbital order).

Source formats
  * ``psci_npz``: ``U``, ``S`` (sorted strings, alpha = beta set), ``c`` grid, ``energy_eh``,
    ``fcidump_sha256`` (written by scripts/server/fe2s_exact_truncation.py and fe2s_control_ladder.py).
  * ``full_ci_npy``: a full PySCF FCI grid (``cistring.make_strings`` order) plus a basis npz with ``U``.

``lane`` is ``oracle`` (built from the exact answer; may not support an energy claim on that target)
or ``deployable`` (built without it). See section 2 of the plan.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field

import numpy as np

SCHEMA = "teacher-package/1"
LANES = ("oracle", "deployable")


def sha256_file(path, chunk=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


@dataclass
class Teacher:
    name: str
    lane: str
    norb: int
    nelec: tuple
    U: np.ndarray
    alpha_strings: np.ndarray
    beta_strings: np.ndarray
    C: np.ndarray
    fcidump: str
    fcidump_sha256: str
    recorded: dict = field(default_factory=dict)
    manifest: dict = field(default_factory=dict)

    def determinants(self, tol=0.0):
        """Return (alpha, beta, coeff) arrays for entries with |c| > tol."""
        i, j = np.nonzero(np.abs(self.C) > tol)
        return self.alpha_strings[i], self.beta_strings[j], self.C[i, j]

    def top_determinants(self, k):
        """The k determinants of largest |c| (ties broken by flat index), as (alpha, beta, coeff)."""
        flat = np.abs(self.C).ravel()
        k = min(int(k), flat.size)
        idx = np.argpartition(-flat, k - 1)[:k] if k < flat.size else np.arange(flat.size)
        idx = idx[np.lexsort((idx, -flat[idx]))]
        i, j = np.unravel_index(idx, self.C.shape)
        return self.alpha_strings[i], self.beta_strings[j], self.C[i, j]

    def sample(self, shots, seed=0):
        idx = np.random.default_rng(seed).choice(self.C.size, size=int(shots), p=self.probabilities())
        i, j = np.unravel_index(idx, self.C.shape)
        return self.alpha_strings[i], self.beta_strings[j]

    def coefficient(self, alpha, beta):
        i, j = np.searchsorted(self.alpha_strings, alpha), np.searchsorted(self.beta_strings, beta)
        if i == len(self.alpha_strings) or j == len(self.beta_strings):
            return 0.0
        return self.C[i, j] if self.alpha_strings[i] == alpha and self.beta_strings[j] == beta else 0.0

    def probabilities(self):
        p = np.abs(self.C.ravel()) ** 2
        return p / p.sum()


def _check_sorted(s, what):
    s = np.asarray(s, np.int64)
    if np.any(np.diff(s) <= 0):
        raise ValueError(f"{what} must be strictly ascending")
    return s


def _check_popcount(s, n, what):
    pc = np.array([bin(int(x)).count("1") for x in s])
    if np.any(pc != n):
        raise ValueError(f"{what}: strings do not all have {n} electrons")


def write_manifest(path, *, name, lane, source_format, source, fcidump, fcidump_sha256, norb, nelec,
                   basis=None, recorded=None, notes=""):
    """Write a manifest after hashing the source files. ``recorded`` holds the diagnostics the
    package must reproduce: energy_eh, s2, physical_residual_eh (as recorded by the producing run)."""
    if lane not in LANES:
        raise ValueError(f"lane must be one of {LANES}")
    m = dict(schema=SCHEMA, name=name, lane=lane, source_format=source_format,
             source=os.path.abspath(source), source_sha256=sha256_file(source),
             basis=None if basis is None else os.path.abspath(basis),
             basis_sha256=None if basis is None else sha256_file(basis),
             fcidump=os.path.abspath(fcidump), fcidump_sha256=fcidump_sha256,
             norb=int(norb), nelec=[int(x) for x in nelec],
             encoding=dict(string_bit="bit p set = spatial orbital p occupied",
                           qubit_order="alpha p -> qubit p; beta p -> qubit norb+p",
                           grid="C[i,j] over sorted alpha_strings[i], beta_strings[j]",
                           sign_convention="PySCF: alpha creators left of beta, ascending orbital order",
                           orbitals="fcidump rotated by U: h' = U^T h U"),
             recorded=recorded or {}, notes=notes)
    with open(path, "w") as f:
        json.dump(m, f, indent=1)
    return m


def load_teacher(manifest_path, verify_hash=True):
    with open(manifest_path) as f:
        m = json.load(f)
    if m.get("schema") != SCHEMA:
        raise ValueError(f"unknown schema {m.get('schema')}")
    if verify_hash:
        for key in ("source", "basis"):
            if m.get(key) and sha256_file(m[key]) != m[f"{key}_sha256"]:
                raise ValueError(f"{key} hash mismatch for {m[key]}")
    norb, nelec = m["norb"], tuple(m["nelec"])
    if m.get("lane") not in (*LANES, "unverified"):
        raise ValueError("invalid provenance lane")
    if nelec[0] != nelec[1]:
        raise ValueError("only Ms = 0 teachers are supported")
    fmt = m["source_format"]
    if fmt in ("masked_npz", "sparse_npz"):
        from .sparse import SparseTeacher, load_sparse_arrays
        from .basis import basis_identity
        with np.load(m["source"]) as Z:
            if str(Z["fcidump_sha256"]) != m["fcidump_sha256"]:
                raise ValueError("vector Hamiltonian hash mismatch")
            if int(Z["norb"]) != norb or tuple(Z["nelec"]) != nelec:
                raise ValueError("vector dimensions disagree with manifest")
            U = np.asarray(Z["U"])
            bid = basis_identity(m["fcidump_sha256"], U, norb, nelec)
            if m.get("basis_identity") and m["basis_identity"] != bid:
                raise ValueError("orbital basis identity mismatch")
            alpha, beta, x = load_sparse_arrays(Z, norb, nelec)
        return SparseTeacher(m["name"], m["lane"], norb, nelec, U, alpha, beta, x,
                             m["fcidump"], m["fcidump_sha256"], dict(m.get("recorded", {})), m)
    if fmt == "psci_npz":
        Z = np.load(m["source"])
        if "fcidump_sha256" in Z.files and str(Z["fcidump_sha256"]) != m["fcidump_sha256"]:
            raise ValueError("vector was written for a different FCIDUMP")
        U = np.asarray(Z["U"])
        S = _check_sorted(Z["S"], "S")
        alpha = beta = S
        C = np.ascontiguousarray(Z["c"], dtype=np.float64)
    elif fmt == "full_ci_npy":
        from pyscf.fci import cistring
        U = np.asarray(np.load(m["basis"])["U"])
        alpha = _check_sorted(cistring.make_strings(range(norb), nelec[0]), "cistring alpha")
        beta = _check_sorted(cistring.make_strings(range(norb), nelec[1]), "cistring beta")
        C = np.array(np.load(m["source"], mmap_mode="r"), dtype=np.float64, order="C", copy=True)
    else:
        raise ValueError(f"unknown source_format {fmt}")
    _check_popcount(alpha, nelec[0], "alpha")
    _check_popcount(beta, nelec[1], "beta")
    if C.shape != (len(alpha), len(beta)):
        raise ValueError(f"grid shape {C.shape} does not match strings {len(alpha)} x {len(beta)}")
    if U.shape != (norb, norb) or not np.allclose(U.T @ U, np.eye(norb), atol=1e-10, rtol=0):
        raise ValueError("U is not an orthogonal norb x norb matrix")
    nrm = float(np.linalg.norm(C))
    if not np.isfinite(nrm) or nrm == 0 or not np.isfinite(C).all():
        raise ValueError("wavefunction must have finite nonzero norm")
    C /= nrm
    rec = dict(m.get("recorded", {}))
    rec["source_norm"] = nrm
    return Teacher(name=m["name"], lane=m["lane"], norb=norb, nelec=nelec, U=U, alpha_strings=alpha,
                   beta_strings=beta, C=C, fcidump=m["fcidump"], fcidump_sha256=m["fcidump_sha256"],
                   recorded=rec, manifest=m)


def embed_full(teacher):
    """Embed a teacher grid in the full PySCF FCI grid (cistring order) of its own orbital basis."""
    from pyscf.fci import cistring
    n, ne = teacher.norb, teacher.nelec
    from chemistry.spinsafe.completion import check_grid
    check_grid(n, ne)
    A = cistring.make_strings(range(n), ne[0])
    B = cistring.make_strings(range(n), ne[1])
    from .sparse import SparseTeacher
    if isinstance(teacher, SparseTeacher):
        full = np.zeros((len(A), len(B)), dtype=teacher.coefficients.dtype)
        full[np.searchsorted(A, teacher.alpha), np.searchsorted(B, teacher.beta)] = teacher.coefficients
        return full
    ia = np.searchsorted(A, teacher.alpha_strings)
    ib = np.searchsorted(B, teacher.beta_strings)
    if not (np.array_equal(A[ia], teacher.alpha_strings) and np.array_equal(B[ib], teacher.beta_strings)):
        raise ValueError("teacher strings are not in the full string list")
    full = np.zeros((len(A), len(B)))
    full[np.ix_(ia, ib)] = teacher.C
    return full
