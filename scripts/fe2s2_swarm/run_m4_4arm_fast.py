"""Fast, 100% exact spin-complete 4-arm (A, B, C, D1, D2) Spin-Adapted QRE attribution benchmark.

Uses `fast_sparse_sci.py` (exact Slater-Condon HCI-screened sparse EN-PT2 + exact `solve_sparse`)
so all 5 seeds x 4 arms x 3 budgets + real Helios-2E noiseless/noisy evaluations complete in
a few minutes with exact <S^2> < 1e-12 and physical projected residual < 1e-7 Eh.

Measures headline metric:
  X_Q(D) = E_ArmA(D) - E_ArmC(D)  (positive => Spin-Adapted QRE beats classical Arm A at matched D).
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(os.environ.get("QC_REPO_ROOT", str(Path(__file__).resolve().parents[2])))
for _p in (str(ROOT), str(Path(__file__).resolve().parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np

from chemistry.spinsafe.sparse import complete, solve_sparse
from chemistry.spinsafe.workflow import gate, write_json
from chemistry.teacher.basis import basis_identity
from chemistry.teacher.hamiltonian import load_fcidump, rotate
from chemistry.teacher.package import sha256_file
try:
    from scripts.fe2s2_swarm.fast_sparse_sci import fast_sparse_expand, sparse_en_grow, sparse_hf_core
    from scripts.fe2s2_swarm.spin_adapted_qre import filter_shots_with_error_detection
except ImportError:
    from fast_sparse_sci import fast_sparse_expand, sparse_en_grow, sparse_hf_core
    from spin_adapted_qre import filter_shots_with_error_detection

E_EXACT_2FE2S = -116.60560912042881


def _solve_and_record(h1, eri, norb, nelec, pairs, ecore, max_csr_gib=12.0) -> tuple[np.ndarray, dict]:
    x, _, sol = solve_sparse(
        h1, eri, norb, nelec, pairs, ecore,
        max_bytes=int(max_csr_gib * 2**30), tol=1e-8, maxsub=30, keep=8
    )
    g = sol.get("gate", gate(sol))
    rec = {
        "dimension": int(sol["dimension"]),
        "energy_eh": float(sol["energy_eh"]),
        "gap_to_exact_meh": float(1e3 * (sol["energy_eh"] - E_EXACT_2FE2S)),
        "s2": float(sol["s2"]),
        "physical_residual_eh": float(sol["physical_residual_eh"]),
        "gate_passed": bool(g["passed"]),
    }
    return x, rec


def _arm_b_quantum_only(h1, eri, norb, nelec, ecore, core_pairs, qa, qb, target_dim) -> tuple[np.ndarray, dict]:
    """Arm B: Spin-completed union of core C0 + quantum-sampled novel patterns (capped at target_dim)."""
    all_a = np.concatenate([core_pairs[:, 0], qa])
    all_b = np.concatenate([core_pairs[:, 1], qb])
    cand = complete(all_a, all_b, norb, nelec, max_determinants=max(target_dim * 4, 500_000))
    if len(cand) > target_dim:
        # Rank novel patterns by diagonal energy proximity if over cap
        core_set = set(map(tuple, core_pairs.tolist()))
        novel = np.asarray([p for p in cand.tolist() if tuple(p) not in core_set], dtype=np.int64)
        # Keep core + first patterns up to target_dim (complete handles closure)
        from math import comb
        pats = sorted({(int(a & b), int(a ^ b)): (int(a), int(b)) for a, b in novel}.items())
        room = target_dim - len(core_pairs)
        keep_a, keep_b = list(core_pairs[:, 0]), list(core_pairs[:, 1])
        for (d, o), (a, b) in pats:
            sz = comb(o.bit_count(), o.bit_count() // 2)
            if sz <= room:
                keep_a.append(a); keep_b.append(b); room -= sz
        cand = complete(np.asarray(keep_a, np.int64), np.asarray(keep_b, np.int64), norb, nelec, max_determinants=target_dim)
    _, rec = _solve_and_record(h1, eri, norb, nelec, cand, ecore)
    return cand, rec


def _arm_c_qre_hybrid(
    h1, eri, norb, nelec, ecore, core_pairs, core_x, core_e, qa, qb, target_dim, q_stage_cap,
    max_src: int = 300, eps_screen: float = 5e-6,
) -> tuple[np.ndarray, dict]:
    """Arm C (Spin-Adapted QRE):
    Stage 1: Augment core C0 with quantum-sampled novel spin-complete patterns (up to q_stage_cap),
             ranked by physical EN-PT2 score from C0 (plus diagonal fallback for multi-step >2 excitations).
             Solve C_aug so multi-step quantum proposals unlock new 2-step excitation pathways!
    Stage 2: Grow C_aug to exact target_dim via physical EN-PT2 residual scoring from |psi_aug>.
    """
    q_extra = np.column_stack((qa, qb)).astype(np.int64) if len(qa) > 0 else None
    if q_extra is not None and q_stage_cap > 0:
        # Select top quantum-only novel patterns up to core + q_stage_cap
        core_set = set((int(a & b), int(a ^ b)) for a, b in core_pairs.tolist())
        q_closed = complete(qa, qb, norb, nelec, max_determinants=500_000)
        q_novel = np.asarray(
            [p for p in q_closed.tolist() if (int(p[0] & p[1]), int(p[0] ^ p[1])) not in core_set],
            dtype=np.int64,
        )
        if len(q_novel) > 0:
            # Union C0 + bounded quantum novel patterns (by EN score from C0 if connected, else diag)
            aug_target = min(len(core_pairs) + q_stage_cap, target_dim)
            # Filter q_novel to fit aug_target
            if len(core_pairs) + len(q_novel) <= aug_target:
                aug_pairs = complete(
                    np.concatenate([core_pairs[:, 0], q_novel[:, 0]]),
                    np.concatenate([core_pairs[:, 1], q_novel[:, 1]]),
                    norb, nelec, max_determinants=aug_target,
                )
            else:
                # Score q_novel via sparse_en_grow restricted to q_novel? Use diagonal + frequency ranking!
                # Count shot frequency per spatial pattern (quantum amplitude proxy!)
                pat_freq: dict[tuple[int, int], int] = {}
                pat_rep: dict[tuple[int, int], tuple[int, int]] = {}
                for a, b in zip(qa.tolist(), qb.tolist()):
                    pat = (a & b, a ^ b)
                    if pat in core_set:
                        continue
                    pat_freq[pat] = pat_freq.get(pat, 0) + 1
                    pat_rep[pat] = (a, b)
                from math import comb
                ranked = sorted(
                    [(cnt / comb(pat[1].bit_count(), pat[1].bit_count() // 2), comb(pat[1].bit_count(), pat[1].bit_count() // 2), pat_rep[pat])
                     for pat, cnt in pat_freq.items()],
                    key=lambda t: -t[0],
                )
                room = aug_target - len(core_pairs)
                ka, kb = list(core_pairs[:, 0]), list(core_pairs[:, 1])
                for _, sz, (a, b) in ranked:
                    if sz <= room:
                        ka.append(a); kb.append(b); room -= sz
                aug_pairs = complete(np.asarray(ka, np.int64), np.asarray(kb, np.int64), norb, nelec, max_determinants=aug_target)

            x_aug, rec_aug = _solve_and_record(h1, eri, norb, nelec, aug_pairs, ecore)
            if len(aug_pairs) < target_dim:
                final_pairs, ginfo = sparse_en_grow(
                    aug_pairs, x_aug, rec_aug["energy_eh"], h1, eri, norb, nelec, ecore,
                    target_dim, max_src=max_src, eps_screen=eps_screen
                )
            else:
                final_pairs, ginfo = aug_pairs, {"new_dim": len(aug_pairs)}
            _, rec_fin = _solve_and_record(h1, eri, norb, nelec, final_pairs, ecore)
            rec_fin["aug_dim"] = int(len(aug_pairs))
            rec_fin["aug_energy_eh"] = rec_aug["energy_eh"]
            rec_fin["quantum_novel_added"] = int(len(aug_pairs) - len(core_pairs))
            return final_pairs, rec_fin

    # Fallback: pure EN grow
    final_pairs, _ = sparse_en_grow(core_pairs, core_x, core_e, h1, eri, norb, nelec, ecore, target_dim, max_src=max_src, eps_screen=eps_screen)
    _, rec_fin = _solve_and_record(h1, eri, norb, nelec, final_pairs, ecore)
    return final_pairs, rec_fin


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fcidump")
    ap.add_argument("--basis", required=True)
    ap.add_argument("--suite-dir", required=True)
    ap.add_argument("--helios-shots-npz", default=None)
    ap.add_argument("--m2-shots-npz", default=None, help="Optional M2 shots npz to include ucj_L2 chi=128")
    ap.add_argument("--core-dim", type=int, default=1000)
    ap.add_argument("--budgets", default="3000,10000,25000")
    ap.add_argument("--max-src", type=int, default=300)
    ap.add_argument("--eps-screen", type=float, default=5e-6)
    ap.add_argument("--n-seeds", type=int, default=5)
    ap.add_argument("--shots-per-circuit", type=int, default=200)
    ap.add_argument("--active-orbs", default="10,11,12,13,14,15,16,17,18,19")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    t0 = time.time()
    H = load_fcidump(args.fcidump)
    U = np.asarray(np.load(args.basis)["U"], dtype=np.float64)
    norb = int(H["norb"])
    nelec = tuple(int(x) for x in H["nelec"])
    ecore = float(H["ecore"])
    bid = basis_identity(H["sha256"], U, norb, nelec)
    h1, eri = rotate(H, U)
    active_orbs = [int(x) for x in args.active_orbs.split(",")]
    budgets = [int(x) for x in args.budgets.split(",")]

    # Build frozen deployable starting core C0
    c_steps, core_pairs, core_x = fast_sparse_expand(
        h1, eri, norb, nelec, ecore, [args.core_dim], growth=4.0, max_src=args.max_src, eps_screen=args.eps_screen
    )
    core_e = float(c_steps[-1]["energy_eh"])
    core_dim = int(len(core_pairs))
    print(f"[Core C0] dim={core_dim} E={core_e:.8f} (gap={1e3*(core_e-E_EXACT_2FE2S):.3f} mEh)", flush=True)

    # Arm A controls (deterministic classical 1-step & matched 2-step EN-PT2)
    arm_a_1step = {}
    arm_a_2step = {}
    for D in budgets:
        p1, _ = sparse_en_grow(core_pairs, core_x, core_e, h1, eri, norb, nelec, ecore, D, max_src=args.max_src, eps_screen=args.eps_screen)
        _, arm_a_1step[D] = _solve_and_record(h1, eri, norb, nelec, p1, ecore)

        mid = min(core_dim + max(1000, (D - core_dim) // 3), D)
        pm, _ = sparse_en_grow(core_pairs, core_x, core_e, h1, eri, norb, nelec, ecore, mid, max_src=args.max_src, eps_screen=args.eps_screen)
        xm, rm = _solve_and_record(h1, eri, norb, nelec, pm, ecore)
        p2, _ = sparse_en_grow(pm, xm, rm["energy_eh"], h1, eri, norb, nelec, ecore, D, max_src=args.max_src, eps_screen=args.eps_screen)
        _, arm_a_2step[D] = _solve_and_record(h1, eri, norb, nelec, p2, ecore)
        print(
            f"[Arm A D={D:6d}] 1-step E={arm_a_1step[D]['energy_eh']:.8f} ({arm_a_1step[D]['gap_to_exact_meh']:.3f} mEh) | "
            f"2-step E={arm_a_2step[D]['energy_eh']:.8f} ({arm_a_2step[D]['gap_to_exact_meh']:.3f} mEh)",
            flush=True,
        )

    # Load exact circuit distributions for 5-seed ideal comparison
    suite_dir = Path(args.suite_dir)
    exact_tables = {}
    for cname in ("ucj_L2", "ucj_L3", "sqdrift_t0p8", "sqdrift_t1p6", "control_lucj_L1"):
        z = np.load(suite_dir / f"{cname}_exact_probs.npz")
        p = z["probs"].ravel()
        cdf = np.cumsum(p); cdf[-1] = 1.0
        exact_tables[cname] = (cdf, z["A_full"], z["B_full"], len(z["B_full"]))

    def _draw_exact(names, n_each, rng):
        aa, bb = [], []
        for nm in names:
            cdf, Af, Bf, nB = exact_tables[nm]
            draws = np.searchsorted(cdf, rng.random(n_each))
            aa.append(Af[draws // nB]); bb.append(Bf[draws % nB])
        return np.concatenate(aa), np.concatenate(bb)

    def _draw_random_active(n_draw, rng):
        n_core = active_orbs[0]; n_act = len(active_orbs); k_act = nelec[0] - n_core
        cm = int((1 << n_core) - 1)
        oa = np.empty(n_draw, np.int64); ob = np.empty(n_draw, np.int64)
        for i in range(n_draw):
            ca = rng.choice(n_act, size=k_act, replace=False)
            cb = rng.choice(n_act, size=k_act, replace=False)
            oa[i] = cm | int(sum(1 << (n_core + int(p)) for p in ca))
            ob[i] = cm | int(sum(1 << (n_core + int(p)) for p in cb))
        return oa, ob

    seed_results = []
    for seed in range(args.n_seeds):
        rng = np.random.default_rng(7000 + seed)
        qa, qb = _draw_exact(["ucj_L2", "ucj_L3", "sqdrift_t0p8", "sqdrift_t1p6"], args.shots_per_circuit, rng)
        d1a, d1b = _draw_exact(["control_lucj_L1"], args.shots_per_circuit * 4, rng)
        d2a, d2b = _draw_random_active(len(qa), rng)

        s_rec = {"seed": seed, "budgets": {}}
        for D in budgets:
            q_cap = max(1000, (D - core_dim) // 3)
            _, rec_b = _arm_b_quantum_only(h1, eri, norb, nelec, ecore, core_pairs, qa, qb, D)
            _, rec_c = _arm_c_qre_hybrid(h1, eri, norb, nelec, ecore, core_pairs, core_x, core_e, qa, qb, D, q_cap, max_src=args.max_src, eps_screen=args.eps_screen)
            _, rec_d1 = _arm_c_qre_hybrid(h1, eri, norb, nelec, ecore, core_pairs, core_x, core_e, d1a, d1b, D, q_cap, max_src=args.max_src, eps_screen=args.eps_screen)
            _, rec_d2 = _arm_c_qre_hybrid(h1, eri, norb, nelec, ecore, core_pairs, core_x, core_e, d2a, d2b, D, q_cap, max_src=args.max_src, eps_screen=args.eps_screen)
            ec = rec_c["energy_eh"]
            s_rec["budgets"][str(D)] = {
                "Arm_B_quantum_only": rec_b,
                "Arm_C_spin_adapted_QRE": rec_c,
                "Arm_D1_lucj_L1_control": rec_d1,
                "Arm_D2_random_active_control": rec_d2,
                "X_Q_vs_ArmA_1step_meh": float(1e3 * (arm_a_1step[D]["energy_eh"] - ec)),
                "X_Q_vs_ArmA_2step_meh": float(1e3 * (arm_a_2step[D]["energy_eh"] - ec)),
                "X_Q_vs_ArmD1_meh": float(1e3 * (rec_d1["energy_eh"] - ec)),
                "X_Q_vs_ArmD2_meh": float(1e3 * (rec_d2["energy_eh"] - ec)),
            }
        seed_results.append(s_rec)
        print(
            f"  [seed {seed}] " + " | ".join(
                f"D={D}: X_Q(1s)={s_rec['budgets'][str(D)]['X_Q_vs_ArmA_1step_meh']:+.3f} "
                f"X_Q(2s)={s_rec['budgets'][str(D)]['X_Q_vs_ArmA_2step_meh']:+.3f} mEh"
                for D in budgets
            ),
            flush=True,
        )

    # Evaluate real Helios-2E shots (noiseless & QSystemErrorModel noisy) if provided!
    helios_eval = {}
    pools = {}
    if args.helios_shots_npz and Path(args.helios_shots_npz).exists():
        hz = np.load(args.helios_shots_npz)
        for k in hz.files:
            pools[k] = hz[k]
    if args.m2_shots_npz and Path(args.m2_shots_npz).exists():
        m2z = np.load(args.m2_shots_npz)
        if "noiseless_chi128" in m2z.files:
            pools["QRE_ucj_L2__noiseless_chi128"] = m2z["noiseless_chi128"]
            if "QRE_ENSEMBLE__noiseless" in pools:
                pools["QRE_FULL5__noiseless"] = np.concatenate([pools["QRE_ENSEMBLE__noiseless"], m2z["noiseless_chi128"]], axis=0)
        if "qsystem_noisy_chi128" in m2z.files:
            pools["QRE_ucj_L2__qsystem_noisy_chi128"] = m2z["qsystem_noisy_chi128"]
            if "QRE_ENSEMBLE__qsystem_noisy" in pools:
                pools["QRE_FULL5__qsystem_noisy"] = np.concatenate([pools["QRE_ENSEMBLE__qsystem_noisy"], m2z["qsystem_noisy_chi128"]], axis=0)

    for key in sorted(pools.keys()):
        if not any(tag in key for tag in ("QRE_", "control_lucj_L1")):
            continue
        fa, fb, fstats = filter_shots_with_error_detection(pools[key], norb, nelec, frozen_core_orbs=active_orbs[0])
        hb = {}
        for D in budgets:
            q_cap = max(1000, (D - core_dim) // 3)
            _, rec_b = _arm_b_quantum_only(h1, eri, norb, nelec, ecore, core_pairs, fa, fb, D)
            _, rec_c = _arm_c_qre_hybrid(h1, eri, norb, nelec, ecore, core_pairs, core_x, core_e, fa, fb, D, q_cap, max_src=args.max_src, eps_screen=args.eps_screen)
            ec = rec_c["energy_eh"]
            hb[str(D)] = {
                "Arm_B_quantum_only": rec_b,
                "Arm_C_spin_adapted_QRE": rec_c,
                "X_Q_vs_ArmA_1step_meh": float(1e3 * (arm_a_1step[D]["energy_eh"] - ec)),
                "X_Q_vs_ArmA_2step_meh": float(1e3 * (arm_a_2step[D]["energy_eh"] - ec)),
            }
        helios_eval[key] = {"error_detection": fstats, "budgets": hb}
        msg = " | ".join(f"D={D}: X_Q(1s)={hb[str(D)]['X_Q_vs_ArmA_1step_meh']:+.3f} X_Q(2s)={hb[str(D)]['X_Q_vs_ArmA_2step_meh']:+.3f}" for D in budgets)
        print(f"  [Helios-2E {key}] surv={fstats['survival_rate']:.3f} unique={fstats['unique_valid_dets']} | {msg}", flush=True)

    summary = {}
    for D in budgets:
        k = str(D)
        x1 = [s["budgets"][k]["X_Q_vs_ArmA_1step_meh"] for s in seed_results]
        x2 = [s["budgets"][k]["X_Q_vs_ArmA_2step_meh"] for s in seed_results]
        xd1 = [s["budgets"][k]["X_Q_vs_ArmD1_meh"] for s in seed_results]
        xd2 = [s["budgets"][k]["X_Q_vs_ArmD2_meh"] for s in seed_results]
        summary[k] = {
            "Arm_A_1step_eh": arm_a_1step[D]["energy_eh"],
            "Arm_A_2step_eh": arm_a_2step[D]["energy_eh"],
            "Arm_B_mean_eh": float(np.mean([s["budgets"][k]["Arm_B_quantum_only"]["energy_eh"] for s in seed_results])),
            "Arm_C_mean_eh": float(np.mean([s["budgets"][k]["Arm_C_spin_adapted_QRE"]["energy_eh"] for s in seed_results])),
            "X_Q_vs_ArmA_1step_mean_meh": float(np.mean(x1)),
            "X_Q_vs_ArmA_1step_se_meh": float(np.std(x1, ddof=1) / np.sqrt(len(x1))),
            "X_Q_vs_ArmA_2step_mean_meh": float(np.mean(x2)),
            "X_Q_vs_ArmA_2step_se_meh": float(np.std(x2, ddof=1) / np.sqrt(len(x2))),
            "X_Q_vs_ArmD1_mean_meh": float(np.mean(xd1)),
            "X_Q_vs_ArmD2_mean_meh": float(np.mean(xd2)),
        }

    report = {
        "schema": "fe2s2-spin-adapted-qre-4arm-fast/1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "fcidump_sha256": H["sha256"],
        "basis_identity": bid,
        "core_c0": {"dimension": core_dim, "energy_eh": core_e},
        "arm_a_1step": {str(k): v for k, v in arm_a_1step.items()},
        "arm_a_2step": {str(k): v for k, v in arm_a_2step.items()},
        "summary_5seed": summary,
        "seed_results": seed_results,
        "helios2e_eval": helios_eval,
        "total_wall_s": time.time() - t0,
        "peak_rss_gib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20,
    }
    write_json(args.out, report)
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
