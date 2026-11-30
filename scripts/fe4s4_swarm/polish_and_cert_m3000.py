"""Zero-noise M=3000 completion (1 half-sweep 2-site 18->0 -> 4 sweeps low-RAM 1-site polish) + fresh replay + 2-RDM.

Reads intact `helios_frag4_12_34_m2000_m3000` M=3000 checkpoint (center=18, backward) read-only into
`--run-dir`. Sweep 0 finishes 18->0 at M=3000 zero-noise (already verified to fit cleanly in RAM and
reach -327.239825 Eh), then `twosite_to_onesite=1` switches cleanly at center=0 into low-memory 1-site
M=3000 polish for sweeps 1..n_sweeps-1 (avoiding the 2-site center-bond OOM), followed by independent
fresh-process `fe4s4_replay.py` and exact 2-RDM `fe4s4_spin_check.py`.
"""
from __future__ import annotations

import argparse
import gc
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
from fe4s4_dmrg_worker import load_rotated, make_driver, sha256, sweep_records  # noqa: E402


def peak_rss_gib() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 ** 2)


def log(*args):
    print(time.strftime("%Y-%m-%dT%H:%M:%S"), "[M3000-POLISH]", *args, flush=True)


def save_json(path: Path, obj: dict):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-dir", required=True, type=Path)
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--loc-basis", type=Path, default=REPO / "research/4fe4s/prerun/results/localized_basis.npz")
    ap.add_argument("--run-basis", type=Path, default=REPO / "results/fe4s4_p2_p3_20261007T025837Z/p2_split_no_basis.npz")
    ap.add_argument("--n-sweeps", type=int, default=5, help="Total sweeps: 1 two-site (18->0) + (n_sweeps-1) one-site")
    ap.add_argument("--threads", type=int, default=18)
    ap.add_argument("--stack-gib", type=float, default=28.0)
    args = ap.parse_args()

    src_dir = args.src_dir.resolve()
    run_dir = args.run_dir.resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "scratch").mkdir(parents=True, exist_ok=True)

    prog_path = run_dir / "progress.json"
    log("copying intact M=3000 MPS files (read-only on source):", src_dir)
    for pat in ("*mps_info.bin", "F.MPS.KET.*", "F.MPS.INFO.KET.*"):
        for fp in sorted((src_dir / "scratch").glob(pat)):
            shutil.copy2(fp, run_dir / "scratch" / fp.name)

    P = json.loads((src_dir / "progress.json").read_text(encoding="utf-8"))
    ham = dict(P["stages"]["hamiltonian"])
    rot = run_dir / Path(ham["rotated_fcidump"]).name
    shutil.copy2(ham["rotated_fcidump"], rot)
    assert sha256(str(rot)) == ham["rotated_sha256"], "Rotated FCIDUMP SHA mismatch!"
    ham["rotated_fcidump"] = str(rot)
    P["stages"]["hamiltonian"] = ham
    P["polish_source_dir"] = str(src_dir)
    P["polish_started_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    P["threads"] = args.threads
    P["stack_gib"] = args.stack_gib
    P["pid"] = os.getpid()
    P["status"] = "running_M3000_twosite_to_onesite"
    save_json(prog_path, P)

    h1, g2, ecore = load_rotated(str(rot))
    idx = P["order"]
    inv = np.argsort(idx)

    drv = make_driver(str(run_dir), args.threads, args.stack_gib)
    mpo = drv.get_qc_mpo(h1e=h1[np.ix_(idx, idx)], g2e=g2[np.ix_(idx, idx, idx, idx)], ecore=ecore, iprint=0)
    ket = drv.load_mps(tag="KET")
    log(f"loaded KET (no adjust_mps): dot={ket.dot} center={ket.center} form={ket.canonical_form} M={ket.info.bond_dim}")

    t_p = time.time()
    ns = args.n_sweeps
    e1 = drv.dmrg(
        mpo, ket,
        n_sweeps=ns,
        bond_dims=[3000] * ns,
        noises=[0.0] * ns,
        thrds=[1e-8] + [1e-9] * (ns - 1),
        twosite_to_onesite=1,
        tol=0.0,
        cached_contraction=False,
        iprint=2,
        forward=False,
    )
    ket_1s = drv.copy_mps(ket, tag="KET_1SITE_M3000")
    norm_post = float(drv.expectation(ket_1s, drv.get_identity_mpo(), ket_1s))
    e_post_ray = float(drv.expectation(ket_1s, mpo, ket_1s) / norm_post)
    sw = sweep_records(drv)
    polish_rec = dict(
        M=3000,
        sweeps=ns,
        energy=float(e1),
        wall_s=time.time() - t_p,
        post_polish_1site_rayleigh=e_post_ray,
        post_polish_norm=norm_post,
        peak_rss_gib=peak_rss_gib(),
        **sw,
    )
    # Record the completed 2-site sweep 0 in ladder if M=3000 not yet present
    if not any(int(s["M"]) == 3000 for s in P.get("ladder", [])):
        P["ladder"].append(dict(
            M=3000,
            sweeps=1,
            energy=float(sw["energies"][0]) if sw.get("energies") else float(e1),
            discarded_weights=[float(sw["discarded_weights"][0])] if sw.get("discarded_weights") else [],
            wall_s=time.time() - t_p,
            peak_rss_gib=peak_rss_gib(),
            note="Zero-noise sweep 0 (18->0) from intact M=3000 sweep-1 checkpoint before twosite_to_onesite=1 polish",
        ))
    P["stages"]["polish"] = polish_rec
    P["peak_rss_gib"] = max(float(P.get("peak_rss_gib", 0.0)), peak_rss_gib())

    dm1 = np.asarray(drv.get_1pdm(ket))[np.ix_(inv, inv)]
    occ = np.sort(np.linalg.eigvalsh(dm1))[::-1]
    np.savez(run_dir / "rdm1_M3000.npz", dm1=dm1, nat_occ=occ)
    np.savez(run_dir / "rdm1_localized.npz", dm1=dm1, nat_occ=occ)
    P["stages"]["rdm"] = dict(
        trace=float(np.trace(dm1)),
        n_between_0p1_1p9=int(((occ > 0.1) & (occ < 1.9)).sum()),
        natural_occupations=[round(float(x), 6) for x in occ],
    )
    P["status"] = "ladder_complete_replay_pending"
    save_json(prog_path, P)
    log(f"POLISH DONE: E={e1:.10f} post_ray={e_post_ray:.10f} norm={norm_post:.15f} rss={peak_rss_gib():.1f}GiB")

    del ket_1s, ket, mpo, drv
    gc.collect()

    py = sys.executable
    srv = REPO / "scripts/server"
    log("launching independent fresh-process replay (fe4s4_replay.py)...")
    subprocess.run(
        [py, str(srv / "fe4s4_replay.py"), "--run-dir", str(run_dir),
         "--threads", str(args.threads), "--stack-gib", str(args.stack_gib)],
        check=True,
    )
    rep = json.loads((run_dir / "replay.json").read_text(encoding="utf-8"))
    save_json(run_dir / "replay_M3000.json", rep)
    log(f"REPLAY DONE: E={rep['replay_energy']:.10f} delta_eh={rep['delta_eh']:.2e} norm={rep['norm']}")

    spin_dir = run_dir / "spin_M3000"
    log("launching independent fresh-process 2-RDM spin check (fe4s4_spin_check.py)...")
    subprocess.run(
        [py, str(srv / "fe4s4_spin_check.py"),
         "--source-run", str(run_dir),
         "--out-dir", str(spin_dir),
         "--sites", str(args.loc_basis),
         "--run-basis", str(args.run_basis),
         "--threads", str(args.threads),
         "--stack-gib", str(args.stack_gib)],
        check=True,
    )
    spin = json.loads((spin_dir / "spin_check.json").read_text(encoding="utf-8"))

    P = json.loads(prog_path.read_text(encoding="utf-8"))
    P.setdefault("milestones", {})["3000"] = dict(
        replayed=abs(rep["delta_eh"]) < 1e-8,
        replay_energy=rep["replay_energy"],
        replay_delta_eh=rep["delta_eh"],
        post_polish_1site_rayleigh=e_post_ray,
        total_S2=spin["total_S2"],
        ferromagnetic_pairs=spin["ferromagnetic_pairs"],
        fe_fe_SS=spin["fe_fe_SS"],
        local_spin=spin["local_spin"],
        site_charge=spin["site_charge"],
    )
    save_json(prog_path, P)
    log(f"M=3000 COMPLETE: E_replay={rep['replay_energy']:.10f} <S^2>={spin['total_S2']:.2e} ferro={spin['ferromagnetic_pairs']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
