"""E4: spin-state ladder and Fe-Fe spin correlations (SU2 DMRG, localized basis).

For each total spin S, a spin-adapted DMRG at modest M gives the lowest state
of that S. Comparing equal-M energies estimates the spin gaps that any MS=0
method (SQD, SCI, AFQMC) must resolve. For S=0 the 1-/2-RDMs give site
charges and <S_A.S_B> between the four Fe d shells; sum_AB <S_A.S_B> over all
36 orbitals must vanish for a singlet, which checks the RDM handling.

Usage: python e4_spin_ladder.py [--spins 0,1,2,3,4,9] [--ladder 100:6,200:4] [--threads 20]
"""
import argparse
import time

import numpy as np
from pyblock2.driver.core import DMRGDriver, SymmetryTypes

from common import NELEC, NORB, RESULTS, environment, load_hamiltonian, peak_rss_gib, rotate, write_json


def spin_correlations(dm1, dm2_pyscf):
    """<s_i.s_j> matrix from spin-free RDMs (pyscf convention dm2[p,q,r,s] = <a+p a+r a_s a_q>)."""
    n = np.diag(dm1)
    p2 = np.einsum("iiii->i", dm2_pyscf) / 2.0
    ss = -0.5 * np.einsum("ijji->ij", dm2_pyscf) - 0.25 * np.einsum("iijj->ij", dm2_pyscf)
    np.fill_diagonal(ss, 0.75 * (n - 2.0 * p2))
    return ss


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spins", default="0,1,2,3,4,9")
    ap.add_argument("--ladder", default="100:6,200:4")
    ap.add_argument("--threads", type=int, default=20)
    ap.add_argument("--scratch", default="/root/fe4s4/scratch_e4")
    args = ap.parse_args()
    t0 = time.time()

    h1, eri, ecore, prov = load_hamiltonian()
    loc = np.load(RESULTS / "localized_basis.npz")
    u, labels = loc["u"], loc["site_labels"]
    hl, gl = rotate(h1, eri, u)
    ladder = [(int(m), int(n)) for m, n in (x.split(":") for x in args.ladder.split(","))]

    results, order = [], None
    for s in [int(x) for x in args.spins.split(",")]:
        driver = DMRGDriver(scratch=f"{args.scratch}_S{s}", symm_type=SymmetryTypes.SU2,
                            n_threads=args.threads, stack_mem=int(4 * 2**30))
        driver.initialize_system(n_sites=NORB, n_elec=NELEC, spin=2 * s, orb_sym=[0] * NORB)
        if order is None:
            order = np.array(driver.orbital_reordering(hl, gl))
        h, g = hl[np.ix_(order, order)], gl[np.ix_(order, order, order, order)]
        mpo = driver.get_qc_mpo(h1e=h, g2e=g, ecore=ecore, iprint=0)
        ket = driver.get_random_mps(tag="KET", bond_dim=ladder[0][0], nroots=1)
        stages = []
        for k, (m, n) in enumerate(ladder):
            noise = 1e-4 if k == 0 else 3e-5
            nn = max(n - 2, 1)
            ts = time.time()
            driver.dmrg(mpo, ket, n_sweeps=nn + 2, bond_dims=[m] * (nn + 2), noises=[noise] * nn + [0, 0],
                        thrds=[1e-6] * nn + [1e-8] * 2, tol=0.0, iprint=0)
            _, dws, es = driver.get_dmrg_results()
            stages.append({"M": m, "energy": float(np.ravel(es[-1])[0]), "discarded_weight": float(dws[-1]),
                           "seconds": round(time.time() - ts, 1)})
            print(f"[S={s}] M={m} E={stages[-1]['energy']:.8f} dw={dws[-1]:.2e} t={stages[-1]['seconds']}s",
                  flush=True)
        entry = {"S": s, "stages": stages, "energy": stages[-1]["energy"]}
        if s == 0:
            inv = np.argsort(order)
            dm1 = np.asarray(driver.get_1pdm(ket))[np.ix_(inv, inv)]
            dm2 = np.asarray(driver.get_2pdm(ket))[np.ix_(inv, inv, inv, inv)]
            # pick the 2-RDM index convention that reproduces the DMRG energy
            best = min([(0, 3, 1, 2), (0, 2, 1, 3), (0, 1, 2, 3)], key=lambda p: abs(
                ecore + np.sum(hl * dm1) + 0.5 * np.einsum("pqrs,pqrs->", gl, dm2.transpose(p)) - entry["energy"]))
            dm2p = dm2.transpose(best)
            e_rdm = float(ecore + np.sum(hl * dm1) + 0.5 * np.einsum("pqrs,pqrs->", gl, dm2p))
            ss = spin_correlations(dm1, dm2p)
            sites = [np.where(labels == k)[0] for k in range(4)]
            lig = np.where(labels < 0)[0]
            groups = sites + [lig]
            sab = np.array([[ss[np.ix_(a, b)].sum() for b in groups] for a in groups])
            entry.update({
                "rdm_convention": best, "rdm_energy_delta_eh": e_rdm - entry["energy"],
                "total_S2_from_rdm": float(ss.sum()),
                "site_charge": [float(np.trace(dm1[np.ix_(s_, s_)])) for s_ in groups],
                "site_SS_matrix_[Fe0,Fe1,Fe2,Fe3,ligands]": sab.round(4),
                "local_spin_from_S2": [float((-1 + np.sqrt(1 + 4 * sab[k, k])) / 2) for k in range(4)],
            })
            print("S.S between groups\n", sab.round(3), "\nsum", ss.sum(), "rdm dE", e_rdm - entry["energy"])
        results.append(entry)
        write_json("e4_spin_ladder.json", {"experiment": "E4 spin ladder", "basis": "localized_fiedler",
                                           "results": results, "provenance": prov})
    e0 = next(r["energy"] for r in results if r["S"] == 0)
    for r in results:
        r["gap_to_S0_mEh"] = 1e3 * (r["energy"] - e0)
    out = {"experiment": "E4 spin ladder", "basis": "localized_fiedler", "order": order, "results": results,
           "note": "equal-M energies; gaps carry truncation error of order the M-dependence in E3",
           "seconds_total": round(time.time() - t0, 1), "peak_rss_gib": peak_rss_gib(),
           "environment": environment(), "provenance": prov}
    print(write_json("e4_spin_ladder.json", out))
    print([(r["S"], round(r["gap_to_S0_mEh"], 3)) for r in results])


if __name__ == "__main__":
    main()
