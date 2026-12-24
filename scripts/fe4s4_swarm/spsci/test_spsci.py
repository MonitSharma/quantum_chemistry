"""Check spsci against an independent second-quantised construction in the full Fock space (n = 5 orbitals)."""
import itertools

import numpy as np
import scipy.sparse as sp

from spsci import SCI, rotate


def ladder(m):
    z, a, i = sp.diags([1., -1.]).tocsr(), sp.csr_matrix([[0., 1.], [0., 0.]]), sp.identity(2, format="csr")
    out = []
    for k in range(m):
        x = sp.identity(1, format="csr")
        for q in range(m):
            x = sp.kron(x, z if q < k else a if q == k else i, format="csr")
        out.append(x)
    return out


def main():
    rng, n, ne = np.random.default_rng(3), 5, 3
    h = rng.normal(size=(n, n)); h = h + h.T
    L = rng.normal(size=(7, n, n)) * 0.35; L = L + L.transpose(0, 2, 1)
    g = np.einsum("xpq,xrs->pqrs", L, L)
    a = ladder(2 * n); ad = [x.T.tocsr() for x in a]
    E1 = [[ad[p] @ a[q] + ad[n + p] @ a[n + q] for q in range(n)] for p in range(n)]
    Hf = sum(h[p, q] * E1[p][q] for p in range(n) for q in range(n))
    for p, q, r, s in itertools.product(range(n), repeat=4):
        Hf = Hf + 0.5 * g[p, q, r, s] * (E1[p][q] @ E1[r][s] - (E1[p][s] if q == r else 0 * E1[p][s]))
    Sp = sum(ad[p] @ a[n + p] for p in range(n)); Sz = 0.5 * sum(ad[p] @ a[p] - ad[n + p] @ a[n + p] for p in range(n))
    S2 = Sp.T @ Sp + Sz @ Sz + Sz
    strs = [sum(1 << i for i in c) for c in itertools.combinations(range(n), ne)]
    dets = [(x, y) for x in strs for y in strs]
    # basis vector index: mode k is bit (2n-1-k) of the kron index; creators ascending => +1 sign
    ix = [sum(1 << (2 * n - 1 - k) for k in range(n) if x >> k & 1) + sum(1 << (n - 1 - k) for k in range(n) if y >> k & 1) for x, y in dets]
    Hd, S2d = Hf[ix][:, ix].toarray(), S2[ix][:, ix].toarray()
    w, v = np.linalg.eigh(S2d); P = v[:, w < 0.5] @ v[:, w < 0.5].T
    M = SCI(h, g, 0.7, np.eye(n), log=lambda *x: None)
    worst = {}

    def chk(k, x):
        worst[k] = max(worst.get(k, 0), float(np.max(np.abs(x))))

    for trial in range(20):
        k = rng.integers(5, 60)
        pick = np.sort(rng.choice(len(dets), k, replace=False))
        A, B = (np.array([dets[i][j] for i in pick], dtype=np.uint64) for j in (0, 1))
        c = rng.normal(size=k); c /= np.linalg.norm(c)
        M.set_space(A, B, c)
        pos = {d: i for i, d in enumerate(dets)}
        idx = [pos[(int(x), int(y))] for x, y in zip(M.A, M.B)]
        Hs = Hd[np.ix_(idx, idx)]
        chk("rayleigh", M.L.rayleigh(M.c) - M.c @ Hs @ M.c)
        t, T = M.tensors(); chk("rdm energy", np.sum(t * h) + np.sum(T * g) - M.c @ Hs @ M.c)
        psi = np.zeros(len(dets)); psi[idx] = M.c
        p = M.project(0.0); wt = psi @ P @ psi
        chk("projector weight", p["w"] - wt); chk("projected energy", (p["EP"] - 0.7) * p["w"] - psi @ Hd @ P @ psi)
        M.c = None; e = M.solve(1e-9, maxit=200); chk("eigenvalue", e - 0.7 - np.linalg.eigvalsh(Hs)[0])
        psi = np.zeros(len(dets)); psi[idx] = M.c
        r = Hd @ psi; out = np.setdiff1d(np.arange(len(dets)), idx)
        ref = r[out] ** 2 / (e - 0.7 - np.diag(Hd)[out])
        pa, pb = np.array(strs[:6], np.uint64), np.array(strs[3:], np.uint64)
        inp = np.array([dets[o][0] in strs[:6] and dets[o][1] in strs[3:] for o in out])
        a1, b1, i = M.ext(4, 0.0, pa, pb, restrict=False)
        chk("E2", i["e2"] - ref.sum()); chk("E2 pool", i["e2_pool"] - ref[inp].sum())
        want = {dets[out[j]] for j in np.argsort(-np.abs(ref))[:4]}
        chk("top-4 mismatch", len(want ^ set(zip(map(int, a1), map(int, b1)))))
        a1, b1, i = M.ext(3, 0.0, pa, pb, restrict=True)
        chk("restricted E2", i["e2"] - ref[inp].sum())
    # orbital gradient against finite differences, and monotone optimisation
    M.set_space(A, B); M.solve(1e-9, maxit=200); t, T = M.tensors()
    f = 2 * M.h @ t + 4 * M.g.reshape(n, -1) @ T.reshape(n, -1).T
    for p_, q_ in ((0, 1), (2, 4)):
        e = []
        for s in (1e-3, -1e-3):
            K = np.eye(n); K[[p_, q_], [p_, q_]] = np.cos(s); K[p_, q_], K[q_, p_] = np.sin(s), -np.sin(s)
            hh, gg = rotate(h, g, K); e.append(np.sum(hh * t) + np.sum(gg * T))
        chk("orbital gradient", (e[0] - e[1]) / 2e-3 - (f - f.T)[p_, q_])
    gain = M.optimize_orbitals(maxit=25, tol=1e-8, conv=1e-9)
    assert gain > 0
    print({k: f"{v:.1e}" for k, v in worst.items()}, f"oo gain {gain:.4f}")
    assert all(v < (2e-5 if k == "orbital gradient" else 2e-6 if k in ("eigenvalue", "E2", "E2 pool", "restricted E2") else 1e-9) for k, v in worst.items())
    print("PASS")


if __name__ == "__main__":
    main()
