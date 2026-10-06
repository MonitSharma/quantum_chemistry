"""E3: small-M spin-adapted (SU2, S=0) DMRG pilots in different orbital bases.

Bases (all exact rotations of the same CAS Hamiltonian):
  canonical          FCIDUMP orbitals (canonical RHF), FCIDUMP order
  canonical_fiedler  same orbitals, Fiedler ordering
  localized_fiedler  Edmiston-Ruedenberg localized orbitals (E1), Fiedler ordering
  uno_fiedler        natural orbitals of the lowest broken-symmetry UHF density (E2), Fiedler ordering

Usage: python e3_dmrg_bases.py <basis> [--ladder 100:6,200:4,400:4] [--threads 16]
Each M stage ends with two zero-noise sweeps; the reported energy and discarded
weight come from the last sweep of that stage. Output: results/e3_dmrg_<basis>.json
and results/e3_dmrg_<basis>_final.npz (1-RDM, orbital entropies, basis, order).
"""
import argparse
import time

import numpy as np
from pyblock2.driver.core import DMRGDriver, SymmetryTypes

from common import (NELEC, NORB, RESULTS, TRIMCI_REF, environment, load_hamiltonian, peak_rss_gib,
                    rotate, write_json)


def basis_matrix(name, h1, eri):
    if name.startswith("canonical"):
        return np.eye(NORB)
    if name.startswith("localized"):
        return np.load(RESULTS / "localized_basis.npz")["u"]
    if name.startswith("uno"):
        b = np.load(RESULTS / "bs_uhf_lowest.npz")
        ca, cb = b["c_alpha"], b["c_beta"]
        dm = ca @ ca.T + cb @ cb.T
        occ, vec = np.linalg.eigh(dm)
        return vec[:, np.argsort(-occ)]
    raise SystemExit(f"unknown basis {name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("basis")
    ap.add_argument("--ladder", default="100:6,200:4,400:4")
    ap.add_argument("--threads", type=int, default=16)
    ap.add_argument("--scratch", default="/root/fe4s4/scratch")
    ap.add_argument("--tag", default="")
    args = ap.parse_args()
    name = args.basis + args.tag
    t0 = time.time()

    h1, eri, ecore, prov = load_hamiltonian()
    u = basis_matrix(args.basis, h1, eri)
    hb, gb = rotate(h1, eri, u)
    driver = DMRGDriver(scratch=f"{args.scratch}_{name}", symm_type=SymmetryTypes.SU2,
                        n_threads=args.threads, stack_mem=int(4 * 2**30))
    driver.initialize_system(n_sites=NORB, n_elec=NELEC, spin=0, orb_sym=[0] * NORB)
    if args.basis.endswith("fiedler"):
        order = np.array(driver.orbital_reordering(hb, gb))
    else:
        order = np.arange(NORB)
    hb, gb = hb[np.ix_(order, order)], gb[np.ix_(order, order, order, order)]
    mpo = driver.get_qc_mpo(h1e=hb, g2e=gb, ecore=ecore, iprint=0)
    ladder = [(int(m), int(n)) for m, n in (x.split(":") for x in args.ladder.split(","))]
    ket = driver.get_random_mps(tag="KET", bond_dim=ladder[0][0], nroots=1)

    stages = []
    noise0 = {0: 1e-4, 1: 5e-5}
    for k, (m, n) in enumerate(ladder):
        noise = noise0.get(k, 1e-5)
        n_noisy = max(n - 2, 1)
        ts = time.time()
        driver.dmrg(mpo, ket, n_sweeps=n_noisy + 2, bond_dims=[m] * (n_noisy + 2),
                    noises=[noise] * n_noisy + [0.0, 0.0],
                    thrds=[1e-6] * n_noisy + [1e-8, 1e-8], tol=0.0, iprint=0)
        bds, dws, es = driver.get_dmrg_results()
        e = float(np.ravel(es[-1])[0])
        stage = {"M": m, "sweeps": n_noisy + 2, "energy": e, "discarded_weight": float(dws[-1]),
                 "sweep_energies": [float(np.ravel(x)[0]) for x in es],
                 "seconds": round(time.time() - ts, 1), "peak_rss_gib": peak_rss_gib(),
                 "delta_trimci_ref_mEh": 1e3 * (e - TRIMCI_REF)}
        stages.append(stage)
        print(f"[{name}] M={m} E={e:.8f} dw={stage['discarded_weight']:.2e} t={stage['seconds']}s", flush=True)
        write_json(f"e3_dmrg_{name}.json", {"experiment": "E3 DMRG basis pilot", "basis": args.basis,
                                            "order": order, "stages": stages, "provenance": prov})

    # Final-state diagnostics in this basis (ordering undone so indices match the basis columns)
    inv = np.argsort(order)
    dm1 = np.asarray(driver.get_1pdm(ket))
    dm1 = dm1[np.ix_(inv, inv)]
    nat_occ = np.sort(np.linalg.eigvalsh(dm1))[::-1]
    # Single-orbital entropies from the spin-free 2-RDM diagonal (block2 has no SU2 entropy path):
    # for a singlet, p(2) = <n_a n_b>, p(a) = p(b) = n/2 - p(2), p(0) = 1 - n + p(2).
    dm2 = np.asarray(driver.get_2pdm(ket))
    dm2 = dm2[np.ix_(inv, inv, inv, inv)]
    n = np.diag(dm1)
    p2 = np.einsum("iiii->i", dm2) / 2.0
    probs = np.stack([1 - n + p2, n / 2 - p2, n / 2 - p2, p2], axis=1).clip(1e-300, None)
    s1 = -(probs * np.log(probs)).sum(axis=1)
    # Rebuild the energy from the RDMs: identifies the 2-RDM index convention and checks it
    h_b, g_b = hb[np.ix_(inv, inv)], gb[np.ix_(inv, inv, inv, inv)]
    rdm_energy = {
        perm: float(ecore + np.sum(h_b * dm1) + 0.5 * np.einsum("pqrs,pqrs->", g_b, dm2.transpose(perm)))
        for perm in [(0, 3, 1, 2), (0, 2, 1, 3), (0, 1, 2, 3)]
    }
    bip = np.asarray(driver.get_bipartite_entanglement())
    np.savez(RESULTS / f"e3_dmrg_{name}_final.npz", u=u, order=order, dm1=dm1, nat_occ=nat_occ,
             s1=s1, pair_density=p2, bipartite=bip)
    strong = int(((nat_occ > 0.02) & (nat_occ < 1.98)).sum())
    out = {
        "experiment": "E3 DMRG basis pilot", "basis": args.basis, "order": order,
        "stages": stages, "final_energy": stages[-1]["energy"],
        "natural_occupations": nat_occ.round(5), "n_strongly_correlated_0p02": strong,
        "n_occ_between_0p1_1p9": int(((nat_occ > 0.1) & (nat_occ < 1.9)).sum()),
        "orbital_entropy_sum": float(np.nansum(s1)), "orbital_entropy": s1.round(4),
        "rdm_energy_by_convention": {str(k): v for k, v in rdm_energy.items()},
        "rdm_energy_best_delta_eh": min(abs(v - stages[-1]["energy"]) for v in rdm_energy.values()),
        "max_bipartite_entropy": float(bip.max()) if bip.size else None,
        "seconds_total": round(time.time() - t0, 1), "peak_rss_gib": peak_rss_gib(),
        "environment": environment(), "provenance": prov,
    }
    print(write_json(f"e3_dmrg_{name}.json", out))
    print(f"[{name}] natural occupations", nat_occ.round(3))


if __name__ == "__main__":
    main()
