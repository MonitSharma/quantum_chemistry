"""Strictly matched-sweep branched benchmark: Bipartite-Cut 2-Site Givens EMO-DMRG vs Fixed 12_34.

Eliminates the sweep-count confound: at each bond dimension M, ALL arms branch from the
EXACT SAME saved base MPS checkpoint (same M, same seed, same occs=None, same ORDER_12_34)
and execute the EXACT SAME number of DMRG sweeps per macro-iteration.

Saves:
  - Per-arm exact Gate-1 integral invariants (< 1e-12)
  - Full bipartite entanglement profiles (both block2 S_red and true physical S_vN)
  - Fe-center IPR, dimer purity, ER sum_i (ii|ii), K_cross_cut at every macro-iteration
  - Rotated FCIDUMP + basis matrix + SHA-256 digests + summary JSON
"""
from __future__ import annotations

import argparse
import gc
import json
import math
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np
from pyblock2.algebra.io import MPSTools
from pyscf import ao2mo
from pyscf.tools import fcidump

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bipartite_emo_dmrg as be  # noqa: E402
import su2_givens as sg  # noqa: E402


def copy_mps_checkpoint(src_dir: Path, dst_dir: Path):
    dst_sc = dst_dir / "scratch"
    dst_sc.mkdir(parents=True, exist_ok=True)
    src_sc = src_dir / "scratch"
    for pat in ("*mps_info.bin", "F.MPS.KET.*", "F.MPS.INFO.KET.*"):
        for fp in sorted(src_sc.glob(pat)):
            shutil.copy2(fp, dst_sc / fp.name)


