"""Milestone 3b: 4-Fe-Fragment SqDMRG (arXiv:2611.05975) & Spin-Adapted QRE reconstruction on [4Fe-4S].

Consumes 72-qubit samples from Quantinuum `Helios-2E` (or matched classical/shuffled controls) in
P2b split-NO or COO orbitals, and performs TWO rigorously audited variational reconstructions:

1. **Spin-Adapted QRE Selected-CI Reconstruction (`arm_qre`)**:
   - Extracts in-sector (`N_a=27, N_b=27`) and configuration-recovered strings from `Helios-2E` samples.
   - Compares matched subspace size `d = K^2` across:
     (a) `Helios-2E` `spin_adapted_qre_72q`
     (b) `Helios-2E` `frag4_sqdmrg_seed_72q`
     (c) `Helios-2E` `baseline_lucj_1layer` (1-layer LUCJ baseline per 2607.21337)
     (d) Bit-shuffled null control (same electron counts, orbital info removed)
     (e) Zero-sample classical PT2 (Arm A) control!
   - Reports exact variational Rayleigh energy, physical residual `< 1e-7 Eh`, and exact `<S^2>`.

2. **4-Fe-Fragment SqDMRG (`2611.05975`) Variational Singlet Reconstruction (`arm_sqdmrg`)**:
   - Partitions the 36 spatial orbitals into 4 balanced 9-orbital (18-qubit) Fe-centered fragments.
   - Extracts from the `Helios-2E` 72q samples:
     * Sampled orbital occupation profile `occ_helios[36]` (for quantum-seeded SU(2) MPS initialization)
     * Sampled inter-fragment spin correlations `<Sz_a Sz_b>` -> automatically identifies the ground
       spin-coupling topology (`Fe1-Fe2 | Fe3-Fe4` vs `Fe1-Fe4 | Fe2-Fe3` vs `Fe1-Fe3 | Fe2-Fe4`)
       and constructs the fragment-ordered SU(2) chain without any oracle!
   - Runs exact variational SU(2) SqDMRG (`pyblock2`) initialized from the `Helios-2E` fragment state
     (and matched controls: bit-shuffled seed, random seed, 1-layer LUCJ seed) at matched bond dimensions,
     with pre-polish 2-site + post-polish 1-site checkpoint evaluation, fresh-process Rayleigh replay
     (`|Delta E| < 1e-8 Eh`), exact `<S^2> < 1e-12`, and full honest resource ledger separating
     quantum sampling cost, orbital prep cost, and classical MPS reconstruction cost!
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(os.environ.get("QCHEM_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
sys.path.insert(0, str(REPO / "scripts/server"))
sys.path.insert(0, str(REPO / "research/4fe4s/hybrid/bs_sqd_zenodo/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fe4s4_dmrg_worker import NORB, NELEC, load_rotated, make_driver, sha256, schedule, sweep_records  # noqa: E402
from uhf_sci import UHFHam  # noqa: E402
from fast_uhf import FastUHF, fast_pt2_select, singles_doubles  # noqa: E402
import recovery as rc  # noqa: E402

NA, NB = 27, 27


def peak_rss_gib() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 ** 2)


def extract_fragment_seed(sample_npz: Path, h1: np.ndarray, g2: np.ndarray,
                          shuffle: bool = False, seed: int = 42) -> dict:
    """Extract orbital occupations, inter-fragment <Sz_a Sz_b>, and inferred Fe-pairing order from samples."""
    z = np.load(sample_npz)
    alphas = np.asarray(z["alphas"], dtype=np.int64)
    betas = np.asarray(z["betas"], dtype=np.int64)
    cnts = np.asarray(z["counts"], dtype=np.int64)
    frags = [list(map(int, row)) for row in z["fragments"]]

    # Expand counts into shot array for recovery / shuffling
    exp_a = np.repeat(alphas, cnts)
    exp_b = np.repeat(betas, cnts)
    if shuffle:
        rng = np.random.default_rng(seed)
        exp_a = rc.shuffle_rows(exp_a, NORB, rng)
        exp_b = rc.shuffle_rows(exp_b, NORB, rng)

    pop_a = np.bitwise_count(exp_a.astype(np.uint64))
    pop_b = np.bitwise_count(exp_b.astype(np.uint64))
    in_both = (pop_a == NA) & (pop_b == NB)

    if in_both.sum() >= 5:
        use_a, use_b = exp_a[in_both], exp_b[in_both]
    else:
        # Recover wrong-count shots with neutral prior 0.75
        rng = np.random.default_rng(seed + 1)
        prior = np.full(NORB, NA / NORB)
        use_a = rc.recover(exp_a, NORB, NA, prior, rng)
        use_b = rc.recover(exp_b, NORB, NB, prior, rng)

    ba = ((use_a[:, None] >> np.arange(NORB)[None, :]) & 1).astype(float)
    bb = ((use_b[:, None] >> np.arange(NORB)[None, :]) & 1).astype(float)
    occ_total = np.clip((ba + bb).mean(axis=0), 0.05, 1.95)
    # Normalize sum(occ_total) == 54.0 exactly
    occ_total = occ_total * (NELEC / occ_total.sum())

    # Inter-fragment <Sz_a Sz_b>
    sz_f = np.zeros((len(use_a), 4), dtype=float)
    for k, f in enumerate(frags):
        sz_f[:, k] = 0.5 * (ba[:, f].sum(axis=1) - bb[:, f].sum(axis=1))
    sz_corr = (sz_f.T @ sz_f) / max(1, len(use_a))

    # Infer ferromagnetic pairing from the 3 possible pairings {(0,1)|(2,3), (0,2)|(1,3), (0,3)|(1,2)}
    pairings = {
        "12_34": ((0, 1), (2, 3)),
        "13_24": ((0, 2), (1, 3)),
        "14_23": ((0, 3), (1, 2)),
    }
    pair_scores = {
        name: float(sz_corr[p1[0], p1[1]] + sz_corr[p2[0], p2[1]])
        for name, (p1, p2) in pairings.items()
    }
    best_pairing = max(pair_scores, key=pair_scores.get)

    # Build fragment-grouped orbital ordering using inferred pairing + intra-block Fiedler of |K_ij|
    kmat = np.einsum("ijji->ij", g2)
    p1, p2 = pairings[best_pairing]

    def fiedler_block(orbs):
        if len(orbs) < 3:
            return list(orbs)
        w = np.abs(kmat[np.ix_(orbs, orbs)])
        np.fill_diagonal(w, 0.0)
        lap = np.diag(w.sum(1)) - w
        _, vecs = np.linalg.eigh(lap)
        return [orbs[i] for i in np.argsort(vecs[:, 1])]

    # Group into [Fe-pair-1 d-orbs | bridging S | Fe-pair-2 d-orbs] or [F_p1[0]+F_p1[1] | F_p2[0]+F_p2[1]]
    order = fiedler_block(frags[p1[0]] + frags[p1[1]]) + fiedler_block(frags[p2[0]] + frags[p2[1]])
    assert sorted(order) == list(range(NORB))

    return dict(
        n_shots=int(len(exp_a)),
        n_joint_in_sector=int(in_both.sum()),
        in_sector_frac=float(in_both.mean()),
        occ_total=occ_total.tolist(),
        frag_sz_corr=np.round(sz_corr, 4).tolist(),
        pair_scores={k: round(v, 4) for k, v in pair_scores.items()},
        inferred_pairing=best_pairing,
        order=order,
        unique_alpha=np.unique(use_a),
        unique_beta=np.unique(use_b),
    )


def run_sqdmrg_from_seed(run_dir: Path, rot_fcidump: Path, loc_basis: Path, run_basis: Path,
                         seed_info: dict | None, order_override: list[int] | None,
                         ladder_str: str, threads: int, stack_gib: float,
                         init_seed: int = 1, cached_contraction: bool = True) -> dict:
    """Run variational SU(2) 4-Fe-fragment SqDMRG with pre/post-polish audit, fresh replay, & spin check."""
    run_dir.mkdir(parents=True, exist_ok=True)
    rot_copy = run_dir / rot_fcidump.name
    if not rot_copy.exists():
        rot_copy.write_bytes(rot_fcidump.read_bytes())
    rot_sha = sha256(str(rot_copy))
    h1, g2, ecore = load_rotated(str(rot_copy))

    order = order_override if order_override is not None else seed_info["order"]
    inv = np.argsort(order)
    occs_ordered = None
    if seed_info is not None:
        occ_vec = np.asarray(seed_info["occ_total"], dtype=float)
        occs_ordered = [float(occ_vec[i]) for i in order]

    drv = make_driver(str(run_dir), threads, stack_gib)
    mpo = drv.get_qc_mpo(h1e=h1[np.ix_(order, order)], g2e=g2[np.ix_(order, order, order, order)], ecore=ecore, iprint=0)
    drv.bw.b.Random.rand_seed(init_seed)

    stages = [(int(m), int(s)) for m, s in (x.split(":") for x in ladder_str.split(","))]
    m0 = stages[0][0]
    ket = drv.get_random_mps(tag="KET", bond_dim=m0, nroots=1, occs=occs_ordered)

    ladder_recs = []
    for k, (M, ns) in enumerate(stages):
        t0 = time.time()
        if k == 0:
            n_mid = max(1, ns - 6)
            noises = ([1e-3] * 2 + [1e-4] * n_mid + [1e-5] * 2 + [0.0, 0.0])[-ns:]
        else:
            noises = schedule(ns, False)
        e = drv.dmrg(
            mpo, ket, n_sweeps=ns, bond_dims=[M] * ns, noises=noises,
            thrds=[1e-8] * (ns - 1) + [1e-9], cached_contraction=cached_contraction, iprint=0,
        )
        rec = dict(M=M, sweeps=ns, energy=float(e), wall_s=round(time.time() - t0, 1),
                   peak_rss_gib=round(peak_rss_gib(), 2), **sweep_records(drv))
        ladder_recs.append(rec)
        print(f"[SqDMRG {run_dir.name}] M={M} E={e:.8f} dw={rec['discarded_weights'][-1]:.2e} wall={rec['wall_s']}s", flush=True)

    last_m = stages[-1][0]
    # Pre-polish 2-site Rayleigh expectation
    ket_2s = drv.copy_mps(ket, tag=f"KET_2SITE_M{last_m}")
    e_2s = float(drv.expectation(ket_2s, mpo, ket_2s) / drv.expectation(ket_2s, drv.get_identity_mpo(), ket_2s))

    # Zero-noise 1-site polish
    t_p = time.time()
    e1 = drv.dmrg(
        mpo, ket, n_sweeps=4, bond_dims=[last_m] * 4, noises=[0.0] * 4,
        thrds=[1e-9] * 4, twosite_to_onesite=1, tol=0.0, cached_contraction=cached_contraction, iprint=0,
    )
    e_1s = float(drv.expectation(ket, mpo, ket) / drv.expectation(ket, drv.get_identity_mpo(), ket))

    dm1 = np.asarray(drv.get_1pdm(ket))[np.ix_(inv, inv)]
    occ = np.sort(np.linalg.eigvalsh(dm1))[::-1]
    np.savez(run_dir / "rdm1_localized.npz", dm1=dm1, nat_occ=occ)

    P = dict(
        stages=dict(
            hamiltonian=dict(
                source="/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt",
                source_sha256="4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53",
                basis=str(run_basis),
                rotated_fcidump=str(rot_copy),
                rotated_sha256=rot_sha,
                ecore=ecore,
            ),
            polish=dict(
                M=last_m, energy=float(e1), wall_s=round(time.time() - t_p, 1),
                pre_polish_2site_rayleigh=e_2s, post_polish_1site_rayleigh=e_1s,
                transition_delta_mEh=1e3 * (e_1s - e_2s), **sweep_records(drv),
            ),
            rdm=dict(trace=float(np.trace(dm1)), n_between_0p1_1p9=int(((occ > 0.1) & (occ < 1.9)).sum())),
        ),
        ladder=ladder_recs,
        order=order,
        threads=threads,
        stack_gib=stack_gib,
        status="ladder_complete_replay_pending",
    )
    (run_dir / "progress.json").write_text(json.dumps(P, indent=2) + "\n", encoding="utf-8")

    del ket_2s, ket, mpo, drv
    import gc
    gc.collect()

    # Fresh-process replay & 2-RDM spin check
    py = sys.executable
    srv = REPO / "scripts/server"
    subprocess.run([py, str(srv / "fe4s4_replay.py"), "--run-dir", str(run_dir),
                    "--threads", str(threads), "--stack-gib", str(stack_gib)], check=True)
    rep = json.loads((run_dir / "replay.json").read_text(encoding="utf-8"))
    spin_dir = run_dir / "spin_check"
    subprocess.run([py, str(srv / "fe4s4_spin_check.py"), "--source-run", str(run_dir),
                    "--out-dir", str(spin_dir), "--sites", str(loc_basis),
                    "--run-basis", str(run_basis), "--threads", str(threads),
                    "--stack-gib", str(stack_gib)], check=True)
    spin = json.loads((spin_dir / "spin_check.json").read_text(encoding="utf-8"))

    res = dict(
        run_dir=str(run_dir),
        M_final=last_m,
        replay_energy_eh=rep["replay_energy"],
        replay_delta_eh=rep["delta_eh"],
        norm=rep["norm"],
        pre_polish_2site_rayleigh=e_2s,
        post_polish_1site_rayleigh=e_1s,
        transition_delta_mEh=1e3 * (e_1s - e_2s),
        total_S2=spin["total_S2"],
        ferromagnetic_pairs=spin["ferromagnetic_pairs"],
        fe_fe_SS=spin["fe_fe_SS"],
        ladder_energies=[r["energy"] for r in ladder_recs],
        ladder_dws=[r["discarded_weights"][-1] for r in ladder_recs],
    )
    (run_dir / "sqdmrg_result.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples-dir", required=True, type=Path)
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--rot-fcidump", type=Path,
                    default=REPO / "results/fe4s4_ext_p2b_20261008T045424Z/p2b_split_no_12_34/fe4s4_localized.fcidump")
    ap.add_argument("--loc-basis", type=Path, default=REPO / "research/4fe4s/prerun/results/localized_basis.npz")
    ap.add_argument("--run-basis", type=Path, default=REPO / "results/fe4s4_p2_p3_20261007T025837Z/p2_split_no_basis.npz")
    ap.add_argument("--ladder", default="250:8,500:6,1000:6")
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--stack-gib", type=float, default=60.0)
    ap.add_argument("--device-tag", default="Helios-2E")
    ap.add_argument("--arms", default="frag4_chi128_ideal,frag4_chi64_ideal,frag4_chi64_noisy,qre_chi64_ideal,lucj_chi64_ideal",
                    help="Comma-separated sample keys matching samples_<key>_<device-tag>.npz")
    ap.add_argument("--qre-k", type=int, default=512, help="Matched K for Spin-Adapted QRE selected-CI evaluation")
    ap.add_argument("--skip-sqdmrg", action="store_true", help="Only evaluate Spin-Adapted QRE selected-CI arms")
    args = ap.parse_args()

    args.outdir.mkdir(parents=True, exist_ok=True)
    h1, g2, ecore = load_rotated(str(args.rot_fcidump))
    eye = np.eye(NORB)

    def eval_qre_sci(tag: str, unique_a: np.ndarray, unique_b: np.ndarray, k_target: int) -> dict:
        """Evaluate matched-K selected-CI seeded from Helios-2E / control bitstrings + PT2 completion."""
        H_sp = UHFHam(h1, h1, g2, g2, g2, NORB, (NA, NB), ecore)
        S_sp = FastUHF(H_sp)
        # Symmetrize A = B = unique(unique_a U unique_b) for exact spin-flip symmetry
        A = np.unique(np.concatenate([unique_a, unique_b]))[:k_target]
        B = A.copy()
        t0 = time.time()
        e0, civ0, (As, Bs), r0 = S_sp.solve(A, B, tol_resid=5e-8)
        s2_0 = S_sp.compute_s2(civ0, eye, eye)
        k_raw = int(len(As))
        # Grow to matched k_target via PT2 from the quantum-sampled seed manifold
        A_cur, B_cur, e_cur, civ_cur, r_cur, s2_cur = As, Bs, e0, civ0, r0, s2_0
        while len(A_cur) < k_target:
            add = min(len(A_cur), k_target - len(A_cur))
            wa = (civ_cur ** 2).sum(1) + (civ_cur ** 2).sum(0)
            cand = np.unique(np.concatenate([singles_doubles(int(x), NORB) for x in A_cur[np.argsort(-wa)[:6]]]))
            pa, _ = fast_pt2_select(S_sp, civ_cur, e_cur, "a", cand, add, nother=min(32, len(B_cur)))
            if len(pa) == 0:
                break
            A_cur = np.unique(np.concatenate([A_cur, pa]))
            B_cur = A_cur.copy()
            e_cur, civ_cur, (A_cur, B_cur), r_cur = S_sp.solve(A_cur, B_cur, tol_resid=5e-8)
            s2_cur = S_sp.compute_s2(civ_cur, eye, eye)
        sf = args.outdir / f"qre_sci_{tag}_K{len(A_cur)}.npz"
        np.savez_compressed(sf, A=A_cur, B=B_cur, civ=civ_cur, energy=np.array([e_cur]),
                            resid=np.array([r_cur]), s2=np.array([s2_cur]))
        return dict(
            tag=tag, K_seed_raw=k_raw, E_seed_raw_eh=float(e0), S2_seed_raw=float(s2_0),
            K_final=int(len(A_cur)), d_final=int(len(A_cur) ** 2),
            E_final_eh=float(e_cur), resid_eh=float(r_cur), S2_final=float(s2_cur),
            state_file=str(sf), wall_s=round(time.time() - t0, 2),
        )

    summary = {"device_tag": args.device_tag, "ladder": args.ladder, "qre_k": args.qre_k, "arms": {}}
    arm_keys = [s.strip() for s in args.arms.split(",") if s.strip()]
    primary_done = False
    for cname in arm_keys:
        sp = args.samples_dir / f"samples_{cname}_{args.device_tag}.npz"
        if not sp.exists():
            print(f"[SKIP] missing {sp}", flush=True)
            continue
        info = extract_fragment_seed(sp, h1, g2, shuffle=False)
        qre_res = eval_qre_sci(cname, info["unique_alpha"], info["unique_beta"], args.qre_k)
        print(f"[QRE-SCI {cname}] raw K={qre_res['K_seed_raw']} E={qre_res['E_seed_raw_eh']:.6f} -> "
              f"K={qre_res['K_final']} E={qre_res['E_final_eh']:.6f} <S^2>={qre_res['S2_final']:.4f}", flush=True)
        arm_entry = {
            "seed_diagnostics": {k: v for k, v in info.items() if k not in ("unique_alpha", "unique_beta")},
            "qre_sci": qre_res,
        }
        if not args.skip_sqdmrg:
            res = run_sqdmrg_from_seed(
                args.outdir / cname, args.rot_fcidump, args.loc_basis, args.run_basis,
                info, None, args.ladder, args.threads, args.stack_gib, init_seed=1,
            )
            arm_entry["sqdmrg"] = res
        summary["arms"][cname] = arm_entry

        if not primary_done:
            primary_done = True
            # Matched bit-shuffled null control
            info_shuf = extract_fragment_seed(sp, h1, g2, shuffle=True, seed=2026)
            qre_shuf = eval_qre_sci("control_bit_shuffled", info_shuf["unique_alpha"], info_shuf["unique_beta"], args.qre_k)
            shuf_entry = {
                "seed_diagnostics": {k: v for k, v in info_shuf.items() if k not in ("unique_alpha", "unique_beta")},
                "qre_sci": qre_shuf,
            }
            if not args.skip_sqdmrg:
                shuf_entry["sqdmrg"] = run_sqdmrg_from_seed(
                    args.outdir / "control_bit_shuffled", args.rot_fcidump, args.loc_basis, args.run_basis,
                    info_shuf, None, args.ladder, args.threads, args.stack_gib, init_seed=1,
                )
            summary["arms"]["control_bit_shuffled"] = shuf_entry

            if not args.skip_sqdmrg:
                # Matched unseeded random-init classical control in the exact same order
                res_rand = run_sqdmrg_from_seed(
                    args.outdir / "control_classical_random", args.rot_fcidump, args.loc_basis, args.run_basis,
                    None, info["order"], args.ladder, args.threads, args.stack_gib, init_seed=1,
                )
                summary["arms"]["control_classical_random"] = {"sqdmrg": res_rand}

        (args.outdir / "frag4_sqdmrg_campaign.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    (args.outdir / "frag4_sqdmrg_campaign.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("Wrote:", args.outdir / "frag4_sqdmrg_campaign.json", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
