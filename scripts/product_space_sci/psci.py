"""Product-space (SQD-style) CI: |S_a| x |S_b| determinants, exact projected H."""
import numpy as np, numba as nb, time, scipy.sparse as sp
from pyscf.fci import cistring, direct_spin1

def same_spin_matrix_full(h1, eri, norb, nel):
    """Exact same-spin Hamiltonian over ALL strings (order = cistring order)."""
    strs = cistring.make_strings(range(norb), nel)
    # use pyscf pspace on (nel,0): returns H in full alpha-only space
    ns = len(strs)
    addr, H = direct_spin1.pspace(h1, eri, norb, (nel, 0), np=ns)
    M = np.zeros((ns, ns)); M[np.ix_(addr, addr)] = H
    return strs, sp.csr_matrix(M)

@nb.njit
def _popcount(x):
    c = 0
    while x:
        x &= x - 1; c += 1
    return c

@nb.njit
def build_singles(strs, lookup, norb):
    """For each target string a (idx), list (src idx, p*norb+q, sign) with E_pq|src> = sign|a>."""
    n = len(strs); maxk = 0
    cnt = np.zeros(n, np.int64)
    out_src = np.empty((n, norb*norb), np.int64); out_pq = np.empty((n, norb*norb), np.int64); out_sg = np.empty((n, norb*norb), np.float64)
    for ia in range(n):
        a = strs[ia]; k = 0
        for p in range(norb):
            if not (a >> p) & 1: continue
            # q == p : diagonal
            out_src[ia, k] = ia; out_pq[ia, k] = p*norb+p; out_sg[ia, k] = 1.0; k += 1
            for q in range(norb):
                if (a >> q) & 1: continue
                src = (a & ~(1 << p)) | (1 << q)
                j = lookup[src]
                if j < 0: continue
                lo = min(p, q); hi = max(p, q)
                mask = ((1 << hi) - 1) & ~((1 << (lo + 1)) - 1)
                sg = -1.0 if _popcount(src & mask) & 1 else 1.0
                out_src[ia, k] = j; out_pq[ia, k] = p*norb+q; out_sg[ia, k] = sg; k += 1
        cnt[ia] = k
    return cnt, out_src, out_pq, out_sg

@nb.njit(parallel=True)
def cross_sigma(C, V, ca, sa, pqa, sga, cb, sb, pqb, sgb):
    """sigma[a,b] = sum V[pq,rs] <a|E_pq|a'><b|E_rs|b'> C[a',b']"""
    na, nbb = C.shape
    out = np.zeros_like(C)
    for ia in nb.prange(na):
        tmp = np.zeros((V.shape[0], nbb))  # sum over a' for each pq
        for k in range(ca[ia]):
            pq = pqa[ia, k]; s = sga[ia, k]; src = sa[ia, k]
            for jb in range(nbb):
                tmp[pq, jb] += s * C[src, jb]
        # contract with V: W[rs, b'] = sum_pq V[pq, rs] tmp[pq,b']
        used = np.zeros(V.shape[0], np.bool_)
        for k in range(ca[ia]):
            used[pqa[ia, k]] = True
        idx = np.nonzero(used)[0]
        W = V[idx, :].T @ tmp[idx, :]
        for jb in range(nbb):
            acc = 0.0
            for k in range(cb[jb]):
                acc += sgb[jb, k] * W[pqb[jb, k], sb[jb, k]]
            out[ia, jb] = acc
    return out

@nb.njit(parallel=True)
def _csr_dense(indptr, indices, data, X):
    out = np.zeros_like(X)
    for i in nb.prange(X.shape[0]):
        for k in range(indptr[i], indptr[i + 1]):
            j = indices[k]; v = data[k]
            for c in range(X.shape[1]):
                out[i, c] += v * X[j, c]
    return out


def csr_dense(M, X):
    return _csr_dense(M.indptr, M.indices, M.data, np.ascontiguousarray(X))


