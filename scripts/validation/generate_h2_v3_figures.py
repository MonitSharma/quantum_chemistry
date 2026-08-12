"""Generate restrained publication-style H2 v3 support and utility figures."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "budget_sqd_2fe2s"
ANALYSIS = OUT / "physical_h2" / "v3" / "zero_hqc_analysis"
FIG = OUT / "physical_h2" / "v3" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def load(name):
    return json.loads((ANALYSIS / name).read_text(encoding="utf-8"))


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.22, linewidth=0.7)
    ax.set_axisbelow(True)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / name, dpi=240, bbox_inches="tight")
    plt.close(fig)


def architecture():
    fig, ax = plt.subplots(figsize=(11, 2.7))
    ax.set_xlim(0, 10); ax.set_ylim(0, 1); ax.axis("off")
    labels = ["Frozen ASCI\nanchor", "Budgeted quantum\nproposal sampler", "Particle-sector\nvalidity filter", "Anchor-novel\ndeterminants", "Exact K-cardinality\nprojected CI"]
    colors = ["#dbeafe", "#ede9fe", "#dcfce7", "#fef3c7", "#fee2e2"]
    xs = [0.2, 2.2, 4.2, 6.2, 8.2]
    for x, label, color in zip(xs, labels, colors):
        ax.add_patch(FancyBboxPatch((x, .27), 1.5, .46, boxstyle="round,pad=.02,rounding_size=.04", facecolor=color, edgecolor="#334155", linewidth=1.0))
        ax.text(x + .75, .5, label, ha="center", va="center", fontsize=9)
    for x in [1.72, 3.72, 5.72, 7.72]:
        ax.add_patch(FancyArrowPatch((x, .5), (x + .42, .5), arrowstyle="-|>", mutation_scale=14, linewidth=1.1, color="#475569"))
    ax.text(5, .93, "BUDGET-SQD fixed-budget determinant discovery", ha="center", fontsize=13, weight="semibold")
    save(fig, "figure_1_architecture.png")


def support_summary():
    rows = load("job_support_summary.json")["rows"]
    labels = [row["experiment_id"].replace("phase2-g2-", "E-").replace("phase3-g2-", "E-").replace("h2_v2_", "H2-") for row in rows]
    valid = [row["particle_valid_fraction"] for row in rows]
    unique = [row["unique_valid"] for row in rows]
    novel = [row["anchor_novel_r5"] for row in rows]
    x = np.arange(len(rows))
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), gridspec_kw={"width_ratios": [1, 1.2]})
    axes[0].bar(x, valid, color=["#2563eb" if row["stratum"] == "H2-1" else "#64748b" for row in rows])
    axes[0].set_ylim(0, 1.05); axes[0].set_ylabel("particle-valid fraction"); axes[0].set_xticks(x, labels, rotation=45, ha="right"); axes[0].set_title("Sector validity")
    style(axes[0])
    width = .32
    axes[1].bar(x - width/2, unique, width, label="unique valid", color="#94a3b8")
    axes[1].bar(x + width/2, novel, width, label="anchor-novel r=5", color="#f59e0b")
    axes[1].axhline(5, color="#b45309", linestyle="--", linewidth=.9, label="r=5 threshold")
    axes[1].set_ylabel("determinants"); axes[1].set_xticks(x, labels, rotation=45, ha="right"); axes[1].set_title("Support by independent job"); axes[1].legend(frameon=False, fontsize=8)
    style(axes[1]); save(fig, "figure_2_support_by_job.png")


def accumulation():
    rows = load("support_accumulation.json")["rows"]
    fig, ax = plt.subplots(figsize=(8.5, 5))
    for row in rows:
        x = [point["shot_index"] for point in row["curve"]]
        y = [point["unique_anchor_novel_r5"] for point in row["curve"]]
        color = "#2563eb" if row["stratum"] == "H2-1" else "#64748b"
        alpha = .95 if row["stratum"] == "H2-1" else .45
        ax.step(x, y, where="post", color=color, alpha=alpha, linewidth=1.5, label=row["experiment_id"])
    ax.axhline(5, color="#b45309", linestyle="--", linewidth=1, label="r=5")
    ax.axhline(10, color="#991b1b", linestyle=":", linewidth=1, label="r=10")
    ax.set_xlabel("shot index"); ax.set_ylabel("unique anchor-novel determinants"); ax.set_title("Independent support accumulation")
    style(ax); ax.legend(frameon=False, fontsize=7, ncol=2); save(fig, "figure_3_support_accumulation.png")


def utility():
    rows = [row for row in load("physical_prefix_utility.json")["rows"] if row["r"] == 5 and row.get("status") == "ok"]
    x = np.arange(len(rows)); labels = [row["experiment_id"].replace("h2_v2_discovery_", "H2-") for row in rows]
    q = [row["GQ_Eh"] for row in rows]; c = [row["registered_classical_gain_Eh"] for row in rows]; d = [row["deltaG_registered_Eh"] for row in rows]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.1))
    width = .36
    axes[0].bar(x - width/2, q, width, label="quantum H2", color="#2563eb")
    axes[0].bar(x + width/2, c, width, label="registered classical", color="#94a3b8")
    axes[0].set_xticks(x, labels); axes[0].set_ylabel("gain (Eh)"); axes[0].set_title("Fixed-budget utility, K=100, r=5"); axes[0].legend(frameon=False, fontsize=8); style(axes[0])
    colors = ["#16a34a" if value > 0 else "#dc2626" for value in d]
    axes[1].bar(x, d, color=colors); axes[1].axhline(0, color="#334155", linewidth=.9); axes[1].set_xticks(x, labels); axes[1].set_ylabel("ΔG registered (Eh)"); axes[1].set_title("Excess over registered continuation"); style(axes[1])
    save(fig, "figure_4_physical_utility.png")


def overlap():
    rows = load("support_overlap.json")["rows"]
    labels = sorted({row["job_a"] for row in rows} | {row["job_b"] for row in rows})
    index = {label: i for i, label in enumerate(labels)}
    matrix = np.eye(len(labels))
    for row in rows:
        a, b = index[row["job_a"]], index[row["job_b"]]
        matrix[a, b] = matrix[b, a] = row["set_jaccard_anchor_novel_r5"]
    fig, ax = plt.subplots(figsize=(7.4, 6.2)); image = ax.imshow(matrix, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(labels)), labels, rotation=60, ha="right", fontsize=7); ax.set_yticks(range(len(labels)), labels, fontsize=7); ax.set_title("Anchor-novel support set Jaccard")
    fig.colorbar(image, ax=ax, shrink=.75, label="set Jaccard")
    save(fig, "figure_5_support_overlap_heatmap.png")


def anatomy():
    rows = [row for row in load("determinant_utility_anatomy.json")["rows"] if row.get("status") == "ok"]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    width = .13; x = np.arange(5)
    for j, row in enumerate(rows):
        vals = [item["shapley_value_Eh"] for item in row["shapley"]]
        ax.bar(x + (j - (len(rows)-1)/2) * width, vals, width, label=row["experiment_id"].replace("h2_v2_discovery_", "H2-"))
    ax.axhline(0, color="#334155", linewidth=.9); ax.set_xticks(x, ["q1", "q2", "q3", "q4", "q5"]); ax.set_ylabel("Shapley diagnostic (Eh)"); ax.set_title("Interaction-aware determinant utility diagnostic"); ax.legend(frameon=False, fontsize=8); style(ax)
    save(fig, "figure_6_determinant_utility_anatomy.png")


def efficiency():
    rows = load("hqc_and_shot_efficiency.json")["rows"]
    rows = [row for row in rows if row["stratum"] in ("H2-1", "Helios-1E-emulator")]
    labels = [row["experiment_id"].replace("phase2-g2-", "E-").replace("phase3-g2-", "E-").replace("h2_v2_discovery_", "H2-") for row in rows]
    x = np.arange(len(rows)); novel = [row["novel_per_hqc"] for row in rows]
    gain = [row.get("gain_per_hqc_Eh") or 0.0 for row in rows]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.1))
    axes[0].bar(x, novel, color=["#2563eb" if row["stratum"] == "H2-1" else "#64748b" for row in rows]); axes[0].set_xticks(x, labels, rotation=50, ha="right"); axes[0].set_ylabel("anchor-novel determinants / HQC"); axes[0].set_title("Support efficiency"); style(axes[0])
    axes[1].bar(x, gain, color=["#2563eb" if row["stratum"] == "H2-1" else "#64748b" for row in rows]); axes[1].set_xticks(x, labels, rotation=50, ha="right"); axes[1].set_ylabel("GQ / HQC (Eh/HQC)"); axes[1].set_title("Utility efficiency"); style(axes[1])
    save(fig, "figure_7_hqc_efficiency.png")


def classical():
    path = OUT / "physical_h2" / "v3" / "classical_robustness" / "classical_robustness.json"
    if not path.is_file():
        return False
    data = json.loads(path.read_text(encoding="utf-8")); rows = data["rows"]
    registered = json.loads((OUT / "matched_classical_continuations_v3.json").read_text(encoding="utf-8"))["rows"]
    registered = [row for row in registered if row["family"] == "common_asci_anchor" and row["K"] == 100 and row["r"] == 5 and row["status"] == "ok"]
    labels = [row["method"] + "\nregistered" for row in registered] + [row["method"] + "\npost-frozen" for row in rows]
    values = [row["gain_Eh"] for row in registered] + [row["gain_Eh"] for row in rows]
    colors = ["#94a3b8"] * len(registered) + ["#7c3aed"] * len(rows)
    fig, ax = plt.subplots(figsize=(11, 4.2)); ax.bar(np.arange(len(values)), values, color=colors); ax.set_xticks(np.arange(len(values)), labels, rotation=55, ha="right"); ax.set_ylabel("matched r=5 gain (Eh)"); ax.set_title("Registered and post-frozen classical robustness baselines"); style(ax); save(fig, "figure_8_classical_robustness.png")
    return True


def main():
    architecture(); support_summary(); accumulation(); utility(); overlap(); anatomy(); efficiency(); has_classical = classical()
    manifest = {"figure_count": len(list(FIG.glob("figure_*.png"))), "classical_robustness_present": has_classical, "files": sorted(path.name for path in FIG.glob("figure_*.png")), "style": "matplotlib restrained scientific styling; no pooled inferential plots"}
    (FIG / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
