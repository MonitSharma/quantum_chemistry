"""Physical Hamiltonian on an arbitrary Ms = 0 determinant set, via a mask on the full FCI grid.

The operator is P H P with P the projector onto the masked determinants. Sigma vectors use PySCF
``direct_spin1.contract_2e`` on the full grid, so the cost per product is one full-space sigma
whatever the selected dimension; this is affordable for 2Fe-2S (2.4e8 grid points) and is code that
shares nothing with ``scripts/product_space_sci/psci.py``. Vectors are stored compressed (masked
entries only).

Spin. When the mask is configuration complete (``completion.complete_mask``), P commutes with S^2,
so a penalty ``lambda * S^2`` only shifts non-singlet roots and the lowest singlet of P(H+lambda S^2)P
is an exact eigenvector of P H P. The physical energy, physical projected residual
``||P(H - E)P x||`` and <S^2> are always evaluated with lambda = 0 and reported separately. On a
mask that is not complete the penalty would bias the physical solution; ``solve`` refuses that
combination.
"""
from __future__ import annotations

import time

import numpy as np


class MaskedHamiltonian:
    def __init__(self, h1, eri, norb, nelec, mask, ecore=0.0):
        from pyscf.fci import cistring, direct_spin1
        self.norb, self.nelec, self.ecore = norb, tuple(nelec), float(ecore)
        self.shape = mask.shape
        self.idx = np.flatnonzero(mask.ravel())
        self.dim = int(self.idx.size)
        self.h2e = direct_spin1.absorb_h1e(h1, eri, norb, self.nelec, 0.5)
        # contract_2e expects the lower-triangular link index (pq packed), not gen_linkstr_index
        la = cistring.gen_linkstr_index_trilidx(range(norb), self.nelec[0])
        lb = la if self.nelec[1] == self.nelec[0] else cistring.gen_linkstr_index_trilidx(range(norb), self.nelec[1])
        self.link = (la, lb)
        self._contract = direct_spin1.contract_2e
        self.hdiag = np.asarray(direct_spin1.make_hdiag(h1, eri, norb, self.nelec)).ravel()[self.idx]
        self.n_sigma = 0
        self.t_sigma = 0.0

    def expand(self, x):
        full = np.zeros(self.shape[0] * self.shape[1])
        full[self.idx] = x
        return full.reshape(self.shape)

    def h(self, x):
        t = time.time()
        y = self._contract(self.h2e, self.expand(x), self.norb, self.nelec, link_index=self.link)
        self.n_sigma += 1
        self.t_sigma += time.time() - t
        return np.asarray(y).ravel()[self.idx]

    def ss(self, x):
        from pyscf.fci import spin_op
        y = spin_op.contract_ss(self.expand(x), self.norb, self.nelec)
        return np.asarray(y).ravel()[self.idx]

    def diagnostics(self, x):
        """Physical energy (with ecore), projected residual and <S^2> of a vector (normalized here)."""
        x = x / np.linalg.norm(x)
        hx = self.h(x)
        e = float(x @ hx)
        r = float(np.linalg.norm(hx - e * x))
        s2 = float(x @ self.ss(x))
        return dict(energy_eh=e + self.ecore, physical_residual_eh=r, s2=s2)


def davidson(op, x0=None, penalty=0.0, tol=1e-8, maxit=400, maxsub=16, keep=3, log=None):
    """Lowest root of P(H + penalty S^2)P by thick-restart Davidson. Returns (x, info)."""
    def A(x):
        y = op.h(x)
        if penalty:
            y = y + penalty * op.ss(x)
        return y

    diag = op.hdiag
    if x0 is None:
        x0 = np.zeros(op.dim)
        x0[np.argmin(diag)] = 1.0
    x = x0 / np.linalg.norm(x0)
    X, AX = [x], [A(x)]
    M = np.array([[x @ AX[0]]])
    t0 = time.time()
    rn, e = np.inf, None
    for it in range(maxit):
        w, v = np.linalg.eigh((M + M.T) / 2)
        e = w[0]
        c = sum(v[i, 0] * X[i] for i in range(len(X)))
        ac = sum(v[i, 0] * AX[i] for i in range(len(X)))
        r = ac - e * c
        rn = float(np.linalg.norm(r))
        if log and it % 5 == 0:
            log(f"it {it} E={e + op.ecore:.12f} |r|={rn:.2e} m={len(X)} t={time.time() - t0:.0f}s")
        if rn < tol:
            break
        d = diag - e
        d[np.abs(d) < 1e-4] = 1e-4
        t = -r / d
        if len(X) >= maxsub:
            k = min(keep, len(X))
            X = [c] + [sum(v[i, j] * X[i] for i in range(len(X))) for j in range(1, k)]
            AX = [ac] + [sum(v[i, j] * AX[i] for i in range(len(AX))) for j in range(1, k)]
            M = np.diag(w[:k])
        for _ in range(2):
            for xx in X:
                t -= (xx @ t) * xx
        nt = np.linalg.norm(t)
        if nt < 1e-14:
            break
        t /= nt
        at = A(t)
        row = np.array([xx @ at for xx in X])
        m = len(X)
        Mn = np.zeros((m + 1, m + 1))
        Mn[:m, :m], Mn[:m, m], Mn[m, :m], Mn[m, m] = M, row, row, t @ at
        M = Mn
        X.append(t)
        AX.append(at)
    c = c / np.linalg.norm(c)
    return c, dict(iterations=it + 1, solved_operator_residual=rn, solved_operator_eigenvalue_eh=float(e) + op.ecore,
                   converged=rn < tol, penalty=penalty, tol=tol, maxsub=maxsub, wall_s=time.time() - t0,
                   n_sigma=op.n_sigma, sigma_wall_s=op.t_sigma)


