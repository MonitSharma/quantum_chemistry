"""Orbital orderings that bias SU(2) DMRG toward each Fe-pair spin coupling (plan phase P3).

The [4Fe-4S]2+ singlet couples two ferromagnetic Fe pairs antiparallel. There are three ways
to pair four irons: {12|34}, {13|24}, {14|23}. An SU(2) MPS couples spins along the chain, so
placing one pair's ten d orbitals together at one end, the 16 sulfur orbitals in the middle and
the other pair at the far end favours that pairing at small bond dimension. Within each block
orbitals follow the Fiedler vector of the exchange matrix |(ij|ji)|. The pairing a run ends in
is checked afterwards with fe4s4_spin_check.py, not assumed.

With --run-basis, the orders index that basis instead: each of its orbitals is assigned to the
Fe site (or the ligand set) carrying most of its weight in the localized basis, and the site
assignment is written to OUT/site_assignment.json.

Writes OUT/order_12_34.json, order_13_24.json, order_14_23.json.
Usage: python fe4s4_pairing_orders.py --fcidump F --loc-basis localized_basis.npz --out-dir OUT
          [--run-basis OTHER_BASIS.npz] [--pairings 12_34,13_24,14_23]
"""
import argparse, json, os
import numpy as np

from fe4s4_dmrg_worker import NORB

PAIRINGS = {"12_34": ((0, 1), (2, 3)), "13_24": ((0, 2), (1, 3)), "14_23": ((0, 3), (1, 2))}


def fiedler(idx, kmat):
    idx = list(idx)
    if len(idx) < 3:
        return idx
    w = np.abs(kmat[np.ix_(idx, idx)])
    np.fill_diagonal(w, 0.0)
    lap = np.diag(w.sum(1)) - w
    vals, vecs = np.linalg.eigh(lap)
    return [idx[i] for i in np.argsort(vecs[:, 1])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fcidump", required=True)
    ap.add_argument("--loc-basis", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--run-basis")
    ap.add_argument("--pairings", default="12_34,13_24,14_23")
    a = ap.parse_args()
    from pyscf import ao2mo
    from pyscf.tools import fcidump
    d = fcidump.read(a.fcidump, verbose=0)
    z = np.load(a.loc_basis)
    u, labels = z["u"], z["site_labels"]
    assignment = None
    if a.run_basis:
        v = np.load(a.run_basis)["u"]
        w2 = (u.T @ v) ** 2  # weight of run-basis orbital (column) on each localized orbital (row)
        groups = [np.where(labels == k)[0] for k in range(4)] + [np.where(labels < 0)[0]]
        weights = np.array([[w2[g, j].sum() for g in groups] for j in range(NORB)])
        best = weights.argmax(1)
        labels = np.where(best < 4, best, -1)
        assignment = {"labels": labels.tolist(), "max_weight": weights.max(1).round(4).tolist(),
                      "per_site_counts": [int((labels == k).sum()) for k in range(4)] + [int((labels < 0).sum())]}
        u = v
    g = ao2mo.restore(1, d["H2"], NORB)
    g = np.einsum("pqrs,pa,qb,rc,sd->abcd", g, u, u, u, u, optimize=True)
    kmat = np.einsum("ijji->ij", g)
    sites = [list(np.where(labels == k)[0]) for k in range(4)]
    ligands = list(np.where(labels < 0)[0])
    os.makedirs(a.out_dir, exist_ok=True)
    if assignment:
        json.dump(assignment, open(os.path.join(a.out_dir, "site_assignment.json"), "w"), indent=1)
        print("site counts Fe1-4, ligands:", assignment["per_site_counts"])
    for name in a.pairings.split(","):
        p1, p2 = PAIRINGS[name]
        order = (fiedler(sites[p1[0]] + sites[p1[1]], kmat) + fiedler(ligands, kmat) +
                 fiedler(sites[p2[0]] + sites[p2[1]], kmat))
        order = [int(i) for i in order]
        assert sorted(order) == list(range(NORB))
        json.dump(order, open(os.path.join(a.out_dir, f"order_{name}.json"), "w"))
        print(name, order)


if __name__ == "__main__":
    main()
