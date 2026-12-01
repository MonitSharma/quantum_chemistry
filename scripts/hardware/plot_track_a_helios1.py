"""Publication-grade figure for Track A: Real Quantinuum Helios-1 (98q Ba-137) Hardware Results.

Generates `research/figures/track_a_real_helios1_hardware.{png,svg}` directly from
`results/hardware_track_a_helios1/track_a_helios1_HARVESTED_FINAL.json` (500 exact shots each):
  - Panel (a): 72q [4Fe-4S] particle-number (27,27) sector survival on log scale:
               ibm_kingston (0.0094%) vs Helios-2E emulator (74.0%) vs Real Helios-1 QPU (78.80%, 8,383x!)
  - Panel (b): 72q [4Fe-4S] real Helios-1 inter-Fe spin correlation matrix <Sz^a Sz^b>
               showing Fe1-Fe2 (+4.28) | Fe3-Fe4 (+4.29) ferromagnetic dimers & AF cross-coupling
  - Panel (c): 40q [2Fe-2S] zero-ancilla S+H Y-quadrature phase interference on Real Helios-1:
               Constructive P(b+) = 17.40% vs Destructive P(b-) = 5.60% (3.11x, 5.68 sigma!)
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA_JSON = ROOT / "results/hardware_track_a_helios1/track_a_helios1_HARVESTED_FINAL.json"
OUT_DIR = ROOT / "research/figures"


def main() -> int:
    data = json.loads(DATA_JSON.read_text(encoding="utf-8"))
    a1 = data["experiments"]["track_a1_fe4s4_72q"]
    a2 = data["experiments"]["track_a2_fe2s2_40q_im"]

    p1 = a1["physics"]
    p2 = a2["physics"]
    ideal2 = a2["exact_ideal_prediction"]

    mpl.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10.5,
            "axes.titlesize": 11.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.5,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.dpi": 240,
        }
    )

    fig = plt.figure(figsize=(15.8, 5.8))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.12, 1.05, 1.15], left=0.055, right=0.98, bottom=0.16, top=0.80, wspace=0.25)

    # ------------------------------------------------------------------
    # Panel (a): 72q [4Fe-4S] Sector Survival (Log Scale Hardware vs HW)
    # ------------------------------------------------------------------
    ax0 = fig.add_subplot(gs[0, 0])
    labels = [
        "IBM Heron r3\n(ibm_kingston)\n[Published QAT]",
        "Quantinuum\nHelios-2E\n[Noisy Emulator]",
        "Quantinuum\nHelios-1 QPU\n[Real 98q Ba-137]",
    ]
    surv_pct = [0.0094, 74.0, p1["joint_in_sector_frac"] * 100.0]
    se_pct = [
        0.0,
        100.0 * np.sqrt(0.74 * 0.26 / 200.0),
        100.0 * np.sqrt(p1["joint_in_sector_frac"] * (1.0 - p1["joint_in_sector_frac"]) / p1["total_shots"]),
    ]
    colors = ["#8C96A5", "#4C8CBF", "#0D7C66"]
    x = np.arange(len(labels))
    ax0.bar(x, surv_pct, width=0.52, color=colors, edgecolor="#1F2937", linewidth=1.1, zorder=3)
    ax0.errorbar(
        x[1:],
        surv_pct[1:],
        yerr=se_pct[1:],
        fmt="none",
        ecolor="#111827",
        elinewidth=1.4,
        capsize=4,
        zorder=4,
    )
    ax0.set_yscale("log")
    ax0.set_ylim(0.003, 420.0)
    ax0.set_xticks(x)
    ax0.set_xticklabels(labels, fontsize=9.1)
    ax0.set_ylabel("Joint (27α, 27β) Particle-Number Survival (%)")
    ax0.set_title("(a) 72-Qubit [4Fe–4S] Sector Survival\n(188 2Q gates, depth₂Q=24, 330.9 HQC)", pad=10)
    ax0.grid(axis="y", which="major", linestyle="--", alpha=0.35, zorder=0)

    ax0.text(x[0], surv_pct[0] * 1.45, "0.0094%", ha="center", va="bottom", fontsize=9.5, fontweight="bold", color="#374151")
    ax0.text(x[1], surv_pct[1] * 1.32, "74.0%\n(148/200)", ha="center", va="bottom", fontsize=9.1, fontweight="bold", color="#1E4E79")
    ax0.text(
        x[2],
        surv_pct[2] * 1.32,
        f"{surv_pct[2]:.2f}%\n({p1['shots_joint_in_sector']}/{p1['total_shots']})",
        ha="center",
        va="bottom",
        fontsize=9.5,
        fontweight="bold",
        color="#065F46",
    )

    ax0.annotate(
        f"{p1['vs_ibm_kingston_survival_ratio']:,.0f}× cleaner\nthan ibm_kingston",
        xy=(x[2] - 0.27, 42.0),
        xytext=(0.12, 2.2),
        ha="center",
        fontsize=9.1,
        fontweight="bold",
        color="#065F46",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#ECFDF5", edgecolor="#0D7C66", linewidth=1.1),
        arrowprops=dict(arrowstyle="->", color="#0D7C66", lw=1.6, connectionstyle="arc3,rad=-0.20"),
        zorder=5,
    )

    # ------------------------------------------------------------------
    # Panel (b): 72q [4Fe-4S] Real Helios-1 Inter-Fe <Sz^a Sz^b> Matrix
    # ------------------------------------------------------------------
    ax1 = fig.add_subplot(gs[0, 1])
    sz = np.asarray(p1["frag_sz_sz_corr"], dtype=float)
    im = ax1.imshow(sz, cmap="RdBu_r", vmin=-6.0, vmax=6.0, aspect="equal")
    fe_labels = ["Fe1", "Fe2", "Fe3", "Fe4"]
    ax1.set_xticks(range(4))
    ax1.set_yticks(range(4))
    ax1.set_xticklabels(fe_labels, fontweight="bold")
    ax1.set_yticklabels(fe_labels, fontweight="bold")
    ax1.set_title("(b) Real Helios-1 Inter-Fe ⟨S_zᵃ S_zᵇ⟩\n(Fe1–Fe2 | Fe3–Fe4 FM Dimers, AF Cross)", pad=10)

    for i in range(4):
        for j in range(4):
            val = sz[i, j]
            txt_col = "white" if abs(val) > 3.8 else "#111827"
            ax1.text(j, i, f"{val:+.2f}", ha="center", va="center", fontsize=9.8, fontweight="bold", color=txt_col)

    for start in (0, 2):
        rect = plt.Rectangle(
            (start - 0.48, start - 0.48),
            1.96,
            1.96,
            fill=False,
            edgecolor="#111827",
            linewidth=2.2,
            linestyle="--",
        )
        ax1.add_patch(rect)

    cbar = fig.colorbar(im, ax=ax1, fraction=0.046, pad=0.04)
    cbar.set_label("⟨S_zᵃ S_zᵇ⟩", fontsize=9.5)
    ax1.set_xlabel(
        f"Pairing score: 12_34 = +{p1['pair_scores']['12_34']:.2f}\n"
        f"(vs 13_24 = {p1['pair_scores']['13_24']:.2f}, 14_23 = {p1['pair_scores']['14_23']:.2f})",
        fontsize=8.6,
        labelpad=8,
    )

    # ------------------------------------------------------------------
    # Panel (c): 40q [2Fe-2S] Zero-Ancilla Phase Interference (Real QPU)
    # ------------------------------------------------------------------
    ax2 = fig.add_subplot(gs[0, 2])
    cats = ["Constructive\nP(b₊)", "Destructive\nP(b₋)"]
    ideal_vals = [ideal2["p_plus_ideal"] * 100.0, ideal2["p_minus_ideal"] * 100.0]
    hw_vals = [p2["p_plus"] * 100.0, p2["p_minus"] * 100.0]
    hw_se = [
        100.0 * np.sqrt(p2["p_plus"] * (1.0 - p2["p_plus"]) / p2["n_shots"]),
        100.0 * np.sqrt(p2["p_minus"] * (1.0 - p2["p_minus"]) / p2["n_shots"]),
    ]

    xc = np.arange(2)
    w = 0.32
    ax2.bar(
        xc - w / 2,
        ideal_vals,
        width=w,
        color="#CBD5E1",
        edgecolor="#475569",
        linewidth=1.1,
        label="Exact 20q Statevector (Ideal)",
        zorder=3,
    )
    ax2.bar(
        xc + w / 2,
        hw_vals,
        width=w,
        color=["#0D7C66", "#D95F02"],
        edgecolor="#111827",
        linewidth=1.1,
        label="Real Helios-1 QPU (500 shots)",
        zorder=3,
    )
    ax2.errorbar(
        xc + w / 2,
        hw_vals,
        yerr=hw_se,
        fmt="none",
        ecolor="#111827",
        elinewidth=1.4,
        capsize=4,
        zorder=4,
    )

    ax2.set_xticks(xc)
    ax2.set_xticklabels(cats, fontsize=10.0, fontweight="bold")
    ax2.set_ylim(0, 33.5)
    ax2.set_ylabel("Outcome Probability (%)")
    ax2.set_title("(c) 40q [2Fe–2S] Zero-Ancilla Phase Interference\n(228 RZZ + 3 CX, 0 ancillas, 317.9 HQC)", pad=10)
    ax2.grid(axis="y", linestyle="--", alpha=0.35, zorder=0)

    ax2.text(xc[0] - w / 2, ideal_vals[0] + 0.6, f"{ideal_vals[0]:.1f}%", ha="center", va="bottom", fontsize=9.0, color="#475569")
    ax2.text(xc[1] - w / 2, ideal_vals[1] + 0.6, f"{ideal_vals[1]:.1f}%", ha="center", va="bottom", fontsize=9.0, color="#475569")
    ax2.text(
        xc[0] + w / 2,
        hw_vals[0] + hw_se[0] + 0.6,
        f"{hw_vals[0]:.1f}%\n({p2['n_plus']}/500)",
        ha="center",
        va="bottom",
        fontsize=9.2,
        fontweight="bold",
        color="#065F46",
    )
    ax2.text(
        xc[1] + w / 2,
        hw_vals[1] + hw_se[1] + 0.6,
        f"{hw_vals[1]:.1f}%\n({p2['n_minus']}/500)",
        ha="center",
        va="bottom",
        fontsize=9.2,
        fontweight="bold",
        color="#9A3412",
    )

    vis_pct = 100.0 * p2["cross_est"] / ideal2["two_im_cross"]
    box_txt = (
        f"2 Im(c_HF* c_Dk) = {p2['cross_est']:+.4f} ± {p2['cross_se']:.4f}\n"
        f"Detection vs zero: {p2['z_vs_zero_sigma']:.2f}σ  (> 5σ)\n"
        f"Contrast P₊/P₋ = {p2['ratio_plus_over_minus']:.2f}×  (vis. {vis_pct:.1f}%)\n"
        f"20q core spectator surv.: {p2['core_spectator_survival_frac']*100:.1f}%"
    )
    ax2.text(
        0.98,
        0.74,
        box_txt,
        transform=ax2.transAxes,
        ha="right",
        va="top",
        fontsize=8.4,
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#F8FAFC", edgecolor="#0D7C66", linewidth=1.1),
        zorder=5,
    )
    ax2.legend(loc="upper right", frameon=True, framealpha=0.95, fontsize=8.4)
    ax2.set_xlabel("Pair (14α, 14β → 15α, 15β), S+H Y-quadrature", fontsize=8.6, labelpad=8)

    fig.suptitle(
        "Track A — Real Quantinuum Helios-1 (98-Qubit ¹³⁷Ba⁺ QPU) Hardware Verification  |  500 Exact Shots Each (648.80 HQC Total)",
        fontsize=12.8,
        fontweight="bold",
        y=0.96,
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    png_path = OUT_DIR / "track_a_real_helios1_hardware.png"
    svg_path = OUT_DIR / "track_a_real_helios1_hardware.svg"
    fig.savefig(png_path, bbox_inches="tight")
    fig.savefig(svg_path, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {png_path} and {svg_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
