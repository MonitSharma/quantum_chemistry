"""N2/cc-pVDZ CAS(14e,28o) (= full basis) D2h + natural-orbital SU(2) DMRG, one geometry.

Resumable stages, each recorded in <run>/progress.json:
  equivalence   PySCF D2h Hamiltonian vs the QAT FCIDUMP (and optional live FCIDUMP):
                identical ECORE, h1 eigenvalues and (pq|rs)-supermatrix eigenvalues.
  canonical     D2h canonical orbitals, M=250 (10 sweeps) -> 500 (6 sweeps); 1-RDM.
  natural       irrep-blocked natural orbitals; rotated FCIDUMP written with ORBSYM.
  ladder        warm M ladder in the NO basis; MPS retained in <run>/scratch (tag KET).
After the ladder, run the replay in a fresh process (n2_replay.py).

Usage: python n2_d2h_no_worker.py --geometry 3.00 --run-dir RUN --threads 18 \
          --ladder 500:6,1000:6,2000:6,3000:6,4000:8 [--stack-gib 60] [--live-fcidump PATH]
"""
import argparse, hashlib, json, os, resource, sys, time
import numpy as np

QAT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "benchmarks", "hamiltonians", "qat_n2_ccpvdz")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def peak_rss_gib():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 ** 2


class Progress:
    def __init__(self, run):
        self.path = os.path.join(run, "progress.json")
        self.d = json.load(open(self.path)) if os.path.exists(self.path) else {"stages": {}, "ladder": []}

    def save(self):
        tmp = self.path + ".tmp"
        json.dump(self.d, open(tmp, "w"), indent=1)
        os.replace(tmp, self.path)


def build_hamiltonian(R):
    from pyscf import gto, scf, ao2mo, symm
    mol = gto.M(atom=f"N 0 0 0; N 0 0 {R}", basis="cc-pvdz", symmetry="d2h", verbose=0)
    mf = scf.RHF(mol).run(conv_tol=1e-12)
    C = mf.mo_coeff
    n = C.shape[1]
    orbsym = [int(x) for x in symm.label_orb_symm(mol, mol.irrep_id, mol.symm_orb, C)]
    h1 = C.T @ mf.get_hcore() @ C
    g2 = ao2mo.restore(1, ao2mo.kernel(mol, C), n)
    return dict(n=n, h1=h1, g2=g2, ecore=mol.energy_nuc(), orbsym=orbsym, e_rhf=mf.e_tot)


def invariants_vs(path, H):
    from pyscf import ao2mo
    from pyscf.tools import fcidump
    d = fcidump.read(path, verbose=0)
    n = d["NORB"]
    V = ao2mo.restore(1, d["H2"], n).reshape(n * n, n * n)
    V2 = H["g2"].reshape(n * n, n * n)
    return dict(path=os.path.abspath(path), sha256=sha256(path), norb=n, nelec=int(d["NELEC"]),
                d_ecore=abs(d["ECORE"] - H["ecore"]),
                d_h1_eigen=float(np.abs(np.linalg.eigvalsh(d["H1"]) - np.linalg.eigvalsh(H["h1"])).max()),
                d_eri_eigen=float(np.abs(np.linalg.eigvalsh(V) - np.linalg.eigvalsh(V2)).max()))


def make_driver(run, n, orbsym, threads, stack_gib):
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes
    os.makedirs(os.path.join(run, "scratch"), exist_ok=True)
    drv = DMRGDriver(scratch=os.path.join(run, "scratch"), symm_type=SymmetryTypes.SU2, clean_scratch=False,
                     n_threads=threads, stack_mem=int(stack_gib * 1024 ** 3))
    drv.initialize_system(n_sites=n, n_elec=14, spin=0, orb_sym=orbsym)
    return drv


def sweep_records(drv):
    try:
        b = drv._dmrg
        return dict(energies=[float(np.asarray(e).ravel()[0]) for e in b.energies],
                    discarded_weights=[float(x) for x in b.discarded_weights],
                    bond_dims=[int(x) for x in b.bond_dims])
    except Exception as exc:  # block2 version differences
        return dict(unavailable=str(exc))


