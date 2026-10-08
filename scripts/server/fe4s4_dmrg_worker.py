"""4Fe-4S CAS(54e,36o) SU(2) DMRG in ER-localized orbitals: plan phase P1 (research/4fe4s/PLAN.md).

Resumable stages, recorded in <run>/progress.json:
  hamiltonian   FCIDUMP SHA-256 check (LF bytes), rotation to the committed localized basis,
                orthonormality check, rotated FCIDUMP written for the replay.
  order         Fiedler ordering of the rotated integrals, or --order-file.
  warmup        M=250 (--warmup-m) from a random singlet (or an occupation-biased start), large noise.
  ladder        warm M ladder; MPS retained in <run>/scratch (tag KET). Before each stage the
                peak RSS is projected as rss * (M_next / M_prev)^2; above --max-rss-gib the
                ladder stops and the last completed M is kept (status reports the gate).
  polish        zero-noise one-site sweeps at the final M, so the energy belongs to the stored MPS.
  rdm           1-RDM of the retained MPS (natural occupations, input for plan phase P2).
Replay in a fresh process with fe4s4_replay.py.

Usage: python fe4s4_dmrg_worker.py --fcidump F --basis research/4fe4s/prerun/results/localized_basis.npz \
          --run-dir RUN --threads 18 --ladder 500:6,1000:6,2000:6 [--init random|occ] [--seed 1]
"""
import argparse, hashlib, json, os, resource, sys, time
import numpy as np

NORB, NELEC = 36, 54
LIVE_QAT_LF_SHA = "4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53"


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


def make_driver(run, threads, stack_gib):
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes
    os.makedirs(os.path.join(run, "scratch"), exist_ok=True)
    drv = DMRGDriver(scratch=os.path.join(run, "scratch"), symm_type=SymmetryTypes.SU2, clean_scratch=False,
                     n_threads=threads, stack_mem=int(stack_gib * 1024 ** 3))
    drv.initialize_system(n_sites=NORB, n_elec=NELEC, spin=0, orb_sym=[0] * NORB)
    return drv


def load_rotated(path):
    from pyscf import ao2mo
    from pyscf.tools import fcidump
    d = fcidump.read(path, verbose=0)
    return np.asarray(d["H1"]), ao2mo.restore(1, d["H2"], NORB), float(d["ECORE"])


def sweep_records(drv):
    try:
        b = drv._dmrg
        return dict(energies=[float(np.asarray(e).ravel()[0]) for e in b.energies],
                    discarded_weights=[float(x) for x in b.discarded_weights],
                    bond_dims=[int(x) for x in b.bond_dims])
    except Exception as exc:
        return dict(unavailable=str(exc))


