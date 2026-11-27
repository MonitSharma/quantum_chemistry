"""Audit the ordinary SU(2) DMRG 2-site -> 1-site transition on 2Fe-2S.

Retains and independently evaluates checkpoints on BOTH sides of the transition:
  1. PRE_1SITE: immediately after the ramped 2-site sweeps (before 1-site conversion).
  2. POST_1SITE_4SW: after the original 4-sweep twosite_to_onesite=1 polish.
  3. POST_1SITE_CONV: after converged pure 1-site sweeps (tol=1e-10).

In --replay mode, a fresh process rebuilds the MPO from the pinned FCIDUMP and basis U
and independently evaluates <H>, <S^2>, and <psi|psi> on every retained checkpoint.
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(os.environ.get("QC_REPO_ROOT", str(Path(__file__).resolve().parents[2])))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np

from chemistry.spinsafe.workflow import write_json
from chemistry.teacher.basis import basis_identity
from chemistry.teacher.hamiltonian import load_fcidump, rotate
from chemistry.teacher.package import sha256_file
from scripts.phase0.dmrg_natural_orbitals import schedule

E_EXACT_2FE2S = -116.60560912042881


def _extract_sweep_diagnostics(driver) -> dict:
    """Extract per-sweep bond_dims, discarded_weights, and energies from pyblock2 driver."""
    try:
        bond_dims, dws, energies = driver.get_dmrg_results()
    except Exception:
        return {}
    en_list = np.asarray(energies).reshape(-1).tolist()
    dw_list = np.asarray(dws).reshape(-1).tolist()
    bd_list = np.asarray(bond_dims).reshape(-1).tolist()
    return {
        "bond_dims": bd_list,
        "discarded_weights": dw_list,
        "energies_eh": en_list,
        "final_discarded_weight": float(dw_list[-1]) if dw_list else None,
        "final_energy_eh": float(en_list[-1]) if en_list else None,
        "final_delta_e_eh": float(en_list[-1] - en_list[-2]) if len(en_list) >= 2 else None,
    }


def _eval_mps(driver, mpo, id_mpo, s2_mpo, ket) -> dict:
    norm = float(driver.expectation(ket, id_mpo, ket))
    energy = float(driver.expectation(ket, mpo, ket) / norm)
    s2 = float(driver.expectation(ket, s2_mpo, ket) / norm)
    bond_dims = None
    try:
        bond_dims = [int(x) for x in ket.info.get_bond_dims()]
    except Exception:
        try:
            bond_dims = [int(x) for x in driver.get_mps_bond_dims(ket)]
        except Exception:
            bond_dims = None
    return {
        "energy_eh": energy,
        "error_to_exact_meh": 1e3 * (energy - E_EXACT_2FE2S),
        "norm": norm,
        "s2": s2,
        "max_bond_dim": max(bond_dims) if bond_dims else None,
        "bond_dims": bond_dims,
        "center": int(getattr(ket, "center", -1)),
        "dot": int(getattr(ket, "dot", -1)),
    }


def _copy_mps_dir(src_dir: Path, dst_dir: Path, tag: str) -> None:
    """Persist only the files belonging to the given MPS tag (plus metadata) for fresh replay."""
    if dst_dir.exists():
        shutil.rmtree(dst_dir)
    dst_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    for p in src_dir.iterdir():
        if p.is_file() and (tag in p.name or p.name.startswith("MPS")):
            shutil.copy2(p, dst_dir / p.name)
            copied += 1
    if copied == 0:
        raise RuntimeError(f"No MPS files found for tag {tag!r} in {src_dir}")


def run_audit(args) -> dict:
    import block2
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    record_path = out / "transition_audit.json"
    if record_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing audit record: {record_path}")

    t0 = time.time()
    H = load_fcidump(args.fcidump)
    U = np.asarray(np.load(args.basis)["U"]) if args.basis else np.eye(H["norb"])
    ortho_err = float(np.max(np.abs(U.T @ U - np.eye(H["norb"]))))
    if ortho_err > 1e-12:
        raise ValueError(f"Orbital transform U is not orthogonal: max err = {ortho_err}")
    bid = basis_identity(H["sha256"], U, H["norb"], H["nelec"])
    h, g = rotate(H, U)

    scratch = out / "scratch_live"
    scratch.mkdir(parents=True, exist_ok=True)
    driver = DMRGDriver(
        scratch=str(scratch),
        symm_type=SymmetryTypes.SU2,
        n_threads=args.threads,
        stack_mem=args.stack_mem_gib * 2**30,
    )
    driver.initialize_system(n_sites=H["norb"], n_elec=sum(H["nelec"]), spin=0)
    order = list(map(int, driver.orbital_reordering(h, g, method="fiedler")))
    mpo = driver.get_qc_mpo(
        h1e=h[np.ix_(order, order)],
        g2e=g[np.ix_(order, order, order, order)],
        ecore=H["ecore"],
        iprint=0,
    )
    id_mpo = driver.get_identity_mpo()
    s2_mpo = driver.get_spin_square_mpo(iprint=0)

    # Stage 1: Exact ramped 2-site DMRG from dmrg_reference.py
    block2.Random.rand_seed(args.seed)
    ket = driver.get_random_mps(tag="KET", bond_dim=min(100, args.bond_dim), nroots=1)
    dims, noises, thresholds = schedule(args.bond_dim, final_sweeps=args.final_2site_sweeps)
    t_2s0 = time.time()
    sweep_2site_energy = float(
        driver.dmrg(
            mpo,
            ket,
            n_sweeps=len(dims),
            bond_dims=dims,
            noises=noises,
            thrds=thresholds,
            tol=1e-10,
            iprint=1,
        )
    )
    t_2s1 = time.time()
    diag_2site = _extract_sweep_diagnostics(driver)

    # Retain checkpoint A: PRE_1SITE (immediately after 2-site sweeps, before any 1-site conversion)
    ket_pre = driver.copy_mps(ket, tag="PRE_1SITE")
    eval_pre = _eval_mps(driver, mpo, id_mpo, s2_mpo, ket_pre)
    ckpt_pre_dir = out / "ckpt_pre_1site"
    _copy_mps_dir(scratch, ckpt_pre_dir, "PRE_1SITE")

    # Stage 2: Exact original 4-sweep twosite_to_onesite=1 polish from dmrg_reference.py
    ket_4sw = driver.copy_mps(ket_pre, tag="POST_1SITE_4SW")
    t_4sw0 = time.time()
    polish_4sw_energy = float(
        driver.dmrg(
            mpo,
            ket_4sw,
            n_sweeps=4,
            bond_dims=[args.bond_dim] * 4,
            noises=[0.0] * 4,
            thrds=[1e-10] * 4,
            twosite_to_onesite=1,
            tol=0,
            iprint=1,
        )
    )
    t_4sw1 = time.time()
    diag_4sw = _extract_sweep_diagnostics(driver)
    eval_4sw = _eval_mps(driver, mpo, id_mpo, s2_mpo, ket_4sw)
    ckpt_4sw_dir = out / "ckpt_post_1site_4sw"
    _copy_mps_dir(scratch, ckpt_4sw_dir, "POST_1SITE_4SW")

    # Stage 3: Pure 1-site continuation to strict convergence (tol=1e-10)
    ket_conv = driver.copy_mps(ket_4sw, tag="POST_1SITE_CONV")
    t_conv0 = time.time()
    conv_1site_energy = float(
        driver.dmrg(
            mpo,
            ket_conv,
            n_sweeps=args.conv_1site_sweeps,
            bond_dims=[args.bond_dim] * args.conv_1site_sweeps,
            noises=[0.0] * args.conv_1site_sweeps,
            thrds=[1e-12] * args.conv_1site_sweeps,
            twosite_to_onesite=0,
            tol=1e-10,
            iprint=1,
        )
    )
    t_conv1 = time.time()
    diag_conv = _extract_sweep_diagnostics(driver)
    eval_conv = _eval_mps(driver, mpo, id_mpo, s2_mpo, ket_conv)
    ckpt_conv_dir = out / "ckpt_post_1site_conv"
    _copy_mps_dir(scratch, ckpt_conv_dir, "POST_1SITE_CONV")

    # Stage 4: Direct pure 1-site polish straight from PRE_1SITE (no extra 2-site sweep)
    # to isolate truncation jump vs extra 2-site sweep!
    ket_direct1s = driver.copy_mps(ket_pre, tag="DIRECT_1SITE_CONV")
    adj = driver.adjust_mps(ket_direct1s, dot=1)
    ket_direct1s = adj[0] if isinstance(adj, tuple) else adj
    t_d1s0 = time.time()
    direct_1site_energy = float(
        driver.dmrg(
            mpo,
            ket_direct1s,
            n_sweeps=args.conv_1site_sweeps,
            bond_dims=[args.bond_dim] * args.conv_1site_sweeps,
            noises=[0.0] * args.conv_1site_sweeps,
            thrds=[1e-12] * args.conv_1site_sweeps,
            twosite_to_onesite=0,
            tol=1e-10,
            iprint=1,
        )
    )
    t_d1s1 = time.time()
    eval_direct1s = _eval_mps(driver, mpo, id_mpo, s2_mpo, ket_direct1s)
    ckpt_direct1s_dir = out / "ckpt_direct_1site_conv"
    _copy_mps_dir(scratch, ckpt_direct1s_dir, "DIRECT_1SITE_CONV")

    # Clean up huge temporary MPO/environment scratch while preserving all 4 MPS checkpoints
    shutil.rmtree(scratch, ignore_errors=True)

    # Compute exact decomposition of the observed 2-site -> 1-site energy difference
    e_2s_reported = sweep_2site_energy
    e_pre_phys = eval_pre["energy_eh"]
    e_4sw_phys = eval_4sw["energy_eh"]
    e_conv_phys = eval_conv["energy_eh"]
    e_d1s_phys = eval_direct1s["energy_eh"]

    decomposition = {
        "reported_2site_sweep_energy_eh": e_2s_reported,
        "pre_1site_physical_energy_eh": e_pre_phys,
        "post_1site_4sw_physical_energy_eh": e_4sw_phys,
        "post_1site_conv_physical_energy_eh": e_conv_phys,
        "direct_1site_conv_physical_energy_eh": e_d1s_phys,
        "truncation_gap_pre_phys_minus_2site_sweep_meh": 1e3 * (e_pre_phys - e_2s_reported),
        "onesite_4sw_gain_vs_pre_phys_meh": 1e3 * (e_4sw_phys - e_pre_phys),
        "onesite_conv_gain_vs_pre_phys_meh": 1e3 * (e_conv_phys - e_pre_phys),
        "onesite_conv_gain_vs_4sw_meh": 1e3 * (e_conv_phys - e_4sw_phys),
        "original_observed_4sw_minus_2site_sweep_meh": 1e3 * (e_4sw_phys - e_2s_reported),
        "direct_1site_minus_post_1site_conv_meh": 1e3 * (e_d1s_phys - e_conv_phys),
        "variational_monotonicity_1site_holds": bool(e_conv_phys <= e_4sw_phys + 1e-12 and e_4sw_phys <= e_pre_phys + 1e-12),
    }

    record = {
        "schema": "dmrg-transition-audit/1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "method": "ordinary-su2-dmrg-transition-audit",
        "fcidump": os.path.abspath(args.fcidump),
        "fcidump_sha256": H["sha256"],
        "basis_file": os.path.abspath(args.basis) if args.basis else None,
        "basis_file_sha256": sha256_file(args.basis) if args.basis else None,
        "basis_orthogonality_error": ortho_err,
        "basis_identity": bid,
        "bond_dim": args.bond_dim,
        "seed": args.seed,
        "threads": args.threads,
        "site_to_orbital": order,
        "stages": {
            "pre_1site": {
                "tag": "PRE_1SITE",
                "checkpoint_dir": str(ckpt_pre_dir),
                "reported_sweep_energy_eh": sweep_2site_energy,
                "wall_s": t_2s1 - t_2s0,
                "physical": eval_pre,
                "sweep_diagnostics": diag_2site,
            },
            "post_1site_4sw": {
                "tag": "POST_1SITE_4SW",
                "checkpoint_dir": str(ckpt_4sw_dir),
                "reported_polish_energy_eh": polish_4sw_energy,
                "wall_s": t_4sw1 - t_4sw0,
                "physical": eval_4sw,
                "sweep_diagnostics": diag_4sw,
            },
            "post_1site_conv": {
                "tag": "POST_1SITE_CONV",
                "checkpoint_dir": str(ckpt_conv_dir),
                "reported_conv_energy_eh": conv_1site_energy,
                "wall_s": t_conv1 - t_conv0,
                "physical": eval_conv,
                "sweep_diagnostics": diag_conv,
            },
            "direct_1site_conv": {
                "tag": "DIRECT_1SITE_CONV",
                "checkpoint_dir": str(ckpt_direct1s_dir),
                "reported_conv_energy_eh": direct_1site_energy,
                "wall_s": t_d1s1 - t_d1s0,
                "physical": eval_direct1s,
            },
        },
        "decomposition": decomposition,
        "total_wall_s": time.time() - t0,
        "peak_rss_gib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20,
        "resource_ledger": {"provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0},
    }
    write_json(str(record_path), record)
    print(json.dumps(decomposition, indent=2), flush=True)
    return record


def run_replay(args) -> dict:
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes

    out = Path(args.out).resolve()
    record_path = out / "transition_audit.json"
    record = json.loads(record_path.read_text())

    if sha256_file(args.fcidump) != record["fcidump_sha256"]:
        raise ValueError("Replay FCIDUMP SHA-256 mismatch")
    basis = record["basis_file"]
    if basis and sha256_file(basis) != record["basis_file_sha256"]:
        raise ValueError("Replay basis SHA-256 mismatch")

    t0 = time.time()
    H = load_fcidump(args.fcidump)
    U = np.asarray(np.load(basis)["U"]) if basis else np.eye(H["norb"])
    bid = basis_identity(H["sha256"], U, H["norb"], H["nelec"])
    if bid != record["basis_identity"]:
        raise ValueError("Replay basis identity mismatch")
    h, g = rotate(H, U)
    order = record["site_to_orbital"]

    replay_stages = {}
    all_passed = True
    for stage_name, stage_info in record["stages"].items():
        ts0 = time.time()
        ckpt_dir = Path(stage_info["checkpoint_dir"])
        replay_scratch = out / f"replay_scratch_{stage_name}"
        if replay_scratch.exists():
            shutil.rmtree(replay_scratch)
        shutil.copytree(ckpt_dir, replay_scratch)
        driver = DMRGDriver(
            scratch=str(replay_scratch),
            symm_type=SymmetryTypes.SU2,
            n_threads=args.threads,
            stack_mem=args.stack_mem_gib * 2**30,
        )
        driver.initialize_system(n_sites=H["norb"], n_elec=sum(H["nelec"]), spin=0)
        mpo = driver.get_qc_mpo(
            h1e=h[np.ix_(order, order)],
            g2e=g[np.ix_(order, order, order, order)],
            ecore=H["ecore"],
            iprint=0,
        )
        id_mpo = driver.get_identity_mpo()
        s2_mpo = driver.get_spin_square_mpo(iprint=0)
        ket = driver.load_mps(tag=stage_info["tag"])
        ev = _eval_mps(driver, mpo, id_mpo, s2_mpo, ket)
        delta_eh = ev["energy_eh"] - stage_info["physical"]["energy_eh"]
        passed = bool(
            np.isfinite(ev["energy_eh"])
            and abs(delta_eh) < 1e-8
            and abs(ev["s2"]) < 1e-5
            and abs(ev["norm"] - 1.0) < 1e-8
        )
        all_passed = all_passed and passed
        replay_stages[stage_name] = {
            "tag": stage_info["tag"],
            "energy_eh": ev["energy_eh"],
            "recorded_energy_eh": stage_info["physical"]["energy_eh"],
            "delta_eh": delta_eh,
            "norm": ev["norm"],
            "s2": ev["s2"],
            "max_bond_dim": ev["max_bond_dim"],
            "wall_s": time.time() - ts0,
            "passed": passed,
        }
        shutil.rmtree(replay_scratch, ignore_errors=True)

    replay_record = {
        "schema": "dmrg-transition-audit-replay/1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "source_record": str(record_path),
        "source_record_sha256": sha256_file(record_path),
        "fcidump_sha256": H["sha256"],
        "basis_identity": bid,
        "bond_dim": record["bond_dim"],
        "seed": record["seed"],
        "stages": replay_stages,
        "all_passed": all_passed,
        "total_wall_s": time.time() - t0,
        "peak_rss_gib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20,
    }
    write_json(str(out / "transition_audit_replay.json"), replay_record)
    print(json.dumps(replay_record, indent=2), flush=True)
    if not all_passed:
        raise SystemExit(1)
    return replay_record


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fcidump")
    ap.add_argument("--basis", default=None)
    ap.add_argument("--bond-dim", type=int, default=500)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--stack-mem-gib", type=int, default=8)
    ap.add_argument("--final-2site-sweeps", type=int, default=14)
    ap.add_argument("--conv-1site-sweeps", type=int, default=24)
    ap.add_argument("--out", required=True)
    ap.add_argument("--replay", action="store_true")
    args = ap.parse_args()
    if args.replay:
        run_replay(args)
    else:
        run_audit(args)


if __name__ == "__main__":
    main()
