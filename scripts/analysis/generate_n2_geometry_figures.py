"""Generate the geometry-centric N2 figures from repository evidence."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research/n2/figures"
STATE = json.loads((ROOT / "results/project_state/CANONICAL_STATUS.json").read_text(encoding="utf-8"))
CURVE = json.loads((ROOT / "results/n2_dissociation_curve.json").read_text(encoding="utf-8"))

GEOMETRIES = [0.80, 0.90, 1.00, 1.10, 1.20, 1.50, 2.00, 2.50, 3.00]
TRIMCI = {1.10: -108.53495673947693, 1.50: -108.85648028252382, 3.00: -108.9187268911662}
HCI = {3.00: -108.9614962}
HI_VQE = {3.00: -108.9612287}


def setup(axis, title: str, ylabel: str) -> None:
    axis.set_title(title, loc="left", weight="bold")
    axis.set_xlabel("N–N distance R (Å)")
    axis.set_ylabel(ylabel)
    axis.grid(alpha=0.25)
    axis.set_axisbelow(True)


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=160)
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    x = GEOMETRIES
    dmrg = [CURVE[f"{r:.1f}"]["energy"] for r in x]

    fig, axis = plt.subplots(figsize=(8, 5))
    axis.plot(x, dmrg, "o-", label="DMRG archived curve")
    axis.plot(list(TRIMCI), list(TRIMCI.values()), "s", label="TrimCI")
    axis.plot(list(HCI), list(HCI.values()), "^", label="HCI")
    axis.plot(list(HI_VQE), list(HI_VQE.values()), "v", label="HI-VQE")
    setup(axis, "N₂ dissociation curve", "Energy (Ha)")
    axis.legend(frameon=False)
    save(fig, "n2_dissociation_curve.png")

    fig, axis = plt.subplots(figsize=(8, 5))
    axis.plot(x, [0.0] * len(x), "o-", label="DMRG archived curve")
    axis.plot(list(TRIMCI), [(TRIMCI[r] - dmrg[x.index(r)]) * 1000 for r in TRIMCI], "s", label="TrimCI")
    axis.plot(list(HCI), [(HCI[r] - dmrg[x.index(r)]) * 1000 for r in HCI], "^", label="HCI")
    axis.plot(list(HI_VQE), [(HI_VQE[r] - dmrg[x.index(r)]) * 1000 for r in HI_VQE], "v", label="HI-VQE")
    setup(axis, "N₂ method error versus archived DMRG curve", "Energy difference (mHa)")
    axis.axhline(0, color="black", linewidth=0.8)
    axis.legend(frameon=False)
    save(fig, "n2_error_vs_bond_length.png")

    fig, axis = plt.subplots(figsize=(8, 5))
    axis.plot(x, [250] * len(x), "o-", label="Archived DMRG curve: M=250")
    axis.plot(x, [500] * len(x), "s-", label="Archived DMRG curve: M=500")
    axis.axvline(3.00, linestyle="--", color="gray", label="3.00 Å hpc_record point")
    setup(axis, "N₂ DMRG bond dimension", "Bond dimension M")
    axis.legend(frameon=False)
    save(fig, "n2_bond_dimension.png")

    fig, axis = plt.subplots(figsize=(8, 5))
    discarded = [CURVE[f"{r:.1f}"]["discarded_weights"]["500"] for r in x]
    axis.plot(x, discarded, "o-")
    axis.set_yscale("log")
    setup(axis, "N₂ archived DMRG discarded weight", "Discarded weight (log scale)")
    save(fig, "n2_discarded_weight.png")


if __name__ == "__main__":
    main()
