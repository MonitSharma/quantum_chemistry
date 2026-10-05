"""2Fe-2S CAS(30e,20o) product-space (SQD-style) feasibility runs, zero provider calls.

Bases:
  holes  - ER-localized orbitals; strings with <= HMAX ligand (S-3p) holes   (N = number of strings)
  no     - natural orbitals of a previous product-space solution; strings ranked by
           independent-NO-occupation likelihood; top-N
  can    - canonical RHF orbitals; strings ranked by Fock orbital-energy sum; top-N

Usage (from repo root):
  python scripts/product_space_sci/run_2fe2s_product_space.py holes 1 --out OUT
  python scripts/product_space_sci/run_2fe2s_product_space.py make-no --from OUT/holes_1 --out OUT
  python scripts/product_space_sci/run_2fe2s_product_space.py no 2352 --out OUT [--init OUT/no_xxx]
"""
import argparse, itertools, json, os, sys, time
import numpy as np
from pyscf import ao2mo
from pyscf.fci import cistring
from pyscf.tools import fcidump

sys.path.insert(0, os.path.dirname(__file__))
from psci import ProductSpace, rdm1  # noqa: E402
from er_localize import er_localize  # noqa: E402

FCIDUMP = "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
E_PHASE_B = -116.60560912042881
E_HIVQE = -116.6046821
NA = 15


def load():
    d = fcidump.read(FCIDUMP)
    n = d["NORB"]
    return n, d["H1"], ao2mo.restore(1, d["H2"], n), d["ECORE"]


def rotate(h1, eri, U):
    return U.T @ h1 @ U, np.einsum("pqrs,pa,qb,rc,sd->abcd", eri, U, U, U, U, optimize=True)


def solve(h, g, n, ec, S, out, tag, init=None, s2shift=0.05, tol=1e-5):
    P = ProductSpace(h, g, n, (NA, NA), S, S, ecore=ec)
    C0 = None
    if init:
        c0 = np.load(init + "_c.npy"); s0 = np.load(init + "_s.npy")
        pos = {int(x): i for i, x in enumerate(P.sa)}
        ii = np.array([pos[int(x)] for x in s0])
        C0 = np.zeros((len(S), len(S))); C0[np.ix_(ii, ii)] = c0
    t = time.time()
    E, c, res = P.davidson(C0=C0, tol=tol, s2shift=s2shift, maxit=400)
    s2 = float(P.s2(c))
    rec = dict(tag=tag, n_strings=len(S), dimension=len(S) ** 2, energy_eh=float(E), s2=s2,
               penalized_residual=float(res), s2_penalty=s2shift,
               gap_to_phase_b_meh=1e3 * (E - E_PHASE_B), gap_to_hivqe_meh=1e3 * (E - E_HIVQE),
               wall_s=time.time() - t, threads=int(os.environ.get("NUMBA_NUM_THREADS", os.cpu_count())))
    print(json.dumps(rec), flush=True)
    os.makedirs(out, exist_ok=True)
    np.save(f"{out}/{tag}_c.npy", c); np.save(f"{out}/{tag}_s.npy", P.sa)
    json.dump(rec, open(f"{out}/{tag}.json", "w"), indent=1)
    return P, c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["holes", "no", "can", "make-no"])
    ap.add_argument("size", nargs="?", type=int, default=0)
    ap.add_argument("--out", default="results/product_space_sci_2fe2s")
    ap.add_argument("--init"); ap.add_argument("--from", dest="src")
    a = ap.parse_args()
    n, h1, eri, ec = load()
    if a.mode == "holes":
        U = er_localize(eri)
        h, g = rotate(h1, eri, U)
        J = np.array([g[i, i, i, i] for i in range(n)])
        D = [i for i in range(n) if J[i] > 0.6]; L = [i for i in range(n) if J[i] < 0.6]
        assert len(D) == 10 and len(L) == 10, (D, L)
        S = sorted(sum(1 << k for k in lo + do) for hh in range(a.size + 1)
                   for lo in itertools.combinations(L, 10 - hh) for do in itertools.combinations(D, 5 + hh))
        os.makedirs(a.out, exist_ok=True); np.save(f"{a.out}/holes_{a.size}_U.npy", U)
        solve(h, g, n, ec, np.array(S, np.int64), a.out, f"holes_{a.size}", init=a.init)
    elif a.mode == "make-no":
        U0 = np.load(a.src + "_U.npy"); h, g = rotate(h1, eri, U0)
        S = np.load(a.src + "_s.npy"); c = np.load(a.src + "_c.npy")
        P = ProductSpace(h, g, n, (NA, NA), S, S, ecore=ec)
        ga, gb = rdm1(P, c); gam = (ga + gb) / 2; gam = (gam + gam.T) / 2
        w, v = np.linalg.eigh(gam); o = np.argsort(-w)
        np.save(f"{a.out}/no_U.npy", U0 @ v[:, o]); np.save(f"{a.out}/no_occ.npy", w[o])
        print("NO occupations per spin:", np.round(w[o], 4))
    else:
        allS = cistring.make_strings(range(n), NA)
        bits = ((allS[:, None] >> np.arange(n)) & 1).astype(float)
        if a.mode == "can":
            U = np.eye(n)
            f = np.diag(h1 + sum(2 * eri[:, :, k, k] - eri[:, k, k, :] for k in range(NA)))
            score = -(bits @ f)
        else:
            U = np.load(f"{a.out}/no_U.npy"); occ = np.clip(np.load(f"{a.out}/no_occ.npy"), 1e-12, 1 - 1e-12)
            score = bits @ np.log(occ) + (1 - bits) @ np.log(1 - occ)
        h, g = rotate(h1, eri, U)
        S = np.sort(allS[np.argsort(-score, kind="stable")[: a.size]])
        np.save(f"{a.out}/{a.mode}_{a.size}_U.npy", U)
        solve(h, g, n, ec, S, a.out, f"{a.mode}_{a.size}", init=a.init)


if __name__ == "__main__":
    main()
