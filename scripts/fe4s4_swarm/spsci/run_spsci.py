"""[4Fe-4S] CAS(54e,36o): selection + orbital optimisation + spin projection from a chosen orbital start.

Example: run_spsci.py --start bsuhf --sizes 25000,100000 --out runs/bsuhf
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np

from spsci import SCI, read_fcidump, rotate

SHA = "4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53"
NE = 27


def er_localize(h, g, u, block):
    """Edmiston-Ruedenberg Jacobi localisation of the columns `block` of u."""
    ub = u[:, block]
    G = np.einsum("pqrs,pi,qj,rk,sl->ijkl", g, ub, ub, ub, ub, optimize=True)
    m = len(block)
    R = np.eye(m)
    for sweep in range(200):
        big = 0.0
        for i in range(m):
            for j in range(i):
                a = G[i, j, i, j] - 0.25 * (G[i, i, i, i] + G[j, j, j, j] - 2 * G[i, i, j, j])
                b = G[i, i, i, j] - G[j, j, i, j]
                if np.hypot(a, b) < 1e-10:
                    continue
                th = 0.25 * np.arctan2(b, -a)
                big = max(big, abs(np.sin(th)))
                c, s = np.cos(th), np.sin(th)
                for ax in range(4):
                    G = np.moveaxis(G, ax, 0)
                    G[[i, j]] = np.stack([c * G[i] + s * G[j], c * G[j] - s * G[i]])
                    G = np.moveaxis(G, 0, ax)
                R[:, [i, j]] = np.stack([c * R[:, i] + s * R[:, j], c * R[:, j] - s * R[:, i]], 1)
        if big < 1e-7:
            break
    u = u.copy()
    u[:, block] = ub @ R
    return u


def string(occ):
    return np.uint64(sum(1 << int(i) for i in occ))


def start_basis(name, data, h, g):
    """Return u and the (alpha, beta) reference strings taken from the broken-symmetry UHF densities."""
    z = np.load(data / ("bs_uhf_lowest.npz" if name != "bsuhf_ibm" else "fe4s4_bsuhf.npz"))
    ca, cb = (z["c_alpha"], z["c_beta"]) if "c_alpha" in z.files else (z["mo_a"][:, z["occ_a"] > 0.5], z["mo_b"][:, z["occ_b"] > 0.5])
    da, db = ca @ ca.T, cb @ cb.T
    if name.startswith("bsuhf"):
        w, v = np.linalg.eigh(da + db)
        w, u = w[::-1], v[:, ::-1]
        for block in (np.where(w > 1.8)[0], np.where((w <= 1.8) & (w >= 0.2))[0], np.where(w < 0.2)[0]):
            if len(block) > 1:
                u = er_localize(h, g, u, block)
    elif name == "p2b":
        q = np.load(data / "p2_split_no_basis.npz")
        u = q[[k for k in q.files if q[k].shape == (36, 36)][0]]
    elif name.startswith("scino:"):  # split-localised natural orbitals of one of our own selected-CI states
        q = np.load(name[6:])
        M = SCI(h, g, 0.0, q["u"], log=lambda *x: None)
        M.set_space(q["A"], q["B"], q["c"])
        w, v = np.linalg.eigh(M.tensors()[0])
        w, u = w[::-1], q["u"] @ v[:, ::-1]
        print("natural occupations", np.round(w, 3).tolist(), flush=True)
        blocks = np.where(w > 1.8)[0], np.where((w <= 1.8) & (w >= 0.2))[0], np.where(w < 0.2)[0]
        print("block sizes", [len(b) for b in blocks], flush=True)
        for block in blocks:
            if len(block) > 1:
                u = er_localize(h, g, u, block)
    elif name == "er":
        u = np.load(data / "localized_basis.npz")["u"]
    oa, ob = np.einsum("pi,pq,qi->i", u, da, u), np.einsum("pi,pq,qi->i", u, db, u)
    return u, string(np.argsort(-oa)[:NE]), string(np.argsort(-ob)[:NE])


def pattern_reference(h, g, e0, u, labels, up):
    """Lowest-energy determinant with ligands doubly occupied, irons `up` high-spin alpha, the others high-spin beta,
    and one extra (opposite-spin) d electron on each side."""
    M = SCI(h, g, e0, u, log=lambda *x: None)
    core = [i for i in range(36) if labels[i] < 0]
    pu, dn = [i for i in range(36) if labels[i] in up], [i for i in range(36) if labels[i] >= 0 and labels[i] not in up]
    assert (len(core), len(pu), len(dn)) == (16, 10, 10), (len(core), len(pu), len(dn))
    pairs = [(string(core + pu + [x]), string(core + dn + [y])) for x in dn for y in pu]
    A, B = (np.array(v, np.uint64) for v in zip(*pairs))
    d = np.zeros(len(A))
    M.L.diagonal(len(A), A, B, d)
    k = int(np.argmin(d))
    return A[k], B[k], d[k] + e0


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--start", default="bsuhf")
    p.add_argument("--resume", type=Path)
    p.add_argument("--pattern", choices=("12", "13", "14"), help="irons with the same spin, e.g. 12 = Fe1-Fe2 | Fe3-Fe4")
    p.add_argument("--project-last", action="store_true", help="project only after the final macroiteration of each size")
    p.add_argument("--data", type=Path, default=Path("data"))
    p.add_argument("--fcidump", type=Path, default=Path("/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt"))
    p.add_argument("--sizes", default="25000,100000")
    p.add_argument("--macro", type=int, default=8)
    p.add_argument("--conv", type=float, default=1e-4)
    p.add_argument("--project-eps", type=float, default=0.0)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    raw = a.fcidump.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(raw).hexdigest() == SHA
    n, h, g, e0 = read_fcidump(a.fcidump)
    t0 = time.time()
    log = lambda *x: print(f"[{time.time()-t0:7.1f}]", *x, flush=True)
    recs = []
    if a.resume:
        z = np.load(a.resume)
        u, A, B, c = z["u"], z["A"], z["B"], z["c"]
    else:
        u, sa, sb = start_basis(a.start, a.data, h, g)
        if a.pattern:
            lb = np.load(a.data / "localized_basis.npz")
            lab = lb["site_labels"].astype(int)
            if a.start != "er":  # carry the iron labels over by orbital overlap
                m = np.array([(np.abs(lb["u"][:, lab == f].T @ u) ** 2).sum(0) for f in range(4)])
                iron = np.argsort(-m.sum(0))[:20]  # the 20 most iron-like orbitals, five per iron
                from scipy.optimize import linear_sum_assignment
                r_, c_ = linear_sum_assignment(-np.repeat(m[:, iron], 5, axis=0))
                lab = np.full(36, -1)
                lab[iron[c_]] = r_ // 5
            sa, sb, er = pattern_reference(h, g, e0, u, lab, {0, int(a.pattern[1]) - 1})
            log("pattern", a.pattern, "labels", lab.tolist(), "reference", er)
        A, B, c = np.array([sa]), np.array([sb]), np.ones(1)
    assert np.abs(u.T @ u - np.eye(n)).max() < 1e-10
    M = SCI(h, g, e0, u, log)
    M.set_space(A, B, c)
    log("reference", a.resume or a.start, "D", len(A), "E", M.solve())

    def lead(k=1):
        o = np.argsort(-np.abs(M.c))[:k]
        return M.A[o], M.B[o], M.c[o]

    for size in map(int, a.sizes.split(",")):
        last = np.inf
        for m in range(a.macro):
            if len(M.A) >= size:  # reselect in the new orbitals, warm-started from the leading determinants
                M.set_space(*lead(max(1, size // 16)))
                M.solve(3e-4)
            M.grow(size)
            e = M.E
            done = last - e < a.conv or a.macro == 1 or m == a.macro - 1
            p_ = M.project(a.project_eps) if done or not a.project_last else dict(EP=np.nan, w=np.nan, n_conf=0)
            r = dict(D=len(M.A), macro=m, E=e, res=M.res, wall_s=time.time() - t0, **p_)
            recs.append(r)
            log(f"D={r['D']} macro={m} E={e:.6f} E_P={p_['EP']:.6f} w={p_['w']:.4f} configs={p_['n_conf']}")
            np.savez(a.out / f"state_D{size}.npz", u=M.u, A=M.A, B=M.B, c=M.c, E=e, EP=p_["EP"])
            (a.out / "log.json").write_text(json.dumps(recs, indent=1))
            if done:
                break
            last = e
            M.optimize_orbitals(maxit=8 if size > 2e5 else 12)


if __name__ == "__main__":
    main()
