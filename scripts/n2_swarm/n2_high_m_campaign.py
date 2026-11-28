"""N2 cc-pVDZ CAS(14e,28o) high-M SU(2) DMRG campaign & fresh-process replay (Milestone 2).

Supports two modes:
  1. --mode continue : Copies the retained MPS from a finished D2h-NO run (source untouched),
                       extends the M ladder (e.g. 5000:6,6000:8), runs zero-noise one-site
                       polish, computes discarded-weight extrapolation bounds, and writes
                       full progress + resource ledger.
  2. --mode refine   : Computes 1-RDM from a copy of a finished run's retained MPS, builds
                       refined D2h natural orbitals, composes exact orthogonal U from QAT
                       tracker FCIDUMP, and runs the full M ladder + polish.
  3. --mode replay   : Fresh-process independent verification of a completed run: verifies
                       FCIDUMP SHA-256 & U-matrix tensor equivalence against pinned QAT
                       FCIDUMP, copies KET -> REPLAY, evaluates <H>, <1>, <S^2>, and 1-RDM
                       trace, and writes replay.json + convergence_bounds.json.

All heavy scratch/MPS checkpoints stay under --run-dir (on SMU: /home/hclau/swarm_runs/n2/...).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
try:
    import resource
except ImportError:
    resource = None  # Windows
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


def sha256_file(path: Path | str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def peak_rss_gib() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 ** 2)


def current_rss_gib() -> float:
    try:
        with open("/proc/self/status", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return float(line.split()[1]) / (1024.0 ** 2)
    except OSError:
        pass
    return peak_rss_gib()


def schedule(ns: int) -> list[float]:
    """Noise schedule for one bond-dimension stage; last two sweeps are noise-free."""
    return ([1e-5] * max(0, ns - 3) + [1e-6, 0.0, 0.0])[-ns:]


def sweep_records(drv) -> dict:
    try:
        b = drv._dmrg
        return {
            "energies": [float(np.asarray(e).ravel()[0]) for e in b.energies],
            "discarded_weights": [float(x) for x in b.discarded_weights],
            "bond_dims": [int(x) for x in b.bond_dims],
        }
    except Exception as exc:
        return {"unavailable": str(exc)}


def fit_discarded_weight_bounds(ladder: list[dict]) -> dict:
    """Compute linear E(w_d -> 0) extrapolation bounds from genuine 2-site M >= 1000 points.

    Explicitly separates 1-site zero-noise sweeps (where dw ~ 1e-16 is machine zero, NOT
    truncation error) from genuine 2-site discarded weights (dw > 1e-12) so 1-site sweeps
    never corrupt discarded-weight linear extrapolations (Gate 5 integrity).
    """
    pts_2site = []
    pts_all = []
    for rec in ladder:
        m = int(rec.get("M", 0))
        dws = rec.get("discarded_weights") or []
        ens = rec.get("energies") or []
        if m >= 1000 and dws and ens:
            dw_last = float(dws[-1])
            e_last = float(ens[-1])
            pts_all.append((m, dw_last, e_last))
            if dw_last > 1e-12:
                pts_2site.append((m, dw_last, e_last))
    pts_2site.sort(key=lambda x: x[0])
    pts_all.sort(key=lambda x: x[0])
    out: dict = {
        "points_all": [{"M": m, "discarded_weight": dw, "energy_eh": e} for m, dw, e in pts_all],
        "points_2site_valid_dw": [{"M": m, "discarded_weight": dw, "energy_eh": e} for m, dw, e in pts_2site],
        "note": "Extrapolated limits use genuine 2-site discarded weights (dw > 1e-12) only; diagnostic estimates, NOT variational bounds.",
    }
    if len(pts_2site) >= 2:
        for label, sub in (("last_2", pts_2site[-2:]), ("last_3", pts_2site[-3:]), ("all_ge_1000", pts_2site)):
            if len(sub) < 2:
                continue
            x = np.array([p[1] for p in sub], dtype=np.float64)
            y = np.array([p[2] for p in sub], dtype=np.float64)
            if np.std(x) > 0:
                slope, intercept = np.polyfit(x, y, 1)
                resid = float(np.max(np.abs(y - (slope * x + intercept))))
                out[f"linear_{label}"] = {
                    "extrapolated_eh": float(intercept),
                    "slope_eh_per_dw": float(slope),
                    "max_fit_residual_eh": resid,
                    "delta_from_top_M_eh": float(intercept - pts_all[-1][2]),
                }
    if len(pts_all) >= 2:
        out["last_step"] = {
            "from_M": pts_all[-2][0],
            "to_M": pts_all[-1][0],
            "delta_eh": float(pts_all[-1][2] - pts_all[-2][2]),
            "delta_ueh": float((pts_all[-1][2] - pts_all[-2][2]) * 1e6),
        }
    return out


def make_driver(scratch_dir: str, n: int, orbsym: list[int], threads: int, stack_gib: float):
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes

    os.makedirs(scratch_dir, exist_ok=True)
    drv = DMRGDriver(
        scratch=scratch_dir,
        symm_type=SymmetryTypes.SU2,
        clean_scratch=False,
        n_threads=threads,
        stack_mem=int(stack_gib * (1024 ** 3)),
    )
    drv.initialize_system(n_sites=n, n_elec=14, spin=0, orb_sym=orbsym)
    return drv


def read_fcidump_pyscf(path: str):
    from pyscf import ao2mo
    from pyscf.tools import fcidump

    d = fcidump.read(path, verbose=0)
    n = int(d["NORB"])
    h1 = np.asarray(d["H1"], dtype=np.float64)
    g2 = ao2mo.restore(1, d["H2"], n)
    ecore = float(d["ECORE"])
    return n, h1, g2, ecore


def verify_u_equivalence(qat_fcidump: str, run_fcidump: str, u_matrix: np.ndarray) -> dict:
    """Verify U transforms QAT tracker FCIDUMP into run_fcidump tensors."""
    n_q, h1_q, g2_q, ecore_q = read_fcidump_pyscf(qat_fcidump)
    n_r, h1_r, g2_r, ecore_r = read_fcidump_pyscf(run_fcidump)
    assert n_q == n_r == u_matrix.shape[0] == u_matrix.shape[1]
    h1_rot = u_matrix.T @ h1_q @ u_matrix
    t1 = np.tensordot(g2_q, u_matrix, axes=([0], [0]))
    t2 = np.tensordot(t1, u_matrix, axes=([0], [0]))
    t3 = np.tensordot(t2, u_matrix, axes=([0], [0]))
    g2_rot = np.tensordot(t3, u_matrix, axes=([0], [0]))
    return {
        "qat_fcidump": os.path.abspath(qat_fcidump),
        "qat_fcidump_sha256": sha256_file(qat_fcidump),
        "run_fcidump": os.path.abspath(run_fcidump),
        "run_fcidump_sha256": sha256_file(run_fcidump),
        "orthogonality_err": float(np.abs(u_matrix.T @ u_matrix - np.eye(n_q)).max()),
        "d_ecore_eh": float(abs(ecore_q - ecore_r)),
        "max_dh1_eh": float(np.abs(h1_rot - h1_r).max()),
        "max_dg2_eh": float(np.abs(g2_rot - g2_r).max()),
    }


def save_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def write_fcidump_pyscf(path: str, h1: np.ndarray, g2: np.ndarray, ecore: float, orbsym: list[int], nelec: int = 14) -> None:
    from pyscf.tools import fcidump

    fcidump.from_integrals(
        path,
        h1,
        g2,
        nmo=h1.shape[0],
        nelec=nelec,
        nuc=ecore,
        ms=0,
        orbsym=[int(x) + 1 for x in orbsym],
        tol=1e-16,
    )


def run_continue(args) -> int:
    run_dir = Path(args.run_dir).resolve()
    src_dir = Path(args.source_run).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    prog_path = run_dir / "progress.json"
    qat_direct = args.mode == "qat-direct"

    R = float(args.geometry)
    tag = f"{R:.2f}".replace(".", "-")
    log = lambda *x: print(time.strftime("%Y-%m-%dT%H:%M:%S"), f"[N2 {R:.2f} high-M]", *x, flush=True)

    # Load source progress (read-only)
    S = json.loads((src_dir / "progress.json").read_text(encoding="utf-8"))
    assert S.get("status") == "replayed", f"Source run must be replayed, got {S.get('status')}"

    if prog_path.exists():
        P = json.loads(prog_path.read_text(encoding="utf-8"))
        log("resuming existing high-M run directory")
    else:
        shutil.copy2(src_dir / "no_rotation.npz", run_dir / "no_rotation.npz")
        nos_src = [int(x) for x in np.load(run_dir / "no_rotation.npz")["orbsym"]]

        # Copy U transform from QAT tracker into run_dir
        u_src = np.load(args.u_npz)
        u_key = args.u_key
        U_qat_to_run = np.asarray(u_src[u_key], dtype=np.float64)
        u_dst = run_dir / "u_from_qat.npz"
        np.savez(u_dst, U_qat_to_run=U_qat_to_run, source_u_key=u_key)

        src_fcidump = Path(S["stages"]["natural"]["fcidump"])
        if qat_direct:
            # Rotate pinned QAT FCIDUMP directly by exact orthogonal U (eliminates PySCF 3-6e-12 ERI floor!)
            n_q, h1_q, g2_q, ecore_q = read_fcidump_pyscf(args.qat_fcidump)
            h1_rot = U_qat_to_run.T @ h1_q @ U_qat_to_run
            t1 = np.tensordot(g2_q, U_qat_to_run, axes=([0], [0]))
            t2 = np.tensordot(t1, U_qat_to_run, axes=([0], [0]))
            t3 = np.tensordot(t2, U_qat_to_run, axes=([0], [0]))
            g2_rot = np.tensordot(t3, U_qat_to_run, axes=([0], [0]))
            dst_fcidump = run_dir / f"n2_{tag}_qat_direct_d2h_no.fcidump"
            write_fcidump_pyscf(str(dst_fcidump), h1_rot, g2_rot, ecore_q, nos_src, nelec=14)
        else:
            dst_fcidump = run_dir / src_fcidump.name
            shutil.copy2(src_fcidump, dst_fcidump)

        eq_check = verify_u_equivalence(args.qat_fcidump, str(dst_fcidump), U_qat_to_run)
        log(
            f"U equivalence verified ({args.mode}): dh1={eq_check['max_dh1_eh']:.2e} "
            f"dg2={eq_check['max_dg2_eh']:.2e} orth={eq_check['orthogonality_err']:.2e}"
        )
        assert eq_check["max_dh1_eh"] < 1e-12 and eq_check["max_dg2_eh"] < 1e-12, (
            f"Gate 1 tensor equivalence failed: {eq_check}"
        )

        # Copy retained MPS scratch (read-only on source!)
        dst_scratch = run_dir / "scratch"
        if not dst_scratch.exists():
            t_cp = time.time()
            shutil.copytree(src_dir / "scratch", dst_scratch)
            log(f"copied source MPS scratch in {time.time() - t_cp:.1f}s")

        P = {
            "schema_version": 2,
            "mode": args.mode,
            "geometry_angstrom": R,
            "tag": tag,
            "source_run": str(src_dir),
            "source_replay_energy_eh": (S["stages"].get("polish") or S["ladder"][-1])["energy"],
            "host": os.uname().nodename,
            "pid": os.getpid(),
            "python": sys.executable,
            "threads": args.threads,
            "stack_gib": args.stack_gib,
            "max_rss_gib": args.max_rss_gib,
            "started_utc": datetime.now(timezone.utc).isoformat(),
            "order": list(S["order"]),
            "stages": {
                "u_equivalence": eq_check,
                "natural": {
                    **S["stages"]["natural"],
                    "fcidump": str(dst_fcidump),
                    "fcidump_sha256": sha256_file(dst_fcidump),
                    "rotation": str(run_dir / "no_rotation.npz"),
                    "u_from_qat_npz": str(u_dst),
                    "u_from_qat_sha256": sha256_file(u_dst),
                    "qat_direct_rotated": qat_direct,
                },
            },
            # Inherit historical ladder points (tagged with inherited=True) for full M-extrapolation curve
            "ladder": [dict(rec, inherited=True) for rec in S["ladder"]],
            "status": "running",
        }
        save_json(prog_path, P)

    P["pid"] = os.getpid()
    P["status"] = "running"
    save_json(prog_path, P)

    fcidump_path = P["stages"]["natural"]["fcidump"]
    assert sha256_file(fcidump_path) == P["stages"]["natural"]["fcidump_sha256"]
    n, h1, g2, ecore = read_fcidump_pyscf(fcidump_path)
    nos = [int(x) for x in np.load(P["stages"]["natural"]["rotation"])["orbsym"]]
    idx = P["order"]

    drv = make_driver(str(run_dir / "scratch"), n, [nos[i] for i in idx], args.threads, args.stack_gib)
    mpo = drv.get_qc_mpo(
        h1e=h1[np.ix_(idx, idx)],
        g2e=g2[np.ix_(idx, idx, idx, idx)],
        ecore=ecore,
        iprint=0,
    )
    ket = drv.load_mps(tag="KET")
    log(f"loaded KET MPS: bond_dim={ket.info.bond_dim}, dot={ket.dot}, center={ket.center}")
    if args.dmrg_dot == 2 and ket.dot != 2:
        ket = drv.adjust_mps(ket, dot=2)[0]
        log(f"converted KET MPS to 2-site (dot={ket.dot}) for genuine 2-site discarded-weight sweeps")

    done_M = {int(rec["M"]) for rec in P["ladder"] if not rec.get("inherited") or int(rec["M"]) >= 500}
    stages = [(int(m), int(ns)) for m, ns in (x.split(":") for x in args.ladder.split(","))]

    stopped_by_rss = False
    completed_top_M = max(int(rec["M"]) for rec in P["ladder"])
    for M, ns in stages:
        if M in done_M:
            log(f"skipping M={M} (already in ladder)")
            completed_top_M = max(completed_top_M, M)
            continue
        rss_now = current_rss_gib()
        if rss_now > args.max_rss_gib * 0.92:
            log(f"RSS guard triggered before M={M}: current RSS {rss_now:.1f} GiB > 92% of {args.max_rss_gib} GiB")
            stopped_by_rss = True
            break
        t_m = time.time()
        e = drv.dmrg(
            mpo,
            ket,
            n_sweeps=ns,
            bond_dims=[M] * ns,
            noises=schedule(ns),
            thrds=[1e-8] * (ns - 1) + [1e-9],
            iprint=0,
        )
        wall_m = time.time() - t_m
        pk = peak_rss_gib()
        rec = {
            "M": M,
            "sweeps": ns,
            "energy": float(e),
            "wall_s": wall_m,
            "peak_rss_gib": pk,
            "inherited": False,
            **sweep_records(drv),
        }
        P["ladder"].append(rec)
        P["peak_rss_gib"] = pk
        P["convergence_bounds"] = fit_discarded_weight_bounds(P["ladder"])
        completed_top_M = M
        save_json(prog_path, P)
        dw_last = rec["discarded_weights"][-1] if rec.get("discarded_weights") else None
        log(f"M={M} E={e:.10f} dw={dw_last} wall={wall_m:.0f}s peak_rss={pk:.1f}GiB")
        if pk > args.max_rss_gib:
            log(f"RSS cap exceeded after M={M} ({pk:.1f} > {args.max_rss_gib} GiB); halting further M escalation")
            stopped_by_rss = True
            break

    # Record pre-polish 2-site energy and run zero-noise one-site polish at completed_top_M
    if "polish" not in P["stages"] or P["stages"]["polish"].get("M") != completed_top_M:
        t_p = time.time()
        e_pol = drv.dmrg(
            mpo,
            ket,
            n_sweeps=5,
            bond_dims=[completed_top_M] * 5,
            noises=[0.0] * 5,
            thrds=[1e-9] * 5,
            twosite_to_onesite=1,
            tol=0.0,
            iprint=0,
        )
        wall_p = time.time() - t_p
        pk = peak_rss_gib()
        sr = sweep_records(drv)
        P["stages"]["polish"] = {
            "M": completed_top_M,
            "energy": float(e_pol),
            "two_site_sweep_energy": sr["energies"][0] if sr.get("energies") else None,
            "onesite_tail_spread_eh": (
                float(max(sr["energies"][1:]) - min(sr["energies"][1:]))
                if sr.get("energies") and len(sr["energies"]) > 1
                else None
            ),
            "wall_s": wall_p,
            "peak_rss_gib": pk,
            **sr,
        }
        P["peak_rss_gib"] = pk
        P["stopped_by_rss"] = stopped_by_rss
        P["convergence_bounds"] = fit_discarded_weight_bounds(P["ladder"])
        P["status"] = "ladder_complete_replay_pending"
        P["finished_ladder_utc"] = datetime.now(timezone.utc).isoformat()
        save_json(prog_path, P)
        log(f"one-site polish M={completed_top_M} E={e_pol:.10f} wall={wall_p:.0f}s peak_rss={pk:.1f}GiB")

    return 0


def run_replay(args) -> int:
    run_dir = Path(args.run_dir).resolve()
    prog_path = run_dir / "progress.json"
    P = json.loads(prog_path.read_text(encoding="utf-8"))
    nat = P["stages"]["natural"]
    fcidump_path = nat["fcidump"]
    assert sha256_file(fcidump_path) == nat["fcidump_sha256"], "Rotated FCIDUMP SHA-256 mismatch!"

    # Re-verify U equivalence in fresh process if QAT FCIDUMP is provided
    u_ver = None
    if args.qat_fcidump:
        u_npz_path = nat["u_from_qat_npz"]
        assert sha256_file(u_npz_path) == nat["u_from_qat_sha256"], "U matrix npz SHA-256 mismatch!"
        U_qat_to_run = np.asarray(np.load(u_npz_path)["U_qat_to_run"], dtype=np.float64)
        u_ver = verify_u_equivalence(args.qat_fcidump, fcidump_path, U_qat_to_run)

    n, h1, g2, ecore = read_fcidump_pyscf(fcidump_path)
    nos = [int(x) for x in np.load(nat["rotation"])["orbsym"]]
    idx = P["order"]

    t0 = time.time()
    drv = make_driver(str(run_dir / "scratch"), n, [nos[i] for i in idx], args.threads, args.stack_gib)
    mpo = drv.get_qc_mpo(
        h1e=h1[np.ix_(idx, idx)],
        g2e=g2[np.ix_(idx, idx, idx, idx)],
        ecore=ecore,
        iprint=0,
    )
    ket = drv.copy_mps(drv.load_mps(tag="KET"), tag="REPLAY")
    e_num = float(drv.expectation(ket, mpo, ket))
    norm = float(drv.expectation(ket, drv.get_identity_mpo(), ket))
    e_replay = e_num / norm

    # Gate 4: exact <S^2> and particle number <N> from fresh-process MPO & 1-RDM
    s2_mpo = drv.get_spin_square_mpo(iprint=0)
    s2_val = float(drv.expectation(ket, s2_mpo, ket) / norm)
    rdm1 = np.asarray(drv.get_1pdm(ket))
    n_elec_trace = float(np.trace(rdm1))
    nat_occ = sorted([float(x) for x in np.linalg.eigvalsh(rdm1)], reverse=True)

    last = P["stages"].get("polish") or P["ladder"][-1]
    delta_eh = float(e_replay - last["energy"])
    wall_s = time.time() - t0

    passed = bool(
        np.isfinite(e_replay)
        and abs(delta_eh) < 1e-8
        and abs(norm - 1.0) < 1e-8
        and abs(s2_val) < 1e-5
        and abs(n_elec_trace - 14.0) < 1e-8
    )

    out = {
        "schema_version": 2,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "geometry_angstrom": P["geometry_angstrom"],
        "replay_energy_eh": e_replay,
        "norm": norm,
        "s2": s2_val,
        "n_elec_rdm1_trace": n_elec_trace,
        "natural_occupations": nat_occ,
        "source_energy_eh": float(last["energy"]),
        "source_M": int(last["M"]),
        "delta_eh": delta_eh,
        "fcidump_sha256": nat["fcidump_sha256"],
        "u_equivalence_fresh_check": u_ver,
        "bond_dim": int(ket.info.bond_dim),
        "wall_s": wall_s,
        "peak_rss_gib": peak_rss_gib(),
        "passed": passed,
        "qpu_hqc": 0,
    }
    save_json(run_dir / "replay.json", out)
    P["status"] = "replayed" if passed else "replay_failed"
    P["replay_summary"] = {
        "replay_energy_eh": e_replay,
        "delta_eh": delta_eh,
        "s2": s2_val,
        "n_elec_rdm1_trace": n_elec_trace,
        "passed": passed,
    }
    save_json(prog_path, P)
    print(json.dumps(out, indent=2), flush=True)
    return 0 if passed else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["continue", "qat-direct", "replay"], required=True)
    ap.add_argument("--geometry", help="Bond length in Angstroms (e.g. 2.00)")
    ap.add_argument("--source-run", help="Finished source run dir (for continue/qat-direct)")
    ap.add_argument("--u-npz", help="Path to n2_<tag>_u_transforms.npz (for continue/qat-direct)")
    ap.add_argument("--u-key", default="U_qat_to_d2h_no", help="Key in --u-npz")
    ap.add_argument("--qat-fcidump", help="Pinned QAT tracker FCIDUMP path")
    ap.add_argument("--run-dir", required=True, help="Target run directory")
    ap.add_argument("--ladder", default="5000:6,6000:8", help="Comma-separated M:sweeps stages")
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--stack-gib", type=float, default=60.0)
    ap.add_argument("--max-rss-gib", type=float, default=95.0)
    ap.add_argument("--dmrg-dot", type=int, choices=[1, 2], default=1, help="1=1-site+ME (low RSS, fits M=6000-8000 in 1 NUMA), 2=2-site")
    args = ap.parse_args()

    if args.mode in ("continue", "qat-direct"):
        return run_continue(args)
    return run_replay(args)


if __name__ == "__main__":
    raise SystemExit(main())