def schedule(ns, first):
    """Noise for one stage; the last two sweeps are noise-free."""
    base = 1e-4 if first else 1e-5
    return ([base] * max(0, ns - 3) + [base / 10, 0.0, 0.0])[-ns:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fcidump", required=True)
    ap.add_argument("--basis", required=True, help="npz with column-orthonormal 'u' (localized orbitals)")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--threads", type=int, default=18)
    ap.add_argument("--stack-gib", type=float, default=80)
    ap.add_argument("--ladder", default="500:6,1000:6,2000:6")
    ap.add_argument("--init", choices=["random", "occ"], default="random")
    ap.add_argument("--occ-from", help="npz with 'dm1' in the localized basis (for --init occ)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--warmup-m", type=int, default=250)
    ap.add_argument("--order-file", help="JSON list of orbital indices (overrides Fiedler ordering)")
    ap.add_argument("--max-rss-gib", type=float, default=110)
    ap.add_argument("--expect-sha", default=LIVE_QAT_LF_SHA)
    a = ap.parse_args()
    run = os.path.abspath(a.run_dir)
    os.makedirs(run, exist_ok=True)
    P = Progress(run)
    P.d.update(threads=a.threads, stack_gib=a.stack_gib, pid=os.getpid(), host=os.uname().nodename,
               python=sys.executable, init=a.init, seed=a.seed, max_rss_gib=a.max_rss_gib)
    P.d["status"] = "running"; P.save()
    log = lambda *x: print(time.strftime("%Y-%m-%dT%H:%M:%S"), "[4Fe-4S]", *x, flush=True)

    rot = os.path.join(run, "fe4s4_localized.fcidump")
    if "hamiltonian" not in P.d["stages"]:
        digest = sha256(a.fcidump)
        if a.expect_sha and digest != a.expect_sha:
            P.d["status"] = "failed_hamiltonian_hash"; P.save()
            raise SystemExit(f"FCIDUMP SHA-256 {digest} != expected {a.expect_sha}")
        from pyscf import ao2mo
        from pyscf.tools import fcidump
        d = fcidump.read(a.fcidump, verbose=0)
        assert d["NORB"] == NORB and d["NELEC"] == NELEC and d["MS2"] == 0
        u = np.load(a.basis)["u"]
        orth = float(np.abs(u.T @ u - np.eye(NORB)).max())
        assert orth < 1e-10, f"basis not orthonormal: {orth}"
        h1, g2 = np.asarray(d["H1"]), ao2mo.restore(1, d["H2"], NORB)
        h1r = u.T @ h1 @ u
        g2r = np.einsum("pqrs,pa,qb,rc,sd->abcd", g2, u, u, u, u, optimize=True)
        fcidump.from_integrals(rot, h1r, g2r, NORB, NELEC, nuc=float(d["ECORE"]), ms=0, tol=1e-15,
                               float_format=" %.16g")
        P.d["stages"]["hamiltonian"] = dict(source=os.path.abspath(a.fcidump), source_sha256=digest,
                                            basis=os.path.abspath(a.basis), basis_sha256=sha256(a.basis),
                                            orthonormality_maxdev=orth, rotated_fcidump=rot,
                                            rotated_sha256=sha256(rot), ecore=float(d["ECORE"]))
        P.save()
        log("hamiltonian ok; rotated FCIDUMP written", digest[:12])
    assert sha256(rot) == P.d["stages"]["hamiltonian"]["rotated_sha256"], "rotated FCIDUMP changed"
    h1, g2, ecore = load_rotated(rot)

    drv = make_driver(run, a.threads, a.stack_gib)
    if "order" not in P.d:
        if a.order_file:
            order = [int(i) for i in json.load(open(a.order_file))]
            assert sorted(order) == list(range(NORB)), "order file is not a permutation"
            P.d["order"], P.d["order_source"] = order, os.path.abspath(a.order_file)
        else:
            P.d["order"] = [int(i) for i in drv.orbital_reordering(h1, g2)]
        P.save()
    idx = P.d["order"]
    mpo = drv.get_qc_mpo(h1e=h1[np.ix_(idx, idx)], g2e=g2[np.ix_(idx, idx, idx, idx)], ecore=ecore, iprint=0)

    done = {s["M"] for s in P.d["ladder"]}
    forward = None
    if done:
        ket = drv.load_mps(tag="KET")
        if ket.dot == 1:  # a polished (one-site) MPS: back to two-site form to continue the ladder
            ket, forward = drv.adjust_mps(ket, dot=2)
        log("resumed from retained MPS after M =", max(done))
    else:
        drv.bw.b.Random.rand_seed(a.seed)
        occs = None
        if a.init == "occ":
            dm1 = np.load(a.occ_from)["dm1"]
            occs = [float(x) for x in np.diag(dm1)[idx]]
        t = time.time()
        wm = a.warmup_m
        ket = drv.get_random_mps(tag="KET", bond_dim=wm, nroots=1, occs=occs)
        e = drv.dmrg(mpo, ket, n_sweeps=12, bond_dims=[wm] * 12,
                     noises=[1e-3] * 2 + [1e-4] * 4 + [1e-5] * 4 + [0, 0], thrds=[1e-7] * 12, iprint=0)
        P.d["ladder"].append(dict(M=wm, sweeps=12, energy=float(e), wall_s=time.time() - t,
                                  peak_rss_gib=peak_rss_gib(), **sweep_records(drv)))
        P.save()
        log(f"warmup M={wm} E={e:.10f}")
        done = {wm}

    stages = [(int(m), int(s)) for m, s in (x.split(":") for x in a.ladder.split(","))]
    last_m = max(done)
    for k, (M, ns) in enumerate(stages):
        if M in done:
            continue
        projected = max(peak_rss_gib(), P.d.get("peak_rss_gib", 0.0)) * (M / last_m) ** 2
        if projected > a.max_rss_gib:
            P.d["memory_gate"] = dict(stopped_before_M=M, projected_rss_gib=projected, limit=a.max_rss_gib)
            P.save()
            log(f"memory gate: M={M} projected {projected:.0f} GiB > {a.max_rss_gib} GiB; stopping ladder")
            break
        t = time.time()
        e = drv.dmrg(mpo, ket, n_sweeps=ns, bond_dims=[M] * ns, noises=schedule(ns, k == 0),
                     thrds=[1e-8] * (ns - 1) + [1e-9], iprint=0, forward=forward)
        forward = None
        rec = dict(M=M, sweeps=ns, energy=float(e), wall_s=time.time() - t, peak_rss_gib=peak_rss_gib(),
                   **sweep_records(drv))
        P.d["ladder"].append(rec); P.d["peak_rss_gib"] = peak_rss_gib(); P.save()
        log(f"M={M} E={e:.10f} dw={rec.get('discarded_weights', [float('nan')])[-1]:.2e} "
            f"wall={rec['wall_s']:.0f}s rss={rec['peak_rss_gib']:.1f}GiB")
        last_m = M

    if "polish" not in P.d["stages"]:
        t = time.time()
        e = drv.dmrg(mpo, ket, n_sweeps=4, bond_dims=[last_m] * 4, noises=[0.0] * 4, thrds=[1e-9] * 4,
                     twosite_to_onesite=1, tol=0.0, iprint=0)
        P.d["stages"]["polish"] = dict(M=last_m, energy=float(e), wall_s=time.time() - t, **sweep_records(drv))
        P.d["peak_rss_gib"] = peak_rss_gib(); P.save()
        log(f"one-site polish M={last_m} E={e:.10f}")
    if "rdm" not in P.d["stages"]:
        inv = np.argsort(idx)
        dm1 = np.asarray(drv.get_1pdm(ket))[np.ix_(inv, inv)]
        occ = np.sort(np.linalg.eigvalsh(dm1))[::-1]
        np.savez(os.path.join(run, "rdm1_localized.npz"), dm1=dm1, nat_occ=occ)
        P.d["stages"]["rdm"] = dict(trace=float(np.trace(dm1)), n_between_0p1_1p9=int(((occ > 0.1) & (occ < 1.9)).sum()),
                                    natural_occupations=[round(float(x), 6) for x in occ])
        P.save()
        log(f"1-RDM trace {np.trace(dm1):.8f}; {P.d['stages']['rdm']['n_between_0p1_1p9']} open orbitals")
    P.d["status"] = "ladder_complete_replay_pending"; P.save()
    log("ladder complete")


if __name__ == "__main__":
    main()