class ProductSpace:
    def __init__(self, h1, eri, norb, nelec, sa, sb, ecore=0.0):
        self.norb = norb; self.ecore = ecore
        na, nbe = nelec
        self.sa = np.asarray(sorted(sa), np.int64); self.sb = np.asarray(sorted(sb), np.int64)
        t = time.time()
        allA, HA = same_spin_matrix_full(h1, eri, norb, na)
        allB, HB = (allA, HA) if nbe == na else same_spin_matrix_full(h1, eri, norb, nbe)
        posA = {int(s): i for i, s in enumerate(allA)}; posB = {int(s): i for i, s in enumerate(allB)}
        ia = np.array([posA[int(s)] for s in self.sa]); ib = np.array([posB[int(s)] for s in self.sb])
        self.HA = HA[ia][:, ia].tocsr(); self.HB = HB[ib][:, ib].tocsr()
        del HA, HB
        V = eri.reshape(norb*norb, norb*norb).copy()
        self.V = V
        la = -np.ones(1 << norb, np.int64); la[self.sa] = np.arange(len(self.sa))
        lb = -np.ones(1 << norb, np.int64); lb[self.sb] = np.arange(len(self.sb))
        self.A = build_singles(self.sa, la, norb); self.B = build_singles(self.sb, lb, norb)
        # spin: S^2 = Na - sum_pq E^a_pq E^b_qp  (Ms=0 only)
        Vs = np.zeros((norb, norb, norb, norb))
        for p in range(norb):
            for q in range(norb): Vs[p, q, q, p] = 1.0
        self.Vs = Vs.reshape(norb*norb, norb*norb); self.na = na; self.nelec = nelec
        # diagonal
        occA = ((self.sa[:, None] >> np.arange(norb)) & 1).astype(float)
        occB = ((self.sb[:, None] >> np.arange(norb)) & 1).astype(float)
        Jpr = np.einsum('ppqq->pq', eri)
        self.diag = self.HA.diagonal()[:, None] + self.HB.diagonal()[None, :] + occA @ Jpr @ occB.T
        self.t_setup = time.time() - t
    def sigma(self, C, V=None):
        V = self.V if V is None else V
        return csr_dense(self.HA, C) + csr_dense(self.HB, C.T).T + cross_sigma(C, V, *self.A, *self.B)
    def s2(self, C):
        C = C / np.linalg.norm(C)
        return self.na - np.vdot(C, cross_sigma(C, self.Vs, *self.A, *self.B)) if self.nelec[0] == self.nelec[1] else np.nan
    def davidson(self, C0=None, tol=1e-6, maxit=300, maxsub=30, s2shift=0.0, verbose=True, keep=4):
        """Thick-restart Davidson; the projected matrix is updated incrementally."""
        shape = self.diag.shape
        Vc = self.V - s2shift * self.Vs
        def H(x):
            y = self.sigma(x, Vc)
            if s2shift: y += s2shift * self.na * x
            return y
        if C0 is None:
            C0 = np.zeros(shape); C0.flat[np.argmin(self.diag)] = 1
        x = C0 / np.linalg.norm(C0); X = [x]; HX = [H(x)]
        A = np.array([[np.vdot(x, HX[0])]])
        rn = np.inf
        for it in range(maxit):
            w, v = np.linalg.eigh((A + A.T) / 2); e = w[0]
            c = sum(v[i, 0] * X[i] for i in range(len(X))); hc = sum(v[i, 0] * HX[i] for i in range(len(X)))
            r = hc - e * c; rn = np.linalg.norm(r)
            if verbose and it % 5 == 0: print(f'  it {it} E={e+self.ecore:.10f} |r|={rn:.2e} m={len(X)}', flush=True)
            if rn < tol: break
            d = self.diag - e; d[np.abs(d) < 1e-4] = 1e-4
            t = -r / d
            del r
            if len(X) >= maxsub:
                k = min(keep, len(X))
                X = [c] + [sum(v[i, j] * X[i] for i in range(len(X))) for j in range(1, k)]
                HX = [hc] + [sum(v[i, j] * HX[i] for i in range(len(HX))) for j in range(1, k)]
                A = np.diag(w[:k])
            for _ in range(2):
                for xx in X: t -= np.vdot(xx, t) * xx
            t /= np.linalg.norm(t); ht = H(t)
            row = np.array([np.vdot(xx, ht) for xx in X])
            m = len(X); An = np.zeros((m + 1, m + 1)); An[:m, :m] = A; An[:m, m] = row; An[m, :m] = row
            An[m, m] = np.vdot(t, ht); A = An
            X.append(t); HX.append(ht)
        c = c / np.linalg.norm(c)
        e_phys = np.vdot(c, self.sigma(c))
        return e_phys + self.ecore, c, rn

@nb.njit(parallel=True)
def _rdm_alpha(C, n2, ca, sa, pqa, sga):
    na, nbb = C.shape
    out = np.zeros((na, n2))
    for ia in nb.prange(na):
        for k in range(ca[ia]):
            s = sga[ia, k]; src = sa[ia, k]; pq = pqa[ia, k]
            acc = 0.0
            for jb in range(nbb):
                acc += C[ia, jb] * C[src, jb]
            out[ia, pq] += s * acc
    return out.sum(axis=0)

def rdm1(P, C):
    n = P.norb
    ga = _rdm_alpha(C, n*n, *P.A).reshape(n, n)
    gb = _rdm_alpha(np.ascontiguousarray(C.T), n*n, *P.B).reshape(n, n)
    return ga, gb
