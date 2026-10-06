"""Generate the curated primary figures for the 2Fe-2S programme.

Energies are read from the committed result records wherever one exists, so
re-running this script after a result changes keeps the figures in step with
the ledgers. Values without a machine-readable record in this repository are
listed in ``LEDGER_VALUES`` with the document they come from.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research/2fe2s/figures"
RESULTS = ROOT / "results"

# Reference palette (validated light-mode categorical slots 1-3) and chart ink.
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
SURFACE, INK, INK_2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"

CLASSICAL = ("Classical, this repo", BLUE, "o")
EXTERNAL = ("External tracker entry", ORANGE, "D")
QUANTUM = ("Quantum-sampled + classical recovery, this repo", AQUA, "s")

HCI = -116.605425  # QAT issue 187, accepted classical reference
HI_VQE = -116.6046821  # QAT issue 114, accepted hybrid reference
ISSUE_239 = -116.60560912042631  # QAT issue 239, Phase-A exact-hash reproduction
FULL_CAS_DIMENSION = 240_374_016

# Results with no JSON record in this repository; source documents in comments.
LEDGER_VALUES = {
    "RHF": -116.20581611847048,  # results/fe2s2_classical/FE2S2_CAMPAIGN_MANIFEST.json
    "CCSD": -116.40570933988958,  # results/fe2s2_classical/FE2S2_CAMPAIGN_MANIFEST.json
    "selected CI": -116.57890503641825,  # research/2fe2s/RESULTS.md, 53,158 determinants
    "Dice": -116.5277641310,  # research/2fe2s/RESULTS.md, 1,573,366 determinants
    "BUDGET-SQD K=25k": -116.4213899080,  # research/2fe2s/RESULTS.md
    "best sampler K=50k": -116.42884505016,  # docs/status/QUANTUM_SAMPLING_CLOSEOUT.md
}
# GNU time records for M=1000: production (38:06) + refinement (1:18:10).
M1000_WALL_S = 2286.01 + 4690.0
M1000_PEAK_GIB = 13_496_984 / 1024**2


def load(path: str) -> dict:
    return json.loads((RESULTS / path).read_text())


def style() -> None:
    plt.rcParams.update({
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "font.family": "sans-serif",
        "font.size": 10.5,
        "text.color": INK,
        "axes.labelcolor": INK_2,
        "axes.edgecolor": AXIS,
        "axes.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "axes.axisbelow": True,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelcolor": INK_2,
        "ytick.labelcolor": INK_2,
        "legend.frameon": False,
        "lines.linewidth": 2,
    })


def title(fig, axis, text: str, subtitle: str) -> None:
    axis.set_title(text, loc="left", fontsize=13, weight="bold", color=INK, pad=26)
    axis.text(0, 1.02, subtitle, transform=axis.transAxes, fontsize=9.5, color=INK_2, va="bottom")


def finish(fig, name: str) -> None:
    fig.savefig(OUT / name, dpi=160, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)


def reference_line(axis, value: float, label: str, horizontal: bool = True,
                   ha: str | None = None, offset: tuple[int, int] | None = None,
                   pos: float = 1.0) -> None:
    draw = axis.axhline if horizontal else axis.axvline
    draw(value, color=MUTED, linewidth=1, linestyle=(0, (4, 3)), zorder=1)
    if horizontal:
        text_ha = ha or "right"
        text_offset = offset or (-4, 3)
        axis.annotate(label, (pos, value), xycoords=("axes fraction", "data"), xytext=text_offset,
                      textcoords="offset points", ha=text_ha, va="bottom", fontsize=8.5, color=INK_2)
    else:
        text_ha = ha or "left"
        text_offset = offset or (4, -4)
        axis.annotate(label, (value, pos), xycoords=("data", "axes fraction"), xytext=text_offset,
                      textcoords="offset points", ha=text_ha, va="top" if pos > 0.8 else "center",
                      fontsize=8.5, color=INK_2)


def category_legend(axis, categories, loc="lower right") -> None:
    handles = [axis.scatter([], [], color=color, marker=marker, s=60, label=label)
               for label, color, marker in categories]
    axis.legend(handles=handles, loc=loc, fontsize=9, handletextpad=0.3)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--only-energy-ladder', action='store_true')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    style()

    fci = load("2fe2s_classical_closeout/RAYLEIGH_CERTIFICATE.json")
    fci_spin0 = float(fci["rayleigh_quotient_eh"])
    phase_b = load("2fe2s_davidson_issue239_reproduction/phase_B/summary.json")
    phase_b_final = phase_b["best_final"]
    final = float(phase_b_final["rayleigh_energy_eh"])
    m1000 = load("2fe2s_dmrg_m1000_production/m1000_certification_summary.json")
    m2000 = load("2fe2s_dmrg_m2000_production/production_result.json")
    m4000 = load("2fe2s_dmrg_m4000_production/production_result.json")
    fci_resources = load("2fe2s_classical_closeout/RESOURCE_ACCOUNTING.json")
    dmrg = {
        1000: (m1000["best_persisted_mps_energy_eh"], m1000["best_discarded_weight"]),
        2000: (m2000["best_direct_energy_eh"], m2000["best_discarded_weight"]),
        4000: (m4000["best_direct_energy_eh"], m4000["best_discarded_weight"]),
    }

    def above(energy: float, scale: float = 1e3) -> float:
        return (energy - final) * scale

    # 1. Headline: energy offsets from the lowest independently verified full-space CI vector.
    ladder = [
        ("Phase B full-space Davidson (best vector)", final, CLASSICAL),
        ("Phase A / QAT issue #239 reproduction", ISSUE_239, CLASSICAL),
        ("PySCF direct-spin-0 full CAS", fci_spin0, CLASSICAL),
        ("RHF (mean field)", LEDGER_VALUES["RHF"], CLASSICAL),
        ("CCSD", LEDGER_VALUES["CCSD"], CLASSICAL),
        ("Dice SHCI, 1.57M determinants", LEDGER_VALUES["Dice"], CLASSICAL),
        ("Selected CI, 53k determinants", LEDGER_VALUES["selected CI"], CLASSICAL),
        ("HI-VQE (issue #114)", HI_VQE, EXTERNAL),
        ("DMRG M=1000", dmrg[1000][0], CLASSICAL),
        ("HCI (issue #187)", HCI, EXTERNAL),
        ("DMRG M=2000", dmrg[2000][0], CLASSICAL),
        ("DMRG M=4000", dmrg[4000][0], CLASSICAL),
    ]
    fig, axis = plt.subplots(figsize=(10, 5.6))
    rows = range(len(ladder))[::-1]
    for row, (label, energy, (_, color, marker)) in zip(rows, ladder):
        error = above(energy)
        axis.hlines(row, 0, error, color=GRID, linewidth=1.2, zorder=1)
        axis.scatter(error, row, color=color, marker=marker, s=70, zorder=3,
                     edgecolor=SURFACE, linewidth=1.5)
        if error == 0:
            text = "0 (best verified state)"
        elif error < 1e-7:
            text = f"{error * 1e6:.3g} nEh"
        elif error < 0.01:
            text = f"{error * 1000:.3g} µEh"
        else:
            text = f"{error:.3g} mHa"
        # Values near zero must be placed inside the axes, away from method labels.
        label_left = 0.01 <= error < 1.6
        axis.annotate(text, (error, row), xytext=(-8 if label_left else 8, 0),
                      textcoords="offset points", va="center",
                      ha="right" if label_left else "left", fontsize=9, color=INK_2)
    axis.set_yticks(list(rows), [item[0] for item in ladder])
    axis.tick_params(axis="y", length=0, labelcolor=INK)
    axis.set_xscale("symlog", linthresh=1e-8, linscale=1)
    axis.set_xlim(0, 3e3)
    axis.set_ylim(-0.8, len(ladder) + 1.4)
    axis.grid(axis="y", visible=False)
    axis.spines["left"].set_visible(False)
    axis.set_xlabel("Energy above the best verified full-space CI Rayleigh value (mHa; lower is better)")
    reference_line(axis, 1.6, "Chemical accuracy\n1.6 mHa", horizontal=False,
                   ha="left", offset=(6, 0), pos=0.035)
    category_legend(axis, (CLASSICAL, EXTERNAL), loc="upper right")
    phase_b_residual = float(phase_b_final['residual_norm_eh'])
    title(fig, axis, "2Fe–2S CAS(30e,20o): methods relative to the best verified CI state",
          f"Zero is the Phase-B explicit-vector Rayleigh value {final:.11f} Ha; its residual is "
          f"{phase_b_residual:.2e} Ha, so it is not claimed as an eigenvalue.")
    finish(fig, "energy_ladder.png")
    if args.only_energy_ladder:
        return

    # 2. DMRG convergence along the M=1000 -> 2000 -> 4000 continuation chain.
    fig, axis = plt.subplots(figsize=(10, 5))
    start = dmrg[1000][0]
    clock = 0.0
    axis.scatter(0, above(start, 1e6), color=MUTED, s=60, zorder=3)
    axis.annotate("start: certified M=1000", (0, above(start, 1e6)), xytext=(8, 4),
                  textcoords="offset points", fontsize=9, color=INK_2)
    for run, color, marker in ((m2000, BLUE, "o"), (m4000, ORANGE, "s")):
        hours = [clock]
        errors = [above(run["source_energy_eh"], 1e6)]
        for sweep in run["sweeps"]:
            clock += sweep["sweep_end_to_end_s"] / 3600
            hours.append(clock)
            errors.append(above(sweep["direct_persisted_mps_energy_eh"], 1e6))
        axis.plot(hours, errors, color=color, marker=marker, markersize=5,
                  markeredgecolor=SURFACE, label=f"M={run['target_M']} sweeps", zorder=2)
        axis.annotate(f"M={run['target_M']}: {errors[-1]:.3g} µHa", (hours[-1], errors[-1]),
                      xytext=(6, 6), textcoords="offset points", fontsize=9, color=INK_2)
    reference_line(axis, above(HI_VQE, 1e6), "HI-VQE, accepted hybrid reference")
    reference_line(axis, above(HCI, 1e6), "HCI, accepted classical reference")
    axis.set_yscale("log")
    axis.set_ylim(1, 2000)
    axis.set_xlabel("Cumulative wall-clock time (hours, 36 cores)")
    axis.set_ylabel("Direct MPS energy above best verified full-space CI (µHa)")
    axis.legend(loc="center right", fontsize=9)
    title(fig, axis, "DMRG closes to 2.61 µHa above the best verified full-space CI state",
          "Reference is the Phase-B explicit vector (residual 9.86e-8 Ha); the 0.129 µHa gap to the prior direct-spin-0 replay is smaller than this DMRG gap.")
    finish(fig, "convergence_to_final_energy.png")

    # 3. DMRG error against discarded weight (no extrapolation fit is drawn).
    fig, axis = plt.subplots(figsize=(8, 5))
    weights = [dmrg[m][1] for m in dmrg]
    errors = [above(dmrg[m][0], 1e6) for m in dmrg]
    axis.plot(weights, errors, color=BLUE, marker="o", markersize=8, markeredgecolor=SURFACE, zorder=3)
    for bond, weight, error in zip(dmrg, weights, errors):
        axis.annotate(f"M={bond}\n{error:.3g} µHa", (weight, error), xytext=(8, -4),
                      textcoords="offset points", fontsize=9, color=INK_2, va="top")
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_xlim(1e-7, 3e-4)
    axis.set_ylim(1, 2000)
    axis.set_xlabel("Discarded weight of the best sweep")
    axis.set_ylabel("Direct MPS energy above best verified full-space CI (µHa)")
    title(fig, axis, "DMRG error shrinks with discarded weight",
          "Straight-line fits of E against discarded weight disagree by >10 µHa, so no extrapolated energy is claimed.")
    finish(fig, "dmrg_discarded_weight.png")

    # 4. Resources: memory and wall time per run, as two aligned panels.
    phase_b_wall_s = sum(float(b["wall_time_s"]) for b in phase_b["blocks"])
    phase_b_peak_gib = max(float(b["peak_rss_kib"]) for b in phase_b["blocks"]) / 1024**2
    runs = [
        ("Phase B Davidson (72/128 updates)", phase_b_wall_s, phase_b_peak_gib, final, "64 threads; stopped on linear dependence"),
        ("PySCF direct-spin-0 FCI", fci_resources["wall_time_s"], fci_resources["peak_rss_bytes"] / 1024**3, fci_spin0, str(fci_resources["physical_threads"]) + " threads"),
        ("DMRG M=1000", M1000_WALL_S, M1000_PEAK_GIB, dmrg[1000][0], "18 threads"),
        ("DMRG M=2000", m2000["elapsed_s"], m2000["peak_rss_gib"], dmrg[2000][0], "36 threads"),
        ("DMRG M=4000", m4000["elapsed_s"], m4000["peak_rss_gib"], dmrg[4000][0], "36 threads"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    rows = range(len(runs))[::-1]
    labels = [f"{name}\n{above(energy, 1e6):.3g} µHa above full CAS" if energy != final
              else f"{name}\nreference energy" for name, _, _, energy, _ in runs]
    for axis, column, unit, heading in ((axes[0], 1, "h", "Wall-clock time (hours)"),
                                        (axes[1], 2, "GiB", "Peak memory (GiB)")):
        values = [run[column] / 3600 if column == 1 else run[column] for run in runs]
        axis.barh(list(rows), values, color=BLUE, height=0.55)
        for row, value, run in zip(rows, values, runs):
            note = f"{value:.1f} {unit}" + (f"  ({run[4]})" if column == 1 else "")
            axis.annotate(note, (value, row), xytext=(5, 0), textcoords="offset points",
                          va="center", fontsize=9, color=INK_2)
        axis.set_xlabel(heading)
        axis.set_xlim(0, max(values) * 1.45)
        axis.grid(axis="y", visible=False)
        axis.tick_params(axis="y", length=0, labelcolor=INK)
    axes[0].set_yticks(list(rows), labels)
    axes[0].spines["left"].set_visible(False)
    axes[1].spines["left"].set_visible(False)
    title(fig, axes[0], "Wall time and peak memory across classical methods",
          "Phase B used 64 threads; DMRG and prior FCI timings are shown at their recorded core counts.")
    finish(fig, "resources_vs_error.png")

    # 5. Error against subspace size: the target any sampled subspace must reach.
    points = [
        ("Hartree–Fock", 1, LEDGER_VALUES["RHF"], CLASSICAL),
        ("Selected CI", 53_158, LEDGER_VALUES["selected CI"], CLASSICAL),
        ("Dice SHCI", 1_573_366, LEDGER_VALUES["Dice"], CLASSICAL),
        ("BUDGET-SQD", 25_000, LEDGER_VALUES["BUDGET-SQD K=25k"], QUANTUM),
        ("Best sampler", 50_000, LEDGER_VALUES["best sampler K=50k"], QUANTUM),
        ("Direct-spin-0 full CAS", FULL_CAS_DIMENSION, fci_spin0, CLASSICAL),
        ("Phase-B full-space CI", FULL_CAS_DIMENSION, final, CLASSICAL),
    ]
    fig, axis = plt.subplots(figsize=(10, 5.2))
    for label, size, energy, (_, color, marker) in points:
        error = above(energy)
        plotted_error = max(error, 1e-5)  # show the zero reference at the log-axis floor
        axis.scatter(size, plotted_error, color=color, marker=marker, s=80, zorder=3,
                     edgecolor=SURFACE, linewidth=1.5)
        left = label == "BUDGET-SQD"  # separate the two nearby sampled-recovery labels
        shown = "0 mHa (reference; at axis floor)" if error == 0 else f"{error:.3g} mHa"
        point_label = f"{label}\n{shown}"
        if "Phase-B" in label or "Direct-spin-0" in label:
            # Annotate the two nearly coincident full-space points together below.
            continue
        elif label == "BUDGET-SQD":
            offset = (-10, 0)
            va = "center"
        elif label == "Best sampler":
            offset = (12, 0)
            va = "center"
        else:
            offset = (-9, 0) if left else (9, 0)
            va = "center"
        axis.annotate(point_label, (size, plotted_error), xytext=offset,
                      textcoords="offset points", va=va, ha="right" if left else "left",
                      fontsize=9, color=INK_2)
    axis.axvline(FULL_CAS_DIMENSION, color=INK_2, linewidth=1.2)
    axis.annotate("Full CAS: 240,374,016 determinants\n(defines zero error)", (FULL_CAS_DIMENSION, 0.03),
                  xytext=(-6, 0), textcoords="offset points", ha="right", fontsize=9, color=INK_2)
    axis.annotate("Direct-spin-0 full CAS\n0.000129 mHa", (FULL_CAS_DIMENSION, 1.29e-4),
                  xytext=(FULL_CAS_DIMENSION * 0.36, 3.0e-4), textcoords="data",
                  ha="right", va="bottom", fontsize=8.7, color=INK_2)
    axis.annotate("Phase-B full-space CI\n0 mHa (reference)", (FULL_CAS_DIMENSION, 1e-5),
                  xytext=(FULL_CAS_DIMENSION * 0.36, 2.3e-5), textcoords="data",
                  ha="right", va="bottom", fontsize=8.7, color=INK_2)
    reference_line(axis, above(HI_VQE), "HI-VQE: the bar a hybrid entry must beat")
    reference_line(axis, above(HCI), "HCI, accepted classical reference")
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_xlim(0.5, 2e9)
    axis.set_ylim(1e-5, 2000)
    axis.set_xlabel("Determinants in the diagonalized subspace (log scale)")
    axis.set_ylabel("Energy above Phase-B best full-space CI (mHa)")
    category_legend(axis, (CLASSICAL, QUANTUM), loc="lower left")
    title(fig, axis, "Subspace size versus error: the gap a quantum sampler must close",
          "The full-CAS line marks 240M determinants; the zero-energy Phase-B point is shown at the log-axis floor (residual 9.86e-8 Ha).")
    finish(fig, "representation_size_vs_error.png")

    # 6. Quantum section: one headline local quantum-sampled recovery, with
    # the full-space reference and accepted classical/hybrid tracker entries.
    comparisons = [
        ("Best local quantum-sampled recovery\nG8/D32, K=50,000", LEDGER_VALUES["best sampler K=50k"], QUANTUM),
        ("HI-VQE (QAT #114; external hybrid)", HI_VQE, EXTERNAL),
        ("HCI (QAT #187; external classical)", HCI, EXTERNAL),
        ("Phase-B full-space CI reference", final, CLASSICAL),
    ]
    fig, axis = plt.subplots(figsize=(9.5, 3.6))
    rows = list(range(len(comparisons)))[::-1]
    for row, (label, energy, (_, color, marker)) in zip(rows, comparisons):
        error = above(energy)
        axis.hlines(row, 0, error, color=GRID, linewidth=1.3, zorder=1)
        axis.scatter(error, row, color=color, marker=marker, s=85, zorder=3,
                     edgecolor=SURFACE, linewidth=1.5)
        detail = f"{error:.3f} mHa" if error > 0 else f"{error * 1000:.3f} µHa"
        axis.annotate(detail, (error, row), xytext=(8, 0), textcoords="offset points",
                      va="center", fontsize=9, color=INK_2)
    axis.axvline(0, color=INK_2, linewidth=1.1, zorder=2)
    axis.set_yticks(rows, [item[0] for item in comparisons])
    axis.tick_params(axis="y", length=0, labelcolor=INK)
    axis.set_xlim(-8, 215)
    axis.set_ylim(-0.65, len(comparisons) - 0.15)
    axis.grid(axis="y", visible=False)
    axis.spines["left"].set_visible(False)
    axis.set_xlabel("Energy above the Phase-B variational reference (mHa; lower is better)")
    title(fig, axis, "Best local quantum-assisted result and external benchmarks",
          "The best sampled-recovery result remains 176.8 mHa above Phase B; it does not improve on matched classical recovery.")
    finish(fig, "quantum_best_result.png")
    phase_b_figures(phase_b)


def phase_b_figures(phase_b: dict) -> None:
    """Plot the actual Phase-B Davidson trajectory and per-block resource costs."""
    phase_root = RESULTS / "2fe2s_davidson_issue239_reproduction/phase_B"
    phase_a_e = float(phase_b["phase_a"]["energy_eh"])
    phase_a_r = float(phase_b["phase_a"]["residual_eh"])
    xs, residuals, energy_delta_nanoeh = [0], [phase_a_r], [0.0]
    blocks = phase_b["blocks"]
    cumulative = 0
    for block_no, block in enumerate(blocks, 1):
        trajectory = phase_root / "maxspace64" / f"block_{block_no:03d}" / "attempt_001" / "continuation_trajectory.jsonl"
        for line in trajectory.read_text().splitlines():
            if not line.strip():
                continue
            point = json.loads(line)
            cumulative += 1
            xs.append(cumulative)
            residuals.append(float(point["residual_norm_eh"]))
            energy_delta_nanoeh.append((float(point["energy_eh"]) - phase_a_e) * 1e9)
    fig, axes = plt.subplots(2, 1, figsize=(9.5, 7), sharex=True, gridspec_kw={"height_ratios": [1.3, 1]})
    axes[0].semilogy(xs, residuals, color=BLUE, marker="o", markersize=2.8, markevery=4, zorder=3)
    axes[0].scatter([0], [phase_a_r], color=INK_2, marker="D", s=48, label="Phase A start", zorder=4)
    axes[0].axhline(1e-8, color=ORANGE, linestyle=(0, (4, 3)), linewidth=1.4, label="target: 1e−8 Eh")
    axes[0].set_ylabel("Explicit-vector residual (Eh)")
    axes[0].set_ylim(4e-9, 2e-6)
    axes[0].legend(loc="lower left", bbox_to_anchor=(0.02, 0.12), fontsize=8.5,
                   frameon=True, facecolor=SURFACE, edgecolor=GRID, framealpha=0.9)
    axes[1].plot(xs, energy_delta_nanoeh, color=ORANGE, marker="o", markersize=2.8, markevery=4, zorder=3)
    axes[1].axhline(0, color=MUTED, linestyle=(0, (4, 3)), linewidth=1)
    axes[1].set_ylabel("Rayleigh change vs Phase A (nEh)")
    axes[1].set_xlabel("Recorded Davidson trajectory updates (total 72)")
    for boundary, label in ((32, "block 1"), (64, "block 2"), (72, "block 3 partial")):
        for axis in axes:
            axis.axvline(boundary, color=GRID, linewidth=1, linestyle=":", zorder=1)
        axes[0].annotate(label, (boundary, 1), xycoords=("data", "axes fraction"), xytext=(4, -4),
                         textcoords="offset points", ha="left", va="top", fontsize=8, color=INK_2)
    axes[0].set_xlim(-2, 76)
    title(fig, axes[0], "Phase B reduced residual about 7× before Davidson stopped",
          "Two complete 32-update B64 blocks, then eight updates before linear dependence; solver target was not reached.")
    finish(fig, "davidson_phase_b_progress.png")

    labels = ["B64 block 1", "B64 block 2", "B64 block 3 (partial)"]
    wall_h = [float(b["wall_time_s"]) / 3600 for b in blocks]
    rss_gib = [float(b["peak_rss_kib"]) / 1024**2 for b in blocks]
    colors = [BLUE, BLUE, ORANGE]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    y = list(range(len(labels)))[::-1]
    for axis, values, unit, xlabel in ((axes[0], wall_h, "h", "Wall time (hours)"),
                                       (axes[1], rss_gib, "GiB", "Peak RSS (GiB)")):
        axis.barh(y, values, color=colors, height=0.55)
        for row, value in zip(y, values):
            axis.annotate(f"{value:.2f} {unit}", (value, row), xytext=(5, 0), textcoords="offset points",
                          va="center", fontsize=9, color=INK_2)
        axis.set_xlabel(xlabel)
        axis.set_xlim(0, max(values) * 1.35)
        axis.grid(axis="y", visible=False)
        axis.tick_params(axis="y", length=0, labelcolor=INK)
    axes[0].set_yticks(y, labels)
    axes[0].spines["left"].set_visible(False)
    axes[1].spines["left"].set_visible(False)
    title(fig, axes[0], "Phase B runtime and memory by B64 block",
          "Block 3 stopped after eight of 32 planned updates; its lower cost reflects early numerical termination.")
    finish(fig, "davidson_phase_b_block_resources.png")



if __name__ == "__main__":
    main()
