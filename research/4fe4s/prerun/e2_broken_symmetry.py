"""E2: high-spin and broken-symmetry UHF landscape in the localized basis.

Guesses put the 16 ligand orbitals doubly occupied and assign each Fe site
majority-alpha or majority-beta d5, plus one extra minority electron on each
spin lattice (the two "ferrous" sites). Every guess is relaxed with UHF,
stabilized with second-order steps and internal stability analysis, and the
distinct solutions are reported with site spin populations and <S^2>.
"""
import itertools
import time

import numpy as np
from pyscf import scf

from common import (NORB, RESULTS, attach_hamiltonian, environment, fake_mol, load_hamiltonian,
                    rotate, scf_energy, write_json)


def site_moments(dma, dmb, sites):
    sp = np.diag(dma - dmb)
    ch = np.diag(dma + dmb)
    return ([round(float(sp[s].sum()), 3) for s in sites], [round(float(ch[s].sum()), 3) for s in sites])


def run_uhf(h1, g, nalpha, nbeta, dma0, dmb0, max_cycle=400):
    mol = fake_mol(nelec=nalpha + nbeta, spin=nalpha - nbeta)
    mf = attach_hamiltonian(scf.UHF(mol), h1, g, 0.0)
    mf.conv_tol = 1e-10
    mf.max_cycle = max_cycle
    mf.level_shift = 0.2
    mf.kernel(np.array([dma0, dmb0]))
    mf.level_shift = 0.0
    mf = mf.newton()
    mf.kernel(mf.make_rdm1())
    for _ in range(3):  # follow internal instabilities downhill
        mo, _, stable, _ = mf.stability(return_status=True)
        if stable:
            break
        mf.kernel(mf.make_rdm1(mo, mf.mo_occ))
    return mf


