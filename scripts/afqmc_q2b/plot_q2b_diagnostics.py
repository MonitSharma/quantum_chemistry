#!/usr/bin/env python3
"""Reference-blind plots for completed Q2b AFQMC runs."""
from __future__ import annotations
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/afqmc_q2b_2fe2s"
FIG = OUT / "convergence"
FIG.mkdir(parents=True, exist_ok=True)


def completed_runs(label="equilibration"):
    base = OUT / label
    best = {}
    for p in base.rglob("completed.json"):
        r = json.loads(p.read_text())
        key = (r["K"], r["seed"])
        if key not in best or r["tau"] > best[key]["tau"]:
            best[key] = r
    return list(best.values())


def main():
    runs = completed_runs()
    analysis_path = FIG / "q2b_equilibration.json"
    analysis = json.loads(analysis_path.read_text())
    rows = {(x["K"], x["seed"]): x for group in analysis["runs"].values() for x in group}
    colors = {100: "#1f77b4", 1000: "#d95f02"}

    fig, axes = plt.subplots(2, 1, figsize=(10, 9), sharex=True)
    for r in sorted(runs, key=lambda z: (z["K"], z["seed"])):
        e = np.asarray(r["energy_series_Eh"], float)
        dtb = r["steps_per_block"] * r["dt"]
        t = np.arange(len(e)) * dtb
        name = f"K={r['K']}, seed={r['seed']}"
        axes[0].plot(t, e, lw=0.9, alpha=0.8, color=colors[r["K"]], label=name)
        x, y = t[1:], e[1:]
        axes[1].plot(x, np.cumsum(y) / np.arange(1, len(y)+1), lw=1.2,
                     color=colors[r["K"]], label=name)
        detail = rows.get((r["K"], r["seed"]), {})
        if detail.get("selected_burn_tau") is not None:
            for ax in axes:
                ax.axvline(detail["selected_burn_tau"], color=colors[r["K"]], ls=":", alpha=0.45)
    axes[0].set_ylabel("Block energy (Eh)")
    axes[0].set_title("Q2b AFQMC energy by estimator block; dotted lines mark selected burn-in")
    axes[1].set_ylabel("Running mean after τ=0 estimator (Eh)")
    axes[1].set_xlabel("Imaginary time τ")
    for ax in axes:
        ax.grid(alpha=0.22)
        ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(FIG / "q2b_energy_and_running_mean.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.4))
    seed_markers = {2801: "o", 2802: "s", 2803: "^"}
    for r in sorted(runs, key=lambda z: (z["K"], z["seed"])):
        detail = rows.get((r["K"], r["seed"]), {})
        selected = detail.get("selected") or next((c for c in detail.get("candidates", [])
                                                     if c.get("burn_tau") == 10 and c.get("windows")), {})
        for w in selected.get("windows", []):
            mid = 0.5 * (w["start_tau"] + w["end_tau"])
            axes[0].errorbar(mid, w["mean_Eh"], yerr=2*w["se_iid_Eh"],
                             fmt=seed_markers.get(r["seed"], "o"),
                             color=colors[r["K"]], alpha=0.75, ms=4)
        if selected.get("windows"):
            wins = selected["windows"]
            fit = selected["late_half_slope"]
            x0 = np.asarray([0.5*(w["start_tau"]+w["end_tau"]) for w in wins])
            y0 = np.asarray([w["mean_Eh"] for w in wins])
            slope = fit["slope_Eh_per_tau"]
            late_n = max(3, (len(wins)+1)//2)
            refx = x0[-late_n:]
            intercept = float(np.mean(y0[-late_n:] - slope*x0[-late_n:]))
            axes[0].plot(refx, intercept + slope*refx, color=colors[r["K"]], lw=1,
                         label=f"K={r['K']} seed={r['seed']} slope={slope*1000:.2f} mEh/τ")
    axes[0].set_title("Candidate-window means ±2 iid SE")
    axes[0].set_xlabel("Imaginary time τ")
    axes[0].set_ylabel("Energy (Eh)")
    axes[0].grid(alpha=0.22)
    axes[0].legend(fontsize=7)

    for k in (100, 1000):
        group = analysis["groups"].get(str(k), {})
        means = group.get("seed_means_Eh", [])
        ses = group.get("seed_autocorrelation_se_Eh", [])
        if means:
            x = np.full(len(means), k)
            axes[1].errorbar(x, means, yerr=2*np.asarray(ses), fmt="o", ms=5,
                             color=colors[k], alpha=0.75, label=f"K={k} accepted seeds")
            axes[1].errorbar(k, group["group_mean_Eh"], yerr=2*group["reported_group_se_Eh"],
                             fmt="D", ms=7, color=colors[k], capsize=4)
        else:
            diagnostic_runs = analysis["runs"].get(str(k), [])
            for i, detail in enumerate(diagnostic_runs):
                c = next((c for c in detail.get("candidates", [])
                          if c.get("burn_tau") == 10 and c.get("windows")), None)
                if c is not None:
                    jitter = {2801: 0.94, 2802: 1.0, 2803: 1.06}.get(detail["seed"], 1.0)
                    axes[1].errorbar(k*jitter, c["post_burn_mean_Eh"],
                                     yerr=2*c["post_burn_autocorrelation"]["se_Eh"],
                                     fmt=seed_markers.get(detail["seed"], "x"), ms=6,
                                     color=colors[k], alpha=0.8,
                                     label=f"K={k}, seed={detail['seed']}, τ≥10 diagnostic")
    axes[1].set_xscale("log")
    axes[1].set_xticks([100, 1000], labels=["100", "1000"])
    axes[1].set_xlabel("Trial determinant count K")
    axes[1].set_ylabel("Post-burn-in mean (Eh), ±2 SE")
    axes[1].set_title("Seed estimates (diagnostics are not plateaus)")
    axes[1].grid(alpha=0.22)
    axes[1].legend(fontsize=8)
    fig.suptitle("Q2b stationarity diagnostics — no common three-seed plateau accepted", y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "q2b_stationarity_and_seed_means.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    scale = json.loads((OUT / "mpi_scaling/summary.json").read_text())
    rows_s = scale["results"]
    ranks = [r["mpi_ranks"] for r in rows_s]
    seconds = [r["propagation_seconds_per_tau"] for r in rows_s]
    mem = [r["aggregate_peak_rss_gib_sum_of_rank_peaks"] for r in rows_s]
    axes[0].plot(ranks, seconds, "o-", color="#4c78a8")
    axes[0].set_xscale("log", base=2)
    axes[0].set_xticks(ranks, labels=[str(r) for r in ranks])
    axes[0].set_ylabel("Propagation seconds per τ")
    axes[0].set_xlabel("MPI ranks; fixed 1024 total walkers")
    axes[0].set_title("MPI throughput")
    axes[0].grid(alpha=0.22)
    axes[1].plot(ranks, mem, "o-", color="#f58518")
    axes[1].set_xscale("log", base=2)
    axes[1].set_xticks(ranks, labels=[str(r) for r in ranks])
    axes[1].set_ylabel("Sum of each rank's peak RSS (GiB)")
    axes[1].set_xlabel("MPI ranks")
    axes[1].set_title("Memory scaling (conservative peak sum)")
    axes[1].grid(alpha=0.22)
    fig.tight_layout()
    fig.savefig(FIG / "q2b_mpi_scaling_memory.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    for r in sorted(runs, key=lambda z: (z["K"], z["seed"])):
        weights = np.asarray(r.get("global_weight_series", []), float)
        if len(weights):
            t = np.arange(len(weights)) * r["steps_per_block"] * r["dt"]
            ax.plot(t, weights / r["total_walkers"], lw=0.9,
                    color=colors[r["K"]], alpha=0.75, label=f"K={r['K']} seed={r['seed']}")
    ax.axhline(1.0, color="black", lw=0.8)
    ax.axhspan(0.8, 1.2, color="gray", alpha=0.10, label="±20% target")
    ax.set_xlabel("Imaginary time τ")
    ax.set_ylabel("Global walker weight / target")
    ax.set_title("Population-control behavior")
    ax.grid(alpha=0.22)
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(FIG / "q2b_population_control.png", dpi=180)
    plt.close(fig)

    walkers2048 = [r for r in completed_runs("population_2048")]
    fig, ax = plt.subplots(figsize=(8, 4))
    if walkers2048:
        for r in walkers2048:
            ax.plot(np.arange(len(r["energy_series_Eh"])) * r["steps_per_block"] * r["dt"],
                    r["energy_series_Eh"], label=f"K={r['K']}, 2048 walkers")
        ax.set_ylabel("Energy (Eh)")
        ax.legend()
    else:
        ax.text(0.5, 0.5, "2048-walker escalation gate was not triggered; no 2048 run.",
                ha="center", va="center", transform=ax.transAxes)
        ax.set_yticks([])
    ax.set_xlabel("Imaginary time τ")
    ax.set_title("2048-walker diagnostic")
    ax.grid(alpha=0.22)
    fig.tight_layout()
    fig.savefig(FIG / "q2b_2048_diagnostic.png", dpi=180)
    plt.close(fig)

    print("Wrote Q2b diagnostics:", *sorted(p.name for p in FIG.glob("q2b_*.png")), sep="\n- ")


if __name__ == "__main__":
    main()
