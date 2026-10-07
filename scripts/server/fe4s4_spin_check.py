"""4Fe-4S plan phase P3 check: spin coupling and charges of a retained P1 MPS.

Copies the source run's scratch (the source checkpoint is never written), loads the retained
KET, and computes the 1- and 2-RDMs in the run's orbital basis. Checks: the energy rebuilt
from the RDMs matches the run's polished energy, and sum_ij <s_i.s_j> = 0 (singlet). Reports
Fe-site charges, Fe-Fe <S_A.S_B>, local spins and natural occupations, using site labels of
the ER-localized basis (valid when the run used that basis). Writes OUT/spin_check.json.

Runs that used another orbital basis (e.g. P2 split natural orbitals) pass --run-basis; the RDMs
are then rotated into the localized basis of --sites before site sums. A run that was stopped
without replay can be checked with --allow-unreplayed; its energy is then taken from the RDMs.

Usage: python fe4s4_spin_check.py --source-run RUN --out-dir OUT --sites localized_basis.npz --threads 18
          [--run-basis RUN_BASIS.npz] [--allow-unreplayed]
"""
import argparse, json, os, shutil, time
import numpy as np

from fe4s4_dmrg_worker import load_rotated, make_driver, peak_rss_gib, sha256


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-run", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--sites", required=True, help="npz with site_labels (Fe site 0-3, ligand -1)")
    ap.add_argument("--threads", type=int, default=18)
    ap.add_argument("--stack-gib", type=float, default=80)
    ap.add_argument("--run-basis", help="npz with the run's orbital columns 'u' (if not the localized basis)")
    ap.add_argument("--allow-unreplayed", action="store_true")
    a = ap.parse_args()
    src, out = os.path.abspath(a.source_run), os.path.abspath(a.out_dir)
    t0 = time.time()
    log = lambda *x: print(time.strftime("%Y-%m-%dT%H:%M:%S"), f"[P3 {os.path.basename(src)}]", *x, flush=True)
    S = json.load(open(os.path.join(src, "progress.json")))
    if not a.allow_unreplayed:
        assert S.get("status") == "replayed", S.get("status")
    ham = S["stages"]["hamiltonian"]
    assert sha256(ham["rotated_fcidump"]) == ham["rotated_sha256"]
    os.makedirs(out, exist_ok=True)
    if not os.path.isdir(os.path.join(out, "scratch")):
        shutil.copytree(os.path.join(src, "scratch"), os.path.join(out, "scratch"))
    log("copied retained MPS")
    h1, g2, ecore = load_rotated(ham["rotated_fcidump"])
    idx = S["order"]
    inv = np.argsort(idx)
    drv = make_driver(out, a.threads, a.stack_gib)
    ket = drv.load_mps(tag="KET")
    recanonicalized = False
    if ket.center not in (0, ket.n_sites - ket.dot):  # stopped mid-sweep: repair the copy, no truncation
        drv.fix_restarting_mps(ket)
        drv.align_mps_center(ket, 0)
        recanonicalized = True
        log(f"moved canonical centre to site 0 (copy only); max bond dimension {ket.info.get_max_bond_dimension()}")
    dm1 = np.asarray(drv.get_1pdm(ket))[np.ix_(inv, inv)]
    log("1-RDM done")
    dm2 = np.asarray(drv.get_2pdm(ket))[np.ix_(inv, inv, inv, inv)]
    log("2-RDM done")
    e_ref = (S["stages"].get("polish") or S["ladder"][-1])["energy"]
    if S.get("status") == "replayed":
        conv = min([(0, 3, 1, 2), (0, 2, 1, 3), (0, 1, 2, 3)], key=lambda p: abs(
            ecore + np.sum(h1 * dm1) + 0.5 * np.einsum("pqrs,pqrs->", g2, dm2.transpose(p)) - e_ref))
    else:
        conv = (0, 3, 1, 2)  # block2 SU2 -> PySCF convention, established on every replayed run
    d2 = dm2.transpose(conv)
    e_rdm = float(ecore + np.sum(h1 * dm1) + 0.5 * np.einsum("pqrs,pqrs->", g2, d2))
    trace = float(np.trace(dm1))
    if a.run_basis:  # rotate RDMs into the localized basis so the Fe-site partition applies
        w = np.load(a.sites)["u"].T @ np.load(a.run_basis)["u"]
        assert np.abs(w @ w.T - np.eye(len(w))).max() < 1e-10
        dm1 = w @ dm1 @ w.T
        d2 = np.einsum("pqrs,ap,bq,cr,ds->abcd", d2, w, w, w, w, optimize=True)
    n = np.diag(dm1)
    p2 = np.einsum("iiii->i", d2) / 2.0
    ss = -0.5 * np.einsum("ijji->ij", d2) - 0.25 * np.einsum("iijj->ij", d2)
    np.fill_diagonal(ss, 0.75 * (n - 2.0 * p2))
    labels = np.load(a.sites)["site_labels"]
    groups = [np.where(labels == k)[0] for k in range(4)] + [np.where(labels < 0)[0]]
    sab = np.array([[ss[np.ix_(x, y)].sum() for y in groups] for x in groups])
    occ = np.sort(np.linalg.eigvalsh(dm1))[::-1]
    pairs = {f"Fe{i+1}-Fe{j+1}": round(float(sab[i, j]), 4) for i in range(4) for j in range(i + 1, 4)}
    ferro = sorted([k for k, v in pairs.items() if v > 0])
    res = dict(source_run=src, source_status=S.get("status"), recanonicalized=recanonicalized, rdm_trace=trace, run_basis=a.run_basis,
               source_energy=e_ref, M=(S["stages"].get("polish") or S["ladder"][-1])["M"],
               rdm_convention=conv, rdm_energy=e_rdm, rdm_energy_delta_eh=e_rdm - e_ref,
               total_S2=float(ss.sum()), site_charge=[round(float(np.trace(dm1[np.ix_(x, x)])), 4) for x in groups],
               local_spin=[round(float((-1 + np.sqrt(1 + 4 * sab[k, k])) / 2), 4) for k in range(4)],
               fe_fe_SS=pairs, ferromagnetic_pairs=ferro,
               site_SS_matrix_Fe1_Fe4_ligands=sab.round(4).tolist(),
               n_open_0p1_1p9=int(((occ > 0.1) & (occ < 1.9)).sum()),
               natural_occupations=[round(float(x), 5) for x in occ],
               wall_s=time.time() - t0, peak_rss_gib=peak_rss_gib())
    json.dump(res, open(os.path.join(out, "spin_check.json"), "w"), indent=1)
    np.savez(os.path.join(out, "rdm_summary.npz"), dm1=dm1, ss=ss)
    shutil.rmtree(os.path.join(out, "scratch"))
    log(f"S2={res['total_S2']:.2e} dE_rdm={res['rdm_energy_delta_eh']:.1e} ferro={ferro} "
        f"charges={res['site_charge'][:4]} spins={res['local_spin']}")


if __name__ == "__main__":
    main()
