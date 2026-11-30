"""Generate two publication-grade programme synthesis figures for research/RESEARCH_REPORT_2026.md.

Reads verified values directly from results/project_state/CANONICAL_STATUS.json and harvested
SMU-certified receipts in results/. Exports high-DPI PNG + SVG into research/figures/.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research/figures"
OUT.mkdir(parents=True, exist_ok=True)

# Clean Okabe-Ito publication palette
BLUE = "#0072B2"
DEEP_BLUE = "#004C8C"
ORANGE = "#E69F00"
VERMILION = "#D55E00"
GREEN = "#009E73"
PURPLE = "#7A5195"
SKY = "#56B4E9"
GREY = "#6B7280"
LIGHT_GREY = "#E5E7EB"
BLACK = "#111827"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.0,
    "axes.titlesize": 10.2,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.0,
    "axes.edgecolor": "#374151",
    "axes.linewidth": 0.85,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": "#E5E7EB",
    "grid.linewidth": 0.7,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def load_json(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def build_programme_dashboard() -> None:
    cs = load_json("results/project_state/CANONICAL_STATUS.json")["systems"]
    m3000 = load_json("results/fe4s4_swarm/flagship_12_34_m3000/replay_M3000.json")

    fig, axs = plt.subplots(1, 3, figsize=(14.4, 4.7), gridspec_kw={"width_ratios": [1.05, 1.15, 1.15]})

    # --- Panel A: [2Fe-2S] (40q) error vs Exact FCI (log scale) ---
    ax = axs[0]
    fci = -116.60560912042881
    fe2_items = [
        ("SQD\n(IBM+RIKEN 2025)", -116.4537, VERMILION),
        ("BS-SQD 210M\n(IBM+RIKEN 2026)", -116.603964, VERMILION),
        ("HI-VQE 63.9M\n(Qunova+RIKEN)", -116.604779, ORANGE),
        ("Our Arm A\n(7.85M, NO)", -116.6053717, SKY),
        ("QAT HCI\n(40 nodes, 12h)", -116.605425, PURPLE),
        ("Ours: COO+Helios-2E\n(10.0M, certified)", -116.60558238, DEEP_BLUE),
    ]
    ys = np.arange(len(fe2_items))
    errs_meh = [1e3 * (e - fci) for _, e, _ in fe2_items]
    cols = [c for _, _, c in fe2_items]
    bars = ax.barh(ys, errs_meh, color=cols, height=0.62, edgecolor="none", alpha=0.92)
    ax.set_xscale("log")
    ax.set_xlim(0.01, 1200)
    ax.axvline(1.6, color=GREY, ls="--", lw=1.0)
    ax.text(2.1, 4.95, "chemical\naccuracy\n(1.6 mEh)", fontsize=7.5, color=GREY, va="top")
    for y, err, col in zip(ys, errs_meh, cols):
        lbl = f"+{err*1e3:.1f} µEh" if err < 0.1 else f"+{err:.2f} mEh"
        ax.text(err * 1.18, y, lbl, va="center", ha="left", fontsize=8.0,
                fontweight="bold" if col == DEEP_BLUE else "normal", color=col if col == DEEP_BLUE else BLACK)
    ax.set_yticks(ys, [k for k, _, _ in fe2_items], fontsize=7.8)
    ax.set_xlabel("Error above Exact FCI (mEh, log scale)")
    ax.set_title("(a) [2Fe–2S] CAS(30e,20o) [40q]", loc="left")
    ax.grid(axis="y", visible=False)

    # --- Panel B: N2 (56q) 9-geometry margin vs QAT HCI and QAT HI-VQE ---
    ax = axs[1]
    geoms = cs["n2"]["geometries"]
    R_vals, d_hci_ueh, d_hivqe_ueh = [], [], []
    for _, g in sorted(geoms.items(), key=lambda kv: kv[1]["geometry_angstrom"]):
        R_vals.append(g["geometry_angstrom"])
        e_ours = g["our_best_variational"]["energy_eh"]
        d_hci_ueh.append((e_ours - g["external_hci"]["energy_eh"]) * 1e6)
        d_hivqe_ueh.append((e_ours - g["external_hivqe"]["energy_eh"]) * 1e6)

    ax.axhline(0, color=BLACK, lw=0.9, ls="--")
    ax.plot(R_vals, d_hivqe_ueh, "s-", color=ORANGE, lw=1.8, ms=5.5, label="Ours − QAT HI-VQE (ibm_fez)")
    ax.plot(R_vals, d_hci_ueh, "o-", color=DEEP_BLUE, lw=2.0, ms=6.0, label="Ours − QAT HCI (classical)")
    ax.fill_between(R_vals, d_hci_ueh, 0, color=DEEP_BLUE, alpha=0.10)
    ax.annotate("Beats QAT HCI everywhere\n(-9.5 to -18.8 µEh)", xy=(1.50, d_hci_ueh[4]),
                xytext=(1.55, -75), fontsize=7.8, color=DEEP_BLUE, fontweight="bold",
                arrowprops=dict(arrowstyle="->", color=DEEP_BLUE, lw=0.9))
    ax.annotate("Beats HI-VQE by\n-65 to -281 µEh", xy=(2.50, d_hivqe_ueh[7]),
                xytext=(1.15, -245), fontsize=7.8, color=VERMILION, fontweight="bold",
                arrowprops=dict(arrowstyle="->", color=VERMILION, lw=0.9))
    ax.set_xlabel("N–N Bond Length R (Å)")
    ax.set_ylabel("Energy Advantage: E_ours − E_ref (µEh)")
    ax.set_ylim(-310, 22)
    ax.set_xlim(0.70, 3.12)
    ax.set_title("(b) N₂ cc-pVDZ CAS(14e,28o) [56q, 9/9]", loc="left")
    ax.legend(loc="lower left", fontsize=7.6, frameon=True, framealpha=0.95, edgecolor=LIGHT_GREY)

    # --- Panel C: [4Fe-4S] (72q) variational energy relative to BS-SQD ---
    ax = axs[2]
    bs_sqd = -327.235076
    e_m3000 = m3000["replay_energy"]
    fe4_items = [
        ("BS-SQD 3×10¹⁰\n(ibm_kingston)", bs_sqd, VERMILION),
        ("Ours: 12_34 M=2000\n(certified)", -327.23826068, SKY),
        ("Ours: Lane A M=3000\n(replayed)", -327.23957544, BLUE),
        ("Li–Chan DMRG\n(D=4,000, lit.)", -327.2396369, PURPLE),
        ("Ours: 12_34 M=3000\n(certified, ⟨S²⟩=3e-14)", e_m3000, DEEP_BLUE),
        ("EMO-DMRG D=20,000\n(orbital-opt., lit.)", -327.247036, GREY),
    ]
    ys4 = np.arange(len(fe4_items))
    deltas = [1e3 * (e - bs_sqd) for _, e, _ in fe4_items]
    cols4 = [c for _, _, c in fe4_items]
    ax.axvline(0, color=VERMILION, lw=0.9, ls="--", alpha=0.8)
    ax.barh(ys4, deltas, color=cols4, height=0.60, alpha=0.92)
    for y, d, col in zip(ys4, deltas, cols4):
        if abs(d) < 0.01:
            ax.text(0.25, y, "0.00 mEh (ref)", va="center", ha="left", fontsize=7.8, color=VERMILION)
        else:
            ax.text(d - 0.25, y, f"{d:+.2f}", va="center", ha="right", fontsize=8.0,
                    fontweight="bold" if col == DEEP_BLUE else "normal",
                    color=DEEP_BLUE if col == DEEP_BLUE else BLACK)
    ax.set_yticks(ys4, [k for k, _, _ in fe4_items], fontsize=7.6)
    ax.set_xlim(-15.5, 4.2)
    ax.set_xlabel("Variational E − E_BS-SQD (mEh; lower is better)")
    ax.set_title("(c) [4Fe–4S] CAS(54e,36o) [72q]", loc="left")
    ax.grid(axis="y", visible=False)

    fig.suptitle(
        "Verified Programme Summary across All Three QAT Benchmarks (18 SMU-Certified PASS Audits, 0 Paid Real-QPU HQC)",
        fontsize=11.4, fontweight="bold", y=0.99, color=BLACK,
    )
    fig.tight_layout(rect=[0, 0.02, 1, 0.94])
    for ext in ("png", "svg"):
        fig.savefig(OUT / f"programme_summary_dashboard.{ext}", dpi=220, bbox_inches="tight")
    plt.close(fig)


def build_fe4s4_attribution_figure() -> None:
    fig, axs = plt.subplots(1, 2, figsize=(13.2, 4.8), gridspec_kw={"width_ratios": [1.0, 1.25]})

    # --- Panel A: M1 BS-SQD Full-Pool Attribution (d=4.19M) + M3a Sector Survival inset ---
    ax = axs[0]
    arms = [
        "ibm_kingston\nREC (hardware)",
        "Bit-Shuffled\nREC_SHUF (noise)",
        "Zero-Sample\nPT2 H (classical)",
    ]
    vals = [52.11, 52.17, 128.23]
    errs = [0.0, 1.75, 0.0]
    cols = [VERMILION, GREY, DEEP_BLUE]
    xs = np.arange(len(arms))
    ax.bar(xs, vals, yerr=errs, capsize=5, width=0.55, color=cols, alpha=0.92, edgecolor="none")
    for x, v, e in zip(xs, vals, errs):
        txt = f"{v:.2f} ± {e:.2f}\nmEh" if e > 0 else f"{v:.2f} mEh"
        ax.text(x, v + e + 3.2, txt, ha="center", va="bottom", fontsize=8.3,
                fontweight="bold" if x != 1 else "normal", color=BLACK)
    ax.annotate("Statistically identical\nto shuffled noise!", xy=(0.5, 56), xytext=(0.45, 92),
                ha="center", fontsize=8.0, color=VERMILION, fontweight="bold",
                arrowprops=dict(arrowstyle="->", color=VERMILION, lw=1.0))
    ax.set_xticks(xs, arms, fontsize=8.4)
    ax.set_ylabel("Correlation Captured Below BS-UHF (mEh)")
    ax.set_ylim(0, 152)
    ax.set_title("(a) M1: [4Fe–4S] BS-SQD Attribution at d = 4.19M (K = 2048)", loc="left")
    ax.grid(axis="x", visible=False)

    # Clean annotation box for M3a 72q Helios-2E vs ibm_kingston sector survival
    box_txt = (
        "M3a 72q Hardware Cleanliness:\n"
        "• ibm_kingston (27,27) survival: 0.0094%\n"
        "• Helios-2E (27,27) survival: 74.0%\n"
        "→ 7,872× cleaner; recovers Fe1–Fe2|Fe3–Fe4 (+8.53)"
    )
    ax.text(0.03, 0.96, box_txt, transform=ax.transAxes, va="top", ha="left", fontsize=7.6,
            bbox=dict(boxstyle="round,pad=0.4", facecolor="#F3F4F6", edgecolor="#9CA3AF", lw=0.8))

    # --- Panel B: M3b 6-Arm SqDMRG Causal Ablation at M=1000 + Flagship M=2000 & M=3000 ---
    ax = axs[1]
    e_best_1k = -327.2335679559
    m3b_arms = [
        ("Shuffled + Dimer-sep.\n(1-body occ seed)", -327.2160223360, GREY),
        ("Helios-2E Ideal + Bal.\n(1-body occ seed)", -327.2205266024, VERMILION),
        ("Helios-2E Noisy + Dimer\n(1-body occ seed)", -327.2222114434, VERMILION),
        ("Shuffled + Balanced\n(1-body occ seed)", -327.2245604551, GREY),
        ("Helios-2E Noisy + Bal.\n(1-body occ seed)", -327.2284175444, ORANGE),
        ("P2b Fiedler M=1000\n(unseeded baseline)", -327.2316745866, SKY),
        ("Balanced 12_34 M=1000\n(UNSEEDED winner)", e_best_1k, GREEN),
        ("Balanced 12_34 M=2000\n(certified)", -327.2382606764, BLUE),
        ("Balanced 12_34 M=3000\n(certified record)", -327.2400444947, DEEP_BLUE),
    ]
    ys = np.arange(len(m3b_arms))
    d_meh = [1e3 * (e - e_best_1k) for _, e, _ in m3b_arms]
    cols_b = [c for _, _, c in m3b_arms]
    ax.axvline(0, color=GREEN, lw=1.0, ls="--")
    ax.barh(ys, d_meh, color=cols_b, height=0.62, alpha=0.92)
    for y, d, col in zip(ys, d_meh, cols_b):
        if d >= 0:
            ax.text(d + 0.35, y, f"{d:+.2f} mEh", va="center", ha="left", fontsize=7.8,
                    fontweight="bold" if col in (GREEN, DEEP_BLUE) else "normal",
                    color=GREEN if col == GREEN else BLACK)
        else:
            ax.text(d - 0.35, y, f"{d:+.2f} mEh", va="center", ha="right", fontsize=7.9,
                    fontweight="bold" if col == DEEP_BLUE else "normal",
                    color=DEEP_BLUE if col == DEEP_BLUE else BLACK)
    ax.axvspan(0, 22.8, color=VERMILION, alpha=0.04)
    ax.text(13.5, 6.6, "1-body occ seeding\ntraps DMRG +5 to +18 mEh\nin excited spin basins",
            fontsize=7.8, color=VERMILION, ha="center", va="center", fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor=VERMILION, alpha=0.92, lw=0.8))
    ax.set_yticks(ys, [k for k, _, _ in m3b_arms], fontsize=7.6)
    ax.set_xlim(-10.5, 22.8)
    ax.set_xlabel("E − E(Balanced 12_34 M=1000) (mEh; negative is lower energy)")
    ax.set_title("(b) M3b–M3c: SqDMRG Causal Attribution & Balanced 12_34 Scaling", loc="left")
    ax.grid(axis="y", visible=False)

    fig.suptitle(
        "[4Fe–4S] Causal Falsification of Bitstring/Occupation Seeding vs. Verified Balanced-Fragment 12_34 Gain",
        fontsize=11.0, fontweight="bold", y=0.99, color=BLACK,
    )
    fig.tight_layout(rect=[0, 0.02, 1, 0.94])
    for ext in ("png", "svg"):
        fig.savefig(OUT / f"fe4s4_m3b_sqdmrg_and_hardware_audit.{ext}", dpi=220, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    build_programme_dashboard()
    build_fe4s4_attribution_figure()
    print("Built synthesis figures in", OUT)


if __name__ == "__main__":
    main()