class DetListHamiltonian(MaskedHamiltonian):
    """P H P and P S^2 P as explicit CSR matrices over the masked determinants (chemistry/spinsafe/detlist.py).

    Cost per product scales with the number of stored couplings, not with the full grid. Same
    interface as MaskedHamiltonian; ``idx`` indexes the full grid. Raises MemoryError when the matrices
    would exceed ``max_bytes``.
    """

    def __init__(self, h1, eri, norb, nelec, mask, ecore=0.0, max_bytes=None):
        from pyscf.fci import cistring
        from chemistry.spinsafe import detlist
        self.norb, self.nelec, self.ecore = norb, tuple(nelec), float(ecore)
        self.shape = mask.shape
        A = np.asarray(cistring.make_strings(range(norb), self.nelec[0]), np.int64)
        B = A if self.nelec[1] == self.nelec[0] else np.asarray(cistring.make_strings(range(norb), self.nelec[1]),
                                                                np.int64)
        self.idx, dets = detlist.determinants_from_mask(mask, A, B, norb)
        self.dim = int(self.idx.size)
        t = time.time()
        self.H = detlist.build(self.idx, dets, norb, h1, eri, A, B, mask.shape, 0, max_bytes)
        self.S2 = detlist.build(self.idx, dets, norb, h1, eri, A, B, mask.shape, 1, max_bytes)
        self.t_build = time.time() - t
        self.hdiag = self.H.diagonal()
        self.n_sigma = 0
        self.t_sigma = 0.0

    def h(self, x):
        t = time.time()
        y = self.H.matvec(x)
        self.n_sigma += 1
        self.t_sigma += time.time() - t
        return y

    def ss(self, x):
        return self.S2.matvec(x)


def make_operator(h1, eri, norb, nelec, mask, ecore=0.0, backend="auto", max_bytes=64 * 2 ** 30):
    """``full``: MaskedHamiltonian (one full-grid sigma per product). ``detlist``: DetListHamiltonian.
    ``auto``: detlist when its matrices fit in ``max_bytes``, otherwise full."""
    op = None
    if backend in ("auto", "detlist"):
        try:
            op = DetListHamiltonian(h1, eri, norb, nelec, mask, ecore, max_bytes=max_bytes)
            backend = "detlist"
        except MemoryError:
            if backend == "detlist":
                raise
            backend = "full"
    if op is None:
        op = MaskedHamiltonian(h1, eri, norb, nelec, mask, ecore)
    op.backend = backend
    return op


def solve(h1, eri, norb, nelec, mask, ecore=0.0, *, spin_closed, penalty=0.0, x0_full=None, log=None,
          backend="auto", max_bytes=64 * 2 ** 30, **kw):
    """Solve on a mask and return (compressed vector, record). ``spin_closed`` must be stated by the
    caller (from ``completion.is_spin_closed`` or by construction)."""
    if penalty and not spin_closed:
        raise ValueError("a spin penalty on a mask that is not configuration complete biases the physical state")
    op = make_operator(h1, eri, norb, nelec, mask, ecore, backend, max_bytes=max_bytes)
    x0 = None
    if x0_full is not None:
        x0 = np.asarray(x0_full).ravel()[op.idx].copy()
        if np.linalg.norm(x0) == 0:
            x0 = None
    x, info = davidson(op, x0=x0, penalty=penalty, log=log, **kw)
    rec = dict(dimension=op.dim, spin_closed=bool(spin_closed), warm_start=x0 is not None, solver=info,
               backend=op.backend, nnz=getattr(getattr(op, "H", None), "nnz", None),
               build_wall_s=getattr(op, "t_build", None))
    rec.update(op.diagnostics(x))
    return x, op, rec