def compute_phys_ent_from_ket(drv, ket) -> dict:
    """Compute exact physical bipartite entropy profile S_vN(k|k+1) and block2 reduced
    entropy profile S_red(k|k+1) without mutating the MPS on disk."""
    bip_red = [float(x) for x in drv.get_bipartite_entanglement(ket)]
    # Read dot=1 copy in memory only for exact physical S_vN (including log(2j+1) degeneracy)
    orig_tag = ket.info.tag
    ket_tmp = ket.deep_copy(tag="KTMP_ENT")
    ket_1, _ = drv.adjust_mps(ket_tmp, dot=1)
    pm = MPSTools.from_block2(ket_1)
    s_phys = sg.get_full_entanglement_profile(pm, max_m=0, init_center=ket_1.center)
    # Clean temporary MPS files
    sc = Path(drv.scratch)
    for fp in sc.glob("*KTMP_ENT*"):
        try:
            fp.unlink()
        except OSError:
            pass
    return dict(
        S_red_max=float(max(bip_red)),
        S_red_mid=float(bip_red[be.NORB // 2 - 1]),
        S_red_sum=float(sum(bip_red)),
        S_red_profile=[round(x, 6) for x in bip_red],
        S_phys_max=float(max(s_phys)),
        S_phys_mid=float(s_phys[be.NORB // 2 - 1]),
        S_phys_sum=float(sum(s_phys)),
        S_phys_profile=[round(float(x), 6) for x in s_phys],
    )


def run_branched_arm(
    arm_name: str,
    mode: str,
    base_dir: Path,
    arm_dir: Path,
    M: int,
    h1_start: np.ndarray,
    g2_start: np.ndarray,
    U_start: np.ndarray,
    u_loc: np.ndarray,
    site_labels: np.ndarray,
    ecore: float,
    inv_ref: dict,
    base_ent: dict,
    base_loc: dict,
    base_energy: float,
    n_macros: int,
    dmrg_sweeps_per_macro: int,
    givens_sweeps_first: int,
    givens_sweeps_next: int,
    theta_max: float,
    n_grid: int,
    lam_dimer: float,
    lam_ipr: float,
    threads: int,
    stack_gib: float,
    deadline: float,
    keep_mps: bool = False,
) -> dict:
    if arm_dir.exists():
        shutil.rmtree(arm_dir)
    arm_dir.mkdir(parents=True, exist_ok=True)
    copy_mps_checkpoint(base_dir, arm_dir)

    h1 = h1_start.copy()
    g2 = g2_start.copy()
    U = U_start.copy()

    bond_filter = None
    penalty_builder = None
    if mode == "bipartite_local":
        penalty_builder = be.make_dimer_penalty_builder(u_loc, site_labels, lam_dimer, lam_ipr)
    elif mode == "bipartite_intra_dimer":
        bond_filter = lambda k, kp1: k != (be.NORB // 2 - 1)
    elif mode == "bipartite_unconstrained":
        pass
    elif mode == "fixed":
        pass
    else:
        raise ValueError(f"Unknown mode: {mode}")

    drv = be.make_driver(arm_dir, threads, stack_gib)
    mpo = drv.get_qc_mpo(h1e=h1, g2e=g2, ecore=ecore, iprint=0)
    ket = drv.load_mps(tag="KET")

    be.log(f"--- BRANCH {arm_name} (M={M}, mode={mode}, n_macros={n_macros}, sw/mac={dmrg_sweeps_per_macro}) ---")
    macros = []
    e_prev = base_energy

    for mac in range(1, n_macros + 1):
        if time.time() > deadline:
            be.log(f"  TIMEBOX reached before {arm_name} mac={mac}")
            break

        g_info = None
        forward = None
        if mode != "fixed":
            ng_sw = givens_sweeps_first if mac == 1 else givens_sweeps_next
            t_g = time.time()
            ket_1, _ = drv.adjust_mps(ket, dot=1)
            e_pre = float(drv.expectation(ket_1, mpo, ket_1))
            n_pre = float(drv.expectation(ket_1, drv.get_identity_mpo(), ket_1))
            e_pre /= n_pre
            basis_dicts = [{b.quanta[j]: b.n_states[j] for j in range(b.n)} for b in ket_1.info.basis]
            pm = MPSTools.from_block2(ket_1)

            g_hist, g_summ = sg.run_bipartite_givens_sweeps(
                pm, h1, g2, U,
                max_m=M,
                n_sweeps=ng_sw,
                theta_max=theta_max,
                n_grid=n_grid,
                bond_filter=bond_filter,
                penalty_builder=penalty_builder,
                sign_n2s0=1.0,
                sign_n3=-1.0,
                init_center=ket_1.center,
            )
            g_wall = time.time() - t_g

            inv_cur = be.integral_invariants(h1, g2)
            inv_chk = be.compare_invariants(inv_ref, inv_cur, U)
            assert inv_chk["gate1_pass"], f"Gate-1 integral invariant FAIL: {inv_chk}"

            del mpo
            mpo = drv.get_qc_mpo(h1e=h1, g2e=g2, ecore=ecore, iprint=0)
            ket_rot = MPSTools.to_block2(pm, list(basis_dicts), center=be.NORB - 1, tag="KET")
            e_post = float(drv.expectation(ket_rot, mpo, ket_rot))
            n_post = float(drv.expectation(ket_rot, drv.get_identity_mpo(), ket_rot))
            e_post /= n_post
            loc_after_g = be.compute_locality_metrics(U, u_loc, site_labels, g2)

            be.log(
                f"  [{arm_name} m{mac}] Givens ({ng_sw}sw, {g_wall:.1f}s): "
                f"S_phys_max {g_summ['S_max_init']:.4f}->{g_summ['S_max_final']:.4f} "
                f"S_mid {g_summ['S_mid_init']:.4f}->{g_summ['S_mid_final']:.4f} "
                f"S_sum {g_summ['S_sum_init']:.4f}->{g_summ['S_sum_final']:.4f} "
                f"rots={g_summ['total_rotations']} dw={g_summ['total_discarded_weight']:.2e} "
                f"dE_rot={e_post - e_pre:+.2e} Fe_IPR={loc_after_g['fe_ipr_mean']:.4f} "
                f"dim_pur={loc_after_g['dimer_purity_mean']:.4f} ER={loc_after_g['er_sum']:.4f}"
            )
            g_info = dict(
                n_givens_sweeps=ng_sw,
                wall_s=g_wall,
                e_pre_givens=e_pre,
                e_post_givens=e_post,
                norm_post_givens=n_post,
                dE_givens=e_post - e_pre,
                summary=g_summ,
                history=g_hist,
                locality_after_givens=loc_after_g,
                gate1=inv_chk,
            )
            ket, forward = drv.adjust_mps(ket_rot, dot=2)

        # Matched DMRG sweeps in current basis (zero noise on final sweep!)
        ns = dmrg_sweeps_per_macro
        noises = ([1e-5] * max(0, ns - 3) + [1e-6, 0.0, 0.0])[-ns:]
        thrds = [1e-8] * max(1, ns - 1) + [1e-9]
        dmrg_rec = be.run_dmrg_stage(
            drv, mpo, ket, M, ns, noises, thrds, forward=forward, label=f"{arm_name}_m{mac}"
        )
        # Fresh Rayleigh quotient verification on final state
        norm_f = float(drv.expectation(ket, drv.get_identity_mpo(), ket))
        e_rayleigh = float(drv.expectation(ket, mpo, ket) / norm_f)
        s2_val = be.verify_exact_spin_s2(drv, ket, arm_dir)
        ent = compute_phys_ent_from_ket(drv, ket)
        loc_cur = be.compute_locality_metrics(U, u_loc, site_labels, g2)
        inv_cur = be.integral_invariants(h1, g2)
        inv_chk = be.compare_invariants(inv_ref, inv_cur, U)

        be.log(
            f"  [{arm_name} m{mac}] POST-DMRG: E={e_rayleigh:.10f} (dE_prev={(e_rayleigh - e_prev)*1e3:+.3f} mEh) "
            f"S_phys_max={ent['S_phys_max']:.4f} S_red_max={ent['S_red_max']:.4f} "
            f"S_mid={ent['S_phys_mid']:.4f} Fe_IPR={loc_cur['fe_ipr_mean']:.4f} "
            f"dim_pur={loc_cur['dimer_purity_mean']:.4f} ER={loc_cur['er_sum']:.4f} "
            f"K_cross={loc_cur['k_cross_cut']:.4f} dw={dmrg_rec['last_dw']:.2e}"
        )
        macros.append(dict(
            macro=mac,
            givens=g_info,
            dmrg=dmrg_rec,
            e_rayleigh=e_rayleigh,
            norm=norm_f,
            dE_vs_sweep_end=e_rayleigh - dmrg_rec["energy"],
            total_S2=s2_val,
            entanglement=ent,
            locality=loc_cur,
            gate1=inv_chk,
        ))
        e_prev = e_rayleigh

    # Save final rotated basis & FCIDUMP
    basis_out = arm_dir / "final_basis_chain.npz"
    np.savez(basis_out, U_chain=U)
    rot_fci = None
    rot_sha = None
    if mode != "fixed":
        rot_fci = arm_dir / f"fe4s4_{arm_name}_M{M}.fcidump"
        fcidump.from_integrals(
            str(rot_fci), h1, g2, be.NORB, be.NELEC, nuc=ecore, ms=0, tol=1e-15, float_format=" %.16g"
        )
        rot_sha = be.sha256(rot_fci)

    del ket, mpo, drv
    gc.collect()
    if not keep_mps:
        shutil.rmtree(arm_dir / "scratch", ignore_errors=True)

    final = macros[-1] if macros else None
    return dict(
        arm_name=arm_name,
        mode=mode,
        M=M,
        final_basis=str(basis_out),
        final_basis_sha256=be.sha256(basis_out),
        rotated_fcidump=str(rot_fci) if rot_fci else None,
        rotated_fcidump_sha256=rot_sha,
        macros=macros,
        final_energy=final["e_rayleigh"] if final else base_energy,
        final_S_red_max=final["entanglement"]["S_red_max"] if final else base_ent["S_red_max"],
        final_S_phys_max=final["entanglement"]["S_phys_max"] if final else base_ent["S_phys_max"],
        final_S_phys_mid=final["entanglement"]["S_phys_mid"] if final else base_ent["S_phys_mid"],
        final_S_phys_sum=final["entanglement"]["S_phys_sum"] if final else base_ent["S_phys_sum"],
        final_dw=final["dmrg"]["last_dw"] if final else None,
        final_fe_ipr=final["locality"]["fe_ipr_mean"] if final else base_loc["fe_ipr_mean"],
        final_dimer_purity=final["locality"]["dimer_purity_mean"] if final else base_loc["dimer_purity_mean"],
        final_er_sum=final["locality"]["er_sum"] if final else base_loc["er_sum"],
        final_k_cross=final["locality"]["k_cross_cut"] if final else base_loc["k_cross_cut"],
        total_S2=final["total_S2"] if final else 0.0,
        peak_rss_gib=be.peak_rss_gib(),
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-fcidump", type=Path, default=Path("/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt"))
    ap.add_argument("--p2b-fcidump", type=Path, default=Path("/home/hclau/quantum_chemistry_main/results/helios1_pathways_n2_followup/fe4s4_p2b.fcidump"))
    ap.add_argument("--p2b-basis", type=Path, default=Path("/home/hclau/quantum_chemistry_main/results/fe4s4_p2_p3_20261007T025837Z/p2_split_no_basis.npz"))
    ap.add_argument("--loc-basis", type=Path, default=Path("/home/hclau/quantum_chemistry_main/research/4fe4s/prerun/results/localized_basis.npz"))
    ap.add_argument("--work-dir", type=Path, required=True)
    ap.add_argument("--out-json", type=Path, required=True)
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--stack-gib", type=float, default=10.0)
    ap.add_argument("--timebox-s", type=float, default=6600.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--run-m500", action="store_true")
    ap.add_argument("--m250-base-sweeps", type=int, default=8)
    ap.add_argument("--m250-macros", type=int, default=2)
    ap.add_argument("--m250-dmrg-sw", type=int, default=4)
    ap.add_argument("--m500-base-sweeps", type=int, default=6)
    ap.add_argument("--m500-macros", type=int, default=1)
    ap.add_argument("--m500-dmrg-sw", type=int, default=4)
    ap.add_argument("--givens-sweeps-first", type=int, default=3)
    ap.add_argument("--givens-sweeps-next", type=int, default=2)
    ap.add_argument("--theta-max", type=float, default=0.25 * math.pi)
    ap.add_argument("--n-grid", type=int, default=11)
    ap.add_argument("--lam-dimer", type=float, default=0.15)
    ap.add_argument("--lam-ipr", type=float, default=0.05)
    ap.add_argument("--arms-m250", default="fixed,bipartite_unconstrained,bipartite_local")
    ap.add_argument("--arms-m500", default="fixed,bipartite_unconstrained,bipartite_local")
    args = ap.parse_args()

    t0 = time.time()
    deadline = t0 + args.timebox_s
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)

    # 1. Verify FCIDUMP SHA-256 & exact orthogonal basis equivalence
    raw_sha = be.sha256(args.raw_fcidump)
    p2b_sha = be.sha256(args.p2b_fcidump)
    assert raw_sha == be.RAW_FCIDUMP_SHA
    assert p2b_sha == be.P2B_FCIDUMP_SHA

    raw_d = fcidump.read(str(args.raw_fcidump), verbose=0)
    p2b_d = fcidump.read(str(args.p2b_fcidump), verbose=0)
    ecore = float(p2b_d["ECORE"])
    h1_raw = np.asarray(raw_d["H1"], dtype=np.float64)
    h1_p2b = np.asarray(p2b_d["H1"], dtype=np.float64)
    g2_p2b = ao2mo.restore(1, p2b_d["H2"], be.NORB)
    u_p2b = np.load(args.p2b_basis)["u"].astype(np.float64)
    h1_diff = float(np.max(np.abs(u_p2b.T @ h1_raw @ u_p2b - h1_p2b)))
    orth_p2b = float(np.abs(u_p2b.T @ u_p2b - np.eye(be.NORB)).max())
    assert h1_diff < 1e-13 and orth_p2b < 1e-12

    loc = np.load(args.loc_basis)
    u_loc = loc["u"].astype(np.float64)
    site_labels = loc["site_labels"].astype(np.int64)

    idx = be.ORDER_12_34
    h1_chain = h1_p2b[np.ix_(idx, idx)].copy()
    g2_chain = g2_p2b[np.ix_(idx, idx, idx, idx)].copy()
    U_chain = u_p2b[:, idx].copy()
    inv_ref = be.integral_invariants(h1_chain, g2_chain)

    be.log(f"Verified raw SHA {raw_sha[:12]}, p2b SHA {p2b_sha[:12]}, h1_diff={h1_diff:.2e}, orth={orth_p2b:.2e}")
    spot = be.verify_exact_unitary_equivalence_spotcheck(h1_chain, g2_chain, ecore)
    be.log(f"Exact SU(2) 2-site Givens unitary spotcheck PASS: |dE|={spot['abs_dE_eh']:.2e} Eh, S_max {spot['S_max_before']:.4f}->{spot['S_max_after']:.4f}")

    summary = dict(
        started_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        host=os.uname().nodename,
        pid=os.getpid(),
        raw_fcidump_sha256=raw_sha,
        p2b_fcidump_sha256=p2b_sha,
        order_12_34=be.ORDER_12_34,
        threads=args.threads,
        stack_gib=args.stack_gib,
        timebox_s=args.timebox_s,
        seed=args.seed,
        givens_params=dict(
            sweeps_first=args.givens_sweeps_first,
            sweeps_next=args.givens_sweeps_next,
            theta_max=args.theta_max,
            n_grid=args.n_grid,
            lam_dimer=args.lam_dimer,
            lam_ipr=args.lam_ipr,
        ),
        ref_flagship_12_34={str(k): v for k, v in be.REF_FLAGSHIP_12_34.items()},
        unitary_equivalence_spotcheck=spot,
        levels={},
    )
    be.save_json(args.out_json, summary)

    # 2. Shared M=250 base checkpoint
    base250_dir = work / "base_M250"
    base250_dir.mkdir(parents=True, exist_ok=True)
    be.log(f"=== BUILDING SHARED BASE M=250 ({args.m250_base_sweeps} sweeps, occs=None, seed={args.seed}) ===")
    drv = be.make_driver(base250_dir, args.threads, args.stack_gib)
    mpo = drv.get_qc_mpo(h1e=h1_chain, g2e=g2_chain, ecore=ecore, iprint=0)
    drv.bw.b.Random.rand_seed(args.seed)
    ket = drv.get_random_mps(tag="KET", bond_dim=250, nroots=1, occs=None)
    ns0 = args.m250_base_sweeps
    noises0 = ([1e-3] * 2 + [1e-4] * 3 + [1e-5] * 2 + [0.0, 0.0])[-ns0:]
    thrds0 = [1e-7] * max(1, ns0 - 2) + [1e-8, 1e-9]
    base250_dmrg = be.run_dmrg_stage(drv, mpo, ket, 250, ns0, noises0, thrds0, label="base_M250")
    norm250 = float(drv.expectation(ket, drv.get_identity_mpo(), ket))
    e250_base = float(drv.expectation(ket, mpo, ket) / norm250)
    ent250_base = compute_phys_ent_from_ket(drv, ket)
    loc250_base = be.compute_locality_metrics(U_chain, u_loc, site_labels, g2_chain)
    be.log(
        f"BASE M=250 READY: E={e250_base:.10f}, S_phys_max={ent250_base['S_phys_max']:.4f}, "
        f"S_red_max={ent250_base['S_red_max']:.4f}, S_mid={ent250_base['S_phys_mid']:.4f}, "
        f"Fe_IPR={loc250_base['fe_ipr_mean']:.4f}, dim_pur={loc250_base['dimer_purity_mean']:.4f}, "
        f"ER={loc250_base['er_sum']:.4f}"
    )
    del ket, mpo, drv
    gc.collect()

    arms_250 = [x.strip() for x in args.arms_m250.split(",") if x.strip()]
    lvl250 = dict(
        base=dict(dmrg=base250_dmrg, e_rayleigh=e250_base, entanglement=ent250_base, locality=loc250_base),
        arms={},
        comparisons_vs_fixed={},
    )
    summary["levels"]["250"] = lvl250
    be.save_json(args.out_json, summary)

    for arm in arms_250:
        if time.time() > deadline:
            break
        res = run_branched_arm(
            arm_name=f"{arm}_M250",
            mode=arm,
            base_dir=base250_dir,
            arm_dir=work / f"M250_{arm}",
            M=250,
            h1_start=h1_chain,
            g2_start=g2_chain,
            U_start=U_chain,
            u_loc=u_loc,
            site_labels=site_labels,
            ecore=ecore,
            inv_ref=inv_ref,
            base_ent=ent250_base,
            base_loc=loc250_base,
            base_energy=e250_base,
            n_macros=args.m250_macros,
            dmrg_sweeps_per_macro=args.m250_dmrg_sw,
            givens_sweeps_first=args.givens_sweeps_first,
            givens_sweeps_next=args.givens_sweeps_next,
            theta_max=args.theta_max,
            n_grid=args.n_grid,
            lam_dimer=args.lam_dimer,
            lam_ipr=args.lam_ipr,
            threads=args.threads,
            stack_gib=args.stack_gib,
            deadline=deadline,
            keep_mps=(arm == "fixed"),
        )
        lvl250["arms"][arm] = res
        be.save_json(args.out_json, summary)

    if "fixed" in lvl250["arms"]:
        fx = lvl250["arms"]["fixed"]
        for arm, res in lvl250["arms"].items():
            if arm == "fixed":
                continue
            dE_meh = (res["final_energy"] - fx["final_energy"]) * 1e3
            dS_red = res["final_S_red_max"] - fx["final_S_red_max"]
            dS_phys = res["final_S_phys_max"] - fx["final_S_phys_max"]
            lvl250["comparisons_vs_fixed"][arm] = dict(
                E_emo=res["final_energy"],
                E_fixed=fx["final_energy"],
                dE_emo_minus_fixed_meh=dE_meh,
                S_red_max_emo=res["final_S_red_max"],
                S_red_max_fixed=fx["final_S_red_max"],
                dS_red_max=dS_red,
                S_phys_max_emo=res["final_S_phys_max"],
                S_phys_max_fixed=fx["final_S_phys_max"],
                dS_phys_max=dS_phys,
                fe_ipr_emo=res["final_fe_ipr"],
                fe_ipr_fixed=fx["final_fe_ipr"],
                dimer_purity_emo=res["final_dimer_purity"],
                er_sum_emo=res["final_er_sum"],
                er_sum_fixed=fx["final_er_sum"],
                passes_gate_1mEh_and_lower_Smax=bool(dE_meh <= -1.0 and (dS_phys < 0.0 or dS_red < 0.0)),
            )
    be.save_json(args.out_json, summary)
    be.log("M=250 COMPARISONS:", json.dumps(lvl250["comparisons_vs_fixed"]))

    # 3. Shared M=500 base checkpoint (if requested and time remains)
    if args.run_m500 and time.time() < deadline - 600:
        base500_dir = work / "base_M500"
        base500_dir.mkdir(parents=True, exist_ok=True)
        src_250 = work / "M250_fixed" if (work / "M250_fixed" / "scratch").exists() else base250_dir
        copy_mps_checkpoint(src_250, base500_dir)
        be.log(f"=== BUILDING SHARED BASE M=500 from {src_250.name} ({args.m500_base_sweeps} sweeps) ===")
        drv = be.make_driver(base500_dir, args.threads, args.stack_gib)
        mpo = drv.get_qc_mpo(h1e=h1_chain, g2e=g2_chain, ecore=ecore, iprint=0)
        ket = drv.load_mps(tag="KET")
        ns5 = args.m500_base_sweeps
        noises5 = ([1e-5] * max(0, ns5 - 3) + [1e-6, 0.0, 0.0])[-ns5:]
        thrds5 = [1e-8] * max(1, ns5 - 1) + [1e-9]
        base500_dmrg = be.run_dmrg_stage(drv, mpo, ket, 500, ns5, noises5, thrds5, label="base_M500")
        norm500 = float(drv.expectation(ket, drv.get_identity_mpo(), ket))
        e500_base = float(drv.expectation(ket, mpo, ket) / norm500)
        ent500_base = compute_phys_ent_from_ket(drv, ket)
        loc500_base = be.compute_locality_metrics(U_chain, u_loc, site_labels, g2_chain)
        be.log(
            f"BASE M=500 READY: E={e500_base:.10f}, S_phys_max={ent500_base['S_phys_max']:.4f}, "
            f"S_red_max={ent500_base['S_red_max']:.4f}, S_mid={ent500_base['S_phys_mid']:.4f}, "
            f"Fe_IPR={loc500_base['fe_ipr_mean']:.4f}, ER={loc500_base['er_sum']:.4f}"
        )
        del ket, mpo, drv
        gc.collect()

        arms_500 = [x.strip() for x in args.arms_m500.split(",") if x.strip()]
        lvl500 = dict(
            base=dict(dmrg=base500_dmrg, e_rayleigh=e500_base, entanglement=ent500_base, locality=loc500_base),
            arms={},
            comparisons_vs_fixed={},
        )
        summary["levels"]["500"] = lvl500
        be.save_json(args.out_json, summary)

        for arm in arms_500:
            if time.time() > deadline - 120:
                be.log(f"TIMEBOX reached before M=500 arm {arm}")
                break
            res = run_branched_arm(
                arm_name=f"{arm}_M500",
                mode=arm,
                base_dir=base500_dir,
                arm_dir=work / f"M500_{arm}",
                M=500,
                h1_start=h1_chain,
                g2_start=g2_chain,
                U_start=U_chain,
                u_loc=u_loc,
                site_labels=site_labels,
                ecore=ecore,
                inv_ref=inv_ref,
                base_ent=ent500_base,
                base_loc=loc500_base,
                base_energy=e500_base,
                n_macros=args.m500_macros,
                dmrg_sweeps_per_macro=args.m500_dmrg_sw,
                givens_sweeps_first=args.givens_sweeps_first,
                givens_sweeps_next=args.givens_sweeps_next,
                theta_max=args.theta_max,
                n_grid=args.n_grid,
                lam_dimer=args.lam_dimer,
                lam_ipr=args.lam_ipr,
                threads=args.threads,
                stack_gib=args.stack_gib,
                deadline=deadline,
                keep_mps=True,
            )
            lvl500["arms"][arm] = res
            be.save_json(args.out_json, summary)

        if "fixed" in lvl500["arms"]:
            fx = lvl500["arms"]["fixed"]
            for arm, res in lvl500["arms"].items():
                if arm == "fixed":
                    continue
                dE_meh = (res["final_energy"] - fx["final_energy"]) * 1e3
                dS_red = res["final_S_red_max"] - fx["final_S_red_max"]
                dS_phys = res["final_S_phys_max"] - fx["final_S_phys_max"]
                lvl500["comparisons_vs_fixed"][arm] = dict(
                    E_emo=res["final_energy"],
                    E_fixed=fx["final_energy"],
                    dE_emo_minus_fixed_meh=dE_meh,
                    S_red_max_emo=res["final_S_red_max"],
                    S_red_max_fixed=fx["final_S_red_max"],
                    dS_red_max=dS_red,
                    S_phys_max_emo=res["final_S_phys_max"],
                    S_phys_max_fixed=fx["final_S_phys_max"],
                    dS_phys_max=dS_phys,
                    fe_ipr_emo=res["final_fe_ipr"],
                    fe_ipr_fixed=fx["final_fe_ipr"],
                    dimer_purity_emo=res["final_dimer_purity"],
                    er_sum_emo=res["final_er_sum"],
                    er_sum_fixed=fx["final_er_sum"],
                    passes_gate_1mEh_and_lower_Smax=bool(dE_meh <= -1.0 and (dS_phys < 0.0 or dS_red < 0.0)),
                )
        be.save_json(args.out_json, summary)
        be.log("M=500 COMPARISONS:", json.dumps(lvl500["comparisons_vs_fixed"]))

    summary["total_wall_s"] = time.time() - t0
    summary["completed_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    be.save_json(args.out_json, summary)
    be.log(f"BENCHMARK COMPLETE in {summary['total_wall_s']:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
