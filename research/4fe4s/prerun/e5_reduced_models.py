"""E5: ligand-frozen reduced models versus the full CAS(54e,36o).

In the ER-localized basis, ligand orbitals are frozen doubly occupied and the
remaining orbitals form a smaller active space with an exact frozen-core
effective Hamiltonian. The frozen determinant restricts the full space, so each
reduced energy is a variational upper bound for the full CAS. Models:
  d20     CAS(22e,20o): all 16 ligand orbitals frozen (Fe 3d only, 40 qubits)
  d20b4   CAS(30e,24o): freeze the 12 ligand orbitals with RHF-localized occupation > 1.8
  no20    CAS(22e,20o): freeze the 16 most-occupied natural orbitals of the E3 localized M=400 DMRG
  no24    CAS(30e,24o): freeze the 12 most-occupied DMRG natural orbitals
Results are merged into results/e5_reduced_models.json, so models can be run separately.
Usage: python e5_reduced_models.py [--models d20,d20b4] [--ladder 100:6,200:4,400:4] [--threads 20]
"""
import argparse
import time

import numpy as np
from pyblock2.driver.core import DMRGDriver, SymmetryTypes

from common import NELEC, RESULTS, TRIMCI_REF, environment, load_hamiltonian, peak_rss_gib, rotate, write_json


def frozen_core(h, g, core, act):
    jc = np.einsum("pqcc->pq", g[np.ix_(range(len(h)), range(len(h)), core, core)])
    kc = np.einsum("pccq->pq", g[np.ix_(range(len(h)), core, core, range(len(h)))])
    f = h + 2 * jc - kc
    e_core = float(np.sum(h[core, core]) + np.sum(f[core, core]))
    return f[np.ix_(act, act)], g[np.ix_(act, act, act, act)], e_core


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="d20,d20b4")
    ap.add_argument("--ladder", default="100:6,200:4,400:4")
    ap.add_argument("--threads", type=int, default=20)
    args = ap.parse_args()
    t0 = time.time()
    h1, eri, ecore, prov = load_hamiltonian()
    loc = np.load(RESULTS / "localized_basis.npz")
    u, labels, occ = loc["u"], loc["site_labels"], loc["occ_rhf"]
    hl, gl = rotate(h1, eri, u)
    ligands = np.where(labels < 0)[0]
    metal = np.where(labels >= 0)[0]
    # DMRG natural orbitals (E3 localized M=400 1-RDM is stored in the localized basis)
    dm1 = np.load(RESULTS / "e3_dmrg_localized_fiedler_final.npz")["dm1"]
    nocc, v = np.linalg.eigh(dm1)
    v = v[:, np.argsort(-nocc)]
    nocc = np.sort(nocc)[::-1]
    hn, gn = rotate(hl, gl, v)
    models = {
        "d20": ("loc", list(ligands)),
        "d20b4": ("loc", [p for p in ligands if occ[p] > 1.8]),
        "no20": ("no", list(range(16))),
        "no24": ("no", list(range(12))),
    }
    ladder = [(int(m), int(n)) for m, n in (x.split(":") for x in args.ladder.split(","))]
    prev = RESULTS / "e5_reduced_models.json"
    out = {"experiment": "E5 reduced models", "models": {}, "provenance": prov}
    if prev.exists():
        out["models"] = __import__("json").loads(prev.read_text()).get("models", {})
    for name in args.models.split(","):
        basis, core = models[name]
        core = sorted(core)
        hb, gb = (hl, gl) if basis == "loc" else (hn, gn)
        act = sorted(set(range(len(hb))) - set(core))
        h, g, ec = frozen_core(hb, gb, core, act)
        nact, nel = len(act), NELEC - 2 * len(core)
        driver = DMRGDriver(scratch=f"/root/fe4s4/scratch_e5_{name}", symm_type=SymmetryTypes.SU2,
                            n_threads=args.threads, stack_mem=int(4 * 2**30))
        driver.initialize_system(n_sites=nact, n_elec=nel, spin=0, orb_sym=[0] * nact)
        order = np.array(driver.orbital_reordering(h, g))
        h, g = h[np.ix_(order, order)], g[np.ix_(order, order, order, order)]
        mpo = driver.get_qc_mpo(h1e=h, g2e=g, ecore=ecore + ec, iprint=0)
        ket = driver.get_random_mps(tag="KET", bond_dim=ladder[0][0], nroots=1)
        stages = []
        for k, (m, n) in enumerate(ladder):
            nn = max(n - 2, 1)
            ts = time.time()
            driver.dmrg(mpo, ket, n_sweeps=nn + 2, bond_dims=[m] * (nn + 2),
                        noises=[1e-4 if k == 0 else 2e-5] * nn + [0, 0],
                        thrds=[1e-6] * nn + [1e-8] * 2, tol=0.0, iprint=0)
            _, dws, es = driver.get_dmrg_results()
            stages.append({"M": m, "energy": float(np.ravel(es[-1])[0]), "discarded_weight": float(dws[-1]),
                           "seconds": round(time.time() - ts, 1),
                           "delta_trimci_ref_mEh": 1e3 * (float(np.ravel(es[-1])[0]) - TRIMCI_REF)})
            print(f"[{name} CAS({nel}e,{nact}o)] M={m} E={stages[-1]['energy']:.8f} dw={dws[-1]:.2e} "
                  f"t={stages[-1]['seconds']}s", flush=True)
        out["models"][name] = {"basis": "ER-localized" if basis == "loc" else "DMRG natural orbitals (E3 localized M=400)",
                               "frozen_occupations": (occ[core] if basis == "loc" else nocc[core]).round(4),
                               "n_active": nact, "n_electrons": nel, "frozen": core,
                               "frozen_core_energy": ec, "stages": stages, "energy": stages[-1]["energy"],
                               "qubits_jordan_wigner": 2 * nact,
                               "fixed_ms_determinants": float(__import__("math").comb(nact, nel // 2) ** 2)}
        write_json("e5_reduced_models.json", out)
    out.update({"seconds_total": round(time.time() - t0, 1), "peak_rss_gib": peak_rss_gib(),
                "environment": environment()})
    print(write_json("e5_reduced_models.json", out))


if __name__ == "__main__":
    main()
