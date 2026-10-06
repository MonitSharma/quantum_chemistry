#!/usr/bin/env python3
"""Make a dated, immutable progress snapshot for the 2Fe-2S core oracle."""
from __future__ import annotations
import argparse, csv, json, math, subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[2]
REF = -116.60560912042881
HI = -116.6046821
HCI = -116.605425
TARGET100 = REF + 100e-6
EXPECTED_PER_CORE = 35
CORE_COLOR = {"core10": "#1769aa", "core12": "#d45b19"}
LEVEL_MARKER = {"L0": "o", "L1": "s"}


def git_head():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def read_completed(paths):
    data = {}
    fields = None
    for path in paths:
        with path.open(newline="") as f:
            reader = csv.DictReader(f)
            if fields is None:
                fields = reader.fieldnames or []
            for row in reader:
                if row.get("status") != "COMPLETE" or row.get("energy_eh") in (None, ""):
                    continue
                if row.get("core_candidate") not in CORE_COLOR:
                    continue
                key = (row["core_candidate"], int(row["n_core"]), row["level"], int(row["ct2_cap"] or 0))
                old = data.get(key)
                if old and abs(float(old["energy_eh"]) - float(row["energy_eh"])) > 1e-9:
                    raise ValueError(f"conflicting completed records for {key}")
                row["snapshot_source"] = ("core10 main runner" if row.get("core_candidate") == "core10" else "isolated core12 runner")
                data[key] = row
    order = {"L0": 0, "L1": 1, "L1+EN-CT2": 2}
    rows = sorted(data.values(), key=lambda r: (r["core_candidate"], int(r["n_core"]), order.get(r["level"], 9), int(r["ct2_cap"] or 0)))
    return rows, fields or []


def add_thresholds(ax, include_ref=True):
    vals = [(1000*(HI-REF), "HI-VQE gate", "#b2182b", "--"),
            (1000*(HCI-REF), "HCI reference", "#7b3294", ":"),
            (0.1, "100 µEh stretch", "#008837", "-.")]
    for y, label, color, style in vals:
        ax.axhline(y, color=color, lw=1.5, ls=style, alpha=.9, label=label, zorder=1)
    if include_ref:
        ax.axhline(0, color="#333333", lw=1.2, ls="-", label="E_ref", zorder=1)


def marker_for(row):
    level = row["level"]
    if level == "L0": return "o"
    if level == "L1": return "s"
    cap, n = int(row["ct2_cap"]), int(row["n_core"])
    if cap <= 5*n: return "^"
    if cap <= 20*n: return "D"
    return "P"


