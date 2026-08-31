"""Generate the curated primary figures for the 2Fe-2S programme."""
from __future__ import annotations

import matplotlib.pyplot as plt

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research/2fe2s/figures"
FINAL = -116.60560899122787
HCI = -116.605425


def finish(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=160)
    plt.close(fig)


def error_mha(energy: float) -> float:
    return (energy - FINAL) * 1000


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    ladder = {
        "RHF": -116.20581611847048,
        "CCSD": -116.40570933988958,
        "Dice": -116.5277641310,
        "selected CI": -116.57890503641825,
        "DMRG M=500": -116.60305698924347,
        "DMRG M=1000": -116.6051498552224,
        "DMRG M=2000": -116.6055614792,
        "HCI reference": HCI,
        "our FCI": FINAL,
    }
    fig, axis = plt.subplots(figsize=(9, 5.5))
    labels = list(ladder)
    errors = [error_mha(value) for value in ladder.values()]
    colors = ["#777777"] * 7 + ["#c47a27", "#245b8a"]
    axis.barh(labels, errors, color=colors)
    axis.axvline(0, color="black", linewidth=0.8)
    axis.set_xlabel("Energy − our FCI (mHa)")
    axis.set_title("2Fe–2S energy ladder", loc="left", weight="bold")
    axis.grid(axis="x", alpha=0.25)
    axis.set_axisbelow(True)
    axis.set_xlim(min(errors) - 1, max(errors) * 1.05)
    finish(fig, "energy_ladder.png")

    fci_cycles = [200, 500, 1000]
    fci_energies = [-116.60553498068, -116.60560296000, -116.60560902657]
    dmrg_sweeps = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]
    dmrg_energies = [-116.60448671708545, -116.60498678347543, -116.60505283616476,
                     -116.60513356761412, -116.60513559395895, -116.60514526786923,
                     -116.60514496895205, -116.60514783342904, -116.60514750337819,
                     -116.60514914955287, -116.60514913785892, -116.60514985845384,
                     -116.6051498552224]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    axes[0].plot(fci_cycles, [error_mha(v) for v in fci_energies], "o-")
    axes[0].set_xlabel("Recorded cycle checkpoint")
    axes[0].set_ylabel("E − final (mHa)")
    axes[0].set_title("FCI checkpoints", loc="left", weight="bold")
    axes[0].set_yscale("symlog", linthresh=1e-4)
    axes[1].plot(dmrg_sweeps, [error_mha(v) for v in dmrg_energies], "o-")
    axes[1].set_xlabel("Sweep")
    axes[1].set_ylabel("E − final (mHa)")
    axes[1].set_title("DMRG M=1000", loc="left", weight="bold")
    for axis in axes:
        axis.grid(alpha=0.25)
    fig.suptitle("2Fe–2S convergence toward the retained FCI energy")
    fig.text(0.5, 0.01, "FCI points are recorded checkpoints; they are not presented as one continuous trajectory.", ha="center", fontsize=9)
    finish(fig, "convergence_to_final_energy.png")

    representation = [
        (1, 116.0),
        (53158, error_mha(-116.57890503641825)),
        (1573366, error_mha(-116.5277641310)),
    ]
    dmrg_rep = [(500, error_mha(-116.60305698924347)), (1000, error_mha(-116.6051498552224)),
                (2000, error_mha(-116.6055614792))]
    fig, axis = plt.subplots(figsize=(8, 5))
    axis.loglog([p[0] for p in representation], [p[1] for p in representation], "o-", label="Selected CI")
    axis.loglog([p[0] for p in dmrg_rep], [p[1] for p in dmrg_rep], "s-", label="DMRG bond dimension")
    axis.set_xlabel("Representation size (determinants or bond dimension)")
    axis.set_ylabel("Energy error above retained FCI (mHa)")
    axis.set_title("2Fe–2S energy error versus representation size", loc="left", weight="bold")
    axis.grid(alpha=0.25, which="both")
    axis.legend(frameon=False)
    finish(fig, "representation_size_vs_error.png")

    samplers = {
        "G-J-G": -116.29087658956,
        "Hamiltonian walk": -116.45887534480,
        "ASCI recovery": -116.42121935181,
        "HCI matched recovery": -116.39654435482,
        "Ext-SQD natural": -116.31546282792,
        "canonical G8/D32": -116.42884505016,
    }
    fig, axis = plt.subplots(figsize=(8, 5))
    labels = list(samplers)
    values = [error_mha(value) for value in samplers.values()]
    axis.barh(labels, values, color="#9e6a2f")
    axis.set_xlabel("Best recovered error above retained FCI (mHa)")
    axis.set_title("2Fe–2S historical sampler closeout", loc="left", weight="bold")
    axis.grid(axis="x", alpha=0.25)
    axis.set_axisbelow(True)
    finish(fig, "sampler_closeout.png")

    resources = {
        "FCI": (28627.55, 71.9, FINAL),
        "DMRG M=1000": (6817.143, 0.248, -116.6051498552224),
    }
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    for name, (runtime, memory, energy) in resources.items():
        axes[0].scatter(runtime, error_mha(energy), label=name, s=70)
        axes[1].scatter(memory, error_mha(energy), label=name, s=70)
    axes[0].set_xlabel("Wall time (s)")
    axes[1].set_xlabel("Peak RSS (GB)")
    for axis in axes:
        axis.set_ylabel("Energy error above retained FCI (mHa)")
        axis.grid(alpha=0.25)
        axis.legend(frameon=False)
    fig.suptitle("2Fe–2S recorded resources versus achieved error")
    finish(fig, "resources_vs_error.png")


if __name__ == "__main__":
    main()
