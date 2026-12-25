"""Full independent check of a stored projected energy: python check_projection.py state.npz [--expect result.json] | --self-test"""
import argparse
import ctypes
import json
import subprocess
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def library():
    so = HERE / "check_projection.so"
    if not so.exists() or so.stat().st_mtime < (HERE / "check_projection.cpp").stat().st_mtime:
        subprocess.check_call(["g++", "-O3", "-march=native", "-fopenmp", "-shared", "-fPIC", str(HERE / "check_projection.cpp"), "-o", str(so)])
    return ctypes.CDLL(str(so))


def overlaps():
    """<m|P_S0|j> for k open shells, f alpha->beta and f beta->alpha changes: (1/2) int dx cos^(k-2f) (-sin^2)^f, x = cos(beta)."""
    x, wt = np.polynomial.legendre.leggauss(24)
    C2, S2, T = (1 + x) / 2, (1 - x) / 2, np.zeros((40, 20))
    for k in range(0, 37, 2):
        for f in range(k // 2 + 1):
            T[k, f] = 0.5 * np.sum(wt * C2 ** (k // 2 - f) * (-S2) ** f)
    return T


def interleave_phase(A, B, n):
    """Sign from reordering (all alpha)(all beta) into alpha_0 beta_0 alpha_1 beta_1 ...: one swap per beta below an alpha."""
    swaps, below = np.zeros(len(A), np.int64), np.zeros(len(A), np.int64)
    for p in range(n):
        swaps += ((A >> np.uint64(p)) & np.uint64(1)).astype(np.int64) * below
        below += ((B >> np.uint64(p)) & np.uint64(1)).astype(np.int64)
    return 1 - 2 * (swaps & 1)


def file_sha256(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_s2_only(n, A, B, c):
    A, B = A.astype(np.uint64), B.astype(np.uint64)
    occ, dbl = A | B, A & B
    o = np.lexsort((A, dbl, occ))
    A, B, occ, dbl = A[o], B[o], occ[o], dbl[o]
    c = (c[o] * interleave_phase(A, B, n)).astype(float)
    first = np.flatnonzero(np.r_[True, (occ[1:] != occ[:-1]) | (dbl[1:] != dbl[:-1])])
    ptr = np.r_[first, len(A)].astype(np.int64)
    occ, dbl, ov, out = occ[first].copy(), dbl[first].copy(), overlaps(), np.zeros(2)
    P = lambda x: x.ctypes.data_as(ctypes.c_void_p)
    library().check_s2(ctypes.c_int(n), ctypes.c_int64(len(first)), P(occ), P(dbl), P(ptr), P(A), P(c), P(ov), P(out))
    norm2 = float(c @ c)
    return dict(w=float(out[0]) / norm2, s2=float(out[1]) / norm2, n_conf=len(first), norm2=norm2)


def run(h, g, A, B, c, verbose=0):
    n = len(h)
    A, B = A.astype(np.uint64), B.astype(np.uint64)
    occ, dbl = A | B, A & B
    o = np.lexsort((A, dbl, occ))
    A, B, occ, dbl = A[o], B[o], occ[o], dbl[o]
    c = (c[o] * interleave_phase(A, B, n)).astype(float)
    first = np.flatnonzero(np.r_[True, (occ[1:] != occ[:-1]) | (dbl[1:] != dbl[:-1])])
    ptr = np.r_[first, len(A)].astype(np.int64)
    occ, dbl, ov, out = occ[first].copy(), dbl[first].copy(), overlaps(), np.zeros(5)
    h, g = np.ascontiguousarray(h), np.ascontiguousarray(g)
    P = lambda x: x.ctypes.data_as(ctypes.c_void_p)
    library().check(ctypes.c_int(n), P(h), P(g), ctypes.c_int64(len(first)), P(occ), P(dbl), P(ptr), P(A), P(B), P(c), P(ov),
                    ctypes.c_int(verbose), P(out))
    norm2 = float(c @ c)
    return dict(w=float(out[0]) / norm2, EP=float(out[1] / out[0]), E=float(out[2] / norm2), s2=float(out[4] / norm2), n_conf=len(first), pairs=int(out[3]))


def self_test():
    """Random 5-orbital problems against dense Jordan-Wigner matrices; the S=0 projector comes from diagonalising S^2."""
    n, rng, worst = 5, np.random.default_rng(7), 0.0
    Z, X, I = np.diag([1.0, -1]), np.array([[0, 1.0], [0, 0]]), np.eye(2)  # mode bit 1 = occupied; X annihilates

    def ann(k):  # modes: all alpha first, then beta
        M = np.eye(1)
        for j in range(2 * n):
            M = np.kron(M, Z if j < k else X if j == k else I)
        return M
    a = [ann(k) for k in range(2 * n)]
    Ex = [[sum(a[p + s * n].T @ a[q + s * n] for s in (0, 1)) for q in range(n)] for p in range(n)]
    Sp = sum(a[p].T @ a[p + n] for p in range(n))
    N = [np.diag(sum(a[p + s * n].T @ a[p + s * n] for p in range(n))) for s in (0, 1)]
    for ne in (2, 3, 4, 2, 3, 4):
        h = rng.normal(size=(n, n)); h += h.T
        g = rng.normal(size=(n,) * 4)
        for ax in ((1, 0, 2, 3), (0, 1, 3, 2), (2, 3, 0, 1)):
            g = g + g.transpose(ax)
        H = sum(h[p, q] * Ex[p][q] for p in range(n) for q in range(n))
        for p in range(n):
            for q in range(n):
                H = H + 0.5 * Ex[p][q] @ sum(g[p, q, r, s] * Ex[r][s] for r in range(n) for s in range(n))
                H = H - 0.5 * sum(g[p, r, r, q] for r in range(n)) * Ex[p][q]
        k = np.flatnonzero((np.round(N[0]) == ne) & (np.round(N[1]) == ne))
        ev, V = np.linalg.eigh((Sp.T @ Sp)[np.ix_(k, k)])  # Ms = 0: S^2 = S- S+
        V = V[:, np.abs(ev) < 1e-8]
        Hk, Pk = H[np.ix_(k, k)], V @ V.T
        S2k = (Sp.T @ Sp)[np.ix_(k, k)]
        bits = (k[:, None] >> (2 * n - 1 - np.arange(2 * n))) & 1
        A, B = bits[:, :n] @ (1 << np.arange(n)), bits[:, n:] @ (1 << np.arange(n))
        for frac in (1.0, 0.4):
            m = rng.random(len(k)) < frac
            v = rng.normal(size=len(k)) * m
            r = run(h, g, A[m], B[m], v[m])
            rs = run_s2_only(n, A[m], B[m], v[m])
            w = v @ Pk @ v
            s2_ref = (v @ S2k @ v) / (v @ v)
            worst = max(worst, abs(r["w"] - w / (v @ v)), abs(r["EP"] - v @ Hk @ Pk @ v / w),
                        abs(r["E"] - v @ Hk @ v / (v @ v)), abs(r["s2"] - s2_ref), abs(rs["s2"] - s2_ref),
                        abs(rs["w"] - w / (v @ v)))
    print("PASS" if worst < 1e-9 else "FAIL", f"self-test (incl. <S^2>), worst difference {worst:.1e}", flush=True)
    return worst < 1e-9


def main():
    p = argparse.ArgumentParser()
    p.add_argument("state", type=Path, nargs="?")
    p.add_argument("--fcidump", default="/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt")
    p.add_argument("--expect", type=Path)
    p.add_argument("--lead", type=int, default=0, help="only the leading determinants, compared with spsci.project")
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--s2-only", action="store_true", help="fast exact <S^2>, singlet weight w, n_conf, and SHA-256 only")
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if not self_test():
        raise SystemExit(1)
    if a.self_test:
        return
    t = time.time()
    z = np.load(a.state)
    sha = file_sha256(a.state)
    if a.s2_only:
        A, B, c = z["A"], z["B"], z["c"]
        n = int(z["u"].shape[0])
        r = run_s2_only(n, A, B, c)
        r.update(state=str(a.state), state_sha256=sha, D=len(A), wall_s=round(time.time() - t, 1))
        print(json.dumps(r), flush=True)
        if a.out:
            a.out.write_text(json.dumps(r, indent=1))
        return
    from pyscf import ao2mo
    from pyscf.tools import fcidump
    d = fcidump.read(a.fcidump, verbose=False)
    n, u, A, B, c = d["NORB"], z["u"], z["A"], z["B"], z["c"]
    h = u.T @ d["H1"] @ u
    g = ao2mo.restore(1, ao2mo.incore.full(ao2mo.restore(8, d["H2"], n), u), n)
    if a.lead:
        o = np.argsort(-np.abs(c))[:a.lead]
        A, B, c = A[o], B[o], c[o] / np.linalg.norm(c[o])
    r = run(h, g, A, B, c, verbose=1)
    r["EP"] += d["ECORE"]
    r["E"] += d["ECORE"]
    r.update(state=str(a.state), state_sha256=sha, D=len(A), wall_s=round(time.time() - t, 1))
    if a.lead:
        from spsci import SCI, read_fcidump
        _, h0, g0, e0 = read_fcidump(a.fcidump)
        M = SCI(h0, g0, e0, u, log=lambda *x: None)
        M.set_space(A, B, c)
        t = time.time()
        q = M.project(0.0)
        r.update(dEP=r["EP"] - q["EP"], dw=r["w"] - q["w"], wall_original_s=round(time.time() - t, 1))
    if a.expect:
        q = json.loads(a.expect.read_text())
        r.update(EP_expected=q["EP"], dEP=r["EP"] - q["EP"], dw=r["w"] - q["w"], dE=r["E"] - q["E"], d_n_conf=r["n_conf"] - q["n_conf"])
    print(json.dumps(r), flush=True)
    if a.out:
        a.out.write_text(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
