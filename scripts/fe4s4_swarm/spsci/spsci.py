"""Spin-projected, orbital-optimised selected CI on CPUs (method: PrOSCI, arXiv:2612.29406; independent code)."""
from __future__ import annotations

import ctypes as C
import os
import re
import subprocess
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
U, F, I = (np.ctypeslib.ndpointer(t, flags="C") for t in (np.uint64, np.float64, np.int64))


def load():
    so = Path(os.environ.get("SPSCI_SO", HERE / "libspsci.so"))
    src = HERE / "spsci_core.cpp"
    if not so.exists() or so.stat().st_mtime < src.stat().st_mtime:
        subprocess.run(["g++", "-O3", "-march=native", "-std=c++17", "-fopenmp", "-shared", "-fPIC", "-o", so, src], check=True)
    L = C.CDLL(str(so))
    L.set_ham.argtypes = [C.c_int, F, F]
    L.space_set.argtypes = [C.c_int64, U, U]
    L.hbuild.restype = C.c_int64
    L.matvec.argtypes = [F, F]
    L.matvec_mf.argtypes = [F, F]
    L.diag_init.argtypes = []
    L.matvec_mf_free.argtypes = []
    L.getdiag.argtypes = [F]
    L.diagonal.argtypes = [C.c_int64, U, U, F]
    L.rayleigh.argtypes, L.rayleigh.restype = [F], C.c_double
    L.rdm.argtypes = [F, F, F]
    L.select_ext.argtypes = [C.c_int64, U, U, F, C.c_double, C.c_double, C.c_int, C.c_int64, U, C.c_int64, U, C.c_int,
                             C.c_int64, U, U, F]
    L.select_ext.restype = C.c_int64
    L.project.argtypes = [C.c_int64, U, U, F, C.c_double, F]
    return L


def read_fcidump(path):
    txt = Path(path).read_text()
    head, body = re.split(r"&END|/\s*\n", txt, maxsplit=1)
    n = int(re.search(r"NORB\s*=\s*(\d+)", head).group(1))
    d = np.array(body.split(), dtype=float).reshape(-1, 5)
    ix = d[:, 1:].astype(int) - 1
    h, g, e = np.zeros((n, n)), np.zeros((n,) * 4), 0.0
    two = ix[:, 2] >= 0
    p, q, r, s = ix[two].T
    v = d[two, 0]
    for a, b, c_, d_ in ((p, q, r, s), (q, p, r, s), (p, q, s, r), (q, p, s, r), (r, s, p, q), (s, r, p, q), (r, s, q, p), (s, r, q, p)):
        g[a, b, c_, d_] = v
    one = (~two) & (ix[:, 1] >= 0)
    h[ix[one, 0], ix[one, 1]] = d[one, 0]
    h[ix[one, 1], ix[one, 0]] = d[one, 0]
    z = ix[:, 0] < 0
    if z.any():
        e = float(d[z, 0].sum())
    return n, h, g, e


def rotate(h, g, u):
    n = len(h)
    x = g.reshape(n ** 3, n) @ u
    for _ in range(3):  # cycle the four indices
        x = (x.reshape(n, n ** 3).T.reshape(n ** 3, n)) @ u
    x = x.reshape(n, n ** 3).T.reshape((n,) * 4)
    return u.T @ h @ u, np.ascontiguousarray(x)