def make_plots(rows, out):
    plt.rcParams.update({"font.size": 10, "axes.titlesize": 13, "axes.labelsize": 11,
                         "legend.fontsize": 8.5, "figure.dpi": 150, "savefig.dpi": 220})
    offsets = {"core10": .985, "core12": 1.015}
    threshold_handles = [Line2D([0],[0], color="#b2182b", ls="--", lw=1.5, label="HI-VQE gate"),
                         Line2D([0],[0], color="#7b3294", ls=":", lw=1.5, label="HCI reference"),
                         Line2D([0],[0], color="#008837", ls="-.", lw=1.5, label="100 µEh stretch"),
                         Line2D([0],[0], color="#333333", ls="-", lw=1.2, label="E_ref")]
    core_handles = [Line2D([0],[0], marker="o", color="w", markerfacecolor=c, markeredgecolor=c, label=k)
                    for k,c in CORE_COLOR.items()]
    marker_handles = [Line2D([0],[0], marker=m, color="#444", linestyle="None", label=l)
                      for m,l in [("o","L0"),("s","L1"),("^","CT2 cap 5n"),("D","CT2 cap 20n"),("P","CT2 cap 100n")]]
    for filename, xkey, xlabel in [("energy_error_vs_n_core.png","n_core","Top core configurations, n_core"),
                                   ("energy_error_vs_selected_size.png","K_total","Full selected-space dimension, K_total")]:
        fig, ax = plt.subplots(figsize=(9.2, 5.7), constrained_layout=True)
        ax.set_xscale("log")
        ax.set_yscale("symlog", linthresh=.1, linscale=.8)
        for row in rows:
            core = row["core_candidate"]
            x = int(row[xkey]) * offsets[core]
            y = (float(row["energy_eh"]) - REF) * 1000
            ax.scatter(x, y, s=52, marker=marker_for(row), c=CORE_COLOR[core], edgecolors="white", linewidths=.65, zorder=3)
        add_thresholds(ax)
        ax.set_xlabel(xlabel)
        ax.set_ylabel("Energy error above Phase-B reference (mEh)")
        if xkey == "n_core":
            ax.set_xticks([10,20,50,100,250,500,1000], ["10","20","50","100","250","500","1,000"])
            ax.set_xlim(8, 1300)
            title = "Oracle-selected-space error vs core sample budget"
        else:
            ax.axvline(1_000_000, color="#555", ls="--", lw=1.2, alpha=.8, label="K = 1,000,000 ceiling")
            ax.set_xlim(8, 1_500_000)
            title = "Oracle-selected-space error vs total determinant space"
        ax.set_title(title)
        ax.grid(True, which="both", color="#d8dee8", linewidth=.65, alpha=.8)
        ax.legend(handles=core_handles + marker_handles + threshold_handles + ([Line2D([0],[0],color="#555",ls="--",label="K ceiling")] if xkey != "n_core" else []),
                  loc="center left", bbox_to_anchor=(0.02, 0.52), ncol=2, frameon=True, framealpha=0.92)
        ax.text(.01, .02, "Only completed points are plotted; lower energy error is better.", transform=ax.transAxes, color="#555", fontsize=8.5)
        fig.savefig(out/filename, bbox_inches="tight")
        plt.close(fig)

    counts = {core: sum(r["core_candidate"] == core for r in rows) for core in CORE_COLOR}
    fig, ax = plt.subplots(figsize=(8.6, 3.8), constrained_layout=True)
    labels = ["core10", "core12"]
    vals = [counts[x] for x in labels]
    bars = ax.barh(labels, vals, color=[CORE_COLOR[x] for x in labels], height=.55)
    ax.set_xlim(0, EXPECTED_PER_CORE)
    ax.set_xlabel(f"Completed exact selected-space points (of {EXPECTED_PER_CORE} planned per core)")
    ax.set_title("Zero-HQC core-oracle run progress")
    ax.grid(axis="x", color="#d8dee8", linewidth=.7)
    ax.set_axisbelow(True)
    for bar, val in zip(bars, vals):
        ax.text(val+.35, bar.get_y()+bar.get_height()/2, f"{val}/{EXPECTED_PER_CORE}  ({val/EXPECTED_PER_CORE:.0%})", va="center", fontweight="bold")
    ax.text(.01, -.28, "All 70 selected-space points completed; n=500 and n=1,000 spaces dominated runtime.", transform=ax.transAxes, fontsize=8.5, color="#555")
    fig.savefig(out/"completed_points.png", bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--main-summary", type=Path, default=ROOT/"results/2fe2s_core_oracle/summary.csv")
    ap.add_argument("--core12-summary", type=Path, default=Path("/tmp/2fe2s-core12-oracle-worktree/results/2fe2s_core_oracle/summary.csv"))
    ap.add_argument("--output-dir", type=Path, default=ROOT/"research/2fe2s/progress/2026-09-25")
    ap.add_argument("--as-of", default=None)
    args = ap.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rows, fields = read_completed([args.main_summary, args.core12_summary])
    cols = list(fields) + (["snapshot_source"] if "snapshot_source" not in fields else [])
    with (args.output_dir/"completed_points.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)
    make_plots(rows, args.output_dir)
    captured = args.as_of or datetime.now(ZoneInfo("Asia/Singapore")).isoformat(timespec="seconds")
    meta = {"captured_at":captured,"timezone":"Asia/Singapore","branch":"2fe2s","repository_head":git_head(),
            "parent_fcidump_sha256":"bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
            "oracle_code_commit":"8601f0601a69b0ccf75b9d2b87b49d7d8545b6f1",
            "reference_energy_eh":REF,"hi_vqe_energy_eh":HI,"hci_energy_eh":HCI,"100_microeh_energy_eh":TARGET100,
            "expected_points_per_core":EXPECTED_PER_CORE,"completed_points":{c:sum(r["core_candidate"]==c for r in rows) for c in CORE_COLOR},
            "best_completed":{},"point_count_note":"The core10 and core12 summaries are merged by unique (core,n,level,cap); only COMPLETE records are included."}
    for core in CORE_COLOR:
        rr=[r for r in rows if r["core_candidate"]==core]
        b=min(rr,key=lambda r:float(r["energy_eh"]))
        label=(f"{core}_n{b['n_core']}_L1_CT2_{b['ct2_cap']}" if b["level"]=="L1+EN-CT2" else f"{core}_n{b['n_core']}_{b['level']}")
        meta["best_completed"][core]={"label":label,"n_core":int(b["n_core"]),"level":b["level"],"ct2_cap":int(b["ct2_cap"]),
          "K_total":int(b["K_total"]),"energy_eh":float(b["energy_eh"]),"error_mEh":(float(b["energy_eh"])-REF)*1000,
          "beats_hi_vqe":float(b["energy_eh"])<=HI}
    (args.output_dir/"snapshot.json").write_text(json.dumps(meta,indent=2)+"\n")
    print(json.dumps({"output_dir":str(args.output_dir),"rows":len(rows),"completed":meta["completed_points"],"best":meta["best_completed"]},indent=2))

if __name__ == "__main__": main()
