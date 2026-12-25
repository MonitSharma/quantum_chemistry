"""Comprehensive analysis & calibration plotter for [4Fe-4S] 20q-36q Spin+Ligand Dynamics.

Strictly reads verified local artifacts in `results/track_b_spin_dynamics/` and
`results/hardware_bundle_a_helios1/` (read-only) and produces:
  - `results/track_b_spin_dynamics/track_b_v3_consolidated_analysis.json`
  - `results/track_b_spin_dynamics/figures/track_b_v3_entanglement_and_solvers.{png,svg}`
  - `results/track_b_spin_dynamics/figures/track_b_v3_helios1e_vs_solvers.{png,svg}`

Never conflates `Helios-1E` (noisy emulator) with real `Helios-1` QPU hardware.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/track_b"))

from run_helios1_track_b_campaign import analyze_nq_shots, parse_qir_strict_dedup  # noqa: E402


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_real_dec2_helios1_20q(init_bits_20: list[int]) -> list[dict]:
    """Re-decode Dec 2 real Helios-1 20q Track B shots directly from archived .tsv.gz with strict dedup."""
    hw_dir = ROOT / "results/hardware_bundle_a_helios1"
    audit = json.loads((hw_dir / "bundle_a_physics_audit.json").read_text(encoding="utf-8"))
    files = {
        0.8: "tb_t0p8_helios1_raw_20261201T062030Z.tsv.gz",
        1.6: "tb_t1p6_helios1_raw_20261201T062030Z.tsv.gz",
        2.5: "tb_t2p5_helios1_raw_20261201T062030Z.tsv.gz",
        4.0: "tb_t4p0_helios1_raw_20261201T062030Z.tsv.gz",
    }
    rows = []
    for pt in audit["track_b_points"]:
        t_val = pt["t"]
        gz_p = hw_dir / files[t_val]
        with gzip.open(gz_p, "rt", encoding="utf-8") as gz:
            raw_txt = gz.read()
        shots, pmeta = parse_qir_strict_dedup(raw_txt, n_qubits=20, expected_shots=200)
        phys = analyze_nq_shots(shots, init_bits_20)
        rows.append({
            "t": t_val,
            "n_rzz": pt["n_rzz"],
            "real_hw_cost_hqc": pt["cost_hqc"],
            "raw_tsv_gz": str(gz_p.relative_to(ROOT).as_posix()),
            "raw_tsv_gz_sha256": sha256_file(gz_p),
            "parse_meta": pmeta,
            "sz0_survival_frac": phys["sz0_survival_frac"],
            "fe_sz_hw_ps": phys["postselected_sz0"]["fe_sz"],
            "fe_sz_hw_se": phys["postselected_sz0"]["fe_sz_se"],
            "fe_sz_ideal_trotter": pt["fe_sz_ideal"],
            "fe_sz_corr_equal_time": phys["postselected_sz0"]["fe_sz_corr_equal_time"],
            "fe_sz_corr_two_time_t_0": phys["postselected_sz0"]["fe_sz_corr_two_time_t_0"],
            "mae_ps_vs_ideal": pt["mae_ps"],
            "mae_raw_vs_ideal": pt["mae_raw"],
        })
    return rows


def main() -> int:
    res_dir = ROOT / "results/track_b_spin_dynamics"
    fig_dir = res_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    ref20 = json.loads((res_dir / "exact_20q_quench_reference.json").read_text(encoding="utf-8"))
    init20 = ref20["quench_init_bits"]
    real_hw = load_real_dec2_helios1_20q(init20)

    out = {
        "schema": "track-b-v3-consolidated-analysis/1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "real_dec2_helios1_20q_redecoded": real_hw,
    }

    # Optional: load SelenePlus harvested point (explicitly labeled SelenePlus, NOT Helios-1E and NOT real Helios-1!)
    sp_p = res_dir / "seleneplus_campaign_manifest.json"
    if sp_p.exists():
        sp = json.loads(sp_p.read_text(encoding="utf-8"))
        sp_rows = []
        for hw in real_hw:
            t_val = hw["t"]
            n_st = {0.8: 1, 1.6: 2, 2.5: 3, 4.0: 4}[t_val]
            k = f"tb_20q_t{str(t_val).replace('.', 'p')}_s{n_st}"
            je = sp.get("jobs", {}).get(k, {})
            if je.get("status") != "COMPLETED":
                continue
            ep = je["physics"]["postselected_sz0"]
            sz_hw = np.array(hw["fe_sz_hw_ps"])
            se_hw = np.array(hw["fe_sz_hw_se"])
            sz_em = np.array(ep["fe_sz"])
            se_em = np.array(ep["fe_sz_se"])
            sz_id = np.array(hw["fe_sz_ideal_trotter"])
            diff_em_hw = np.abs(sz_em - sz_hw)
            z_em_hw = diff_em_hw / np.sqrt(se_em ** 2 + se_hw ** 2)
            sp_rows.append({
                "t": t_val,
                "n_rzz": hw["n_rzz"],
                "backend": "SelenePlus (HeliosRuntime + QSystemErrorModel, NOT Helios-1E, NOT real Helios-1)",
                "cost_hqc": je.get("cost_hqc"),
                "job_id": je.get("job_id"),
                "shots": je.get("shots"),
                "dedup_dropped": je.get("parse_meta", {}).get("repeated_first_shots_dropped"),
                "hw_sz0_survival": hw["sz0_survival_frac"],
                "seleneplus_sz0_survival": je["physics"]["sz0_survival_frac"],
                "mae_hw_vs_ideal": round(float(np.mean(np.abs(sz_hw - sz_id))), 5),
                "mae_seleneplus_vs_ideal": round(float(np.mean(np.abs(sz_em - sz_id))), 5),
                "mae_seleneplus_vs_hw": round(float(np.mean(diff_em_hw)), 5),
                "max_z_seleneplus_vs_hw": round(float(np.max(z_em_hw)), 3),
                "mean_z_seleneplus_vs_hw": round(float(np.mean(z_em_hw)), 3),
            })
        out["calibration_20q_seleneplus_vs_real_helios1"] = sp_rows

    # Include local calibrated forecast & converged bridging-S ablation if present
    fc_p = res_dir / "local_calibrated_noisy_forecast.json"
    if fc_p.exists():
        fc = json.loads(fc_p.read_text(encoding="utf-8"))
        out["local_calibrated_noise_fit"] = fc.get("calibration_fit_from_dec2_real_helios1_20q")
        out["bridging_s_ablation_forecasts_local"] = fc.get("bridging_s_ablation_forecasts")
    ab_p = res_dir / "bridging_s_ablation_converged.json"
    if ab_p.exists():
        out["bridging_s_ablation_converged"] = json.loads(ab_p.read_text(encoding="utf-8")).get("models")

    # Optional: load Helios-1E manifest and calibrate 20q emulator vs real Dec 2 Helios-1
    emu_p = res_dir / "helios1e_campaign_manifest.json"
    if emu_p.exists():
        emu = json.loads(emu_p.read_text(encoding="utf-8"))
        cal_rows = []
        for hw in real_hw:
            t_val = hw["t"]
            n_st = {0.8: 1, 1.6: 2, 2.5: 3, 4.0: 4}[t_val]
            k = f"tb_20q_t{str(t_val).replace('.', 'p')}_s{n_st}"
            je = emu.get("jobs", {}).get(k, {})
            if je.get("status") != "COMPLETED":
                continue
            ep = je["physics"]["postselected_sz0"]
            sz_hw = np.array(hw["fe_sz_hw_ps"])
            se_hw = np.array(hw["fe_sz_hw_se"])
            sz_em = np.array(ep["fe_sz"])
            se_em = np.array(ep["fe_sz_se"])
            sz_id = np.array(hw["fe_sz_ideal_trotter"])
            diff_em_hw = np.abs(sz_em - sz_hw)
            z_em_hw = diff_em_hw / np.sqrt(se_em ** 2 + se_hw ** 2)
            # Effective Sz=0 survival error rate lambda_eff = -ln(surv) / n_rzz
            lam_hw = -math.log(max(hw["sz0_survival_frac"], 1e-6)) / hw["n_rzz"]
            lam_em = -math.log(max(je["physics"]["sz0_survival_frac"], 1e-6)) / hw["n_rzz"]
            cal_rows.append({
                "t": t_val,
                "n_rzz": hw["n_rzz"],
                "hw_sz0_survival": hw["sz0_survival_frac"],
                "emu1e_sz0_survival": je["physics"]["sz0_survival_frac"],
                "lambda_eff_hw_per_rzz": round(lam_hw, 6),
                "lambda_eff_emu1e_per_rzz": round(lam_em, 6),
                "mae_hw_vs_ideal": round(float(np.mean(np.abs(sz_hw - sz_id))), 5),
                "mae_emu1e_vs_ideal": round(float(np.mean(np.abs(sz_em - sz_id))), 5),
                "mae_emu1e_vs_hw": round(float(np.mean(diff_em_hw)), 5),
                "max_z_emu1e_vs_hw": round(float(np.max(z_em_hw)), 3),
                "mean_z_emu1e_vs_hw": round(float(np.mean(z_em_hw)), 3),
            })
        out["calibration_20q_helios1e_vs_real_helios1"] = cal_rows

    # Load TDVP v3, Trotter, and 2nd-solver TEBD if present
    tdvp_v3_p = res_dir / "spin_ligand_tdvp_results_v3.json"
    tebd_p = res_dir / "second_solver_tebd_comparison.json"
    trot_p = res_dir / "trotter_error_analysis.json"
    tdvp_v3 = json.loads(tdvp_v3_p.read_text(encoding="utf-8")) if tdvp_v3_p.exists() else None
    tebd = json.loads(tebd_p.read_text(encoding="utf-8")) if tebd_p.exists() else None
    trot = json.loads(trot_p.read_text(encoding="utf-8")) if trot_p.exists() else None

    if tdvp_v3:
        out["tdvp_v3_bond_drifts"] = {
            mk: mv.get("bond_dim_drifts", {}) for mk, mv in tdvp_v3.get("models", {}).items()
        }
    if tebd and tdvp_v3:
        comp = {}
        for mk, mv in tebd.get("models", {}).items():
            td_m = tdvp_v3.get("models", {}).get(mk, {}).get("tdvp", {})
            te_m = mv.get("tebd_2nd_order", {})
            if not td_m or not te_m:
                continue
            rows_cmp = {}
            for m_str in ("256", "512"):
                if m_str in td_m and m_str in te_m and td_m[m_str].get("trajectory") and te_m[m_str].get("trajectory"):
                    d_rows = []
                    for pt_td, pt_te in zip(td_m[m_str]["trajectory"], te_m[m_str]["trajectory"]):
                        d = np.abs(np.array(pt_td["fe_sz"]) - np.array(pt_te["fe_sz"]))
                        d_rows.append({
                            "t": pt_td["t"],
                            "mae_tdvp_vs_tebd": round(float(np.mean(d)), 6),
                            "max_diff_tdvp_vs_tebd": round(float(np.max(d)), 6),
                            "s_max_tdvp": pt_td["s_cut_max"],
                            "s_max_tebd": pt_te.get("s_cut_max"),
                        })
                    rows_cmp[f"M={m_str}"] = d_rows
            if rows_cmp:
                comp[mk] = rows_cmp
        out["tdvp_v3_vs_independent_tebd"] = comp

    out_p = res_dir / "track_b_v3_consolidated_analysis.json"
    out_p.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_p}")

    # Generate figures if matplotlib is available and data exists
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return 0

    if tdvp_v3:
        fig, axs = plt.subplots(1, 3, figsize=(15.0, 4.7))
        colors = {"20q": "#1f77b4", "24q": "#2ca02c", "28q": "#9467bd", "32q": "#d62728", "36q": "#111827"}

        # Panel (a): S_cut_max growth vs t at highest available M
        ax = axs[0]
        for nq_s in ("20q", "24q", "28q", "32q", "36q"):
            td = tdvp_v3.get("models", {}).get(nq_s, {}).get("tdvp", {})
            ms = sorted(int(k) for k, v in td.items() if len(v.get("trajectory", [])) == 4)
            if not ms:
                continue
            m_best = ms[-1]
            tr = td[str(m_best)]["trajectory"]
            ax.plot([p["t"] for p in tr], [p["s_cut_max"] for p in tr], "o-", color=colors[nq_s], lw=2.0,
                    label=f"{nq_s} TDVP M={m_best}")
        ax.set_xlabel("Dimensionless Time t")
        ax.set_ylabel("Max Bipartite Entropy S_max (nats)")
        ax.set_title("(a) Entanglement Wall (20q→36q)", loc="left", fontweight="bold")
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)

        # Panel (b): TDVP Bond-dimension convergence drift at t=4.0
        ax = axs[1]
        for nq_s in ("24q", "28q", "32q", "36q"):
            dr = tdvp_v3.get("models", {}).get(nq_s, {}).get("bond_dim_drifts", {})
            xs, ys = [], []
            for label, rows in dr.items():
                r4 = [r for r in rows if abs(r["t"] - 4.0) < 0.05]
                if r4:
                    m_hi = int(label.split("->")[1])
                    xs.append(m_hi)
                    ys.append(r4[0]["max_abs_fe_sz"])
            if xs:
                order = np.argsort(xs)
                ax.plot(np.array(xs)[order], np.array(ys)[order], "s-", color=colors[nq_s], lw=2.0, label=nq_s)
        ax.set_xscale("log", base=2)
        ax.set_yscale("log")
        ax.set_xlabel("Higher Bond Dimension M_hi")
        ax.set_ylabel("Max |Δ⟨Sz_Fe⟩| vs M_hi/2 at t=4.0")
        ax.set_title("(b) TDVP Bond-Dim Drift (t=4.0)", loc="left", fontweight="bold")
        ax.legend(fontsize=8)
        ax.grid(True, which="both", alpha=0.3)

        # Panel (c): Solver-to-solver divergence (TDVP vs independent U(1)-MPS TEBD)
        ax = axs[2]
        comp = out.get("tdvp_v3_vs_independent_tebd", {})
        for nq_s in ("20q", "24q", "32q", "36q"):
            rows = comp.get(nq_s, {}).get("M=256") or comp.get(nq_s, {}).get("M=512")
            if rows:
                ax.plot([r["t"] for r in rows], [r["max_diff_tdvp_vs_tebd"] for r in rows], "D-",
                        color=colors[nq_s], lw=2.0, label=f"{nq_s} |TDVP−TEBD|")
        ax.set_xlabel("Dimensionless Time t")
        ax.set_ylabel("Max |⟨Sz_Fe⟩_TDVP − ⟨Sz_Fe⟩_TEBD|")
        ax.set_title("(c) Independent Solver Divergence", loc="left", fontweight="bold")
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)

        fig.suptitle("[4Fe–4S] 20q–36q Classical Entanglement Wall & Independent Solver Comparison", fontweight="bold")
        fig.tight_layout(rect=[0, 0, 1, 0.94])
        for ext in ("png", "svg"):
            fig.savefig(fig_dir / f"track_b_v3_entanglement_and_solvers.{ext}", dpi=200, bbox_inches="tight")
        plt.close(fig)

    if emu_p.exists() and out.get("calibration_20q_helios1e_vs_real_helios1"):
        emu = json.loads(emu_p.read_text(encoding="utf-8"))
        fig, axs = plt.subplots(1, 3, figsize=(15.0, 4.7))

        # Panel (a): 20q calibration real Helios-1 vs Helios-1E noisy emulator
        ax = axs[0]
        cal = out["calibration_20q_helios1e_vs_real_helios1"]
        rzz = [r["n_rzz"] for r in cal]
        ax.plot(rzz, [r["hw_sz0_survival"] * 100 for r in cal], "o-", color="#004C8C", lw=2.0, label="Real Dec 2 Helios-1 (200 sh)")
        ax.plot(rzz, [r["emu1e_sz0_survival"] * 100 for r in cal], "s--", color="#D55E00", lw=2.0, label="Helios-1E noisy emulator (500 sh)")
        ax.set_xlabel("Native RZZ Gates (20q)")
        ax.set_ylabel("Exact Sz=0 Survival (%)")
        ax.set_title("(a) 20q Real Helios-1 vs Helios-1E", loc="left", fontweight="bold")
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)

        # Panel (b): Sz=0 survival scaling across 20q -> 36q on Helios-1E
        ax = axs[1]
        for nq in (20, 24, 28, 32, 36):
            pts = sorted(
                (j["qir_stats"]["n_rzz"], j["physics"]["sz0_survival_frac"] * 100)
                for j in emu.get("jobs", {}).values()
                if j.get("kind") == "trajectory" and j.get("n_qubits") == nq and j.get("status") == "COMPLETED"
            )
            if pts:
                ax.plot([p[0] for p in pts], [p[1] for p in pts], "o-", lw=1.8, label=f"{nq}q (Helios-1E)")
        ax.set_xlabel("Native RZZ Gates (0 CX, 0 SWAP)")
        ax.set_ylabel("Exact Sz=0 Survival (%)")
        ax.set_title("(b) Helios-1E Survival Scaling (20q→36q)", loc="left", fontweight="bold")
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)

        # Panel (c): Bridging-S ablation contrast on 32q & 36q (Helios-1E)
        ax = axs[2]
        ab = emu.get("ablation_contrasts", {})
        x = np.arange(4)
        w = 0.36
        for idx, (lbl, key, col) in enumerate([("32q (t=2.5)", "32q_bridging_s_ablation", "#004C8C"),
                                                ("36q (t=2.5)", "36q_bridging_s_ablation", "#D55E00")]):
            if key in ab:
                ax.bar(x + (idx - 0.5) * w, ab[key]["ctrl_minus_top4"], width=w,
                       yerr=ab[key]["contrast_se"], capsize=3, color=col, alpha=0.85,
                       label=f"{lbl} (max {ab[key]['max_z_sigma']:.1f}σ)")
        ax.axhline(0, color="#6B7280", lw=0.8, ls="--")
        ax.set_xticks(x)
        ax.set_xticklabels(["Fe1", "Fe2", "Fe3", "Fe4"])
        ax.set_ylabel("Δ⟨Sz_Fe⟩ (control_weak4 − ablate_top4)")
        ax.set_title("(c) Bridging-S Ablation (Helios-1E)", loc="left", fontweight="bold")
        ax.legend(fontsize=8)
        ax.grid(True, axis="y", alpha=0.3)

        fig.suptitle("[4Fe–4S] Helios-1E Noisy-Emulator Campaign (Calibrated vs Real Dec 2 Helios-1 20q)", fontweight="bold")
        fig.tight_layout(rect=[0, 0, 1, 0.94])
        for ext in ("png", "svg"):
            fig.savefig(fig_dir / f"track_b_v3_helios1e_vs_solvers.{ext}", dpi=200, bbox_inches="tight")
        plt.close(fig)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
