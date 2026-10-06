#!/usr/bin/env python3
"""Create reference-free plots from committed Q2 AFQMC calibration summaries."""
from __future__ import annotations
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/afqmc_q2_2fe2s"
CONV = OUT / "convergence"
QUALITY = list(csv.DictReader((OUT / "trial_quality.csv").open()))

# Prospective trial quality: energy error is relative to the classical K=10,000 parent,
# never to the post-hoc reference.
parent = -116.40646902003664
fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
for fam, label, color, marker in (
    ("reoptimized_topK", "Reoptimized top-K", "#0077b6", "o"),
    ("truncated_parent", "Truncated parent", "#e76f51", "s"),
):
    rows = sorted((r for r in QUALITY if r["family"] == fam), key=lambda r: int(r["K"]))
    ks = [int(r["K"]) for r in rows]
    axes[0].plot(ks, [1000*(float(r["E_var_Eh"])-parent) for r in rows],
                 marker=marker, color=color, label=label)
    axes[1].plot(ks, [float(r["variance_Eh2"]) for r in rows],
                 marker=marker, color=color, label=label)
for ax in axes:
    ax.set_xscale("log")
    ax.set_xlabel("Trial determinant count K")
    ax.grid(True, alpha=.25)
axes[0].set_ylabel("Variational excess over K=10,000 parent (mEh)")
axes[0].set_title("Classical variational quality")
axes[1].set_ylabel("Full Hamiltonian variance (Eh²)")
axes[1].set_title("Trial variance")
axes[1].legend(frameon=False)
fig.suptitle("2Fe–2S compact trial diagnostics (no reference energy used)")
fig.tight_layout()
fig.savefig(CONV / "trial_quality.png", dpi=180, bbox_inches="tight")
plt.close(fig)

# Exploratory equilibration behavior, plotted as 40-block window means.
fig, axes = plt.subplots(2, 2, figsize=(12, 8), sharex="col")
colors = {801: "#0077b6", 802: "#e76f51", 803: "#2a9d8f"}
for col, stage in enumerate(("equilibration_tau10", "equilibration_tau20")):
    data = json.loads((CONV / f"{stage}_equilibration.json").read_text())
    for row, k in enumerate((1, 100)):
        ax = axes[row, col]
        for run in data["runs"]:
            if run["K"] != k:
                continue
            xs = [w["end_block"] * 5 * run["dt"] for w in run["window_means"]]
            ys = [w["mean_Eh"] for w in run["window_means"]]
            ax.plot(xs, ys, marker=".", linewidth=1.0, markersize=3,
                    color=colors[run["seed"]], alpha=.8, label=f"seed {run['seed']}")
        ax.set_title(f"{stage.replace('_', ' ')}; K={k}")
        ax.grid(True, alpha=.25)
        if col == 0:
            ax.set_ylabel("Window mean energy (Eh)")
        if row == 1:
            ax.set_xlabel("Imaginary time τ (a.u.)")
        if row == 0 and col == 1:
            ax.legend(frameon=False, fontsize=8)
fig.suptitle("Exploratory AFQMC equilibration scans; all six seed/trial groups fail plateau gate")
fig.tight_layout()
fig.savefig(CONV / "equilibration_scan_diagnostic.png", dpi=180, bbox_inches="tight")
plt.close(fig)

# Walker count comparison at dt=0.005 and tau≈2; displayed error bars are combined
# independent-seed standard errors from the saved summary.
data = json.loads((CONV / "walker_summary.json").read_text())
fig, ax = plt.subplots(figsize=(7, 4.5))
for k, color, marker in ((1, "#0077b6", "o"), (100, "#e76f51", "s")):
    rows = sorted((r for r in data["summaries"] if r["K"] == k), key=lambda r: r["walkers"])
    ax.errorbar([r["walkers"] for r in rows], [r["mean_Eh"] for r in rows],
                yerr=[r["combined_se_Eh"] for r in rows], marker=marker, capsize=4,
                color=color, label=f"K={k}")
ax.set_xscale("log", base=2)
ax.set_xticks([256, 512, 1024], labels=["256", "512", "1,024"])
ax.set_xlabel("Total walkers")
ax.set_ylabel("Mean AFQMC energy (Eh)")
ax.set_title("Walker scan at dt=0.005, τ≈2 (exploratory, not production)")
ax.grid(True, alpha=.25)
ax.legend(frameon=False)
fig.tight_layout()
fig.savefig(CONV / "walker_stability.png", dpi=180, bbox_inches="tight")
print("\n".join(str(CONV / p) for p in (
    "trial_quality.png", "equilibration_scan_diagnostic.png", "walker_stability.png"
)))
