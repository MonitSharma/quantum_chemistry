"""Milestone 2a: Gate G2 — Extend P2b split-localized natural orbitals SU(2) DMRG to M=2000 and M=3000.

Preserves the original P2b M=1000 checkpoint untouched by copying into `--run-dir`.
At each target M (2000, optionally 3000):
- Runs 2-site SU(2) DMRG sweeps, retains pre-polish 2-site MPS (`KET_2SITE_M<M>`) and evaluates
  its exact Rayleigh energy `<psi_2s|H|psi_2s>/<psi_2s|psi_2s>` to audit the 2-site -> 1-site transition.
- Runs 4 sweeps of zero-noise 1-site polish (`KET`), saves `KET_1SITE_M<M>`, computes 1-RDM.
- Launches an independent fresh subprocess for Rayleigh replay (`fe4s4_replay.py`) and 2-RDM spin check
  (`fe4s4_spin_check.py`) at EACH target M so M=2000 is fully certified before M=3000 begins.
- Computes Gate G2 two-orbital-set discarded-weight linear extrapolation against Lane A (ER-localized).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(os.environ.get("QCHEM_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
sys.path.insert(0, str(REPO / "scripts/server"))
from fe4s4_dmrg_worker import NORB, NELEC, load_rotated, make_driver, sha256, sweep_records, schedule  # noqa: E402


def peak_rss_gib() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 ** 2)


def log(*args):
    print(time.strftime("%Y-%m-%dT%H:%M:%S"), "[P2b-G2]", *args, flush=True)


def save_json(path: Path, obj: dict):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def prepare_copy(src_run: Path, run_dir: Path, resume_from_dir: Path | None = None) -> dict:
    prog_path = run_dir / "progress.json"
    if prog_path.exists():
        log("resuming existing extension dir:", run_dir)
        return json.loads(prog_path.read_text(encoding="utf-8"))
    if resume_from_dir is not None:
        log("seeding fresh resume dir from mid-sweep checkpoint:", resume_from_dir)
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "scratch").mkdir(parents=True, exist_ok=True)
        for pat in ("*mps_info.bin", "F.MPS.KET.*", "F.MPS.INFO.KET.*"):
            for fp in sorted((resume_from_dir / "scratch").glob(pat)):
                shutil.copy2(fp, run_dir / "scratch" / fp.name)
        P = json.loads((resume_from_dir / "progress.json").read_text(encoding="utf-8"))
        ham = dict(P["stages"]["hamiltonian"])
        rot = run_dir / Path(ham["rotated_fcidump"]).name
        shutil.copy2(ham["rotated_fcidump"], rot)
        assert sha256(str(rot)) == ham["rotated_sha256"]
        ham["rotated_fcidump"] = str(rot)
        P["stages"]["hamiltonian"] = ham
        P["resumed_from_dir"] = str(resume_from_dir)
        P["resumed_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        P["status"] = "mid_sweep_resume_prepared"
        save_json(prog_path, P)
        return P
    S = json.loads((src_run / "progress.json").read_text(encoding="utf-8"))
    assert S.get("status") == "replayed", f"Source run not replayed: {S.get('status')}"
    run_dir.mkdir(parents=True, exist_ok=True)
    log("copying source scratch (read-only on source):", src_run)
    shutil.copytree(src_run / "scratch", run_dir / "scratch")
    ham = dict(S["stages"]["hamiltonian"])
    rot = run_dir / Path(ham["rotated_fcidump"]).name
    shutil.copy2(ham["rotated_fcidump"], rot)
    assert sha256(str(rot)) == ham["rotated_sha256"]
    ham["rotated_fcidump"] = str(rot)
    replay = json.loads((src_run / "replay.json").read_text(encoding="utf-8"))
    P = {k: v for k, v in S.items() if k not in ("stages", "status")}
    P["stages"] = {"hamiltonian": ham}
    P["previous_final"] = {
        "polish": S["stages"].get("polish"),
        "rdm": S["stages"].get("rdm"),
        "replay": replay,
    }
    P["milestones"] = {}
    P["extended_from"] = str(src_run)
    P["extended_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    P["status"] = "extension_prepared"
    save_json(prog_path, P)
    log(f"prepared copy; existing ladder M = {[s['M'] for s in P['ladder']]}")
    return P


def run_fresh_replay_and_spin(run_dir: Path, M: int, threads: int, stack_gib: float,
                              loc_basis: Path, run_basis: Path) -> tuple[dict, dict]:
    py = sys.executable
    srv = REPO / "scripts/server"
    # Fresh-process replay
    log(f"M={M}: launching fresh-process replay...")
    subprocess.run(
        [py, str(srv / "fe4s4_replay.py"), "--run-dir", str(run_dir),
         "--threads", str(threads), "--stack-gib", str(stack_gib)],
        check=True,
    )
    rep = json.loads((run_dir / "replay.json").read_text(encoding="utf-8"))
    save_json(run_dir / f"replay_M{M}.json", rep)

    # Fresh-process 2-RDM spin check
    spin_dir = run_dir / f"spin_M{M}"
    log(f"M={M}: launching fresh-process 2-RDM spin check...")
    subprocess.run(
        [py, str(srv / "fe4s4_spin_check.py"),
         "--source-run", str(run_dir),
         "--out-dir", str(spin_dir),
         "--sites", str(loc_basis),
         "--run-basis", str(run_basis),
         "--threads", str(threads),
         "--stack-gib", str(stack_gib)],
        check=True,
    )
    spin = json.loads((spin_dir / "spin_check.json").read_text(encoding="utf-8"))
    return rep, spin


def gate_g2_summary(P: dict) -> dict:
    # Lane A (ER-localized) historical ladder points from results/server_campaigns_20261008
    lane_a = [
        (500, -327.22037214843544, 0.00027006297239997576),
        (1000, -327.2304814527998, 0.0001517517338738218),
        (2000, -327.2370068218701, 7.991731409700086e-05),
        (3000, -327.2396068264583, 5.504563125667851e-05),
    ]
    p2b = [
        (int(s["M"]), float(s["energy"]), float(s["discarded_weights"][-1]))
        for s in P["ladder"]
        if int(s["M"]) >= 500 and s.get("discarded_weights")
    ]

    def lin_extrap(pts):
        if len(pts) < 2:
            return None
        dw = np.array([p[2] for p in pts], dtype=float)
        en = np.array([p[1] for p in pts], dtype=float)
        slope, intercept = np.polyfit(dw, en, 1)
        return dict(n_pts=len(pts), Ms=[p[0] for p in pts], slope=float(slope),
                    extrap_eh=float(intercept), last_M=pts[-1][0], last_E=pts[-1][1], last_dw=pts[-1][2])

    la_all = lin_extrap(lane_a)
    la_last3 = lin_extrap(lane_a[-3:])
    p2b_all = lin_extrap(p2b)
    p2b_last3 = lin_extrap(p2b[-3:]) if len(p2b) >= 3 else None

    diff_all_mEh = None
    if la_all and p2b_all:
        diff_all_mEh = 1e3 * (p2b_all["extrap_eh"] - la_all["extrap_eh"])
    diff_last3_mEh = None
    if la_last3 and p2b_last3:
        diff_last3_mEh = 1e3 * (p2b_last3["extrap_eh"] - la_last3["extrap_eh"])

    return dict(
        lane_a_all4=la_all,
        lane_a_last3=la_last3,
        p2b_all=p2b_all,
        p2b_last3=p2b_last3,
        diff_all_mEh=diff_all_mEh,
        diff_last3_mEh=diff_last3_mEh,
        g2_within_2mEh_all=(abs(diff_all_mEh) < 2.0) if diff_all_mEh is not None else False,
        g2_within_2mEh_last3=(abs(diff_last3_mEh) < 2.0) if diff_last3_mEh is not None else False,
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-run", type=Path,
                    default=REPO / "results/fe4s4_ext_p2b_20261008T045424Z/p2b_split_no_12_34")
    ap.add_argument("--resume-from-dir", type=Path, default=None,
                    help="Optional interrupted extension dir to seed a fresh resume dir from intact F.MPS.KET.*")
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--loc-basis", type=Path,
                    default=REPO / "research/4fe4s/prerun/results/localized_basis.npz")
    ap.add_argument("--run-basis", type=Path,
                    default=REPO / "results/fe4s4_p2_p3_20261007T025837Z/p2_split_no_basis.npz")
    ap.add_argument("--targets", default="2000:6", help="Comma-separated M:sweeps stages, e.g. 2000:6 or 2000:6,3000:6")
    ap.add_argument("--noises-override", default="", help="Optional comma-separated noise schedule for the first pending stage")
    ap.add_argument("--resume-direction", choices=["forward", "backward"], default="forward",
                    help="Sweep direction when resuming a 2-site MPS from the middle of a sweep")
    ap.add_argument("--midmem-noise", action="store_true", help="Enable block2 midmem_noise=True to reduce peak RSS")
    ap.add_argument("--no-cached-contraction", action="store_true",
                    help="Set block2 cached_contraction=False to cut operator heap Hmem (~139 GB -> ~50 GB)")
    ap.add_argument("--iprint", type=int, default=1, help="block2 dmrg verbosity (1=per-sweep, 2=per-site)")
    ap.add_argument("--threads", type=int, default=28)
    ap.add_argument("--stack-gib", type=float, default=80.0)
    ap.add_argument("--max-rss-gib", type=float, default=220.0)
    args = ap.parse_args()

    run_dir = args.run_dir.resolve()
    resume_src = args.resume_from_dir.resolve() if args.resume_from_dir is not None else None
    P = prepare_copy(args.source_run.resolve(), run_dir, resume_from_dir=resume_src)
    prog_path = run_dir / "progress.json"
    ham = P["stages"]["hamiltonian"]
    rot = ham["rotated_fcidump"]
    assert sha256(rot) == ham["rotated_sha256"]
    h1, g2, ecore = load_rotated(rot)
    idx = P["order"]
    inv = np.argsort(idx)

    stages = [(int(m), int(s)) for m, s in (x.split(":") for x in args.targets.split(","))]
    noises_override = [float(x) for x in args.noises_override.split(",") if x.strip()] if args.noises_override else None

    for stage_idx, (M, ns) in enumerate(stages):
        done_ms = {int(s["M"]) for s in P["ladder"]}
        if M in done_ms and str(M) in P.get("milestones", {}) and P["milestones"][str(M)].get("replayed"):
            log(f"M={M} already completed & replayed; skipping")
            continue

        last_m = max(done_ms)
        prev_rss = float(P.get("peak_rss_gib", 48.0))
        proj = prev_rss * (M / last_m) ** 2
        if proj > args.max_rss_gib:
            log(f"MEMORY GATE: M={M} projected {proj:.1f} GiB > limit {args.max_rss_gib} GiB; stopping")
            P["memory_gate"] = dict(stopped_before_M=M, projected_rss_gib=proj, limit=args.max_rss_gib)
            save_json(prog_path, P)
            break

        P["threads"] = args.threads
        P["stack_gib"] = args.stack_gib
        P["pid"] = os.getpid()
        P["status"] = f"running_M{M}"
        save_json(prog_path, P)

        drv = make_driver(str(run_dir), args.threads, args.stack_gib)
        mpo = drv.get_qc_mpo(h1e=h1[np.ix_(idx, idx)], g2e=g2[np.ix_(idx, idx, idx, idx)], ecore=ecore, iprint=0)
        ket = drv.load_mps(tag="KET")
        forward = None
        if ket.dot == 1:
            ket, forward = drv.adjust_mps(ket, dot=2)
            log(f"adjusted 1-site MPS -> 2-site to start M={M}")
        elif 0 < ket.center < ket.n_sites - 2:
            # pyblock2 contract: do NOT call adjust_mps when restarting from the middle of a sweep
            forward = (args.resume_direction == "forward")
            log(f"mid-sweep resume (no adjust_mps): dot={ket.dot} center={ket.center} form={ket.canonical_form} bond_dim={ket.info.bond_dim} forward={forward}")
        else:
            ket, forward = drv.adjust_mps(ket, dot=2)
            log(f"resumed 2-site MPS at boundary: center={ket.center} form={ket.canonical_form} bond_dim={ket.info.bond_dim} forward={forward}")

        if M not in done_ms:
            stage_noises = noises_override if (noises_override is not None and stage_idx == 0) else schedule(ns, first=False)
            assert len(stage_noises) == ns, f"noises len {len(stage_noises)} != ns {ns}"
            t0 = time.time()
            e2 = drv.dmrg(
                mpo, ket, n_sweeps=ns, bond_dims=[M] * ns,
                noises=stage_noises,
                thrds=[1e-8] * (ns - 1) + [1e-9],
                midmem_noise=args.midmem_noise,
                cached_contraction=not args.no_cached_contraction,
                iprint=args.iprint, forward=forward,
            )
            rec = dict(
                M=M, sweeps=ns, energy=float(e2), wall_s=time.time() - t0,
                peak_rss_gib=peak_rss_gib(), **sweep_records(drv),
            )
            P["ladder"].append(rec)
            P["peak_rss_gib"] = max(float(P.get("peak_rss_gib", 0.0)), peak_rss_gib())
            save_json(prog_path, P)
            log(f"M={M} 2-site done: E={e2:.10f} dw={rec['discarded_weights'][-1]:.2e} wall={rec['wall_s']:.0f}s rss={rec['peak_rss_gib']:.1f}GiB")

        # Audit 2-site -> 1-site transition: evaluate exact expectation of pre-polish 2-site MPS
        t_2s = time.time()
        ket_2s = drv.copy_mps(ket, tag=f"KET_2SITE_M{M}")
        e_2s_ray = float(drv.expectation(ket_2s, mpo, ket_2s) / drv.expectation(ket_2s, drv.get_identity_mpo(), ket_2s))
        log(f"M={M} pre-polish 2-site Rayleigh E={e_2s_ray:.10f} ({time.time() - t_2s:.1f}s)")

        # Zero-noise 1-site polish
        t_p = time.time()
        e1 = drv.dmrg(
            mpo, ket, n_sweeps=4, bond_dims=[M] * 4, noises=[0.0] * 4,
            thrds=[1e-9] * 4, twosite_to_onesite=1, tol=0.0,
            cached_contraction=not args.no_cached_contraction, iprint=0,
        )
        ket_1s = drv.copy_mps(ket, tag=f"KET_1SITE_M{M}")
        e_1s_ray = float(drv.expectation(ket_1s, mpo, ket_1s) / drv.expectation(ket_1s, drv.get_identity_mpo(), ket_1s))
        polish_rec = dict(
            M=M, energy=float(e1), wall_s=time.time() - t_p,
            pre_polish_2site_rayleigh=e_2s_ray,
            post_polish_1site_rayleigh=e_1s_ray,
            transition_delta_mEh=1e3 * (e_1s_ray - e_2s_ray),
            **sweep_records(drv),
        )
        P["stages"]["polish"] = polish_rec
        P["peak_rss_gib"] = max(float(P.get("peak_rss_gib", 0.0)), peak_rss_gib())

        # 1-RDM
        dm1 = np.asarray(drv.get_1pdm(ket))[np.ix_(inv, inv)]
        occ = np.sort(np.linalg.eigvalsh(dm1))[::-1]
        np.savez(run_dir / f"rdm1_M{M}.npz", dm1=dm1, nat_occ=occ)
        np.savez(run_dir / "rdm1_localized.npz", dm1=dm1, nat_occ=occ)
        P["stages"]["rdm"] = dict(
            trace=float(np.trace(dm1)),
            n_between_0p1_1p9=int(((occ > 0.1) & (occ < 1.9)).sum()),
            natural_occupations=[round(float(x), 6) for x in occ],
        )
        P["status"] = "ladder_complete_replay_pending"
        save_json(prog_path, P)
        log(f"M={M} polish done: E={e1:.10f}, 1s-2s delta={polish_rec['transition_delta_mEh']:+.4f} mEh")

        # Release block2 driver memory BEFORE spawning fresh-process replay & spin check!
        del ket_2s, ket_1s, ket, mpo, drv
        import gc
        gc.collect()

        rep, spin = run_fresh_replay_and_spin(
            run_dir, M, args.threads, args.stack_gib, args.loc_basis, args.run_basis
        )
        P = json.loads(prog_path.read_text(encoding="utf-8"))
        P.setdefault("milestones", {})[str(M)] = dict(
            replayed=abs(rep["delta_eh"]) < 1e-8,
            replay_energy=rep["replay_energy"],
            replay_delta_eh=rep["delta_eh"],
            pre_polish_2site_rayleigh=e_2s_ray,
            post_polish_1site_rayleigh=e_1s_ray,
            transition_delta_mEh=polish_rec["transition_delta_mEh"],
            total_S2=spin["total_S2"],
            ferromagnetic_pairs=spin["ferromagnetic_pairs"],
            fe_fe_SS=spin["fe_fe_SS"],
            local_spin=spin["local_spin"],
            site_charge=spin["site_charge"],
        )
        P["gate_g2"] = gate_g2_summary(P)
        save_json(prog_path, P)
        save_json(run_dir / "GATE_G2_SUMMARY.json", P["gate_g2"])
        log(f"M={M} COMPLETE: E_replay={rep['replay_energy']:.10f} <S^2>={spin['total_S2']:.2e} ferro={spin['ferromagnetic_pairs']}")

    log("all requested targets complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