class SCI:
    def __init__(self, h0, g0, ecore, u, log=print):
        self.L, self.h0, self.g0, self.ecore, self.n, self.log = load(), h0, g0, ecore, len(h0), log
        self.set_u(u)

    def set_u(self, u):
        self.u = u
        self.h, self.g = rotate(self.h0, self.g0, u)
        self.L.set_ham(self.n, np.ascontiguousarray(self.h), self.g)

    def set_space(self, A, B, c=None):
        o = np.lexsort((B, A))
        self.A, self.B = np.ascontiguousarray(A[o]), np.ascontiguousarray(B[o])
        self.c = None if c is None else c[o]
        self.L.space_set(len(o), self.A, self.B)

    def solve(self, tol=1e-6, maxit=60, maxsub=8, matrix_free=False):
        """Davidson for the lowest eigenpair, warm-started from self.c. tol = residual norm."""
        D = len(self.A)
        if matrix_free:
            self.L.diag_init()
            self.nnz = -1
            mv = self.L.matvec_mf
        else:
            self.nnz = self.L.hbuild()
            mv = self.L.matvec
        d = np.empty(D)
        self.L.getdiag(d)
        x = self.c if self.c is not None else (np.arange(D) == np.argmin(d)).astype(float)
        if D == 1:
            self.c, self.E, self.res = np.ones(1), d[0] + self.ecore, 0.0
            return self.E
        X, Y, x = [], [], x / np.linalg.norm(x)
        for it in range(maxit):
            y = np.empty(D)
            mv(x, y)
            X.append(x), Y.append(y)
            S = np.array([[a @ b for b in Y] for a in X])
            w, v = np.linalg.eigh((S + S.T) / 2)
            xr, yr = sum(a * b for a, b in zip(v[:, 0], X)), sum(a * b for a, b in zip(v[:, 0], Y))
            r = yr - w[0] * xr
            self.res = np.linalg.norm(r)
            if self.res < tol or len(X) >= D:
                break
            if len(X) >= maxsub:
                k = min(2, len(X))
                X, Y = ([sum(a * b for a, b in zip(v[:, m], Z)) for m in range(k)] for Z in (X, Y))
                xr = X[0]
            den = w[0] - d
            den[np.abs(den) < 1e-3] = -1e-3
            t = r / den
            t -= xr * ((xr / den) @ r) / ((xr / den) @ xr)
            for _ in range(2):
                for a in X:
                    t -= (a @ t) * a
            x = t / np.linalg.norm(t)
        if matrix_free:
            self.L.matvec_mf_free()
        self.c, self.E, self.its = xr / np.linalg.norm(xr), w[0] + self.ecore, it + 1
        return self.E

    def ext(self, nadd, eps, pa=None, pb=None, restrict=True, npass=1):
        pa, pb = (np.zeros(0, np.uint64) if p is None else np.ascontiguousarray(p) for p in (pa, pb))
        oa, ob, o2 = np.zeros(max(nadd, 1), np.uint64), np.zeros(max(nadd, 1), np.uint64), np.zeros(4)
        k = self.L.select_ext(len(self.A), self.A, self.B, self.c, self.E - self.ecore, eps, npass, len(pa), pa, len(pb), pb,
                              int(restrict), nadd, oa, ob, o2)
        return oa[:k], ob[:k], dict(e2=o2[0], e2_pool=o2[1], n_ext=int(o2[2]), n_gen=int(o2[3]))

    def grow(self, target, pa=None, pb=None, factor=2.0, tol=1e-5, npass=None, mf_above=0):
        """CIPSI growth from the current space to `target` determinants."""
        while len(self.A) < target:
            D, t = len(self.A), time.time()
            nadd = int(min(target, max(D + 1, factor * D))) - D
            eps = max(2e-7, min(1e-4, 3e-3 / D ** 0.5)) if D > 50 else 1e-6
            n_pass = npass or (1 if D < 6e5 else (8 if D >= 10_000_000 else 4))
            a, b, i = self.ext(nadd, eps, pa, pb, npass=n_pass)
            if len(a) == 0:
                self.log(f"    pool exhausted at D={D}")
                break
            t1 = time.time()
            self.set_space(np.r_[self.A, a], np.r_[self.B, b], np.r_[self.c, np.zeros(len(a))])
            use_mf = bool(mf_above and len(self.A) > mf_above)
            self.solve(tol=tol if len(self.A) >= target else 3e-4, matrix_free=use_mf)
            if len(self.A) > 2e4:
                nnz_s = "mf" if use_mf else f"{self.nnz/len(self.A):.0f}"
                self.log(f"    D={len(self.A)} E={self.E:.6f} gen={i['n_gen']:.2e} nnz/D={nnz_s} its={self.its} res={self.res:.1e} "
                         f"sel={t1-t:.1f}s solve={time.time()-t1:.1f}s")
        return self.E

    def project(self, eps=0.0):
        o = np.zeros(4)
        self.L.project(len(self.A), self.A, self.B, self.c, eps, o)
        return dict(EP=o[1] / o[0] + self.ecore, w=o[0], n_conf=int(o[2]))

    # ---------------------------------------------------------------- orbitals
    def tensors(self):
        n = self.n
        t, T = np.zeros((n, n)), np.zeros((n,) * 4)
        self.L.rdm(self.c, t, T)
        t = (t + t.T) / 2
        T = (T + T.transpose(1, 0, 2, 3)) / 2
        T = (T + T.transpose(0, 1, 3, 2)) / 2
        T = (T + T.transpose(2, 3, 0, 1)) / 2
        return t, np.ascontiguousarray(T)

    def optimize_orbitals(self, maxit=12, conv=1e-5, maxstep=0.25, tol=1e-5):
        """BFGS on E(kappa) = min_c <c|H(kappa)|c> with the fixed-density orbital Hessian as the initial metric."""
        n, iu = self.n, np.triu_indices(self.n, 1)

        def fock(h, g, t, T):
            return 2 * h @ t + 4 * g.reshape(n, -1) @ T.reshape(n, -1).T

        def grad(h, g, t, T):
            f = fock(h, g, t, T)
            return (f - f.T)[iu]

        def expm(k):
            K = np.zeros((n, n))
            K[iu] = k
            K = K - K.T
            w, v = np.linalg.eigh(1j * K)
            return ((v * np.exp(-1j * w)) @ v.conj().T).real

        self.solve(tol)
        t, T = self.tensors()
        e_t = np.sum(t * self.h) + np.sum(T * self.g) + self.ecore
        assert abs(e_t - self.E) < 2e-6, (e_t, self.E)
        gr = grad(self.h, self.g, t, T)
        # numerical Hessian of the fixed-density energy, column by column (Python threads; BLAS releases the GIL)
        from concurrent.futures import ThreadPoolExecutor
        h, g, st = self.h, self.g, 1e-3

        def column(m):
            K = np.zeros((n, n))
            p, q = iu[0][m], iu[1][m]
            K[p, q], K[q, p] = st, -st
            dh = h @ K - K @ h
            X = np.tensordot(g, K, (3, 0))
            dg = X + X.transpose(0, 1, 3, 2)
            dg = dg + dg.transpose(2, 3, 0, 1)
            f0 = 2 * dh @ t + 4 * dg.reshape(n, -1) @ T.reshape(n, -1).T
            f = f0 - f0.T
            return f[iu] / st

        with ThreadPoolExecutor(8) as ex:
            Hs = np.array(list(ex.map(column, range(len(iu[0])))))
        w, v = np.linalg.eigh((Hs + Hs.T) / 2)
        Hinv = (v / np.maximum(np.abs(w), 0.02)) @ v.T
        small, E0 = 0, self.E
        for it in range(maxit):
            s = -Hinv @ gr
            s *= min(1.0, maxstep / np.abs(s).max())
            uo, Eo, co = self.u, self.E, self.c
            for _ in range(5):
                self.set_u(uo @ expm(s))
                self.c = co
                self.solve(tol)
                if self.E < Eo:
                    break
                s = s / 3
            else:
                self.set_u(uo)
                self.c = co
                self.solve(tol)
                break
            t, T = self.tensors()
            g2 = grad(self.h, self.g, t, T)
            y = g2 - gr
            if s @ y > 1e-12:
                r = 1 / (s @ y)
                Z = np.eye(len(s)) - r * np.outer(s, y)
                Hinv = Z @ Hinv @ Z.T + r * np.outer(s, s)
            gr = g2
            small = small + 1 if Eo - self.E < conv else 0
            self.log(f"    oo {it}: E={self.E:.6f} dE={1e3*(self.E-Eo):.3f} mEh |g|={np.linalg.norm(gr):.2e} step={np.abs(s).max():.3f}")
            if small >= 2:
                break
        q, r_ = np.linalg.qr(self.u)
        self.u = q * np.sign(np.diag(r_))
        return E0 - self.E
