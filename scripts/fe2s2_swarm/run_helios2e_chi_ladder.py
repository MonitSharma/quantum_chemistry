"""Milestone 2: Calibrate 40-qubit Helios-2E MPS chi ladder against exact (15a,15b) ffsim.

Reads:
  - circuit_40q_rzz.qasm (or circuit_40q_cx.qasm)
  - exact_reference.json & exact_top_dets.npz (from SMU exact ffsim simulation)

Runs:
  1. Free Helios-2SC syntax & cost check.
  2. Helios-2E NoErrorModel across chi = 16, 32, 64, 128, 256 (and optional 512).
  3. Helios-2E QSystemErrorModel (realistic Helios-2E hardware noise) at chi = 256.

Measures exact agreement with 40q ffsim ground truth:
  - (N_alpha=15, N_beta=15) conservation / survival rate
  - Marginal occupation max/L2 error vs exact ffsim (and vs finite-shot SE)
  - Two-orbital covariance max/Frobenius error vs exact ffsim
  - Excitation-rank distribution TV distance vs exact ffsim
  - Exact top-5000 support hit fraction & mean exact probability of sampled dets

STRICT SAFETY: Helios-2SC and Helios-2E ONLY. ZERO real QPU submissions.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.fe2s2_swarm.helios2e_runner import (
    pytket_to_clean_qir_bitcode,
    qasm2_to_pytket,
    run_helios2e_job,
    run_helios2sc_syntax_check,
)


def _shots_to_alpha_beta(shots: np.ndarray, norb: int) -> tuple[np.ndarray, np.ndarray]:
    """Convert (n_shots, 2*norb) uint8 bit array into int64 (alpha, beta) bitmasks.

    Qubit ordering (matches ffsim JW): qubits 0..norb-1 = alpha, qubits norb..2*norb-1 = beta.
    """
    bits = (np.int64(1) << np.arange(norb, dtype=np.int64))
    alpha = shots[:, :norb].astype(np.int64) @ bits
    beta = shots[:, norb : 2 * norb].astype(np.int64) @ bits
    return alpha, beta


def _evaluate_shots_vs_exact(
    shots: np.ndarray,
    norb: int,
    nelec: tuple[int, int],
    exact_means: np.ndarray,
    exact_cov: np.ndarray,
    exact_rank_probs: np.ndarray,
    top_map: dict[tuple[int, int], float],
) -> dict:
    n_shots = len(shots)
    na = shots[:, :norb].sum(axis=1)
    nb = shots[:, norb : 2 * norb].sum(axis=1)
    valid_mask = (na == nelec[0]) & (nb == nelec[1])
    total_n_mask = (na + nb) == sum(nelec)
    n_valid = int(valid_mask.sum())

    # Metrics on ALL raw shots AND on particle-number-postselected valid shots
    def _dist_metrics(arr: np.ndarray) -> dict:
        if len(arr) == 0:
            return {"count": 0}
        m_emp = arr.mean(axis=0)
        centered = arr - m_emp
        cov_emp = (centered.T @ centered) / len(arr)
        diff_m = np.abs(m_emp - exact_means)
        # Expected finite-shot SE per qubit
        se_m = np.sqrt(np.maximum(exact_means * (1.0 - exact_means), 0.0) / len(arr))
        # Z-score only on active (non-frozen) qubits where se > 1e-6
        act = se_m > 1e-6
        z_scores = np.abs(m_emp[act] - exact_means[act]) / se_m[act] if np.any(act) else np.array([0.0])

        diff_cov = np.abs(cov_emp - exact_cov)

        alpha, beta = _shots_to_alpha_beta(arr, norb)
        hf_a = int((1 << nelec[0]) - 1)
        hf_b = int((1 << nelec[1]) - 1)
        ranks = np.array(
            [(((int(a) ^ hf_a).bit_count() + (int(b) ^ hf_b).bit_count()) // 2) for a, b in zip(alpha, beta)],
            dtype=np.int64,
        )
        max_r = max(len(exact_rank_probs) - 1, int(ranks.max()) if len(ranks) else 0)
        emp_r = np.zeros(max_r + 1, dtype=np.float64)
        for r in ranks:
            emp_r[r] += 1.0 / len(arr)
        ex_r = np.zeros(max_r + 1, dtype=np.float64)
        ex_r[: len(exact_rank_probs)] = exact_rank_probs
        rank_tv = float(0.5 * np.sum(np.abs(emp_r - ex_r)))

        # Top-5000 support overlap & mean exact probability
        probs_of_shots = [top_map.get((int(a), int(b)), 0.0) for a, b in zip(alpha, beta)]
        in_top = sum(1 for p in probs_of_shots if p > 0.0)
        unique_dets = len(set(zip(alpha.tolist(), beta.tolist())))
        p_hf_emp = float(np.mean((alpha == hf_a) & (beta == hf_b)))
        return {
            "count": int(len(arr)),
            "unique_dets": int(unique_dets),
            "p_hf_empirical": p_hf_emp,
            "marginal_max_abs_err": float(diff_m.max()),
            "marginal_l2_err": float(np.linalg.norm(m_emp - exact_means)),
            "marginal_active_rms_zscore": float(np.sqrt(np.mean(z_scores ** 2))),
            "marginal_active_max_zscore": float(z_scores.max()),
            "cov_max_abs_err": float(diff_cov.max()),
            "cov_frobenius_err": float(np.linalg.norm(cov_emp - exact_cov)),
            "rank_tv_distance": rank_tv,
            "rank_hist": {str(k): float(v) for k, v in enumerate(emp_r) if v > 0},
            "in_exact_top5000_frac": float(in_top / len(arr)),
            "mean_exact_prob_of_samples": float(np.mean(probs_of_shots)),
        }

    return {
        "n_shots": int(n_shots),
        "n_valid_sector": n_valid,
        "valid_sector_rate": float(n_valid / max(n_shots, 1)),
        "total_n_conservation_rate": float(total_n_mask.sum() / max(n_shots, 1)),
        "raw_metrics": _dist_metrics(shots),
        "postselected_metrics": _dist_metrics(shots[valid_mask]),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qasm", required=True)
    ap.add_argument("--exact-json", required=True)
    ap.add_argument("--exact-npz", required=True)
    ap.add_argument("--project", default="fe2s2-swarm-helios2e-calib")
    ap.add_argument("--chis", default="16,32,64,128,256")
    ap.add_argument("--noisy-chi", type=int, default=256)
    ap.add_argument("--shots", type=int, default=500)
    ap.add_argument("--max-cost-per-job", type=float, default=150.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--reuse-job", action="append", default=[],
                    help="Optional label=job_id to reuse an already submitted Nexus job")
    ap.add_argument("--out-json", default="results/fe2s2_swarm/m2_helios2e_chi_ladder.json")
    ap.add_argument("--out-shots-npz", default="results/fe2s2_swarm/m2_helios2e_chi_ladder_shots.npz")
    args = ap.parse_args()

    import qnexus as qnx
    from scripts.fe2s2_swarm.helios2e_runner import make_helios2e_config, parse_qir_labeled_results

    reuse_map = {}
    for item in args.reuse_job:
        k, v = item.split("=", 1)
        reuse_map[k.strip()] = v.strip()

    exact_ref = json.loads(Path(args.exact_json).read_text(encoding="utf-8"))
    exact_npz = np.load(args.exact_npz)
    norb = int(exact_ref["norb"])
    nelec = tuple(int(x) for x in exact_ref["nelec"])
    nq = 2 * norb

    exact_means = np.asarray(exact_npz["marginal_occ"], dtype=np.float64)
    exact_cov = np.asarray(exact_npz["pair_cov"], dtype=np.float64)
    exact_rank_probs = np.asarray(exact_npz["rank_probs"], dtype=np.float64)
    top_map = {
        (int(a), int(b)): float(p)
        for a, b, p in zip(exact_npz["top_alpha"], exact_npz["top_beta"], exact_npz["top_prob"])
    }

    qasm_str = Path(args.qasm).read_text(encoding="utf-8")
    circ = qasm2_to_pytket(qasm_str)
    qir_bc, _, qir_stats = pytket_to_clean_qir_bitcode(circ, name="fe2s2_40q_calib")

    project = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(project)
    qir_ref = qnx.qir.upload(
        qir=qir_bc,
        name=f"fe2s2_40q_calib_{int(time.time())}",
        project=project,
    )

    # Step 1: Free Helios-2SC syntax & cost check
    sc_rec = run_helios2sc_syntax_check(qir_ref, nq, project, name="fe2s2_40q_calib_2sc")
    print("Helios-2SC:", json.dumps(sc_rec, indent=2), flush=True)

    chis = [int(x) for x in args.chis.split(",") if x.strip()]
    job_specs = [(f"noiseless_chi{chi}", "noiseless", chi, False) for chi in chis]
    job_specs.append((f"qsystem_noisy_chi{args.noisy_chi}", "qsystem_noisy", args.noisy_chi, True))

    # Step 2: Submit ALL Helios-2E jobs IN PARALLEL (reusing any already-submitted job IDs!)
    pending = []
    for label, mode, chi, noisy in job_specs:
        cfg = make_helios2e_config(chi=chi, precision=64, noisy=noisy, error_model_name="alpha")
        t_sub = time.time()
        if label in reuse_map:
            job = qnx.jobs.get(id=reuse_map[label])
            print(f"Reusing existing Helios-2E job {label}: {job.id}", flush=True)
        else:
            job = qnx.start_execute_job(
                programs=[qir_ref],
                n_shots=[args.shots],
                n_qubits=[nq],
                max_cost=[args.max_cost_per_job],
                backend_config=cfg,
                name=f"fe2s2_40q_{label}",
                project=project,
            )
            print(f"Submitted Helios-2E {label}: {job.id}", flush=True)
        pending.append((label, mode, chi, noisy, cfg, job, t_sub))

    # Step 3: Collect all results as they finish
    runs = []
    saved_shots = {}
    total_hqc = 0.0
    total_shots = 0
    for label, mode, chi, noisy, cfg, job, t_sub in pending:
        qnx.jobs.wait_for(job)
        st = qnx.jobs.status(job)
        res_obj = qnx.jobs.results(job)[0].download_result()
        shots = parse_qir_labeled_results(res_obj.results, nq)
        meta = {
            "job_id": str(job.id),
            "status": str(st.status),
            "cost_hqc": float(st.cost) if st.cost is not None else None,
            "wall_s": time.time() - t_sub,
            "n_shots_requested": int(args.shots),
            "n_shots_received": int(len(shots)),
            "chi": chi,
            "precision": 64,
            "noisy": noisy,
            "config_dump": cfg.model_dump(mode="json"),
        }
        ev = _evaluate_shots_vs_exact(shots, norb, nelec, exact_means, exact_cov, exact_rank_probs, top_map)
        saved_shots[label] = shots
        if meta["cost_hqc"] is not None:
            total_hqc += float(meta["cost_hqc"])
        total_shots += int(meta["n_shots_received"])
        runs.append({"label": label, "mode": mode, "chi": chi, "job": meta, "eval_vs_exact_ffsim": ev})
        m_key = "postselected_metrics" if noisy else "raw_metrics"
        print(
            f"  [DONE] {label:24s}: valid={ev['valid_sector_rate']:.4f} "
            f"marg_max={ev[m_key].get('marginal_max_abs_err', -1):.4f} "
            f"rms_z={ev[m_key].get('marginal_active_rms_zscore', -1):.2f} "
            f"rank_TV={ev[m_key].get('rank_tv_distance', -1):.4f} "
            f"cost={meta['cost_hqc']} wall={meta['wall_s']:.1f}s",
            flush=True,
        )

    out_npz = Path(args.out_shots_npz)
    out_npz.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out_npz, **saved_shots)

    report = {
        "schema": "fe2s2-helios2e-chi-ladder/1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "project": {"name": args.project, "id": str(project.id)},
        "qir_ref_id": str(qir_ref.id),
        "qir_stats": qir_stats,
        "exact_reference_summary": {
            "fcidump_sha256": exact_ref["fcidump_sha256"],
            "basis_identity": exact_ref["basis_identity"],
            "energy_eh": exact_ref["exact_ffsim"]["energy_eh"],
            "s2": exact_ref["exact_ffsim"]["s2"],
            "p_hf": exact_ref["exact_ffsim"]["p_hf"],
            "entropy_nats": exact_ref["exact_ffsim"]["entropy_nats"],
            "rank_probs": exact_ref["exact_ffsim"]["rank_probs"],
            "ideal_sqd_mean_eh": exact_ref["ideal_sqd_mean_eh"],
            "ideal_sqd_std_eh": exact_ref["ideal_sqd_std_eh"],
        },
        "helios2sc": sc_rec,
        "runs": runs,
        "shots_npz": str(out_npz),
        "resource_ledger": {
            "real_qpu_submissions": 0,
            "emulator_system": "Helios-2E",
            "total_emulator_shots": total_shots,
            "total_emulator_hqc": total_hqc,
        },
    }
    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
    print("Wrote", out_json)


if __name__ == "__main__":
    main()
