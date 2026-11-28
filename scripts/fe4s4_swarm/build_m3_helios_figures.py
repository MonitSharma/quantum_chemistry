"""Build 4-panel publication figure for Milestone 2c (COO compression to d=10.24M) & Milestone 3a (72q Helios-2E).

Reads:
- `results/fe4s4_swarm/helios_2e_m3/chi_convergence_summary.json`
- `results/fe4s4_swarm/m3_qre_sci_p2b/frag4_sqdmrg_campaign.json`
- `results/fe4s4_swarm/coo_pt2_v1/coo_pt2_summary.json`
- `results/fe4s4_swarm/coo_pt2_v1/coo_matched_and_replay.json`

Outputs `research/4fe4s/figures/current/fe4s4_coo_and_helios2e_72q.{png,svg,pdf}`.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BLUE, ORANGE, GREEN, VERMILION, PURPLE, SKY, BLACK, GREY = (
    "#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#000000", "#8C8C8C"
)
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9.3, "axes.titlesize": 10.2, "axes.labelsize": 9.3,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.8,
    "xtick.direction": "out", "ytick.direction": "out", "legend.frameon": False, "legend.fontsize": 7.8,
    "axes.grid": True, "grid.color": "#E6E6E6", "grid.linewidth": 0.6, "lines.linewidth": 1.6,
    "savefig.facecolor": "white", "svg.fonttype": "none", "pdf.fonttype": 42,
})


def panel(ax, letter: str) -> None:
    ax.text(-0.12, 1.04, letter, transform=ax.transAxes, fontsize=11, fontweight="bold", va="bottom")


def main() -> int:
    chi_sum = json.loads(Path("results/fe4s4_swarm/helios_2e_m3/chi_convergence_summary.json").read_text(encoding="utf-8"))
    m3_sci = json.loads(Path("results/fe4s4_swarm/m3_qre_sci_p2b/frag4_sqdmrg_campaign.json").read_text(encoding="utf-8"))
    coo_sum = json.loads(Path("results/fe4s4_swarm/coo_pt2_v1/coo_pt2_summary.json").read_text(encoding="utf-8"))
    coo_mat = json.loads(Path("results/fe4s4_swarm/coo_pt2_v1/coo_matched_and_replay.json").read_text(encoding="utf-8"))

    fig, axs = plt.subplots(2, 2, figsize=(11.4, 8.4))
    (ax_a, ax_b), (ax_c, ax_d) = axs

    # Panel (a): M2c Orbital Compression Ladder (ER vs P2b vs COO-from-P2b to d = 10.24M)
    for lab, rows, col, mk in [
        ("ER-localized (orth 3.9e-15)", [r for r in coo_sum["ladders"]["er_localized"] if r["K"] >= 64], GREY, "^"),
        ("P2b split-NO (orth 4.2e-15)", [r for r in coo_sum["ladders"]["p2b_split_no"] if r["K"] >= 64], BLUE, "s"),
        ("COO from P2b (Hungarian-matched)", [r for r in coo_mat["coo_matched_ladder"] if r["K"] >= 64], VERMILION, "o"),
    ]:
        ds = [r["d"] for r in rows]
        es = [r["E"] for r in rows]
        ax_a.plot(ds, es, mk + "-", color=col, ms=5.5, label=lab)
    ax_a.axhline(-327.080917, color=BLACK, ls=":", lw=0.9, label="BS-UHF single det (−327.0809 Eh)")
    ax_a.annotate("10×–16× compression\n(COO K=1024 beats P2b K=3200)",
                  xy=(1.05e6, -327.1182), xytext=(3e4, -327.02),
                  arrowprops=dict(arrowstyle="->", color=VERMILION, lw=1.0),
                  fontsize=7.7, color=VERMILION)
    ax_a.set_xscale("log")
    ax_a.set_xlabel("Symmetric product-space dimension $d = K^2$")
    ax_a.set_ylabel("Variational energy $E$ (Eh)")
    ax_a.set_title("4Fe–4S orbital compression: ER vs P2b vs COO (to d=10.24M)", loc="left")
    ax_a.legend(loc="upper right", fontsize=7.5)
    panel(ax_a, "a")

    # Panel (b): 72q Helios-2E Sector Survival vs ibm_kingston (log scale bar chart!)
    labels_b = [
        "ibm_kingston\n3944 CZ",
        "QRE-72q\nchi=64 ideal",
        "Frag4\nQSystemErr",
        "Frag4\nchi=64 ideal",
        "Frag4\nchi=128 ideal",
        "LUCJ-1L\nchi=64 ideal",
    ]
    run_by_k = {r["key"]: r for r in chi_sum["runs"]}
    vals_b = [
        100.0 * chi_sum["ibm_kingston_72q_sector_frac"],
        100.0 * run_by_k["qre_chi64_ideal"]["joint_in_sector_frac"],
        100.0 * run_by_k["frag4_chi64_noisy"]["joint_in_sector_frac"],
        100.0 * run_by_k["frag4_chi64_ideal"]["joint_in_sector_frac"],
        100.0 * run_by_k["frag4_chi128_ideal"]["joint_in_sector_frac"],
        100.0 * run_by_k["lucj_chi64_ideal"]["joint_in_sector_frac"],
    ]
    cols_b = [GREY, ORANGE, VERMILION, BLUE, GREEN, SKY]
    x_b = np.arange(len(labels_b))
    bars = ax_b.bar(x_b, vals_b, color=cols_b, width=0.62, edgecolor="none")
    for rect, v in zip(bars, vals_b):
        txt = f"{v:.4f}%" if v < 1.0 else f"{v:.0f}%"
        ax_b.text(rect.get_x() + rect.get_width() / 2, v * 1.18, txt, ha="center", va="bottom", fontsize=7.6)
    ax_b.set_yscale("log")
    ax_b.set_ylim(0.003, 250.0)
    ax_b.set_xticks(x_b)
    ax_b.set_xticklabels(labels_b, fontsize=7.4)
    ax_b.set_ylabel("Joint (Nα=27, Nβ=27) sector survival (%)")
    ax_b.set_title("72-qubit sector fidelity: 7,872× gain on noisy Helios-2E", loc="left")
    panel(ax_b, "b")

    # Panel (c): 4-Fe Inter-Fragment Spin-Pairing Signal from 72q Helios-2E Shots
    arms_c = [
        ("Frag4 chi=128\nideal", "frag4_chi128_ideal"),
        ("Frag4 chi=64\nideal", "frag4_chi64_ideal"),
        ("Frag4 chi=64\nQSystemError", "frag4_chi64_noisy"),
        ("LUCJ-1L\nchi=64 ideal", "lucj_chi64_ideal"),
        ("QRE-72q\nchi=64 ideal", "qre_chi64_ideal"),
        ("Bit-shuffled\nnull control", "control_bit_shuffled"),
    ]
    x_c = np.arange(len(arms_c))
    w = 0.26
    s12 = [m3_sci["arms"][k]["seed_diagnostics"]["pair_scores"]["12_34"] for _, k in arms_c]
    s13 = [m3_sci["arms"][k]["seed_diagnostics"]["pair_scores"]["13_24"] for _, k in arms_c]
    s14 = [m3_sci["arms"][k]["seed_diagnostics"]["pair_scores"]["14_23"] for _, k in arms_c]
    ax_c.bar(x_c - w, s12, width=w, color=GREEN, label="Fe1–Fe2 | Fe3–Fe4 (ground basin)")
    ax_c.bar(x_c, s13, width=w, color=BLUE, label="Fe1–Fe3 | Fe2–Fe4")
    ax_c.bar(x_c + w, s14, width=w, color=GREY, label="Fe1–Fe4 | Fe2–Fe3")
    ax_c.axhline(0.0, color=BLACK, lw=0.8)
    ax_c.set_xticks(x_c)
    ax_c.set_xticklabels([a for a, _ in arms_c], fontsize=7.4)
    ax_c.set_ylabel(r"Inter-fragment pairing score $\langle S_a^z S_b^z \rangle + \langle S_c^z S_d^z \rangle$")
    ax_c.set_title("4-Fe spin-basin identification directly from 72q Helios-2E", loc="left")
    ax_c.legend(loc="lower right", fontsize=7.3)
    panel(ax_c, "c")

    # Panel (d): 72q Helios-2E QRE-SCI Attribution (Raw 100-shot vs PT2 K=512, P2b basis)
    arms_d = [
        ("Bit-shuffled\nnull", "control_bit_shuffled"),
        ("QRE-72q\nchi=64 ideal", "qre_chi64_ideal"),
        ("LUCJ-1L\nchi=64 ideal", "lucj_chi64_ideal"),
        ("Frag4\nchi=64 ideal", "frag4_chi64_ideal"),
        ("Frag4\nchi=128 ideal", "frag4_chi128_ideal"),
        ("Frag4\nQSystemError", "frag4_chi64_noisy"),
    ]
    x_d = np.arange(len(arms_d))
    e_raw = [m3_sci["arms"][k]["qre_sci"]["E_seed_raw_eh"] for _, k in arms_d]
    e_512 = [m3_sci["arms"][k]["qre_sci"]["E_final_eh"] for _, k in arms_d]
    w2 = 0.34
    ax_d.bar(x_d - w2 / 2, [e + 327.1 for e in e_raw], width=w2, color=SKY, label="Raw 100-shot subspace (K=98–200)")
    ax_d.bar(x_d + w2 / 2, [e + 327.1 for e in e_512], width=w2, color=BLUE, label="Matched K=512 (d=262k, replayed)")
    ax_d.axhline(-327.092985 + 327.1, color=VERMILION, ls="--", lw=1.0, label="Zero-sample P2b PT2 K=512 (−327.0930 Eh)")
    ax_d.set_xticks(x_d)
    ax_d.set_xticklabels([a for a, _ in arms_d], fontsize=7.4)
    ax_d.set_ylabel(r"Energy offset $E + 327.10$ (Eh)  [lower = better]")
    ax_d.set_title("72q Helios-2E QRE-SCI attribution (+854 mEh vs shuffled null)", loc="left")
    ax_d.legend(loc="upper right", fontsize=7.3)
    panel(ax_d, "d")

    fig.tight_layout(w_pad=2.2, h_pad=1.9)
    outdir = Path("research/4fe4s/figures/current")
    outdir.mkdir(parents=True, exist_ok=True)
    stem = outdir / "fe4s4_coo_and_helios2e_72q"
    for ext in ("png", "svg", "pdf"):
        fig.savefig(f"{stem}.{ext}", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Wrote:", stem)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
