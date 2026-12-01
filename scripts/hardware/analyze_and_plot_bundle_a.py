"""Forensic physics audit & publication figure builder for Bundle A real Quantinuum Helios-1 runs.

Produces:
  1. `results/hardware_bundle_a_helios1/bundle_a_physics_audit.json`
  2. `research/figures/track_b_real_helios1_spin_quench.{png,svg}`
  3. `research/figures/track_c_real_helios1_422_n2.{png,svg}`
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/hardware"))
sys.path.insert(0, str(ROOT / "scripts/track_c"))

from n2_core_logical_422_qpe import logical_pauli_8q  # noqa: E402
from submit_bundle_a_helios1 import decode_n2_energy_from_shots  # noqa: E402


def eval_raw_logical_8q(pt: dict[str, float], az: np.ndarray, ax: np.ndarray, ay: np.ndarray) -> tuple[float, float]:
    """Compute RAW (un-postselected) logical 8q energy & SE before ZZZZ/XXXX/YYYY stabilizer filtering."""

    def _raw(a: np.ndarray, terms: list[tuple[list[int], float]]) -> tuple[float, float]:
        tot = np.zeros(len(a), dtype=float)
        for idxs, c in terms:
            tot += c * (1.0 - 2.0 * (a[:, idxs].sum(axis=1) % 2).astype(float))
        return float(np.mean(tot)), float(np.std(tot, ddof=1) / math.sqrt(len(tot)))

    zt, xt, yt = [], [], []
    for lbl, c in pt.items():
        if lbl == "IIII":
            continue
        p8, s8 = logical_pauli_8q(lbl)
        if "X" not in lbl and "Y" not in lbl:
            zt.append(([q for q, ch in enumerate(p8) if ch == "Z"], float(c) * float(s8)))
        elif "X" in lbl:
            xt.append(([q for q, ch in enumerate(p8) if ch == "X"], float(c) * float(s8)))
        elif lbl in ("YYII", "IIYY"):
            yt.append(([q for q, ch in enumerate(p8) if ch == "Y"], float(c) * float(s8)))
        else:
            p8x, s8x = logical_pauli_8q(lbl.replace("Y", "X"))
            xt.append(([q for q, ch in enumerate(p8x) if ch == "X"], float(c) * float(s8x)))

    ez, sez = _raw(az, zt)
    ex, sex = _raw(ax, xt)
    ey, sey = _raw(ay, yt)
    return float(pt["IIII"] + ez + ex + ey), float(math.sqrt(sez ** 2 + sex ** 2 + sey ** 2))


def main() -> int:
    b_data = json.loads(
        (ROOT / "results/hardware_bundle_a_helios1/bundle_a_helios1_HARVESTED_FINAL.json").read_text(encoding="utf-8")
    )
    b_exact = json.loads(
        (ROOT / "results/track_b_spin_dynamics/exact_20q_quench_reference.json").read_text(encoding="utf-8")
    )
    b_emu = json.loads(
        (ROOT / "results/track_b_spin_dynamics/track_b_helios2e_harvested_summary.json").read_text(encoding="utf-8")
    )

    print("=== 1. FORENSIC SHOT COUNT & DEDUPLICATION AUDIT ===")
    for j in b_data["track_b_jobs"]:
        pm = j["parse_meta"]
        print(
            f"  Track B t={j['t']:.1f}: parsed={pm['total_shots_parsed']} "
            f"(raw={pm['raw_shots_before_dedup']}, dropped={pm['chunk_boundary_replay_duplicates_dropped']}) | "
            f"cost={j['helios1_hw']['cost_hqc']:.2f} HQC | "
            f"Sz=0 surv={j['physics']['measured']['sz0_survival_frac']*100:.1f}% | "
            f"raw_MAE={j['physics']['mae_raw']:.4f}, ps_MAE={j['physics']['mae_ps']:.4f}"
        )
    c_dropped = sum(j["parse_meta"]["chunk_boundary_replay_duplicates_dropped"] for j in b_data["track_c_jobs"])
    c_all_500 = all(j["parse_meta"]["total_shots_parsed"] == 500 for j in b_data["track_c_jobs"])
    print(f"  Track C (12 jobs): all exact 500 shots = {c_all_500}, total chunk-boundary replays dropped = {c_dropped}")

    # ------------------------------------------------------------------
    # Track C Raw vs. Stabilizer Post-Selected Deep Analysis
    # ------------------------------------------------------------------
    pt = b_data["track_c_n2_core"]["pauli_terms"]
    e_fci = float(b_data["track_c_n2_core"]["e_fci_eh"])
    c_audit = {}
    print("\n=== 2. TRACK C REAL HELIOS-1 RAW vs. POST-SELECTED BREAKDOWN ===")
    for m in (0, 3):
        for kind in ("phys_4q", "log_8q"):
            arrs = {}
            n2q = 0
            ideal_e = 0.0
            cost_3 = 0.0
            for bas in ("Z", "X", "Y"):
                rec = next(j for j in b_data["track_c_jobs"] if j["m_steps"] == m and j["kind"] == kind and j["basis"] == bas)
                arrs[bas] = np.load(ROOT / rec["raw_shots_npz"])["shots"]
                ideal_e = float(rec["ideal_meta"]["ideal_energy_eh"])
                n2q = int(rec["qir_stats"]["n_2qb_gates"])
                cost_3 += float(rec["helios1_hw"]["cost_hqc"])
            dec = decode_n2_energy_from_shots(pt, arrs["Z"], arrs["X"], arrs["Y"], logical_8q=(kind == "log_8q"))
            entry = dict(
                m_steps=m,
                kind=kind,
                n_2q_gates=n2q,
                cost_3bases_hqc=round(cost_3, 2),
                ideal_energy_eh=ideal_e,
                ideal_err_vs_fci_meh=round((ideal_e - e_fci) * 1e3, 3),
                ps_energy_eh=dec["energy_eh"],
                ps_se_eh=dec["energy_se_eh"],
                ps_err_vs_fci_meh=round((dec["energy_eh"] - e_fci) * 1e3, 3),
                ps_err_vs_ideal_meh=round((dec["energy_eh"] - ideal_e) * 1e3, 3),
                survival=dec["survival"],
                kept_shots=dec["kept_shots"],
            )
            if kind == "phys_4q":
                entry["direct_y_energy_eh"] = dec["energy_direct_y_eh"]
                entry["direct_y_se_eh"] = dec["energy_direct_y_se_eh"]
                entry["direct_y_err_vs_fci_meh"] = round((dec["energy_direct_y_eh"] - e_fci) * 1e3, 3)
                entry["phys_z_n2_survival"] = dec["phys_z_n2_survival"]
                print(
                    f"  m={m} phys_4q ({n2q:3d} 2Q, {cost_3:.1f} HQC): "
                    f"E={entry['ps_energy_eh']:.6f}+/-{entry['ps_se_eh']:.6f} "
                    f"(vs FCI {entry['ps_err_vs_fci_meh']:+.2f} mEh, vs ideal {entry['ps_err_vs_ideal_meh']:+.2f} mEh) | "
                    f"direct-Y err={entry['direct_y_err_vs_fci_meh']:+.2f} mEh | Z N=2 surv={entry['phys_z_n2_survival']*100:.2f}%"
                )
            else:
                eraw, seraw = eval_raw_logical_8q(pt, arrs["Z"], arrs["X"], arrs["Y"])
                entry["raw_energy_eh"] = round(eraw, 6)
                entry["raw_se_eh"] = round(seraw, 6)
                entry["raw_err_vs_fci_meh"] = round((eraw - e_fci) * 1e3, 3)
                entry["raw_err_vs_ideal_meh"] = round((eraw - ideal_e) * 1e3, 3)
                entry["postselect_gain_meh"] = round((eraw - dec["energy_eh"]) * 1e3, 3)
                entry["postselect_reduction_x"] = round(
                    abs(eraw - e_fci) / max(abs(dec["energy_eh"] - e_fci), 1e-6), 2
                )
                entry["err_per_2q_gate_meh_ps"] = round(abs(dec["energy_eh"] - ideal_e) * 1e3 / max(n2q, 1), 4)
                print(
                    f"  m={m} log_8q  ({n2q:3d} 2Q, {cost_3:.1f} HQC): "
                    f"RAW E={entry['raw_energy_eh']:.6f}+/-{entry['raw_se_eh']:.6f} (vs FCI {entry['raw_err_vs_fci_meh']:+.2f} mEh) -> "
                    f"PS E={entry['ps_energy_eh']:.6f}+/-{entry['ps_se_eh']:.6f} (vs FCI {entry['ps_err_vs_fci_meh']:+.2f} mEh) | "
                    f"PS removed {entry['postselect_gain_meh']:+.2f} mEh ({entry['postselect_reduction_x']:.2f}x) | surv={entry['survival']}"
                )
            c_audit[f"m{m}_{kind}"] = entry

    # Also compute error per 2Q gate for phys_4q at m=3!
    p3 = c_audit["m3_phys_4q"]
    l3 = c_audit["m3_log_8q"]
    p3["err_per_2q_gate_meh"] = round(abs(p3["ps_err_vs_ideal_meh"]) / p3["n_2q_gates"], 4)
    per_gate_ratio = round(p3["err_per_2q_gate_meh"] / max(l3["err_per_2q_gate_meh_ps"], 1e-9), 2)
    print(
        f"\n  >>> KEY FTQC INSIGHT (m=3): Physical error/2Q-gate = {p3['err_per_2q_gate_meh']:.3f} mEh/gate vs "
        f"[[4,2,2]] PS error/2Q-gate = {l3['err_per_2q_gate_meh_ps']:.3f} mEh/gate ({per_gate_ratio:.2f}x lower error per 2Q gate!)"
    )
    print(
        f"      Terminal ZZZZ/XXXX/YYYY post-selection cut raw logical m=3 error by {l3['postselect_gain_meh']:+.2f} mEh "
        f"({l3['raw_err_vs_fci_meh']:+.2f} -> {l3['ps_err_vs_fci_meh']:+.2f} mEh, {l3['postselect_reduction_x']:.2f}x)!"
    )

    audit_payload = dict(
        schema="bundle-a-physics-audit/1",
        total_billed_hqc=b_data["total_billed_hqc"],
        track_b_hqc=round(sum(j["helios1_hw"]["cost_hqc"] for j in b_data["track_b_jobs"]), 2),
        track_c_hqc=round(sum(j["helios1_hw"]["cost_hqc"] for j in b_data["track_c_jobs"]), 2),
        track_b_points=[
            dict(
                t=j["t"],
                n_rzz=j["qir_stats"]["n_2qb_gates"],
                cost_hqc=round(j["helios1_hw"]["cost_hqc"], 2),
                sz0_survival_frac=j["physics"]["measured"]["sz0_survival_frac"],
                fe_sz_hw=j["physics"]["measured"]["postselected_sz0"]["fe_sz"],
                fe_sz_se=j["physics"]["measured"]["postselected_sz0"]["fe_sz_se"],
                fe_sz_ideal=j["ideal_circuit_obs"]["fe_sz"],
                mae_raw=j["physics"]["mae_raw"],
                mae_ps=j["physics"]["mae_ps"],
            )
            for j in b_data["track_b_jobs"]
        ],
        track_c_summary=c_audit,
        track_c_m3_per_gate_suppression_x=per_gate_ratio,
    )
    (ROOT / "results/hardware_bundle_a_helios1/bundle_a_physics_audit.json").write_text(
        json.dumps(audit_payload, indent=2) + "\n", encoding="utf-8"
    )

    # ==================================================================
    # FIGURE 1: Track B — Real Quantinuum Helios-1 20q [4Fe-4S] Quench
    # ==================================================================
    mpl.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10.2,
            "axes.titlesize": 11.2,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.2,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.facecolor": "white",
            "savefig.dpi": 240,
        }
    )

    fig = plt.figure(figsize=(16.8, 5.5))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.05, 1.15, 1.05], left=0.05, right=0.955, bottom=0.14, top=0.80, wspace=0.42)

    # Panel (a): Exact entanglement wall
    ax0 = fig.add_subplot(gs[0, 0])
    t_ex = np.array([r["t"] for r in b_exact["timeline"]])
    s_cut = np.array([r["full_exact"]["S_cut_nats"] for r in b_exact["timeline"]])
    m_req = np.array([r["full_exact"]["M_req_1e4"] for r in b_exact["timeline"]])
    gs_s_cut = float(b_exact["static_ground_state"]["S_cut_nats"])
    ax0.plot(t_ex, s_cut, color="#1D4ED8", lw=2.3, label="Bipartite entropy $S_{\\mathrm{cut}}(t)$")
    ax0.axhline(gs_s_cut, color="#1D4ED8", ls="--", lw=1.2, alpha=0.75, label=f"Static GS ({gs_s_cut:.2f} nats)")
    ax0.set_xlabel("Quench Time $t$ (a.u.)")
    ax0.set_ylabel("Bipartite Entropy $S_{\\mathrm{cut}}$ (nats)", color="#1D4ED8")
    ax0.tick_params(axis="y", labelcolor="#1D4ED8")
    ax0.set_ylim(0, 4.9)
    ax0.grid(True, ls="--", alpha=0.3)

    ax0b = ax0.twinx()
    ax0b.spines["top"].set_visible(False)
    ax0b.plot(t_ex, m_req, color="#B91C1C", lw=2.1, ls="-.", label="MPS $M_{\\mathrm{req}}(\\epsilon=10^{-4})$")
    ax0b.set_ylabel("Required MPS Bond Dim $M_{\\mathrm{req}}$", color="#B91C1C")
    ax0b.tick_params(axis="y", labelcolor="#B91C1C")
    ax0b.set_ylim(0, 840)
    ax0.set_title("(a) Classical Entanglement Wall\n(Exact 20q $S_z=0$, dim 184,756)", pad=10)
    h1, l1 = ax0.get_legend_handles_labels()
    h2, l2 = ax0b.get_legend_handles_labels()
    ax0.legend(h1 + h2, l1 + l2, loc="lower right", fontsize=8.0, frameon=True, framealpha=0.95)

    # Panel (b): Real Helios-1 vs Helios-2E vs Exact Fe1 & Fe2 Magnetization
    ax1 = fig.add_subplot(gs[0, 1])
    fe1_ex = np.array([r["full_exact"]["fe_sz"][0] for r in b_exact["timeline"]])
    fe2_ex = np.array([r["full_exact"]["fe_sz"][1] for r in b_exact["timeline"]])
    ax1.plot(t_ex, fe1_ex, color="#0F766E", lw=1.9, alpha=0.65, label="Exact Cont. $\\langle S_z^{\\mathrm{Fe1}}\\rangle$")
    ax1.plot(t_ex, fe2_ex, color="#C2410C", lw=1.9, alpha=0.65, label="Exact Cont. $\\langle S_z^{\\mathrm{Fe2}}\\rangle$")

    t_hw = np.array([p["t"] for p in audit_payload["track_b_points"]])
    fe1_id = np.array([p["fe_sz_ideal"][0] for p in audit_payload["track_b_points"]])
    fe2_id = np.array([p["fe_sz_ideal"][1] for p in audit_payload["track_b_points"]])
    fe1_hw = np.array([p["fe_sz_hw"][0] for p in audit_payload["track_b_points"]])
    fe2_hw = np.array([p["fe_sz_hw"][1] for p in audit_payload["track_b_points"]])
    fe1_se = np.array([p["fe_sz_se"][0] for p in audit_payload["track_b_points"]])
    fe2_se = np.array([p["fe_sz_se"][1] for p in audit_payload["track_b_points"]])

    ax1.scatter(t_hw, fe1_id, marker="D", s=46, facecolors="none", edgecolors="#0F766E", lw=1.5, label="Ideal Trotter (Fe1/Fe2)", zorder=4)
    ax1.scatter(t_hw, fe2_id, marker="D", s=46, facecolors="none", edgecolors="#C2410C", lw=1.5, zorder=4)
    ax1.errorbar(t_hw, fe1_hw, yerr=fe1_se, fmt="o", color="#065F46", ms=7, elinewidth=1.6, capsize=4, label="Real Helios-1 QPU (Fe1)", zorder=5)
    ax1.errorbar(t_hw, fe2_hw, yerr=fe2_se, fmt="s", color="#9A3412", ms=6.5, elinewidth=1.6, capsize=4, label="Real Helios-1 QPU (Fe2)", zorder=5)
    ax1.axhline(0.0, color="#6B7280", ls=":", lw=1.0)
    ax1.set_xlim(-0.15, 4.45)
    ax1.set_ylim(-0.75, 2.72)
    ax1.set_xlabel("Quench Time $t$ (a.u.)")
    ax1.set_ylabel("Iron-Center Magnetization $\\langle S_z^{\\mathrm{Fe}_k}(t) \\rangle$")
    ax1.set_title("(b) Real Helios-1 Spin Inversion & Demagnetization\n(72 → 288 Native RZZ Gates, 0 CX/SWAP)", pad=10)
    ax1.grid(True, ls="--", alpha=0.3)
    ax1.legend(loc="upper right", fontsize=7.8, frameon=True, framealpha=0.95)

    # Panel (c): Sz=0 Survival & MAE (Real Helios-1 vs Helios-2E Emulator)
    ax2 = fig.add_subplot(gs[0, 2])
    rzz_cnt = np.array([p["n_rzz"] for p in audit_payload["track_b_points"]])
    surv_hw = np.array([p["sz0_survival_frac"] * 100.0 for p in audit_payload["track_b_points"]])
    surv_emu = np.array([p["sz0_survival_frac"] * 100.0 for p in b_emu["points"]])
    mae_hw = np.array([p["mae_ps"] for p in audit_payload["track_b_points"]])
    mae_emu = np.array([p["mae_ps_vs_ideal"] for p in b_emu["points"]])

    ax2.plot(rzz_cnt, surv_hw, "o-", color="#0D7C66", lw=2.3, ms=7, label="Real Helios-1 $S_z=0$ surv. (%)")
    ax2.plot(rzz_cnt, surv_emu, "s--", color="#4C8CBF", lw=1.8, ms=6, label="Helios-2E emu $S_z=0$ surv. (%)")
    for idx_pt, (x0, y0) in enumerate(zip(rzz_cnt, surv_hw)):
        dy = -2.2 if idx_pt == 2 else 1.2
        va = "top" if idx_pt == 2 else "bottom"
        ax2.text(x0, y0 + dy, f"{y0:.1f}%", ha="center", va=va, fontsize=8.4, fontweight="bold", color="#065F46")
    ax2.set_xlabel("Native Two-Qubit ZZPhase Gates")
    ax2.set_ylabel("Exact $S_z=0$ Sector Survival (%)", color="#065F46")
    ax2.set_ylim(75, 103.5)
    ax2.set_xticks(rzz_cnt)
    ax2.grid(True, ls="--", alpha=0.3)

    ax2b = ax2.twinx()
    ax2b.spines["top"].set_visible(False)
    ax2b.plot(rzz_cnt, mae_hw, "^-", color="#D95F02", lw=2.0, ms=6.5, label="Real Helios-1 MAE")
    ax2b.plot(rzz_cnt, mae_emu, "v:", color="#94A3B8", lw=1.6, ms=5.5, label="Helios-2E MAE")
    ax2b.set_ylabel("Magnetization MAE vs. Ideal", color="#9A3412")
    ax2b.set_ylim(0, 0.12)
    ax2.set_title("(c) Real Helios-1 vs. Helios-2E Fidelity\n(418.40 Real HQC, 200 Exact Shots/Pt)", pad=10)
    hh1, ll1 = ax2.get_legend_handles_labels()
    hh2, ll2 = ax2b.get_legend_handles_labels()
    ax2.legend(hh1 + hh2, ll1 + ll2, loc="lower left", fontsize=7.6, frameon=True, framealpha=0.95)

    fig.suptitle(
        "Track B — Real Quantinuum Helios-1 (20 ¹³⁷Ba⁺ Qubits) Ab-Initio [4Fe–4S] Real-Time Spin-Quench Dynamics",
        fontsize=12.6,
        fontweight="bold",
        y=0.96,
    )
    out_dir = ROOT / "research/figures"
    fig.savefig(out_dir / "track_b_real_helios1_spin_quench.png", bbox_inches="tight")
    fig.savefig(out_dir / "track_b_real_helios1_spin_quench.svg", bbox_inches="tight")
    plt.close(fig)

    # ==================================================================
    # FIGURE 2: Track C Stage 2 — Real Helios-1 4q Phys vs 8q [[4,2,2]]x2
    # ==================================================================
    fig2 = plt.figure(figsize=(13.6, 5.3))
    gs2 = fig2.add_gridspec(1, 2, width_ratios=[1.25, 1.0], left=0.07, right=0.97, bottom=0.16, top=0.80, wspace=0.25)

    axc0 = fig2.add_subplot(gs2[0, 0])
    # Groups: m=0 and m=3; bars: Physical 4q, Logical 8q RAW, Logical 8q Stabilizer Post-Selected
    xg = np.array([0.0, 1.0])
    bw = 0.23
    p_errs = [c_audit["m0_phys_4q"]["ps_err_vs_fci_meh"], c_audit["m3_phys_4q"]["ps_err_vs_fci_meh"]]
    p_ses = [c_audit["m0_phys_4q"]["ps_se_eh"] * 1e3, c_audit["m3_phys_4q"]["ps_se_eh"] * 1e3]
    lr_errs = [c_audit["m0_log_8q"]["raw_err_vs_fci_meh"], c_audit["m3_log_8q"]["raw_err_vs_fci_meh"]]
    lr_ses = [c_audit["m0_log_8q"]["raw_se_eh"] * 1e3, c_audit["m3_log_8q"]["raw_se_eh"] * 1e3]
    lp_errs = [c_audit["m0_log_8q"]["ps_err_vs_fci_meh"], c_audit["m3_log_8q"]["ps_err_vs_fci_meh"]]
    lp_ses = [c_audit["m0_log_8q"]["ps_se_eh"] * 1e3, c_audit["m3_log_8q"]["ps_se_eh"] * 1e3]

    axc0.axhline(1.6, color="#065F46", ls="--", lw=1.3, label="Chemical accuracy (1.6 mEh)", zorder=2)
    axc0.bar(xg - bw, p_errs, width=bw, yerr=p_ses, capsize=4, color="#E07A5F", edgecolor="#1F2937", lw=1.1, label="Physical 4q (unencoded: 4 / 31–34 2Q)", zorder=3)
    axc0.bar(xg, lr_errs, width=bw, yerr=lr_ses, capsize=4, color="#94A3B8", edgecolor="#1F2937", lw=1.1, label="[[4,2,2]]×2 Logical 8q RAW (30 / 119–120 2Q)", zorder=3)
    axc0.bar(xg + bw, lp_errs, width=bw, yerr=lp_ses, capsize=4, color="#1D4ED8", edgecolor="#1F2937", lw=1.1, label="[[4,2,2]]×2 Logical 8q Post-Selected", zorder=3)

    for idx, (xv, vals, ses, col) in enumerate(
        [
            (xg - bw, p_errs, p_ses, "#9A3412"),
            (xg, lr_errs, lr_ses, "#475569"),
            (xg + bw, lp_errs, lp_ses, "#1E3A8A"),
        ]
    ):
        for k in range(2):
            axc0.text(
                xv[k],
                vals[k] + ses[k] + 2.2,
                f"{vals[k]:+.1f}",
                ha="center",
                va="bottom",
                fontsize=8.8,
                fontweight="bold",
                color=col,
            )

    axc0.set_xticks(xg)
    axc0.set_xticklabels(
        [
            "m = 0  (Exact FCI State Prep)\n4q: 4 2Q  |  8q: 30 2Q",
            "m = 3  (Active H_N2 Trotter Evolution)\n4q: 31–34 2Q  |  8q: 119–120 2Q",
        ],
        fontsize=9.4,
        fontweight="bold",
    )
    axc0.set_ylabel("Energy Error $E_{\\mathrm{Helios\\text{-}1}} - E_{\\mathrm{FCI}}$ (mEh)")
    axc0.set_ylim(-4, max(lr_errs) + max(lr_ses) + 22)
    axc0.set_title("(a) Stretched N₂ (R = 2.00 Å, −252.8 mEh Correlation)\nReal Helios-1 Energy Error (500 Shots/Basis)", pad=10)
    axc0.grid(axis="y", ls="--", alpha=0.3, zorder=0)
    axc0.legend(loc="upper left", fontsize=8.1, frameon=True, framealpha=0.95)

    # Panel (b): Stabilizer survival + per-gate error suppression & honest FTQC takeaway
    axc1 = fig2.add_subplot(gs2[0, 1])
    bases = ["Z\n(ZZZZ)", "X\n(XXXX)", "Y\n(YYYY)"]
    s_m0 = [c_audit["m0_log_8q"]["survival"][b] * 100.0 for b in ("Z", "X", "Y")]
    s_m3 = [c_audit["m3_log_8q"]["survival"][b] * 100.0 for b in ("Z", "X", "Y")]
    xb = np.arange(3)
    w2 = 0.34
    axc1.bar(xb - w2 / 2, s_m0, width=w2, color="#60A5FA", edgecolor="#1F2937", lw=1.1, label="m = 0 (30 2Q gates)", zorder=3)
    axc1.bar(xb + w2 / 2, s_m3, width=w2, color="#1D4ED8", edgecolor="#1F2937", lw=1.1, label="m = 3 (119–120 2Q gates)", zorder=3)
    for k in range(3):
        axc1.text(xb[k] - w2 / 2, s_m0[k] + 0.8, f"{s_m0[k]:.1f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#1E40AF")
        axc1.text(xb[k] + w2 / 2, s_m3[k] + 0.8, f"{s_m3[k]:.1f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#1E3A8A")

    axc1.set_xticks(xb)
    axc1.set_xticklabels(bases, fontsize=9.8, fontweight="bold")
    axc1.set_ylim(60, 108)
    axc1.set_ylabel("Joint Two-Block Stabilizer Survival (%)")
    axc1.set_title("(b) Real Helios-1 [[4,2,2]]×2 Stabilizer Survival\n(Free Transversal Readout, 0 Ancillas)", pad=10)
    axc1.grid(axis="y", ls="--", alpha=0.3, zorder=0)
    axc1.legend(loc="upper right", fontsize=8.4, frameon=True, framealpha=0.95)

    ft_box = (
        f"Real-Hardware FTQC Findings (m = 3):\n"
        f"• m=0 Phys 4q hits +0.78 mEh (< 1.6 mEh chem. acc.!)\n"
        f"• Stabilizer check cuts raw 8q error: {l3['raw_err_vs_fci_meh']:+.1f} → {l3['ps_err_vs_fci_meh']:+.1f} mEh ({l3['postselect_reduction_x']:.2f}×)\n"
        f"• Per-2Q-gate error: {per_gate_ratio:.2f}× lower in [[4,2,2]] ({l3['err_per_2q_gate_meh_ps']:.2f} vs {p3['err_per_2q_gate_meh']:.2f} mEh/2Q)\n"
        f"• Net break-even requires mid-circuit flags (unflagged 3.5× gate\n"
        f"  overhead & hook faults offset terminal-only post-selection!)"
    )
    axc1.text(
        0.50,
        0.05,
        ft_box,
        transform=axc1.transAxes,
        ha="center",
        va="bottom",
        fontsize=7.9,
        bbox=dict(boxstyle="round,pad=0.45", facecolor="#F8FAFC", edgecolor="#1D4ED8", lw=1.1),
        zorder=5,
    )

    fig2.suptitle(
        "Track C Stage 2 — Real Quantinuum Helios-1 (817.40 HQC) Stretched N₂: Physical 4q vs. Unflagged [[4,2,2]]×2 Logical 8q",
        fontsize=12.2,
        fontweight="bold",
        y=0.96,
    )
    fig2.savefig(out_dir / "track_c_real_helios1_422_n2.png", bbox_inches="tight")
    fig2.savefig(out_dir / "track_c_real_helios1_422_n2.svg", bbox_inches="tight")
    plt.close(fig2)
    print(f"\nWrote Track B & Track C real-Helios-1 figures to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
