"""Refined natural orbitals for one N2 geometry from a finished n2_d2h_no_worker.py run.

The worker builds its natural orbitals from a canonical M=500 state. When that state is
poor (1.50 A on 6 October: 1.8 mEh above HCI), the NO basis can leave the ladder converging
slowly. This script copies the source run's retained MPS (the source checkpoint is never
written), takes its 1-RDM, diagonalizes it per D2h irrep, and composes the rotation with the
source NO rotation. It then writes a new run directory whose equivalence and natural stages
are filled, so n2_d2h_no_worker.py --run-dir NEW runs only the ladder in the refined basis.

Usage: python n2_refine_no.py --source-run OLD --run-dir NEW --threads 18 [--stack-gib 60]
"""
import argparse, json, os, shutil, time
import numpy as np

from n2_d2h_no_worker import build_hamiltonian, peak_rss_gib, sha256


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-run", required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--threads", type=int, default=18)
    ap.add_argument("--stack-gib", type=float, default=60)
    a = ap.parse_args()
    src, run = os.path.abspath(a.source_run), os.path.abspath(a.run_dir)
    if os.path.exists(os.path.join(run, "progress.json")):
        print("refined run already initialised:", run, flush=True)
        return
    S = json.load(open(os.path.join(src, "progress.json")))
    assert S.get("status") == "replayed", f"source run not replayed: {S.get('status')}"
    R = float(S["geometry_angstrom"])
    tag = f"{R:.2f}".replace(".", "-")
    log = lambda *x: print(time.strftime("%Y-%m-%dT%H:%M:%S"), f"[N2 {R:.2f} refine]", *x, flush=True)
    t = time.time()

    # Work on a copy of the retained MPS so the source checkpoint stays untouched.
    os.makedirs(run, exist_ok=True)
    copy = os.path.join(run, "source_mps")
    if not os.path.isdir(copy):
        shutil.copytree(os.path.join(src, "scratch"), copy)
    Z = np.load(os.path.join(src, "no_rotation.npz"))
    U1, nos1 = Z["U"], [int(x) for x in Z["orbsym"]]
    idx = S["order"]
    n = len(nos1)
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes
    drv = DMRGDriver(scratch=copy, symm_type=SymmetryTypes.SU2, clean_scratch=False,
                     n_threads=a.threads, stack_mem=int(a.stack_gib * 1024 ** 3))
    drv.initialize_system(n_sites=n, n_elec=14, spin=0, orb_sym=[nos1[i] for i in idx])
    ket = drv.load_mps(tag="KET")
    inv = np.argsort(idx)
    pdm = np.asarray(drv.get_1pdm(ket))[np.ix_(inv, inv)]  # in source-NO order
    log(f"source 1-RDM trace {np.trace(pdm):.10f}")

    # Irrep-blocked diagonalization in the source NO basis; compose with U1.
    osym = np.array(nos1)
    V = np.zeros((n, n)); new = []; occ = []
    col = 0
    for ir in sorted(set(nos1)):
        ii = np.where(osym == ir)[0]
        w, v = np.linalg.eigh(pdm[np.ix_(ii, ii)])
        for k in np.argsort(-w):
            V[ii, col] = v[:, k]; new.append(ir); occ.append(float(w[k])); col += 1
    U = U1 @ V
    H = build_hamiltonian(R)
    assert np.abs(U.T @ U - np.eye(n)).max() < 1e-10
    nopath = os.path.join(run, "no_rotation.npz")
    np.savez(nopath, U=U, orbsym=np.array(new), occ=np.array(occ), source_U=U1, refine_V=V)
    h1n = U.T @ H["h1"] @ U
    g2n = np.einsum("pqrs,pa,qb,rc,sd->abcd", H["g2"], U, U, U, U, optimize=True)
    from pyscf.tools import fcidump
    fpath = os.path.join(run, f"n2_{tag}_d2h_refined_natural_orbitals.fcidump")
    fcidump.from_integrals(fpath, h1n, g2n, n, 14, nuc=H["ecore"], ms=0,
                           orbsym=[fcidump.ORBSYM_MAP["D2h"][x] for x in new], tol=1e-15, float_format=" %.16g")
    last = S["stages"].get("polish") or S["ladder"][-1]
    P = {"stages": {}, "ladder": [], "geometry_angstrom": R, "status": "refined_basis_ready"}
    P["stages"]["equivalence"] = dict(S["stages"]["equivalence"], copied_from=src)
    P["stages"]["canonical"] = dict(skipped=True, note="refined NOs from the source run's retained MPS",
                                    source_run=src, source_energy=last["energy"], source_M=last["M"])
    P["stages"]["natural"] = dict(occupations=occ, orbsym=new, rotation=nopath, fcidump=fpath,
                                  fcidump_sha256=sha256(fpath), refined_from=src,
                                  max_occ_change=float(np.abs(np.sort(occ) - np.sort(S["stages"]["natural"]["occupations"])).max()))
    P["refine_wall_s"] = time.time() - t
    P["peak_rss_gib"] = peak_rss_gib()
    json.dump(P, open(os.path.join(run, "progress.json"), "w"), indent=1)
    shutil.rmtree(copy)  # the copy was only needed for the 1-RDM
    log(f"refined NO basis written; max occupation change {P['stages']['natural']['max_occ_change']:.2e}")


if __name__ == "__main__":
    main()
