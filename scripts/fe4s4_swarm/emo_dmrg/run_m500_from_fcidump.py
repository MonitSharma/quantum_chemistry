"""Turnkey SU(2) DMRG runner for promoting a verified bipartite-EMO FCIDUMP to M=500 / M=1000.

Features:
  - Hard SHA-256 verification of input FCIDUMP.
  - Strictly enforces --max-rss-gib (live VmRSS / ru_maxrss monitor thread) and --timebox-s.
  - Saves MPS checkpoint cleanly (does NOT delete scratch/).
  - Runs exact Rayleigh quotient verification, <S^2>=0 check, S_red/S_phys bipartite entropy profiles.
  - Optionally performs a fresh-process replay check (--verify-replay) verifying |dE| < 1e-12 Eh.
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
from pyscf import ao2mo
from pyscf.tools import fcidump

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bipartite_emo_dmrg as be  # noqa: E402
import branch_benchmark as bb  # noqa: E402


def current_vmrss_gib() -> float:
    try:
        with open("/proc/self/status", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / (1024.0 ** 2)
    except OSError:
        pass
    return be.peak_rss_gib()


def start_watchdog(max_rss_gib: float, deadline: float, out_json: Path, stop_flag: dict):
    def watch():
        while not stop_flag["done"]:
            rss = current_vmrss_gib()
            if rss > max_rss_gib:
                be.log(f"WATCHDOG HARD RSS CAP HIT: VmRSS={rss:.2f} GiB > {max_rss_gib:.2f} GiB; aborting cleanly.")
                stop_flag["reason"] = f"rss_cap_exceeded:{rss:.2f}GiB"
                os._exit(42)
            if time.time() > deadline + 120:
                be.log("WATCHDOG HARD TIMEBOX HIT; aborting cleanly.")
                stop_flag["reason"] = "timebox_hard_exceeded"
                os._exit(43)
            time.sleep(5.0)

    t = threading.Thread(target=watch, daemon=True)
    t.start()
    return t


def run_replay_only(fcidump_path: Path, expect_sha: str, work_dir: Path, threads: int, stack_gib: float, order: str) -> dict:
    t0 = time.time()
    digest = be.sha256(fcidump_path)
    assert digest == expect_sha
    d = fcidump.read(str(fcidump_path), verbose=0)
    h1 = np.asarray(d["H1"], dtype=np.float64)
    g2 = ao2mo.restore(1, d["H2"], be.NORB)
    ecore = float(d["ECORE"])
    if order == "order_12_34":
        idx = be.ORDER_12_34
        h1 = h1[np.ix_(idx, idx)].copy()
        g2 = g2[np.ix_(idx, idx, idx, idx)].copy()
    drv = be.make_driver(work_dir, threads, stack_gib)
    mpo = drv.get_qc_mpo(h1e=h1, g2e=g2, ecore=ecore, iprint=0)
    ket = drv.load_mps(tag="KET")
    norm = float(drv.expectation(ket, drv.get_identity_mpo(), ket))
    e_rep = float(drv.expectation(ket, mpo, ket) / norm)
    s2 = be.verify_exact_spin_s2(drv, ket, work_dir)
    ent = bb.compute_phys_ent_from_ket(drv, ket)
    return dict(
        replay_energy=e_rep,
        norm=norm,
        total_S2=s2,
        fcidump_sha256=digest,
        S_red_max=ent["S_red_max"],
        S_phys_max=ent["S_phys_max"],
        S_phys_mid=ent["S_phys_mid"],
        S_phys_sum=ent["S_phys_sum"],
        wall_s=time.time() - t0,
        peak_rss_gib=be.peak_rss_gib(),
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fcidump", type=Path, required=True)
    ap.add_argument("--expect-sha256", required=True)
    ap.add_argument("--basis-npz", type=Path, default=None)
    ap.add_argument("--loc-basis", type=Path, default=Path("/home/hclau/quantum_chemistry_main/research/4fe4s/prerun/results/localized_basis.npz"))
    ap.add_argument("--work-dir", type=Path, required=True)
    ap.add_argument("--out-json", type=Path, required=True)
    ap.add_argument("--ladder", default="250:4,500:6", help="Comma-separated M:sweeps")
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--stack-gib", type=float, default=14.0)
    ap.add_argument("--max-rss-gib", type=float, default=24.0)
    ap.add_argument("--timebox-s", type=float, default=4500.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--order", choices=["identity", "order_12_34"], default="identity")
    ap.add_argument("--replay-only", action="store_true")
    ap.add_argument("--verify-replay", action="store_true")
    args = ap.parse_args()

    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)

    if args.replay_only:
        rep = run_replay_only(args.fcidump, args.expect_sha256, work, args.threads, args.stack_gib, args.order)
        print(json.dumps(rep, indent=2), flush=True)
        return 0

    t0 = time.time()
    deadline = t0 + args.timebox_s
    stop_flag = {"done": False, "reason": None}
    start_watchdog(args.max_rss_gib, deadline, args.out_json, stop_flag)

    digest = be.sha256(args.fcidump)
    assert digest == args.expect_sha256, f"FCIDUMP SHA mismatch: {digest} != {args.expect_sha256}"

    d = fcidump.read(str(args.fcidump), verbose=0)
    assert d["NORB"] == be.NORB and d["NELEC"] == be.NELEC and d["MS2"] == 0
    h1 = np.asarray(d["H1"], dtype=np.float64)
    g2 = ao2mo.restore(1, d["H2"], be.NORB)
    ecore = float(d["ECORE"])
    if args.order == "order_12_34":
        idx = be.ORDER_12_34
        h1 = h1[np.ix_(idx, idx)].copy()
        g2 = g2[np.ix_(idx, idx, idx, idx)].copy()

    loc_info = None
    if args.basis_npz is not None and args.basis_npz.exists():
        loc = np.load(args.loc_basis)
        U = np.load(args.basis_npz)["U_chain"].astype(np.float64)
        loc_info = be.compute_locality_metrics(U, loc["u"].astype(np.float64), loc["site_labels"].astype(np.int64), g2)

    be.log(f"START ladder={args.ladder} fcidump={args.fcidump.name} sha={digest[:12]} "
           f"threads={args.threads} stack={args.stack_gib}G max_rss={args.max_rss_gib}G timebox={args.timebox_s}s")

    drv = be.make_driver(work, args.threads, args.stack_gib)
    mpo = drv.get_qc_mpo(h1e=h1, g2e=g2, ecore=ecore, iprint=0)
    drv.bw.b.Random.rand_seed(args.seed)

    stages = [tuple(int(x) for x in s.split(":")) for s in args.ladder.split(",")]
    ket = None
    forward = None
    records = []
    status = "running"

    def save_state():
        be.save_json(
            args.out_json,
            dict(
                status=status,
                host=os.uname().nodename,
                pid=os.getpid(),
                fcidump=str(args.fcidump),
                fcidump_sha256=digest,
                order=args.order,
                threads=args.threads,
                stack_gib=args.stack_gib,
                max_rss_gib=args.max_rss_gib,
                timebox_s=args.timebox_s,
                seed=args.seed,
                locality=loc_info,
                records=records,
                peak_rss_gib=be.peak_rss_gib(),
                current_vmrss_gib=current_vmrss_gib(),
                wall_s=time.time() - t0,
                updated_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            ),
        )

    save_state()
    for M, ns in stages:
        if ket is None:
            ket = drv.get_random_mps(tag="KET", bond_dim=M, nroots=1, occs=None)
            noises = ([1e-3] * 2 + [1e-4] * 2 + [1e-5] * 2 + [0.0, 0.0])[-ns:]
            thrds = [1e-7] * max(1, ns - 2) + [1e-8, 1e-9][-min(2, ns):]
            if len(thrds) < ns:
                thrds = [1e-7] * ns
        else:
            noises = ([1e-5] * max(0, ns - 3) + [1e-6, 0.0, 0.0])[-ns:]
            thrds = [1e-8] * max(1, ns - 1) + [1e-9]

        # Run sweep-by-sweep so timebox/RSS is checked cleanly after EVERY sweep!
        sw_records = []
        stage_t0 = time.time()
        e_last = None
        for sw_i in range(ns):
            if time.time() > deadline:
                be.log(f"TIMEBOX reached before M={M} sw={sw_i}; stopping cleanly.")
                status = "stopped_timebox"
                break
            t_sw = time.time()
            e_sw = float(
                drv.dmrg(
                    mpo, ket, n_sweeps=1, bond_dims=[M],
                    noises=[noises[sw_i]], thrds=[thrds[sw_i]],
                    iprint=0, forward=forward,
                )
            )
            forward = None
            b = drv._dmrg
            dw = float(b.discarded_weights[-1]) if len(b.discarded_weights) else float("nan")
            rss_now = current_vmrss_gib()
            rss_pk = be.peak_rss_gib()
            be.log(f"  [M={M} sw={sw_i+1}/{ns}] E={e_sw:.10f} dw={dw:.2e} noise={noises[sw_i]:.0e} "
                   f"wall={time.time()-t_sw:.1f}s vm={rss_now:.2f}GiB peak={rss_pk:.2f}GiB")
            sw_records.append(dict(sw=sw_i + 1, energy=e_sw, dw=dw, noise=noises[sw_i], thrd=thrds[sw_i],
                                   wall_s=time.time() - t_sw, vmrss_gib=rss_now, peak_rss_gib=rss_pk))
            e_last = e_sw

        if not sw_records:
            break

        norm = float(drv.expectation(ket, drv.get_identity_mpo(), ket))
        e_ray = float(drv.expectation(ket, mpo, ket) / norm)
        ent = bb.compute_phys_ent_from_ket(drv, ket)
        s2 = be.verify_exact_spin_s2(drv, ket, work)
        be.log(
            f"STAGE M={M} DONE ({len(sw_records)}/{ns} sw, {time.time()-stage_t0:.1f}s): "
            f"E_sw={e_last:.10f} E_ray={e_ray:.10f} S_red_max={ent['S_red_max']:.4f} "
            f"S_phys_max={ent['S_phys_max']:.4f} S_mid={ent['S_phys_mid']:.4f} peak={be.peak_rss_gib():.2f}GiB"
        )
        records.append(dict(
            M=M, sweeps_done=len(sw_records), sweeps_target=ns,
            energy_last_sweep=e_last, e_rayleigh=e_ray, norm=norm, total_S2=s2,
            last_dw=sw_records[-1]["dw"], entanglement=ent, sweeps=sw_records,
            wall_s=time.time() - stage_t0, peak_rss_gib=be.peak_rss_gib(),
        ))
        save_state()
        if status == "stopped_timebox":
            break

    del ket, mpo, drv
    gc.collect()
    stop_flag["done"] = True

    if status == "running":
        status = "completed"
    save_state()

    if args.verify_replay and records:
        be.log("Running fresh-process independent replay verification...")
        proc = subprocess.run(
            [
                sys.executable, str(Path(__file__).resolve()),
                "--replay-only",
                "--fcidump", str(args.fcidump),
                "--expect-sha256", args.expect_sha256,
                "--work-dir", str(work),
                "--out-json", str(args.out_json),
                "--threads", str(args.threads),
                "--stack-gib", str(args.stack_gib),
                "--order", args.order,
            ],
            capture_output=True, text=True, check=True,
        )
        rep = json.loads(proc.stdout)
        rep["delta_vs_e_rayleigh_eh"] = rep["replay_energy"] - records[-1]["e_rayleigh"]
        rep["pass_1e12"] = bool(abs(rep["delta_vs_e_rayleigh_eh"]) < 1e-12)
        be.save_json(work / "replay_verify.json", rep)
        d = json.loads(args.out_json.read_text(encoding="utf-8"))
        d["replay_verify"] = rep
        be.save_json(args.out_json, d)
        be.log(f"REPLAY VERIFIED: E_rep={rep['replay_energy']:.10f}, dE={rep['delta_vs_e_rayleigh_eh']:.2e} Eh, pass={rep['pass_1e12']}")

    be.log(f"EXIT status={status} total_wall={time.time()-t0:.1f}s peak_rss={be.peak_rss_gib():.2f}GiB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
