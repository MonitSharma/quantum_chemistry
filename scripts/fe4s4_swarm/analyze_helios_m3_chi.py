"""Compute Milestone 3 72-qubit Helios-2E MPS chi-convergence & noise-resilience summary."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--harvest", type=Path, default=Path("results/fe4s4_swarm/helios_2e_m3/helios_2e_harvest.json"))
    ap.add_argument("--out", type=Path, default=Path("results/fe4s4_swarm/helios_2e_m3/chi_convergence_summary.json"))
    args = ap.parse_args()

    h = json.loads(args.harvest.read_text(encoding="utf-8"))
    jobs = h["jobs"]
    ref = jobs["frag4_chi128_ideal"]["sample_diagnostics"]
    ref_oa = np.asarray(ref["occ_a_avg"], dtype=float)
    ref_ob = np.asarray(ref["occ_b_avg"], dtype=float)
    ref_occ = ref_oa + ref_ob
    ref_sz = np.asarray(ref["frag_sz_sz_corr"], dtype=float)

    rows = []
    total_hqc = 0.0
    total_shots = 0
    for key, rec in jobs.items():
        if "sample_diagnostics" not in rec:
            continue
        d = rec["sample_diagnostics"]
        oa = np.asarray(d["occ_a_avg"], dtype=float)
        ob = np.asarray(d["occ_b_avg"], dtype=float)
        occ = oa + ob
        sz = np.asarray(d["frag_sz_sz_corr"], dtype=float)
        hqc = float(rec.get("nexus_cost_hqc") or 0.0)
        total_hqc += hqc
        total_shots += int(d["total_shots"])

        # Expected shot noise floor for 100 shots on Bernoulli marginals: sqrt(p(1-p)/100) ~ 0.03-0.05
        marg_a_max = float(np.abs(oa - ref_oa).max())
        marg_b_max = float(np.abs(ob - ref_ob).max())
        occ_mae = float(np.abs(occ - ref_occ).mean())
        sz_mae = float(np.abs(sz - ref_sz).mean())
        sz_pair_12_34 = float(sz[0, 1] + sz[2, 3])
        sz_pair_13_24 = float(sz[0, 2] + sz[1, 3])
        sz_pair_14_23 = float(sz[0, 3] + sz[1, 2])
        inferred_pairing = max(
            [("12_34", sz_pair_12_34), ("13_24", sz_pair_13_24), ("14_23", sz_pair_14_23)],
            key=lambda x: x[1],
        )[0]
        row = dict(
            key=key,
            circuit_name=rec["circuit_name"],
            chi=rec["chi"],
            noisy=rec["noisy"],
            job_id=rec["job_id"],
            nexus_cost_hqc=round(hqc, 2),
            shots_parsed=int(d["total_shots"]),
            joint_in_sector_frac=float(d["joint_in_sector_frac"]),
            unique_alpha=int(d["unique_alpha_in_sector"]),
            unique_beta=int(d["unique_beta_in_sector"]),
            mean_rank_a=round(float(d["mean_rank_a_in_sector"]), 3),
            mean_rank_b=round(float(d["mean_rank_b_in_sector"]), 3),
            occ_mae_vs_chi128=round(occ_mae, 4),
            marg_max_vs_chi128=round(max(marg_a_max, marg_b_max), 4),
            sz_corr_mae_vs_chi128=round(sz_mae, 4),
            inferred_pairing=inferred_pairing,
            pair_score_12_34=round(sz_pair_12_34, 3),
            pair_score_14_23=round(sz_pair_14_23, 3),
            pair_score_13_24=round(sz_pair_13_24, 3),
            frag_mean_elec=d["frag_mean_elec"],
            parse_meta=rec.get("parse_meta"),
        )
        rows.append(row)
        print(
            f"{key:20s} chi={rec['chi']:3d} noisy={str(rec['noisy']):5s} "
            f"hqc={hqc:5.2f} shots={d['total_shots']:3d} sec={d['joint_in_sector_frac']:.3f} "
            f"occ_MAE={occ_mae:.4f} sz_MAE={sz_mae:.3f} pair={inferred_pairing}({sz_pair_12_34:+.2f})",
            flush=True,
        )

    out = dict(
        device="Helios-2E",
        is_real_qpu=False,
        n_jobs_completed=len(rows),
        total_shots=total_shots,
        total_hqc=round(total_hqc, 2),
        ibm_kingston_72q_sector_frac=166 / 1765772,
        noisy_survival_gain_vs_kingston=round(
            next((r["joint_in_sector_frac"] for r in rows if r["noisy"]), 0.0) / (166 / 1765772), 1
        ),
        runs=rows,
    )
    args.out.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"TOTAL: {len(rows)} jobs, {total_shots} shots, {total_hqc:.2f} HQC -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
