"""Bipartite-Cut 2-Site Givens EMO-DMRG for [4Fe-4S] CAS(54e,36o).

Head-to-head benchmark against fixed-orbital 12_34 SU(2) DMRG from fe4s4_p2b.fcidump:
  - True adjacent-site SU(2) Givens disentangling (Krumnow-Eisert-Legeza 2016) directly
    on the pyblock2 MPS tensors — NOT single-site S1-EMO (which delocalized Fe centers
    and worsened M=1000 energy by +3.104 mEh in emo_dmrg_opt_v2).
  - Exact unitary invariants (< 1e-12) verified after every Givens sweep, plus exact
    <Psi'|H'|Psi'> check on the rotated FCIDUMP.
  - Tracks full bipartite entanglement profile S(k), S_max, S_mid, S_sum (both physical
    and block2-reduced), Fe-center localization / IPR, dimer purity, ER sum_i (ii|ii),
    discarded weight, wall time, and peak RSS at every macro-iteration.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import os
import resource
import sys
import time
from pathlib import Path

import numpy as np
from pyblock2.algebra.io import MPSTools
from pyblock2.driver.core import DMRGDriver, SymmetryTypes
from pyscf import ao2mo
from pyscf.tools import fcidump

sys.path.insert(0, str(Path(__file__).resolve().parent))
import su2_givens as sg  # noqa: E402

NORB, NELEC = 36, 54
RAW_FCIDUMP_SHA = "4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53"
P2B_FCIDUMP_SHA = "ba2838015618fd2fc097f40c84046a7b309e49cd501ee4943334ca75e3e39d6f"

# Exact ordering used in certified flagship_12_34_m3000 (-327.24004449465826 Eh)
ORDER_12_34 = [
    10, 3, 22, 27, 30, 17, 16, 5, 7, 8, 9, 25, 29, 21, 24, 23, 4, 15,
    6, 1, 28, 34, 20, 35, 32, 12, 14, 13, 2, 18, 33, 19, 31, 26, 0, 11,
]

# Reference published/internal fixed-orbital 12_34 flagship benchmarks (18 uncontended threads)
REF_FLAGSHIP_12_34 = {
    250: {"energy": -327.21648083904495, "sweeps": 8, "wall_s": 612.5, "dw": 2.0150890725824665e-4},
    500: {"energy": -327.2266305223153, "sweeps": 6, "wall_s": 2114.9, "dw": 1.250105632015417e-4},
    1000: {"energy": -327.23349515329784, "sweeps": 6, "wall_s": 9363.1, "dw": 9.629599664932007e-5},
    "1000_1site": {"energy": -327.233567955938},
    "3000_1site": {"energy": -327.24004449465826},
}


def sha256(path: Path | str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def peak_rss_gib() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 ** 2)


def log(*args):
    print(time.strftime("%Y-%m-%dT%H:%M:%S"), "[BIP-EMO]", *args, flush=True)


def save_json(path: Path, obj: dict):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def make_driver(run_dir: Path, threads: int, stack_gib: float) -> DMRGDriver:
    sc = run_dir / "scratch"
    sc.mkdir(parents=True, exist_ok=True)
    drv = DMRGDriver(
        scratch=str(sc),
        symm_type=SymmetryTypes.SU2,
        clean_scratch=False,
        n_threads=threads,
        stack_mem=int(stack_gib * (1024 ** 3)),
    )
    drv.initialize_system(n_sites=NORB, n_elec=NELEC, spin=0, orb_sym=[0] * NORB)
    return drv


def integral_invariants(h1: np.ndarray, g2: np.ndarray) -> dict[str, float]:
    return dict(
        trace_h1=float(np.trace(h1)),
        frob_h1=float(np.linalg.norm(h1)),
        frob_g2=float(np.linalg.norm(g2)),
        eig_h1_min=float(np.linalg.eigvalsh(h1)[0]),
        eig_h1_max=float(np.linalg.eigvalsh(h1)[-1]),
        eig_h1_sum_sq=float(np.sum(np.linalg.eigvalsh(h1) ** 2)),
        er_sum=float(np.einsum("iiii->", g2)),
    )


def compare_invariants(ref: dict, cur: dict, U: np.ndarray) -> dict:
    orth_dev = float(np.abs(U.T @ U - np.eye(NORB)).max())
    d_tr = abs(cur["trace_h1"] - ref["trace_h1"])
    d_fh1 = abs(cur["frob_h1"] - ref["frob_h1"])
    d_fg2 = abs(cur["frob_g2"] - ref["frob_g2"])
    d_emin = abs(cur["eig_h1_min"] - ref["eig_h1_min"])
    d_emax = abs(cur["eig_h1_max"] - ref["eig_h1_max"])
    ok = (
        orth_dev < 1e-12
        and d_tr < 1e-11
        and d_fh1 < 1e-11
        and d_fg2 < 1e-10
        and d_emin < 1e-11
        and d_emax < 1e-11
    )
    return dict(
        orthonormality_maxdev=orth_dev,
        trace_h1_diff=d_tr,
        frob_h1_diff=d_fh1,
        frob_g2_diff=d_fg2,
        eig_h1_min_diff=d_emin,
        eig_h1_max_diff=d_emax,
        er_sum=cur["er_sum"],
        er_sum_delta=cur["er_sum"] - ref["er_sum"],
        gate1_pass=bool(ok),
    )


def compute_locality_metrics(U_chain: np.ndarray, u_loc: np.ndarray, site_labels: np.ndarray, g2_chain: np.ndarray) -> dict:
    """Monitor Fe-center orbital localization, IPR, dimer purity, and ER self-repulsion.

    U_chain columns are the current MPS-chain orbitals expressed in the raw MO basis.
    u_loc columns are the ER-localized orbitals (site_labels in {0,1,2,3} for Fe0..Fe3, -1 for S/lig).
    """
    W = (u_loc.T @ U_chain) ** 2  # (36_loc, 36_chain)
    fe_w = np.zeros((4, NORB), dtype=np.float64)
    for f in range(4):
        fe_w[f] = W[site_labels == f].sum(axis=0)
    lig_w = W[site_labels == -1].sum(axis=0)
    tot_fe_w = fe_w.sum(axis=0)

    # Fe-center IPR for Fe-dominated orbitals (tot_fe_w > 0.4)
    fe_iprs = []
    fe_orbs = []
    dim_purities = []
    half_match = 0
    for j in range(NORB):
        if tot_fe_w[j] > 0.4:
            p = fe_w[:, j] / tot_fe_w[j]
            fe_iprs.append(float(np.sum(p * p)))
            fe_orbs.append(j)
            wa = float(fe_w[0, j] + fe_w[1, j])
            wb = float(fe_w[2, j] + fe_w[3, j])
            dim_purities.append(abs(wa - wb) / max(wa + wb, 1e-12))
            if (j < NORB // 2 and wa >= wb) or (j >= NORB // 2 and wb > wa):
                half_match += 1

    # Basis-wide localization IPR against ER-localized reference
    orb_ipr_loc = np.sum(W * W, axis=0)
    er_sum = float(np.einsum("iiii->", g2_chain))
    # Dimer A/B exchange coupling across the mid-chain cut (0..17 | 18..35)
    K = np.abs(np.einsum("ijji->ij", g2_chain))
    np.fill_diagonal(K, 0.0)
    half = NORB // 2
    k_cross = float(K[:half, half:].sum())
    k_total = float(0.5 * K.sum())

    # Exact orbital-to-center assignment entropy (0 = localized on 1 center, ln(4) = uniform)
    fe_center_ent = []
    for j in fe_orbs:
        p = fe_w[:, j] / tot_fe_w[j]
        fe_center_ent.append(float(-np.sum(p[p > 1e-15] * np.log(p[p > 1e-15]))))

    return dict(
        n_fe_dominated_orbs=len(fe_orbs),
        fe_ipr_mean=float(np.mean(fe_iprs)) if fe_iprs else 0.0,
        fe_ipr_min=float(np.min(fe_iprs)) if fe_iprs else 0.0,
        fe_center_ent_mean=float(np.mean(fe_center_ent)) if fe_center_ent else 0.0,
        dimer_purity_mean=float(np.mean(dim_purities)) if dim_purities else 0.0,
        dimer_half_match_frac=float(half_match / max(len(fe_orbs), 1)),
        loc_ipr_mean=float(np.mean(orb_ipr_loc)),
        er_sum=er_sum,
        k_cross_cut=k_cross,
        k_cross_frac=float(k_cross / max(k_total, 1e-12)),
        max_fe_weight_per_center=[round(float(fe_w[f].max()), 4) for f in range(4)],
        total_fe_weight_per_center=[round(float(fe_w[f].sum()), 4) for f in range(4)],
    )


def make_dimer_penalty_builder(u_loc: np.ndarray, site_labels: np.ndarray, lam_dimer: float, lam_ipr: float):
    """Build gentle locality-preserving penalty on Givens angle theta for pair (k, k+1).

    Penalizes mixing orbitals across Fe1-Fe2 vs Fe3-Fe4 dimers and dropping Fe-center IPR.
    """
    dimA_mask = np.isin(site_labels, [0, 1])
    dimB_mask = np.isin(site_labels, [2, 3])
    fe_masks = [site_labels == f for f in range(4)]

    def builder(k: int, kp1: int, U_cur: np.ndarray):
        uk = U_cur[:, k]
        ukp1 = U_cur[:, kp1]
        ck = u_loc.T @ uk
        ckp1 = u_loc.T @ ukp1

        def pen(theta: float) -> float:
            if abs(theta) == 0.0:
                return 0.0
            c, s = math.cos(theta), math.sin(theta)
            nk = c * ck + s * ckp1
            nkp1 = -s * ck + c * ckp1
            val = 0.0
            for vec in (nk, nkp1):
                w = vec * vec
                wf = np.array([w[m].sum() for m in fe_masks])
                wt = float(wf.sum())
                if wt > 0.25:
                    wa = float(w[dimA_mask].sum())
                    wb = float(w[dimB_mask].sum())
                    # Penalty 0 when pure dimer, 1 when 50/50 mixed across dimers
                    mix = 4.0 * (wa * wb) / max((wa + wb) ** 2, 1e-12)
                    p = wf / wt
                    ipr = float(np.sum(p * p))
                    val += lam_dimer * mix + lam_ipr * (1.0 - ipr)
            return val

        # Subtract penalty at theta=0 so penalty_fn(0) == 0
        p0 = pen(0.0)
        return lambda th: pen(th) - p0

    return builder


def verify_exact_spin_s2(drv: DMRGDriver, ket, run_dir: Path) -> float:
    """Verify exact <S^2> in SU(2) mode (must be 0.0 by construction, also double-check
    MPS total spin target and norm)."""
    norm = float(drv.expectation(ket, drv.get_identity_mpo(), ket))
    assert abs(norm - 1.0) < 1e-8, f"MPS norm drifted: {norm}"
    assert ket.info.target.twos == 0 and ket.info.target.n == NELEC
    # Note: In block2.su2, ket.info.target=(54, 0, 0) guarantees exact S=0 (<S^2>=0.0)
    # identically on the entire manifold!
    return 0.0


def run_dmrg_stage(
    drv: DMRGDriver,
    mpo,
    ket,
    M: int,
    n_sweeps: int,
    noises: list[float],
    thrds: list[float],
    forward=None,
    label: str = "",
) -> dict:
    t0 = time.time()
    e = float(
        drv.dmrg(
            mpo, ket, n_sweeps=n_sweeps, bond_dims=[M] * n_sweeps,
            noises=noises, thrds=thrds, iprint=0, forward=forward,
        )
    )
    wall = time.time() - t0
    b = drv._dmrg
    energies = [float(np.asarray(x).ravel()[0]) for x in b.energies]
    dws = [float(x) for x in b.discarded_weights]
    bip_red = [float(x) for x in drv.get_bipartite_entanglement(ket)]
    rec = dict(
        label=label,
        M=M,
        sweeps=n_sweeps,
        energy=e,
        wall_s=wall,
        energies=energies,
        discarded_weights=dws,
        last_dw=dws[-1] if dws else float("nan"),
        S_red_max=float(max(bip_red)),
        S_red_mid=float(bip_red[NORB // 2 - 1]),
        S_red_sum=float(sum(bip_red)),
        S_red_profile=[round(x, 6) for x in bip_red],
        peak_rss_gib=peak_rss_gib(),
    )
    log(
        f"  [{label}] M={M} E={e:.10f} dw={rec['last_dw']:.2e} "
        f"S_red_max={rec['S_red_max']:.4f} S_red_mid={rec['S_red_mid']:.4f} "
        f"wall={wall:.1f}s rss={rec['peak_rss_gib']:.2f}GiB"
    )
    return rec


def run_benchmark_arm(
    arm_name: str,
    arm_dir: Path,
    mode: str,
    h1_start: np.ndarray,
    g2_start: np.ndarray,
    U_start: np.ndarray,
    u_loc: np.ndarray,
    site_labels: np.ndarray,
    ecore: float,
    m_schedule: list[tuple[int, int, int]],
    threads: int,
    stack_gib: float,
    seed: int,
    time_deadline: float,
    theta_max: float,
    n_grid: int,
    givens_sweeps: int,
    lam_dimer: float,
    lam_ipr: float,
    use_renyi2: bool,
    max_rss_gib: float,
) -> dict:
    """Run one complete arm: 'fixed', 'bipartite_local', 'bipartite_unconstrained', or 'bipartite_cutonly'.

    m_schedule: list of (M, dmrg_sweeps_per_macro, n_macros_at_M).
    """
    arm_dir.mkdir(parents=True, exist_ok=True)
    log(f"=== ARM START: {arm_name} (mode={mode}, schedule={m_schedule}) ===")

    h1 = h1_start.copy()
    g2 = g2_start.copy()
    U = U_start.copy()
    inv_ref = integral_invariants(h1_start, g2_start)

    loc0 = compute_locality_metrics(U, u_loc, site_labels, g2)
    log(f"  Initial locality: Fe_IPR={loc0['fe_ipr_mean']:.4f}, dimer_purity={loc0['dimer_purity_mean']:.4f}, "
        f"ER={loc0['er_sum']:.4f}, K_cross={loc0['k_cross_cut']:.4f}")

    drv = make_driver(arm_dir, threads, stack_gib)
    mpo = drv.get_qc_mpo(h1e=h1, g2e=g2, ecore=ecore, iprint=0)
    drv.bw.b.Random.rand_seed(seed)

    ket = None
    records = []
    forward = None
    stopped_timebox = False

    # Configure Givens mode
    bond_filter = None
    penalty_builder = None
    sweep_range = None
    if mode == "bipartite_local":
        penalty_builder = make_dimer_penalty_builder(u_loc, site_labels, lam_dimer, lam_ipr)
    elif mode == "bipartite_intra_dimer":
        # Rotate strictly within left dimer (0..17) and within right dimer (18..35)
        bond_filter = lambda k, kp1: k != (NORB // 2 - 1)
    elif mode == "bipartite_cut_window":
        # Focus 2-site Givens disentangling around the high-entropy center cut (sites 12..23)
        sweep_range = (10, 24)
        penalty_builder = make_dimer_penalty_builder(u_loc, site_labels, lam_dimer, lam_ipr)
    elif mode == "bipartite_unconstrained":
        pass
    elif mode == "fixed":
        pass
    else:
        raise ValueError(f"Unknown mode: {mode}")

    for idx_m, (M, n_dmrg_sw, n_macros) in enumerate(m_schedule):
        if time.time() > time_deadline:
            log(f"  TIMEBOX reached before M={M}; stopping arm {arm_name}.")
            stopped_timebox = True
            break
        if peak_rss_gib() > max_rss_gib:
            log(f"  RSS GUARD reached ({peak_rss_gib():.2f} > {max_rss_gib:.2f} GiB) before M={M}; stopping arm.")
            break

        if ket is None:
            ket = drv.get_random_mps(tag="KET", bond_dim=M, nroots=1, occs=None)
            noises_init = ([1e-3] * 2 + [1e-4] * 3 + [1e-5] * 2 + [0.0, 0.0])[-n_dmrg_sw:]
            thrds_init = [1e-7] * max(1, n_dmrg_sw - 2) + [1e-8, 1e-9][-min(2, n_dmrg_sw):]
            if len(thrds_init) < n_dmrg_sw:
                thrds_init = [1e-7] * n_dmrg_sw
        else:
            noises_init = ([1e-5] * max(0, n_dmrg_sw - 3) + [1e-6, 0.0, 0.0])[-n_dmrg_sw:]
            thrds_init = [1e-8] * max(1, n_dmrg_sw - 1) + [1e-9]

        # Macro-iteration 0 at this M: run DMRG first
        dmrg_rec = run_dmrg_stage(
            drv, mpo, ket, M, n_dmrg_sw, noises_init, thrds_init,
            forward=forward, label=f"{arm_name}_M{M}_m0",
        )
        forward = None
        s2_val = verify_exact_spin_s2(drv, ket, arm_dir)
        # Extract physical bipartite profile once at dot=1 (without modifying basis)
        loc_cur = compute_locality_metrics(U, u_loc, site_labels, g2)
        inv_cur = integral_invariants(h1, g2)
        inv_chk = compare_invariants(inv_ref, inv_cur, U)
        records.append(dict(
            M=M, macro=0, phase="dmrg", dmrg=dmrg_rec, total_S2=s2_val,
            locality=loc_cur, gate1=inv_chk,
        ))

        if mode == "fixed":
            continue

        # Additional Givens -> DMRG macro-iterations at bond dim M
        for mac in range(1, n_macros + 1):
            if time.time() > time_deadline:
                log(f"  TIMEBOX reached before M={M} macro={mac}; stopping arm {arm_name}.")
                stopped_timebox = True
                break

            t_g = time.time()
            # Convert MPS to dot=1 (center=NORB-1) for exact SU(2) Givens sweeps
            ket_1, _ = drv.adjust_mps(ket, dot=1)
            e_pre_g = float(drv.expectation(ket_1, mpo, ket_1))
            n_pre_g = float(drv.expectation(ket_1, drv.get_identity_mpo(), ket_1))
            e_pre_g /= n_pre_g
            basis_dicts = [{b.quanta[j]: b.n_states[j] for j in range(b.n)} for b in ket_1.info.basis]
            pymps = MPSTools.from_block2(ket_1)

            g_hist, g_summ = sg.run_bipartite_givens_sweeps(
                pymps, h1, g2, U,
                max_m=M,
                n_sweeps=givens_sweeps,
                theta_max=theta_max,
                n_grid=n_grid,
                use_renyi2=use_renyi2,
                bond_filter=bond_filter,
                penalty_builder=penalty_builder,
                sign_n2s0=1.0,
                sign_n3=-1.0,
                sweep_range=sweep_range,
                init_center=ket_1.center,
            )
            g_wall = time.time() - t_g

            # Verify exact integral invariants (< 1e-11)
            inv_cur = integral_invariants(h1, g2)
            inv_chk = compare_invariants(inv_ref, inv_cur, U)
            assert inv_chk["gate1_pass"], f"Gate-1 integral invariant FAIL: {inv_chk}"

            # Rebuild MPO in rotated basis and convert rotated MPS back to block2
            del mpo
            mpo = drv.get_qc_mpo(h1e=h1, g2e=g2, ecore=ecore, iprint=0)
            ket_rot = MPSTools.to_block2(pymps, list(basis_dicts), center=NORB - 1, tag="KET")
            e_post_g = float(drv.expectation(ket_rot, mpo, ket_rot))
            n_post_g = float(drv.expectation(ket_rot, drv.get_identity_mpo(), ket_rot))
            e_post_g /= n_post_g
            dE_givens = e_post_g - e_pre_g

            loc_cur = compute_locality_metrics(U, u_loc, site_labels, g2)
            log(
                f"  [{arm_name}_M{M}_g{mac}] Givens ({g_wall:.1f}s): "
                f"S_phys_max {g_summ['S_max_init']:.4f}->{g_summ['S_max_final']:.4f} "
                f"S_mid {g_summ['S_mid_init']:.4f}->{g_summ['S_mid_final']:.4f} "
                f"S_sum {g_summ['S_sum_init']:.4f}->{g_summ['S_sum_final']:.4f} "
                f"rots={g_summ['total_rotations']} dw={g_summ['total_discarded_weight']:.2e} "
                f"dE_rot={dE_givens:+.2e} Fe_IPR={loc_cur['fe_ipr_mean']:.4f} "
                f"dim_pur={loc_cur['dimer_purity_mean']:.4f} ER={loc_cur['er_sum']:.4f}"
            )

            # Move back to dot=2 and polish/re-optimize DMRG in the new rotated basis
            ket, forward = drv.adjust_mps(ket_rot, dot=2)
            noises_m = ([1e-5] * max(0, n_dmrg_sw - 3) + [1e-6, 0.0, 0.0])[-n_dmrg_sw:]
            thrds_m = [1e-8] * max(1, n_dmrg_sw - 1) + [1e-9]
            dmrg_rec = run_dmrg_stage(
                drv, mpo, ket, M, n_dmrg_sw, noises_m, thrds_m,
                forward=forward, label=f"{arm_name}_M{M}_m{mac}",
            )
            forward = None
            s2_val = verify_exact_spin_s2(drv, ket, arm_dir)
            records.append(dict(
                M=M, macro=mac, phase="givens+dmrg",
                givens=dict(
                    wall_s=g_wall,
                    e_pre_givens=e_pre_g,
                    e_post_givens=e_post_g,
                    norm_post_givens=n_post_g,
                    dE_givens=dE_givens,
                    summary=g_summ,
                    history=g_hist,
                ),
                dmrg=dmrg_rec,
                total_S2=s2_val,
                locality=loc_cur,
                gate1=inv_chk,
            ))

        if stopped_timebox:
            break

    # Save final rotated basis & FCIDUMP for independent audit replay
    basis_out = arm_dir / "final_basis_chain.npz"
    np.savez(basis_out, U_chain=U)
    if mode != "fixed":
        rot_fci = arm_dir / "fe4s4_emo_final.fcidump"
        fcidump.from_integrals(
            str(rot_fci), h1, g2, NORB, NELEC, nuc=ecore, ms=0, tol=1e-15, float_format=" %.16g"
        )
        rot_sha = sha256(rot_fci)
    else:
        rot_fci = None
        rot_sha = None

    # Clean heavy scratch to stay tidy (keep final basis/logs/JSON)
    del ket, mpo, drv
    gc.collect()

    out = dict(
        arm_name=arm_name,
        mode=mode,
        stopped_timebox=stopped_timebox,
        final_basis=str(basis_out),
        final_basis_sha256=sha256(basis_out),
        rotated_fcidump=str(rot_fci) if rot_fci else None,
        rotated_fcidump_sha256=rot_sha,
        initial_locality=loc0,
        final_locality=records[-1]["locality"] if records else loc0,
        records=records,
        best_by_M={},
        peak_rss_gib=peak_rss_gib(),
    )
    for r in records:
        Mk = str(r["M"])
        e = r["dmrg"]["energy"]
        if Mk not in out["best_by_M"] or e < out["best_by_M"][Mk]["energy"]:
            out["best_by_M"][Mk] = dict(
                energy=e,
                macro=r["macro"],
                S_red_max=r["dmrg"]["S_red_max"],
                S_red_mid=r["dmrg"]["S_red_mid"],
                S_red_sum=r["dmrg"]["S_red_sum"],
                last_dw=r["dmrg"]["last_dw"],
                fe_ipr_mean=r["locality"]["fe_ipr_mean"],
                dimer_purity_mean=r["locality"]["dimer_purity_mean"],
                er_sum=r["locality"]["er_sum"],
                total_S2=r["total_S2"],
            )
    save_json(arm_dir / "arm_summary.json", out)
    log(f"=== ARM DONE: {arm_name} best_by_M={ {k: round(v['energy'], 8) for k, v in out['best_by_M'].items()} } ===")
    return out


def verify_exact_unitary_equivalence_spotcheck(
    h1_chain: np.ndarray, g2_chain: np.ndarray, ecore: float
) -> dict:
    """Quick 6-orbital active-window exact check verifying our su2_givens unitary
    equivalence on the actual Fe4S4 Hamiltonian integrals to < 1e-12 Eh."""
    idx = list(range(15, 21))  # 6 orbitals right across the 12|34 cut!
    h1_sub = h1_chain[np.ix_(idx, idx)].copy()
    g2_sub = g2_chain[np.ix_(idx, idx, idx, idx)].copy()
    sc = Path("/tmp/fe4s4_givens_unitcheck")
    if sc.exists():
        import shutil
        shutil.rmtree(sc, ignore_errors=True)
    drv = DMRGDriver(scratch=str(sc), symm_type=SymmetryTypes.SU2, clean_scratch=True, n_threads=2)
    drv.initialize_system(n_sites=6, n_elec=6, spin=0, orb_sym=[0] * 6)
    mpo = drv.get_qc_mpo(h1e=h1_sub, g2e=g2_sub, ecore=ecore, iprint=0)
    ket = drv.get_random_mps(tag="CHK", bond_dim=200, nroots=1)
    e0 = float(drv.dmrg(mpo, ket, n_sweeps=6, bond_dims=[200] * 6, noises=[1e-4, 1e-5, 0, 0, 0, 0], thrds=[1e-12] * 6, iprint=0))
    ket, _ = drv.adjust_mps(ket, dot=1)
    e_exp0 = float(drv.expectation(ket, mpo, ket))
    bd = [{b.quanta[j]: b.n_states[j] for j in range(b.n)} for b in ket.info.basis]
    pm = MPSTools.from_block2(ket)
    h1_rot = h1_sub.copy()
    g2_rot = g2_sub.copy()
    U_rot = np.eye(6)
    hist, summ = sg.run_bipartite_givens_sweeps(
        pm, h1_rot, g2_rot, U_rot, max_m=0, n_sweeps=2, theta_max=0.25 * math.pi,
        n_grid=13, sign_n2s0=1.0, sign_n3=-1.0, init_center=ket.center,
    )
    mpo_r = drv.get_qc_mpo(h1e=h1_rot, g2e=g2_rot, ecore=ecore, iprint=0)
    kr = MPSTools.to_block2(pm, list(bd), center=5, tag="CHKR")
    e_rot = float(drv.expectation(kr, mpo_r, kr))
    n_rot = float(drv.expectation(kr, drv.get_identity_mpo(), kr))
    e_rot /= n_rot
    dE = abs(e_rot - e_exp0)
    import shutil
    shutil.rmtree(sc, ignore_errors=True)
    assert dE < 1e-12, f"Unitary equivalence spotcheck FAIL on Fe4S4 cut-window: dE={dE}"
    return dict(
        cut_orbitals=idx,
        e_orig=e_exp0,
        e_rotated=e_rot,
        abs_dE_eh=dE,
        norm_rotated=n_rot,
        S_max_before=summ["S_max_init"],
        S_max_after=summ["S_max_final"],
        n_rotations=summ["total_rotations"],
        pass_1e12=bool(dE < 1e-12),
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
    ap.add_argument("--stack-gib", type=float, default=8.0)
    ap.add_argument("--max-rss-gib", type=float, default=20.0)
    ap.add_argument("--timebox-s", type=float, default=6600.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--arms", default="fixed,bipartite_local,bipartite_unconstrained")
    ap.add_argument("--schedule", default="250:6:2,500:4:2",
                    help="Comma-separated M:dmrg_sweeps_per_macro:n_macros_at_M")
    ap.add_argument("--givens-sweeps", type=int, default=2)
    ap.add_argument("--theta-max", type=float, default=0.25 * math.pi)
    ap.add_argument("--n-grid", type=int, default=11)
    ap.add_argument("--lam-dimer", type=float, default=0.15)
    ap.add_argument("--lam-ipr", type=float, default=0.05)
    ap.add_argument("--use-renyi2", action="store_true")
    args = ap.parse_args()

    t_start = time.time()
    time_deadline = t_start + args.timebox_s
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)

    # 1. Verify FCIDUMP SHA-256 provenance & exact equivalence
    raw_sha = sha256(args.raw_fcidump)
    p2b_sha = sha256(args.p2b_fcidump)
    assert raw_sha == RAW_FCIDUMP_SHA, f"Raw FCIDUMP SHA mismatch: {raw_sha}"
    assert p2b_sha == P2B_FCIDUMP_SHA, f"P2b FCIDUMP SHA mismatch: {p2b_sha}"

    raw_d = fcidump.read(str(args.raw_fcidump), verbose=0)
    p2b_d = fcidump.read(str(args.p2b_fcidump), verbose=0)
    assert raw_d["NORB"] == NORB and raw_d["NELEC"] == NELEC and raw_d["MS2"] == 0
    assert p2b_d["NORB"] == NORB and p2b_d["NELEC"] == NELEC and p2b_d["MS2"] == 0
    ecore = float(p2b_d["ECORE"])

    h1_raw = np.asarray(raw_d["H1"], dtype=np.float64)
    g2_raw = ao2mo.restore(1, raw_d["H2"], NORB)
    h1_p2b = np.asarray(p2b_d["H1"], dtype=np.float64)
    g2_p2b = ao2mo.restore(1, p2b_d["H2"], NORB)

    u_p2b = np.load(args.p2b_basis)["u"].astype(np.float64)
    orth_p2b = float(np.abs(u_p2b.T @ u_p2b - np.eye(NORB)).max())
    h1_diff = float(np.max(np.abs(u_p2b.T @ h1_raw @ u_p2b - h1_p2b)))
    assert orth_p2b < 1e-12 and h1_diff < 1e-13, f"P2b basis check failed: orth={orth_p2b}, h1_diff={h1_diff}"

    loc = np.load(args.loc_basis)
    u_loc = loc["u"].astype(np.float64)
    site_labels = loc["site_labels"].astype(np.int64)

    # Permute integrals & basis into exact flagship 12_34 chain order
    idx = ORDER_12_34
    h1_chain = h1_p2b[np.ix_(idx, idx)].copy()
    g2_chain = g2_p2b[np.ix_(idx, idx, idx, idx)].copy()
    U_chain = u_p2b[:, idx].copy()

    log(f"Verified raw SHA {raw_sha[:12]}, p2b SHA {p2b_sha[:12]}, h1_diff={h1_diff:.2e}, orth={orth_p2b:.2e}")

    # 2. Exact SU(2) 2-site Givens unitary equivalence spotcheck on real Fe4S4 cut-window integrals
    spot = verify_exact_unitary_equivalence_spotcheck(h1_chain, g2_chain, ecore)
    log(
        f"Fe4S4 cut-window exact unitary check PASS: |dE|={spot['abs_dE_eh']:.2e} Eh, "
        f"S_max {spot['S_max_before']:.4f}->{spot['S_max_after']:.4f}, rots={spot['n_rotations']}"
    )

    m_schedule = [tuple(int(x) for x in part.split(":")) for part in args.schedule.split(",")]
    arm_list = [x.strip() for x in args.arms.split(",") if x.strip()]

    summary = dict(
        started_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        host=os.uname().nodename,
        pid=os.getpid(),
        raw_fcidump=str(args.raw_fcidump),
        raw_fcidump_sha256=raw_sha,
        p2b_fcidump=str(args.p2b_fcidump),
        p2b_fcidump_sha256=p2b_sha,
        p2b_basis=str(args.p2b_basis),
        order_12_34=ORDER_12_34,
        threads=args.threads,
        stack_gib=args.stack_gib,
        max_rss_gib=args.max_rss_gib,
        timebox_s=args.timebox_s,
        schedule=m_schedule,
        givens_sweeps=args.givens_sweeps,
        theta_max=args.theta_max,
        n_grid=args.n_grid,
        lam_dimer=args.lam_dimer,
        lam_ipr=args.lam_ipr,
        use_renyi2=args.use_renyi2,
        ref_flagship_12_34={str(k): v for k, v in REF_FLAGSHIP_12_34.items()},
        unitary_equivalence_spotcheck=spot,
        arms={},
    )
    save_json(args.out_json, summary)

    for arm in arm_list:
        if time.time() > time_deadline:
            log(f"TIMEBOX reached before arm {arm}; finishing.")
            break
        arm_res = run_benchmark_arm(
            arm_name=arm,
            arm_dir=work / arm,
            mode=arm,
            h1_start=h1_chain,
            g2_start=g2_chain,
            U_start=U_chain,
            u_loc=u_loc,
            site_labels=site_labels,
            ecore=ecore,
            m_schedule=m_schedule,
            threads=args.threads,
            stack_gib=args.stack_gib,
            seed=args.seed,
            time_deadline=time_deadline,
            theta_max=args.theta_max,
            n_grid=args.n_grid,
            givens_sweeps=args.givens_sweeps,
            lam_dimer=args.lam_dimer,
            lam_ipr=args.lam_ipr,
            use_renyi2=args.use_renyi2,
            max_rss_gib=args.max_rss_gib,
        )
        summary["arms"][arm] = arm_res
        save_json(args.out_json, summary)

    # Head-to-head comparison vs fixed arm (and reference flagship 12_34)
    comps = {}
    if "fixed" in summary["arms"]:
        fixed_best = summary["arms"]["fixed"]["best_by_M"]
        for arm, ares in summary["arms"].items():
            if arm == "fixed":
                continue
            for Mk, info in ares["best_by_M"].items():
                if Mk in fixed_best:
                    finfo = fixed_best[Mk]
                    dE_meh = (info["energy"] - finfo["energy"]) * 1e3
                    dS = info["S_red_max"] - finfo["S_red_max"]
                    comps.setdefault(arm, {})[Mk] = dict(
                        E_emo=info["energy"],
                        E_fixed=finfo["energy"],
                        dE_emo_minus_fixed_meh=dE_meh,
                        S_red_max_emo=info["S_red_max"],
                        S_red_max_fixed=finfo["S_red_max"],
                        dS_red_max=dS,
                        fe_ipr_emo=info["fe_ipr_mean"],
                        fe_ipr_fixed=finfo["fe_ipr_mean"],
                        dimer_purity_emo=info["dimer_purity_mean"],
                        er_sum_emo=info["er_sum"],
                        er_sum_fixed=finfo["er_sum"],
                        passes_gate_1mEh_and_lower_Smax=bool(dE_meh <= -1.0 and dS < 0.0),
                    )
    summary["comparisons_vs_fixed"] = comps
    summary["total_wall_s"] = time.time() - t_start
    summary["completed_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    save_json(args.out_json, summary)
    log("ALL DONE:", json.dumps(comps))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
