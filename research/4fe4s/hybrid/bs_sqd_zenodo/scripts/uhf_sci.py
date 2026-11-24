"""Product-space selected CI for spin-unrestricted (alpha/beta different orbitals) Hamiltonians.

Built on pyscf's selected-CI C kernels. Strings are Python ints, bit k = orbital k.
H = sum h^a + h^b + 1/2(aa|aa) + 1/2(bb|bb) + (aa|bb).
"""
import ctypes

import numpy as np
from pyscf import ao2mo, lib
from pyscf.fci import cistring, direct_uhf, selected_ci
from pyscf.fci.selected_ci import libfci


class UHFHam:
    def __init__(self, h1a, h1b, eri_aa, eri_ab, eri_bb, norb, nelec, ecore=0.0):
        self.norb, self.nelec, self.ecore = norb, tuple(nelec), ecore
        self.h1a, self.h1b = np.asarray(h1a), np.asarray(h1b)
        self.eaa = ao2mo.restore(1, eri_aa, norb)
        self.ebb = ao2mo.restore(1, eri_bb, norb)
        self.eab = np.asarray(eri_ab).reshape(norb, norb, norb, norb)
        n = norb
        h2 = direct_uhf.absorb_h1e((self.h1a, self.h1b), (self.eaa, self.eab, self.ebb), n, nelec, 0.5)
        self.h2aa = ao2mo.restore(1, h2[0], n)
        self.h2bb = ao2mo.restore(1, h2[2], n)
        # h2[1] is 4-fold packed (pq|rs) with alpha pair first
        self.h2ab = ao2mo.restore(1, h2[1], n) if h2[1].ndim == 2 and h2[1].shape[0] == h2[1].shape[1] \
            and h2[1].shape[0] == n * (n + 1) // 2 else h2[1]
        idx, idy = np.tril_indices(n, -1)
        self._tril = idx * n + idy

    def _same_spin_eri1(self, e):
        n = self.norb
        e1 = e.transpose(0, 2, 1, 3) - e.transpose(0, 2, 3, 1)
        return lib.take_2d(e1.reshape(n * n, -1), self._tril, self._tril) * 2

    def links(self, strs):
        return selected_ci._all_linkstr_index(strs, self.norb, self.nelec)

    def contract(self, c, strs, link):
        n, (nea, neb) = self.norb, self.nelec
        cda, dda, cdb, ddb = link
        na, nlinka = cda.shape[:2]
        nb, nlinkb = cdb.shape[:2]
        f = np.ascontiguousarray(c.reshape(na, nb))
        eb1 = self._same_spin_eri1(self.h2bb)
        ea1 = self._same_spin_eri1(self.h2aa)
        if neb > 1:
            mb, mlb = ddb.shape[:2]
            fT = lib.transpose(f)
            o1T = np.zeros((nb, na))
            libfci.SCIcontract_2e_aaaa(eb1.ctypes.data_as(ctypes.c_void_p), fT.ctypes.data_as(ctypes.c_void_p),
                                       o1T.ctypes.data_as(ctypes.c_void_p), ctypes.c_int(n), ctypes.c_int(nb),
                                       ctypes.c_int(na), ctypes.c_int(mb), ctypes.c_int(mlb),
                                       ddb.ctypes.data_as(ctypes.c_void_p))
            out = np.ascontiguousarray(lib.transpose(o1T))
        else:
            out = np.zeros_like(f)
        if nea > 1:
            ma, mla = dda.shape[:2]
            libfci.SCIcontract_2e_aaaa(ea1.ctypes.data_as(ctypes.c_void_p), f.ctypes.data_as(ctypes.c_void_p),
                                       out.ctypes.data_as(ctypes.c_void_p), ctypes.c_int(n), ctypes.c_int(na),
                                       ctypes.c_int(nb), ctypes.c_int(ma), ctypes.c_int(mla),
                                       dda.ctypes.data_as(ctypes.c_void_p))
        hps_a = np.einsum("pqqs->ps", self.h2aa)
        hps_b = np.einsum("pqqs->ps", self.h2bb)
        # cross term: kernel layout eri1[beta pair, alpha pair]
        e1 = self.h2ab.transpose(2, 3, 0, 1) * 2
        for k in range(n):
            e1[:, :, k, k] += hps_b / nea
            e1[k, k, :, :] += hps_a / neb
        e1 = ao2mo.restore(4, np.ascontiguousarray(e1), n)
        libfci.SCIcontract_2e_bbaa(e1.ctypes.data_as(ctypes.c_void_p), f.ctypes.data_as(ctypes.c_void_p),
                                   out.ctypes.data_as(ctypes.c_void_p), ctypes.c_int(n), ctypes.c_int(na),
                                   ctypes.c_int(nb), ctypes.c_int(nlinka), ctypes.c_int(nlinkb),
                                   cda.ctypes.data_as(ctypes.c_void_p), cdb.ctypes.data_as(ctypes.c_void_p))
        return out.reshape(-1)

    def hdiag(self, strs):
        n = self.norb
        sa, sb = strs
        hd = np.empty(len(sa) * len(sb))
        ja = np.ascontiguousarray(np.einsum("iijj->ij", self.eaa))
        jb = np.ascontiguousarray(np.einsum("iijj->ij", self.ebb))
        jab = np.ascontiguousarray(np.einsum("iijj->ij", self.eab))
        ka = np.ascontiguousarray(np.einsum("ijji->ij", self.eaa))
        kb = np.ascontiguousarray(np.einsum("ijji->ij", self.ebb))
        oa = cistring._strs2occslst(np.asarray(sa, dtype=np.int64), n)
        ob = cistring._strs2occslst(np.asarray(sb, dtype=np.int64), n)
        h1a, h1b = np.ascontiguousarray(self.h1a), np.ascontiguousarray(self.h1b)
        p = lambda x: x.ctypes.data_as(ctypes.c_void_p)
        libfci.FCImake_hdiag_uhf(p(hd), p(h1a), p(h1b), p(ja), p(jab), p(jb), p(ka), p(kb),
                                 ctypes.c_int(n), ctypes.c_int(len(sa)), ctypes.c_int(len(sb)),
                                 ctypes.c_int(self.nelec[0]), ctypes.c_int(self.nelec[1]), p(oa), p(ob))
        return hd

    def solve(self, strs, ci0=None, tol=1e-8, max_cycle=200, max_space=16, verbose=False):
        strs = (np.asarray(sorted(set(int(x) for x in strs[0])), dtype=np.int64),
                np.asarray(sorted(set(int(x) for x in strs[1])), dtype=np.int64))
        link = self.links(strs)
        hd = self.hdiag(strs)
        if ci0 is None:
            ci0 = np.zeros_like(hd)
            ci0[np.argmin(hd)] = 1.0
        hop = lambda x: self.contract(x, strs, link)
        prec = lambda x, e, *a: x / (hd - e + 1e-4)
        e, c = lib.davidson(hop, ci0, prec, tol=tol, max_cycle=max_cycle, max_space=max_space,
                            verbose=4 if verbose else 0)
        r = hop(c) - e * c
        return e + self.ecore, c.reshape(len(strs[0]), len(strs[1])), strs, float(np.linalg.norm(r))


def from_rhf_integrals(h1, eri, mo_a, mo_b, norb, nelec, ecore=0.0):
    eri = ao2mo.restore(1, eri, norb)
    h1a, h1b = mo_a.T @ h1 @ mo_a, mo_b.T @ h1 @ mo_b
    eaa = ao2mo.general(eri, (mo_a,) * 4, compact=False).reshape((norb,) * 4)
    ebb = ao2mo.general(eri, (mo_b,) * 4, compact=False).reshape((norb,) * 4)
    eab = ao2mo.general(eri, (mo_a, mo_a, mo_b, mo_b), compact=False).reshape((norb,) * 4)
    return UHFHam(h1a, h1b, eaa, eab, ebb, norb, nelec, ecore)