def schedule(ns):
    """Noise for one bond-dimension stage; the last two sweeps are noise-free."""
    return ([1e-5] * max(0, ns - 3) + [1e-6, 0.0, 0.0])[-ns:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--geometry", required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--threads", type=int, default=18)
    ap.add_argument("--stack-gib", type=float, default=60)
    ap.add_argument("--ladder", default="500:6,1000:6,2000:6,3000:6,4000:8")
    ap.add_argument("--live-fcidump")
    a = ap.parse_args()
    R = float(a.geometry)
    tag = f"{R:.2f}".replace(".", "-")
    run = os.path.abspath(a.run_dir)
    os.makedirs(run, exist_ok=True)
    P = Progress(run)
    P.d.update(geometry_angstrom=R, threads=a.threads, stack_gib=a.stack_gib, pid=os.getpid(),
               host=os.uname().nodename, python=sys.executable)
    P.d["status"] = "running"
    P.save()
    log = lambda *x: print(time.strftime("%Y-%m-%dT%H:%M:%S"), f"[N2 {R:.2f}]", *x, flush=True)

    H = build_hamiltonian(R)
    n = H["n"]
    if "equivalence" not in P.d["stages"]:
        eq = dict(e_rhf=H["e_rhf"], ecore=H["ecore"],
                  qat=invariants_vs(os.path.join(QAT_DIR, f"n2_{tag}_14e_28o.fcidump"), H))
        if a.live_fcidump:
            eq["live"] = invariants_vs(a.live_fcidump, H)
        for k in ("qat", "live"):
            if k in eq:
                ok = eq[k]["d_ecore"] < 1e-9 and eq[k]["d_h1_eigen"] < 1e-8 and eq[k]["d_eri_eigen"] < 1e-8
                eq[k]["pass"] = bool(ok)
                if not ok:
                    P.d["status"] = f"failed_equivalence_{k}"; P.d["stages"]["equivalence"] = eq; P.save()
                    raise SystemExit(f"equivalence check failed vs {k}: {eq[k]}")
        P.d["stages"]["equivalence"] = eq; P.save()
        log("equivalence passed", json.dumps({k: v.get("pass") for k, v in eq.items() if isinstance(v, dict)}))

    nopath = os.path.join(run, "no_rotation.npz")
    if "natural" not in P.d["stages"]:
        t = time.time()
        drv = make_driver(run + "/canonical", n, H["orbsym"], a.threads, a.stack_gib)
        idx = drv.orbital_reordering(H["h1"], H["g2"])
        drv.initialize_system(n_sites=n, n_elec=14, spin=0, orb_sym=[H["orbsym"][i] for i in idx])
        mpo = drv.get_qc_mpo(h1e=H["h1"][np.ix_(idx, idx)], g2e=H["g2"][np.ix_(idx, idx, idx, idx)],
                             ecore=H["ecore"], iprint=0)
        ket = drv.get_random_mps(tag="CAN", bond_dim=250, nroots=1)
        e250 = drv.dmrg(mpo, ket, n_sweeps=10, bond_dims=[250] * 10, noises=[1e-4] * 4 + [1e-5] * 4 + [0, 0],
                        thrds=[1e-7] * 10, iprint=0)
        e500 = drv.dmrg(mpo, ket, n_sweeps=6, bond_dims=[500] * 6, noises=[1e-5] * 4 + [0, 0],
                        thrds=[1e-8] * 6, iprint=0)
        inv = np.argsort(idx)
        pdm = np.asarray(drv.get_1pdm(ket))[np.ix_(inv, inv)]
        osym = np.array(H["orbsym"])
        U = np.zeros((n, n)); new = []; occ = []
        col = 0
        for ir in sorted(set(H["orbsym"])):
            ii = np.where(osym == ir)[0]
            w, v = np.linalg.eigh(pdm[np.ix_(ii, ii)])
            for k in np.argsort(-w):
                U[ii, col] = v[:, k]; new.append(ir); occ.append(float(w[k])); col += 1
        np.savez(nopath, U=U, orbsym=np.array(new), occ=np.array(occ))
        h1n = U.T @ H["h1"] @ U
        g2n = np.einsum("pqrs,pa,qb,rc,sd->abcd", H["g2"], U, U, U, U, optimize=True)
        from pyscf.tools import fcidump
        from pyscf import symm
        fpath = os.path.join(run, f"n2_{tag}_d2h_natural_orbitals.fcidump")
        fcidump.from_integrals(fpath, h1n, g2n, n, 14, nuc=H["ecore"], ms=0,
                               orbsym=[fcidump.ORBSYM_MAP["D2h"][x] for x in new],
                               tol=1e-15, float_format=" %.16g")
        P.d["stages"]["canonical"] = dict(e_m250=float(e250), e_m500=float(e500), wall_s=time.time() - t)
        P.d["stages"]["natural"] = dict(occupations=occ, orbsym=new, rotation=nopath,
                                        fcidump=fpath, fcidump_sha256=sha256(fpath))
        P.d["peak_rss_gib"] = peak_rss_gib(); P.save()
        log(f"canonical M250 {e250:.10f} M500 {e500:.10f}; NOs written")
        del drv, mpo, ket

    Z = np.load(nopath)
    U, nos = Z["U"], [int(x) for x in Z["orbsym"]]
    h1n = U.T @ H["h1"] @ U
    g2n = np.einsum("pqrs,pa,qb,rc,sd->abcd", H["g2"], U, U, U, U, optimize=True)
    drv = make_driver(run, n, nos, a.threads, a.stack_gib)
    if "order" not in P.d:
        P.d["order"] = [int(i) for i in drv.orbital_reordering(h1n, g2n)]; P.save()
    idx = P.d["order"]
    drv.initialize_system(n_sites=n, n_elec=14, spin=0, orb_sym=[nos[i] for i in idx])
    mpo = drv.get_qc_mpo(h1e=h1n[np.ix_(idx, idx)], g2e=g2n[np.ix_(idx, idx, idx, idx)], ecore=H["ecore"], iprint=0)
    done = {s["M"] for s in P.d["ladder"]}
    if done:
        ket = drv.load_mps(tag="KET")
        log("resumed from retained MPS after M =", max(done))
    else:
        ket = drv.get_random_mps(tag="KET", bond_dim=250, nroots=1)
        e = drv.dmrg(mpo, ket, n_sweeps=12, bond_dims=[250] * 12, noises=[1e-3] * 2 + [1e-4] * 4 + [1e-5] * 4 + [0, 0],
                     thrds=[1e-7] * 12, iprint=0)
        P.d["ladder"].append(dict(M=250, sweeps=12, energy=float(e), wall_s=None)); P.save()
    stages = [(int(m), int(s)) for m, s in (x.split(":") for x in a.ladder.split(","))]
    for M, ns in stages:
        if M in done:
            continue
        t = time.time()
        e = drv.dmrg(mpo, ket, n_sweeps=ns, bond_dims=[M] * ns, noises=schedule(ns),
                     thrds=[1e-8] * (ns - 1) + [1e-9], iprint=0)
        rec = dict(M=M, sweeps=ns, energy=float(e), wall_s=time.time() - t, peak_rss_gib=peak_rss_gib(),
                   **sweep_records(drv))
        P.d["ladder"].append(rec); P.d["peak_rss_gib"] = peak_rss_gib(); P.save()
        log(f"M={M} E={e:.10f} wall={rec['wall_s']:.0f}s rss={rec['peak_rss_gib']:.1f}GiB")
    if "polish" not in P.d["stages"] and stages:
        # One two-site sweep, then zero-noise one-site sweeps: no truncation, so the sweep
        # energy belongs to the retained MPS (the replay remains the authority).
        M = stages[-1][0]
        t = time.time()
        e = drv.dmrg(mpo, ket, n_sweeps=4, bond_dims=[M] * 4, noises=[0.0] * 4, thrds=[1e-9] * 4,
                     twosite_to_onesite=1, tol=0.0, iprint=0)
        P.d["stages"]["polish"] = dict(M=M, energy=float(e), wall_s=time.time() - t, **sweep_records(drv))
        P.d["peak_rss_gib"] = peak_rss_gib(); P.save()
        log(f"one-site polish M={M} E={e:.10f}")
    P.d["status"] = "ladder_complete_replay_pending"; P.save()
    log("ladder complete")


if __name__ == "__main__":
    main()
