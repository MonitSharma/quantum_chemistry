"""Split-localized natural orbitals for 4Fe-4S plan phase P2.

Takes a P1 run's 1-RDM (stored in the ER-localized basis), diagonalizes it, partitions the
natural orbitals by occupation into doubly occupied (n > --hi), open (--lo <= n <= --hi) and
weakly occupied (n < --lo) blocks, and Edmiston-Ruedenberg-localizes each block separately.
Each block spans the same space as its natural orbitals, so the open-shell manifold is kept
apart from the near-closed shells while every orbital stays local (good for DMRG).
Writes an npz with column-orthonormal 'u' in the FCIDUMP basis, for fe4s4_dmrg_worker.py --basis.

Usage: python fe4s4_split_no_basis.py --fcidump F --loc-basis localized_basis.npz \
          --rdm RUN/rdm1_localized.npz --out OUT.npz [--hi 1.9] [--lo 0.1]
"""
import argparse, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "research", "4fe4s", "prerun"))
from e1_structure import er_localize  # noqa: E402

from fe4s4_dmrg_worker import NORB, sha256  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fcidump", required=True)
    ap.add_argument("--loc-basis", required=True)
    ap.add_argument("--rdm", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--hi", type=float, default=1.9)
    ap.add_argument("--lo", type=float, default=0.1)
    a = ap.parse_args()
    from pyscf import ao2mo
    from pyscf.tools import fcidump
    d = fcidump.read(a.fcidump, verbose=0)
    g = ao2mo.restore(1, d["H2"], NORB)
    u_loc = np.load(a.loc_basis)["u"]
    dm1 = np.load(a.rdm)["dm1"]
    occ, v = np.linalg.eigh(dm1)
    order = np.argsort(-occ)
    occ, v = occ[order], v[:, order]
    no = u_loc @ v  # natural orbitals in the FCIDUMP basis
    blocks = {"doubly": np.where(occ > a.hi)[0], "open": np.where((occ >= a.lo) & (occ <= a.hi))[0],
              "weak": np.where(occ < a.lo)[0]}
    cols, info = [], {}
    for name, idx in blocks.items():
        if len(idx) == 0:
            continue
        c = no[:, idx]
        if len(idx) > 1:
            gb = np.einsum("pqrs,pa,qb,rc,sd->abcd", g, c, c, c, c, optimize=True)
            w, _, hist = er_localize(gb)
            c = c @ w
            info[name] = dict(n=int(len(idx)), occupations=[round(float(x), 5) for x in occ[idx]],
                              er_sweeps=len(hist), er_objective=hist[-1])
        else:
            info[name] = dict(n=1, occupations=[round(float(occ[idx][0]), 5)])
        cols.append(c)
    u = np.hstack(cols)
    dev = float(np.abs(u.T @ u - np.eye(NORB)).max())
    assert u.shape == (NORB, NORB) and dev < 1e-10, dev
    np.savez(a.out, u=u, natural_occupations=occ)
    meta = dict(fcidump_sha256=sha256(a.fcidump), loc_basis=os.path.abspath(a.loc_basis),
                rdm=os.path.abspath(a.rdm), rdm_trace=float(np.trace(dm1)), thresholds=[a.lo, a.hi],
                blocks=info, orthonormality_maxdev=dev, out_sha256=sha256(a.out))
    json.dump(meta, open(os.path.splitext(a.out)[0] + ".json", "w"), indent=1)
    print(json.dumps({k: (v["n"] if isinstance(v, dict) else v) for k, v in info.items()}), "dev", dev, flush=True)


if __name__ == "__main__":
    main()
