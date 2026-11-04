"""Hash-checked FCIDUMP loading and the orbital rotation a teacher carries."""
from __future__ import annotations

import numpy as np

from .package import sha256_file


def load_fcidump(path, expect_sha256=None):
    from pyscf import ao2mo
    from pyscf.tools import fcidump
    digest = sha256_file(path)
    if expect_sha256 and digest != expect_sha256:
        raise ValueError(f"FCIDUMP hash mismatch for {path}: {digest}")
    d = fcidump.read(path, verbose=0)
    n = int(d["NORB"])
    ne = int(d["NELEC"])
    ms2 = int(d.get("MS2", 0))
    nelec = ((ne + ms2) // 2, (ne - ms2) // 2)
    return dict(norb=n, nelec=nelec, h1=np.asarray(d["H1"]), eri=ao2mo.restore(1, d["H2"], n),
                ecore=float(d["ECORE"]), sha256=digest, path=path)


def rotate(H, U):
    """Integrals in the orbitals phi'_a = sum_p phi_p U[p, a]."""
    h = U.T @ H["h1"] @ U
    g = np.einsum("pqrs,pa,qb,rc,sd->abcd", H["eri"], U, U, U, U, optimize=True)
    return h, g


def teacher_hamiltonian(teacher):
    H = load_fcidump(teacher.fcidump, teacher.fcidump_sha256)
    if H["norb"] != teacher.norb or tuple(H["nelec"]) != tuple(teacher.nelec):
        raise ValueError("teacher and FCIDUMP disagree on orbitals or electrons")
    h, g = rotate(H, teacher.U)
    return h, g, H["ecore"], H
