"""Generate the curated primary figures for the 2Fe-2S programme.

Energies are read from the committed result records wherever one exists, so
re-running this script after a result changes keeps the figures in step with
the ledgers. Values without a machine-readable record in this repository are
listed in ``LEDGER_VALUES`` with the document they come from.
"""
from __future__ import annotations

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
ISSUE_239 = -116.60560912042631  # QAT issue 239, external Davidson on the same Hamiltonian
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


def reference_line(axis, value: float, label: str, horizontal: bool = True) -> None:
    draw = axis.axhline if horizontal else axis.axvline
    draw(value, color=MUTED, linewidth=1, linestyle=(0, (4, 3)), zorder=1)
    if horizontal:
        axis.annotate(label, (1, value), xycoords=("axes fraction", "data"), xytext=(-4, 3),
                      textcoords="offset points", ha="right", va="bottom", fontsize=8.5, color=INK_2)
    else:
        axis.annotate(label, (value, 1), xycoords=("data", "axes fraction"), xytext=(4, -4),
                      textcoords="offset points", ha="left", va="top", fontsize=8.5, color=INK_2)


def category_legend(axis, categories, loc="lower right") -> None:
    handles = [axis.scatter([], [], color=color, marker=marker, s=60, label=label)
               for label, color, marker in categories]
    axis.legend(handles=handles, loc=loc, fontsize=9, handletextpad=0.3)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    style()

    fci = load("2fe2s_classical_closeout/RAYLEIGH_CERTIFICATE.json")
    final = fci["rayleigh_quotient_eh"]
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

    # 1. Headline: every method's distance above the certified full-CAS energy.
    ladder = [
        ("RHF (mean field)", LEDGER_VALUES["RHF"], CLASSICAL),
        ("CCSD", LEDGER_VALUES["CCSD"], CLASSICAL),
        ("Best of ~30 quantum samplers, K=50,000", LEDGER_VALUES["best sampler K=50k"], QUANTUM),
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
        axis.hlines(row, 1e-3, error, color=GRID, linewidth=1.2, zorder=1)
        axis.scatter(error, row, color=color, marker=marker, s=70, zorder=3,
                     edgecolor=SURFACE, linewidth=1.5)
        text = f"{error:.3g} mHa" if error >= 0.01 else f"{error * 1000:.2f} µHa"
        axis.annotate(text, (error, row), xytext=(8, 0), textcoords="offset points",
                      va="center", fontsize=9, color=INK_2)
    axis.set_yticks(list(rows), [item[0] for item in ladder])
    axis.tick_params(axis="y", length=0, labelcolor=INK)
    axis.set_xscale("log")
    axis.set_xlim(1e-3, 3e3)
    axis.grid(axis="y", visible=False)
    axis.spines["left"].set_visible(False)
    axis.set_xlabel("Energy above our certified full-CAS energy (mHa, log scale; lower is better)")
    reference_line(axis, 1.6, "1.6 mHa\n(chemical accuracy)", horizontal=False)
    category_legend(axis, (CLASSICAL, EXTERNAL, QUANTUM), loc="lower right")
    title(fig, axis, "2Fe–2S CAS(30e,20o): how close each method gets",
          f"Zero is our certified full-CAS energy {final:.8f} Ha (240M determinants). "
          f"Issue #239 sits {-above(ISSUE_239, 1e6):.2f} µHa below it.")
    finish(fig, "energy_ladder.png")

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
    axis.set_ylabel("Direct MPS energy above full CAS (µHa)")
    axis.legend(loc="center right", fontsize=9)
    title(fig, axis, "DMRG passes both tracker references and closes to 2.5 µHa",
          "Each point is the direct energy of the persisted MPS after one sweep; "
          "each bond dimension continues from the previous state.")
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
    axis.set_ylabel("Direct MPS energy above full CAS (µHa)")
    title(fig, axis, "DMRG error shrinks with discarded weight",
          "Straight-line fits of E against discarded weight disagree by >10 µHa, so no extrapolated energy is claimed.")
    finish(fig, "dmrg_discarded_weight.png")

    # 4. Resources: memory and wall time per run, as two aligned panels.
    runs = [
        ("DMRG M=1000", M1000_WALL_S, M1000_PEAK_GIB, dmrg[1000][0], "18 threads"),
        ("DMRG M=2000", m2000["elapsed_s"], m2000["peak_rss_gib"], dmrg[2000][0], "36 threads"),
        ("DMRG M=4000", m4000["elapsed_s"], m4000["peak_rss_gib"], dmrg[4000][0], "36 threads"),
        ("Full-CAS FCI", fci_resources["wall_time_s"], fci_resources["peak_rss_bytes"] / 1024**3, final,
         f"{fci_resources['physical_threads']} threads"),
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
    title(fig, axes[0], "What each classical result cost",
          "Each DMRG run continues from the previous one; times are per run, on one server.")
    finish(fig, "resources_vs_error.png")

    # 5. Error against subspace size: the target any sampled subspace must reach.
    points = [
        ("Hartree–Fock", 1, LEDGER_VALUES["RHF"], CLASSICAL),
        ("Selected CI", 53_158, LEDGER_VALUES["selected CI"], CLASSICAL),
        ("Dice SHCI", 1_573_366, LEDGER_VALUES["Dice"], CLASSICAL),
        ("BUDGET-SQD", 25_000, LEDGER_VALUES["BUDGET-SQD K=25k"], QUANTUM),
        ("Best sampler", 50_000, LEDGER_VALUES["best sampler K=50k"], QUANTUM),
    ]
    fig, axis = plt.subplots(figsize=(10, 5.2))
    for label, size, energy, (_, color, marker) in points:
        error = above(energy)
        axis.scatter(size, error, color=color, marker=marker, s=80, zorder=3,
                     edgecolor=SURFACE, linewidth=1.5)
        left = label == "BUDGET-SQD"  # sits next to the best sampler; label it on the other side
        axis.annotate(f"{label}\n{error:.3g} mHa", (size, error), xytext=(-9 if left else 9, 0),
                      textcoords="offset points", va="center", ha="right" if left else "left",
                      fontsize=9, color=INK_2)
    axis.axvline(FULL_CAS_DIMENSION, color=INK_2, linewidth=1.2)
    axis.annotate("Full CAS: 240,374,016 determinants\n(defines zero error)", (FULL_CAS_DIMENSION, 0.03),
                  xytext=(-6, 0), textcoords="offset points", ha="right", fontsize=9, color=INK_2)
    reference_line(axis, above(HI_VQE), "HI-VQE: the bar a hybrid entry must beat")
    reference_line(axis, above(HCI), "HCI, accepted classical reference")
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_xlim(0.5, 2e9)
    axis.set_ylim(0.02, 2000)
    axis.set_xlabel("Determinants in the diagonalized subspace (log scale)")
    axis.set_ylabel("Energy above full CAS (mHa)")
    category_legend(axis, (CLASSICAL, QUANTUM), loc="lower left")
    title(fig, axis, "Subspace size versus error: the gap a quantum sampler must close",
          "A useful hybrid result needs a point below the HI-VQE line and well left of the full-CAS line.")
    finish(fig, "representation_size_vs_error.png")

    # 6. Historical quantum sampler closeout, on the same zero.
    samplers = {
        "G–J–G, K=500": -116.29087658956,
        "Ext-SQD natural basis, K=2,099": -116.31546282792,
        "HCI matched recovery, K=5,000": -116.39654435482,
        "ASCI recovery, K=25,000": -116.42121935181,
        "G8/D32 canonical, K=50,000": LEDGER_VALUES["best sampler K=50k"],
        "Hamiltonian walk, K=100,000 (diagnostic)": -116.45887534480,
    }
    fig, axis = plt.subplots(figsize=(9, 4.4))
    rows = range(len(samplers))[::-1]
    values = [above(energy) for energy in samplers.values()]
    axis.barh(list(rows), values, color=AQUA, height=0.55)
    for row, value in zip(rows, values):
        axis.annotate(f"{value:.0f} mHa", (value, row), xytext=(5, 0), textcoords="offset points",
                      va="center", fontsize=9, color=INK_2)
    axis.set_yticks(list(rows), list(samplers))
    axis.tick_params(axis="y", length=0, labelcolor=INK)
    axis.set_xlim(0, max(values) * 1.18)
    axis.grid(axis="y", visible=False)
    axis.spines["left"].set_visible(False)
    axis.set_xlabel("Recovered energy above full CAS (mHa)")
    title(fig, axis, "Earlier quantum samplers stayed >140 mHa above full CAS",
          "About 30 static-circuit sampler families were screened; none reached the −116.58 Ha local gate.")
    finish(fig, "sampler_closeout.png")


if __name__ == "__main__":
    main()