def main():
    t0 = time.time()
    h1, eri, ecore, prov = load_hamiltonian()
    loc = np.load(RESULTS / "localized_basis.npz")
    u, labels = loc["u"], loc["site_labels"]
    hl, gl = rotate(h1, eri, u)
    sites = [list(np.where(labels == k)[0]) for k in range(4)]
    ligands = list(np.where(labels < 0)[0])
    # Within each site, order d orbitals by their RHF occupation (fill the most occupied first)
    occ = loc["occ_rhf"]
    sites_sorted = [sorted(s, key=lambda p: -occ[p]) for s in sites]

    def guess(up_sites, extra_alpha_site, extra_beta_site):
        na, nb = np.zeros(NORB), np.zeros(NORB)
        na[ligands] = nb[ligands] = 1.0
        for k, s in enumerate(sites_sorted):
            (na if k in up_sites else nb)[s] = 1.0
        if extra_alpha_site is not None:
            na[sites_sorted[extra_alpha_site][0]] = 1.0
        if extra_beta_site is not None:
            nb[sites_sorted[extra_beta_site][0]] = 1.0
        return np.diag(na), np.diag(nb)

    sols, mfs = [], {}
    # High-spin ferromagnet: MS = 9 (all four sites majority alpha, two extra beta electrons)
    for pair in [(0, 1), (0, 2)]:
        na, nb = np.zeros(NORB), np.zeros(NORB)
        na[ligands] = nb[ligands] = 1.0
        for s in sites_sorted:
            na[s] = 1.0
        for k in pair:
            nb[sites_sorted[k][0]] = 1.0
        mf = run_uhf(hl, gl, int(na.sum()), int(nb.sum()), np.diag(na), np.diag(nb))
        dma, dmb = mf.make_rdm1()
        spins, charges = site_moments(dma, dmb, sites)
        sols.append({"label": f"HS_MS9_extra{pair}", "ms": 9, "energy": float(mf.e_tot + ecore),
                     "s2": float(mf.spin_square()[0]), "converged": bool(mf.converged),
                     "site_spin": spins, "site_charge": charges})
        print(sols[-1]["label"], sols[-1]["energy"], sols[-1]["s2"], spins)

    # Broken symmetry MS = 0: choose the alpha pair; place one extra electron on each sublattice
    for up in [(0, 1), (0, 2), (0, 3)]:
        down = [k for k in range(4) if k not in up]
        for xa, xb in itertools.product(down, up):
            dma0, dmb0 = guess(up, xa, xb)
            mf = run_uhf(hl, gl, 27, 27, dma0, dmb0)
            dma, dmb = mf.make_rdm1()
            spins, charges = site_moments(dma, dmb, sites)
            sols.append({"label": f"BS_up{up}_xa{xa}_xb{xb}", "ms": 0, "alpha_pair": list(up),
                         "energy": float(mf.e_tot + ecore), "s2": float(mf.spin_square()[0]),
                         "converged": bool(mf.converged), "site_spin": spins, "site_charge": charges})
            mfs[sols[-1]["label"]] = mf
            print(sols[-1]["label"], sols[-1]["energy"], sols[-1]["s2"], spins, charges)

    # Distinct solutions (energy rounded to 1e-6 Eh)
    distinct = {}
    for s in sorted(sols, key=lambda s: s["energy"]):
        key = (s["ms"], round(s["energy"], 6))
        distinct.setdefault(key, s)
    distinct = list(distinct.values())
    e_hs = min(s["energy"] for s in sols if s["ms"] == 9)
    e_bs = min(s["energy"] for s in sols if s["ms"] == 0)
    rhf = __import__("json").load(open(RESULTS / "e1_structure.json"))["rhf"]["energy"]

    # Independent check of the lowest BS determinant in the original FCIDUMP basis
    best = min((s for s in sols if s["ms"] == 0), key=lambda s: s["energy"])
    mf = mfs[best["label"]]
    ca = u @ mf.mo_coeff[0][:, mf.mo_occ[0] > 0]
    cb = u @ mf.mo_coeff[1][:, mf.mo_occ[1] > 0]
    dma, dmb = ca @ ca.T, cb @ cb.T
    check = {
        "label": best["label"], "nalpha": round(float(np.trace(dma)), 10), "nbeta": round(float(np.trace(dmb)), 10),
        "orthonormal_maxdev": float(max(np.abs(ca.T @ ca - np.eye(27)).max(), np.abs(cb.T @ cb - np.eye(27)).max())),
        "energy_fcidump_basis": float(scf_energy(h1, eri, ecore, dma, dmb)),
    }
    check["delta_vs_pyscf_eh"] = check["energy_fcidump_basis"] - best["energy"]
    np.savez(RESULTS / "bs_uhf_lowest.npz", c_alpha=ca, c_beta=cb,
             mo_alpha=u @ mf.mo_coeff[0], mo_beta=u @ mf.mo_coeff[1],
             occ_alpha=mf.mo_occ[0], occ_beta=mf.mo_occ[1], energy=check["energy_fcidump_basis"])
    print("independent check", check)
    out = {
        "experiment": "E2 broken-symmetry UHF", "provenance": prov, "environment": environment(),
        "rhf_energy": rhf, "lowest_hs_ms9": e_hs, "lowest_bs_ms0": e_bs,
        "bs_minus_hs_mEh": 1e3 * (e_bs - e_hs), "bs_minus_rhf_mEh": 1e3 * (e_bs - rhf),
        "independent_check": check, "trimci_k10k_variational": -327.0427023211641,
        "bs_minus_trimci_k10k_mEh": 1e3 * (e_bs + 327.0427023211641),
        "n_guesses": len(sols), "distinct_solutions": distinct, "all_solutions": sols,
        "seconds_total": round(time.time() - t0, 1),
    }
    print(write_json("e2_broken_symmetry.json", out))
    print("HS", e_hs, "BS", e_bs, "BS-HS mEh", 1e3 * (e_bs - e_hs), "BS-RHF mEh", 1e3 * (e_bs - rhf))
    print("distinct", [(d["label"], round(d["energy"], 6), round(d["s2"], 3)) for d in distinct])


if __name__ == "__main__":
    main()
