"""Harvest all Track B Helios-2E noisy spin-quench jobs (including in-flight t=4.0) & build publication figure.

Reads:
  - results/track_b_spin_dynamics/exact_20q_quench_reference.json
  - Saved local `helios2e_noisy_t*.npz` files (t = 0.8, 1.6, 2.5)
  - Queries Nexus project `qchem-track-b-spin-dynamics` for `t = 4.0` (`f43a595b-31f3-4f78-a08c-902c60d587dc`)
    and downloads its `.npz` automatically if COMPLETED (zero re-submission / zero extra HQC!).

Produces:
  - results/track_b_spin_dynamics/track_b_helios2e_harvested_summary.json
  - research/figures/track_b_fe4s4_spin_quench_dynamics.{png,svg}
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/track_b"))
sys.path.insert(0, str(ROOT / "scripts/fe2s2_swarm"))

from exact_20q_fe4s4_spin_quench import (  # noqa: E402
    apply_heisenberg_edge_vec,
    enumerate_sector_basis,
    site_observables,
)
from helios2e_runner import parse_qir_labeled_results  # noqa: E402
from run_track_b_helios2e import analyze_20q_shots  # noqa: E402

JOBS_MAP = {
    0.8: ("ca3ed6b9-be5f-4193-8d3e-e061583fab88", 1, 72, "helios2e_noisy_t0p8_20261130T041714Z.npz", 49.88),
    1.6: ("315d73f3-a0a5-4616-bac9-d3577909eb2e", 2, 144, "helios2e_noisy_t1p6_20261130T041714Z.npz", 86.36),
    2.5: ("a0efb25b-648c-4761-8983-9eb3e4345b6c", 3, 216, "helios2e_noisy_t2p5_20261130T041714Z.npz", 122.84),
    4.0: ("f43a595b-31f3-4f78-a08c-902c60d587dc", 4, 288, "helios2e_noisy_t4p0_20261130T041714Z.npz", None),
}


def main() -> int:
    out_dir = ROOT / "results/track_b_spin_dynamics"
    ref = json.loads((out_dir / "exact_20q_quench_reference.json").read_text(encoding="utf-8"))
    init_bits = ref["quench_init_bits"]
    edges = [(int(i), int(j), float(v)) for i, j, v in ref["compressed_24_edges"]]

    states, idx_map = enumerate_sector_basis(20, 10)
    psi0 = np.zeros(len(states), dtype=np.complex128)
    psi0[idx_map[sum(int(b) << q for q, b in enumerate(init_bits))]] = 1.0

    # Check if t=4.0 finished on Nexus and download if needed
    npz4 = out_dir / JOBS_MAP[4.0][3]
    cost4 = None
    stat4 = "UNKNOWN"
    try:
        import qnexus as qnx

        j4 = qnx.jobs.get(id=JOBS_MAP[4.0][0])
        st4 = qnx.jobs.status(j4)
        stat4 = str(st4.status)
        try:
            cost4 = float(qnx.jobs.cost(j4))
        except Exception:
            pass
        print(f"[Nexus t=4.0] job_id={JOBS_MAP[4.0][0]} status={stat4} cost={cost4}", flush=True)
        if "COMPLETED" in stat4 and not npz4.exists():
            res4 = qnx.jobs.results(j4)[0].download_result()
            raw_txt = res4.results if hasattr(res4, "results") else str(res4)
            arr4 = parse_qir_labeled_results(raw_txt, n_qubits=20)
            np.savez_compressed(npz4, shots=arr4)
            print(f"  Downloaded t=4.0 shots ({arr4.shape}) -> {npz4}", flush=True)
    except Exception as exc:
        print(f"[Nexus check note] {exc}", flush=True)

    # Analyze all available noisy Helios-2E points
    hw_points = []
    tot_hqc = 0.0
    for t_val, (jid, n_st, n2q, fname, known_cost) in JOBS_MAP.items():
        p = out_dir / fname
        if not p.exists():
            continue
        shots = np.load(p)["shots"]
        meas = analyze_20q_shots(shots)

        # Ideal 1st-order Trotter reference for this exact circuit
        psi_c = psi0.copy()
        dt = t_val / n_st
        for _ in range(n_st):
            for i, j, jij in edges:
                psi_c = apply_heisenberg_edge_vec(psi_c, states, i, j, dt * jij)
        obs_id = site_observables(psi_c, states)
        mae_raw = float(np.mean(np.abs(np.array(meas["raw"]["fe_sz"]) - np.array(obs_id["fe_sz"]))))
        mae_ps = float(np.mean(np.abs(np.array(meas["postselected_sz0"]["fe_sz"]) - np.array(obs_id["fe_sz"]))))
        c_hqc = cost4 if (t_val == 4.0 and cost4 is not None) else (known_cost or 0.0)
        tot_hqc += c_hqc
        pt = dict(
            t=t_val,
            job_id=jid,
            n_steps=n_st,
            n_rzz=n2q,
            cost_hqc=c_hqc,
            sz0_survival_frac=meas["sz0_survival_frac"],
            ideal_circuit_fe_sz=obs_id["fe_sz"],
            noisy_raw_fe_sz=meas["raw"]["fe_sz"],
            noisy_ps_fe_sz=meas["postselected_sz0"]["fe_sz"],
            noisy_ps_fe_sz_se=meas["postselected_sz0"]["fe_sz_se"],
            ideal_corr_13=obs_id["fe_sz_corr"][0][2],
            noisy_ps_corr_13=meas["postselected_sz0"]["fe_sz_corr"][0][2],
            mae_raw_vs_ideal=round(mae_raw, 5),
            mae_ps_vs_ideal=round(mae_ps, 5),
        )
        hw_points.append(pt)
        print(
            f"  [t={t_val:3.1f} | {n2q:3d} RZZ] Sz=0 surv={meas['sz0_survival_frac']*100:5.1f}% | "
            f"MAE_ps={mae_ps:.4f} (raw={mae_raw:.4f}) | Fe1={meas['postselected_sz0']['fe_sz'][0]:+.3f} "
            f"(ideal {obs_id['fe_sz'][0]:+.3f}) | Fe2={meas['postselected_sz0']['fe_sz'][1]:+.3f} "
            f"(ideal {obs_id['fe_sz'][1]:+.3f}) | cost={c_hqc:.2f} HQC",
            flush=True,
        )

    summary = dict(
        schema="track-b-fe4s4-20q-helios2e-harvest/1",
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        real_qpu_submissions=0,
        emulator_system="Helios-2E (QSystemErrorModel, chi=256, 200 shots/pt)",
        t4_status=stat4,
        n_points_harvested=len(hw_points),
        total_emulator_hqc=round(tot_hqc, 2),
        points=hw_points,
    )
    out_json = out_dir / "track_b_helios2e_harvested_summary.json"
    out_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    # --- Build Publication-Grade 3-Panel Track B Figure ---
    fig, axs = plt.subplots(1, 3, figsize=(14.4, 4.6), gridspec_kw={"width_ratios": [1.25, 1.1, 1.0]})

    ts_ref = [r["t"] for r in ref["timeline"]]
    fe_cols = ["#004C8C", "#009E73", "#D55E00", "#7A5195"]
    fe_names = ["Fe1 (quenched ↑)", "Fe2 (dimer A ↑)", "Fe3 (quenched ↓)", "Fe4 (dimer B ↓)"]

    # Panel (a): Real-time Fe-site spin waves (Exact comp24 curve vs Noisy Helios-2E points!)
    ax = axs[0]
    ax.axhline(0, color="#9CA3AF", lw=0.8, ls="--")
    for k in range(4):
        ys_comp = [r["comp24_exact"]["fe_sz"][k] for r in ref["timeline"]]
        ax.plot(ts_ref, ys_comp, "-", color=fe_cols[k], lw=1.8, alpha=0.85, label=fe_names[k])
        if hw_points:
            th = [p["t"] for p in hw_points]
            yh = [p["noisy_ps_fe_sz"][k] for p in hw_points]
            eh = [p["noisy_ps_fe_sz_se"][k] for p in hw_points]
            ax.errorbar(th, yh, yerr=eh, fmt="o", color=fe_cols[k], ms=5.8, capsize=3,
                        mec="white", mew=0.7, zorder=5)
    ax.plot([], [], "ko", ms=5.5, label="Noisy Helios-2E (200 sh, ±1σ)")
    ax.set_xlabel("Dimensionless Time t (units of 1/J_max)")
    ax.set_ylabel("Site Magnetization ⟨S_z^(Fe)⟩")
    ax.set_xlim(-0.15, 6.2)
    ax.set_ylim(-2.75, 2.75)
    ax.set_title("(a) 20q [4Fe–4S] Real-Time Spin Waves (Helios-2E)", loc="left", fontweight="bold", fontsize=9.8)
    ax.legend(loc="upper right", fontsize=7.2, frameon=True, framealpha=0.95)
    ax.grid(True, alpha=0.3)

    # Panel (b): The Classical DMRG Entanglement Wall S_cut(t) & M_req(t)
    ax = axs[1]
    s_cut = [r["full_exact"]["S_cut_nats"] for r in ref["timeline"]]
    m_req = [r["full_exact"]["M_req_1e4"] for r in ref["timeline"]]
    s_gs = ref["static_ground_state"]["S_cut_nats"]
    ax.plot(ts_ref, s_cut, "o-", color="#004C8C", lw=2.0, ms=5.5, label="Quench S_cut(t) [Fe1–Fe2 | Fe3–Fe4]")
    ax.axhline(s_gs, color="#D55E00", ls="--", lw=1.2, label=f"Static ground state S_cut = {s_gs:.2f}")
    ax.set_xlabel("Dimensionless Time t")
    ax.set_ylabel("Bipartite Entropy S_cut (nats)", color="#004C8C")
    ax.tick_params(axis="y", labelcolor="#004C8C")
    ax.set_ylim(-0.2, 4.9)
    ax.set_title("(b) Classical MPS Entanglement Wall", loc="left", fontweight="bold", fontsize=9.8)
    ax.grid(True, alpha=0.3)

    ax2 = ax.twinx()
    ax2.plot(ts_ref, m_req, "s--", color="#009E73", lw=1.6, ms=4.8, label="Min MPS bond dim M_req (ε=10⁻⁴)")
    ax2.set_ylabel("Required MPS Bond Dim M_req", color="#009E73")
    ax2.tick_params(axis="y", labelcolor="#009E73")
    ax2.set_ylim(-20, 860)
    lines1, labs1 = ax.get_legend_handles_labels()
    lines2, labs2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labs1 + labs2, loc="lower right", fontsize=7.1, frameon=True, framealpha=0.95)

    # Panel (c): Helios-2E All-to-All Circuit Fidelity (Sz=0 Survival & MAE vs RZZ Depth)
    ax = axs[2]
    if hw_points:
        rzzs = [p["n_rzz"] for p in hw_points]
        survs = [p["sz0_survival_frac"] * 100 for p in hw_points]
        maes = [p["mae_ps_vs_ideal"] for p in hw_points]
        ax.plot(rzzs, survs, "D-", color="#004C8C", lw=2.0, ms=6.2, label="Exact Sz=0 sector survival (%)")
        for x, y in zip(rzzs, survs):
            ax.text(x, y + 2.5, f"{y:.1f}%", ha="center", va="bottom", fontsize=8.0, color="#004C8C", fontweight="bold")
        ax.set_xlabel("Native All-to-All RZZ Gates (0 CX, 0 SWAP)")
        ax.set_ylabel("Sz=0 Symmetry Survival (%)", color="#004C8C")
        ax.tick_params(axis="y", labelcolor="#004C8C")
        ax.set_ylim(55, 108)
        ax.set_xlim(min(rzzs) - 25, max(rzzs) + 30)
        ax.set_title("(c) Helios-2E Fidelity & Accuracy", loc="left", fontweight="bold", fontsize=9.8)
        ax.grid(True, alpha=0.3)

        ax3 = ax.twinx()
        ax3.bar(rzzs, maes, width=22, color="#E69F00", alpha=0.55, label="Post-selected ⟨Sz⟩ MAE")
        ax3.set_ylabel("Magnetization MAE vs. Ideal", color="#B45309")
        ax3.tick_params(axis="y", labelcolor="#B45309")
        ax3.set_ylim(0, 0.20)
        l1, lb1 = ax.get_legend_handles_labels()
        l2, lb2 = ax3.get_legend_handles_labels()
        ax.legend(l1 + l2, lb1 + lb2, loc="lower left", fontsize=7.2, frameon=True, framealpha=0.95)

    fig.suptitle(
        "Track B: 20-Qubit Ab-Initio [4Fe–4S] Spin-Quench Dynamics — Classical Entanglement Explosion vs. All-to-All Helios-2E",
        fontsize=10.8, fontweight="bold", y=0.99,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig_path = ROOT / "research/figures/track_b_fe4s4_spin_quench_dynamics.png"
    for ext in ("png", "svg"):
        fig.savefig(fig_path.with_suffix(f".{ext}"), dpi=220, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {out_json} & {fig_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
