"""Build the pre-run figures from results/*.json into research/4fe4s/figures/prerun_*.png.

Each figure is skipped when its inputs are missing, so this can be rerun as
experiments finish. Literature values are nominal CAS(54e,36o) context; the
project values here use the live QAT FCIDUMP (SHA-256 4ef1d575..., LF bytes).
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
FIG = HERE.parent / "figures"
TRIMCI = -327.175

# Published context (see research/4fe4s/README.md for sources). finite = variational at finite size.
LIT_FINITE = [
    ("Li–Chan DMRG D=4,000", -327.2396369),
    ("TrimCI+COO 5.12×10⁹ det. (BS1)", -327.242156),
    ("GPU SU(2)-DMRG D=12,288", -327.24466),
    ("EMO-DMRG D=20,000 (BS3)", -327.247036),
]
LIT_EXTRAP = [("EMO-DMRG extrapolation (BS3)", -327.248858)]
QAT = [("QAT SQD", -326.913), ("QAT TrimCI ~6.2×10⁷ det.", TRIMCI)]
PROJECT_OLD = [("Project TrimCI K=10,000", -327.0427023211641)]
PT2 = [("Project EN-PT2 K=10,000 (non-var.)", -327.0724849889)]

GREY, ACCENT, QATC, LITC, OLDC = "#8a94a3", "#1f6fd1", "#3b4b63", "#7656a5", "#9aa4b2"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})


def load(name):
    p = RES / name
    return json.loads(p.read_text()) if p.exists() else None


def mEh(e):
    return 1e3 * (e - TRIMCI)


def fig_energy_ladder():
    e2, loc = load("e2_broken_symmetry.json"), load("e3_dmrg_localized_fiedler.json")
    if not (e2 and loc):
        return
    rows = [("QAT", n, e, QATC, "o") for n, e in QAT]
    rows += [("Project, before", n, e, OLDC, "o") for n, e in PROJECT_OLD]
    rows += [("Project, before", n, e, OLDC, "^") for n, e in PT2]
    rows += [("Pre-run (this work)", "Broken-symmetry UHF, 1 determinant", e2["lowest_bs_ms0"], ACCENT, "s")]
    for st in loc["stages"]:
        rows.append(("Pre-run (this work)", f"SU(2) DMRG, localized orbitals, M={st['M']}", st["energy"], ACCENT, "D"))
    rows += [("Literature (finite)", n, e, LITC, "o") for n, e in LIT_FINITE]
    rows += [("Literature (extrapolated)", n, e, LITC, "d") for n, e in LIT_EXTRAP]
    fig, ax = plt.subplots(figsize=(10, 0.42 * len(rows) + 1.6))
    y = np.arange(len(rows))[::-1]
    for yi, (grp, name, e, c, m) in zip(y, rows):
        face = "white" if m == "d" else c
        ax.plot(mEh(e), yi, m, color=c, mfc=face, ms=8 if m != "D" else 7)
        ax.text(mEh(e) + 6, yi, f"{e:.4f}", va="center", fontsize=8.5, color=c)
    ax.axvline(0, color=QATC, ls="--", lw=1)
    ax.set_yticks(y, [r[1] for r in rows])
    ax.set_xlabel("Energy relative to QAT TrimCI, −327.175 Eh (mEh; lower is better)")
    best = loc["stages"][-1]
    ax.set_title(f"4Fe-4S: laptop DMRG at M={best['M']} is {-mEh(best['energy']):.0f} mEh below QAT TrimCI,\n"
                 f"{mEh(best['energy']) - mEh(-327.247036):.0f} mEh above the best published finite DMRG",
                 loc="left", fontsize=11.5, fontweight="bold")
    ax.grid(axis="x", color="#e6e9ee")
    ax.set_xlim(-110, 300)
    fig.text(0.01, 0.005, "Literature points: nominal CAS(54e,36o); integrals, orbitals and spin basin not audited "
             "against this FCIDUMP. Project points: live QAT FCIDUMP.", fontsize=7.5, color=GREY)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(FIG / "prerun_energy_ladder.png", dpi=160)
    plt.close(fig)


def fig_dmrg_bases():
    names = {"localized_fiedler": ("ER-localized, Fiedler order", ACCENT),
             "canonical_fiedler": ("Canonical RHF, Fiedler order", "#d9822b"),
             "canonical": ("Canonical RHF, FCIDUMP order", "#b0413e"),
             "uno_fiedler": ("Broken-symmetry UHF natural orbitals", GREY)}
    data = {k: load(f"e3_dmrg_{k}.json") for k in names}
    data = {k: v for k, v in data.items() if v}
    if not data:
        return
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.4))
    for k, d in data.items():
        lab, c = names[k]
        ms = [s["M"] for s in d["stages"]]
        es = [mEh(s["energy"]) for s in d["stages"]]
        a.plot(ms, es, "o-", color=c, label=lab)
        dws = [s["discarded_weight"] for s in d["stages"]]
        b.plot(dws, es, "o", color=c)
        if k == "localized_fiedler" and len(ms) >= 3:
            fit = np.polyfit(dws[-3:], es[-3:], 1)
            xs = np.linspace(0, max(dws), 50)
            b.plot(xs, np.polyval(fit, xs), "--", color=c, lw=1)
            b.annotate(f"localized, linear in dw → {fit[1]:+.0f} mEh\n"
                       f"({TRIMCI + fit[1] / 1e3:.3f} Eh; 3 points, crude)",
                       (0, fit[1]), xytext=(0.0022, -60), fontsize=8.5, color=c,
                       arrowprops=dict(arrowstyle="-", color=c, lw=0.8))
    for ax in (a, b):
        ax.axhline(0, color=QATC, ls="--", lw=1)
        ax.axhline(mEh(-327.247036), color=LITC, ls=":", lw=1)
        ax.grid(color="#eef0f3")
    a.text(105, 4, "QAT TrimCI", fontsize=8, color=QATC)
    a.text(105, mEh(-327.247036) - 14, "EMO-DMRG D=20,000", fontsize=8, color=LITC)
    a.set_xscale("log")
    a.set_xlabel("Bond dimension M (SU(2) multiplets)")
    a.set_ylabel("Energy relative to QAT TrimCI (mEh, symlog)")
    a.set_title("Orbital choice decides small-M DMRG", loc="left", fontweight="bold")
    fig.legend(*a.get_legend_handles_labels(), loc="lower center", ncol=4, frameon=False, fontsize=8.5)
    b.set_xlabel("Discarded weight of the last sweep")
    b.set_title("Energy against truncation", loc="left", fontweight="bold")
    b.set_xlim(left=0)
    ymax = max(mEh(s["energy"]) for d in data.values() for s in d["stages"])
    for ax in (a, b):
        ax.set_yscale("symlog", linthresh=100, linscale=1.5)
        ax.set_ylim(-100, ymax * 2.5)
        ax.set_yticks([-100, -50, 0, 50, 100, 300, 1000])
        ax.set_yticklabels(["−100", "−50", "0", "+50", "+100", "+300", "+1000"])
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(FIG / "prerun_dmrg_bases.png", dpi=160)
    plt.close(fig)


def fig_structure():
    e1 = load("e1_structure.json")
    loc_npz = RES / "localized_basis.npz"
    final = RES / "e3_dmrg_localized_fiedler_final.npz"
    if not (e1 and loc_npz.exists()):
        return
    import os

    os.environ.setdefault("FE4S4_FCIDUMP", "")
    z = np.load(loc_npz)
    labels = z["site_labels"]
    # Rebuild J_ij = (ii|jj) in the localized basis from the stored rotation
    from common import load_hamiltonian, rotate

    h1, eri, _, _ = load_hamiltonian()
    _, g = rotate(h1, eri, z["u"])
    jm = np.einsum("iijj->ij", g)
    sites = e1["classification"]["sites"]
    lig = e1["classification"]["diffuse_orbitals"]
    thiol = [int(p) for p, v in lig.items() if sorted(v["site_coulomb"])[-2] < 0.2]
    bridge = [int(p) for p in lig if int(p) not in thiol]
    order = [p for s in sites.values() for p in s] + thiol + bridge
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), gridspec_kw={"width_ratios": [1.05, 1]})
    im = axes[0].imshow(jm[np.ix_(order, order)], cmap="Blues", vmin=0, vmax=0.9)
    edges = np.cumsum([5, 5, 5, 5, len(thiol), len(bridge)])[:-1] - 0.5
    for e in edges:
        axes[0].axhline(e, color="white", lw=1.2)
        axes[0].axvline(e, color="white", lw=1.2)
    ticks = [2, 7, 12, 17, 20 + len(thiol) / 2 - 0.5, 20 + len(thiol) + len(bridge) / 2 - 0.5]
    axes[0].set_xticks(ticks, ["Fe1 3d", "Fe2 3d", "Fe3 3d", "Fe4 3d", "S thiol.", "μ3-S"], fontsize=8,
                       rotation=30)
    axes[0].set_yticks(ticks, ["Fe1 3d", "Fe2 3d", "Fe3 3d", "Fe4 3d", "S thiol.", "μ3-S"], fontsize=8)
    axes[0].set_title("Coulomb (ii|jj) between ER-localized\norbitals (Eh): four Fe 3d blocks of five", loc="left", fontsize=10.5,
                      fontweight="bold")
    fig.colorbar(im, ax=axes[0], fraction=0.046)
    if final.exists():
        f = np.load(final)
        occ = f["nat_occ"]
        axes[1].bar(range(1, 37), occ, color=[ACCENT if 0.1 < o < 1.9 else GREY for o in occ])
        axes[1].axhline(1, color=QATC, lw=0.8, ls=":")
        n_open = int(((occ > 0.1) & (occ < 1.9)).sum())
        axes[1].set_title(f"DMRG natural occupations (M=400):\n{n_open} orbitals between 0.1 and 1.9", loc="left",
                          fontsize=10.5, fontweight="bold")
        axes[1].set_xlabel("Natural orbital (sorted)")
        axes[1].set_ylabel("Occupation")
        axes[1].set_ylim(0, 2.05)
    fig.tight_layout()
    fig.savefig(FIG / "prerun_orbital_structure.png", dpi=160)
    plt.close(fig)


def fig_spin_and_models():
    e4, e5 = load("e4_spin_ladder.json"), load("e5_reduced_models.json")
    if not (e4 or e5):
        return
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    if e4 and all("gap_to_S0_mEh" in r for r in e4["results"]):
        rs = e4["results"]
        axes[0].bar([str(r["S"]) for r in rs], [r["gap_to_S0_mEh"] for r in rs],
                    color=[ACCENT if r["S"] == 0 else GREY for r in rs])
        for i, r in enumerate(rs):
            axes[0].text(i, r["gap_to_S0_mEh"] + 0.3, f"{r['gap_to_S0_mEh']:.1f}", ha="center", fontsize=8.5)
        m = rs[0]["stages"][-1]["M"]
        axes[0].set_title(f"Lowest state per total spin S at M={m}:\nS = 1–4 not converged (non-monotonic)",
                          loc="left", fontsize=10.5,
                          fontweight="bold")
        axes[0].set_xlabel("Total spin S")
        axes[0].set_ylabel("Energy above S=0 (mEh)")
    if e5:
        full = load("e3_dmrg_localized_fiedler.json")
        rows = []
        if full:
            rows.append(("Full CAS(54e,36o)", full["stages"][-1]["energy"], full["stages"][-1]["M"]))
        for name, d in e5["models"].items():
            frozen = "localized ligands" if d.get("basis", "ER").startswith("ER") else "natural orbitals"
            conv = "" if frozen == "localized ligands" else ", unconverged"
            rows.append((f"CAS({d['n_electrons']}e,{d['n_active']}o), freeze {len(d['frozen'])} {frozen}",
                         d["energy"], f"{d['stages'][-1]['M']}{conv}"))
        axes[1].barh(range(len(rows))[::-1], [mEh(e) for _, e, _ in rows],
                     color=[ACCENT if i == 0 else GREY for i in range(len(rows))])
        axes[1].set_yticks(range(len(rows))[::-1], [f"{n}\nM={m}" for n, _, m in rows], fontsize=8)
        for i, (_, e, _) in enumerate(rows):
            axes[1].text(max(mEh(e), 0) + 8, len(rows) - 1 - i, f"{mEh(e):+.0f}",
                         va="center", ha="left", fontsize=8.5)
        axes[1].axvline(0, color=QATC, ls="--", lw=1)
        axes[1].set_xlabel("Energy relative to QAT TrimCI (mEh)")
        axes[1].set_title("Freezing the sulfur ligands costs energy", loc="left", fontsize=10.5,
                          fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "prerun_spin_and_reduced_models.png", dpi=160)
    plt.close(fig)


def fig_compactness():
    e6 = load("e6_csf_compactness.json")
    if not e6:
        return
    names = {"localized_fiedler": ACCENT, "canonical_fiedler": "#d9822b", "canonical": "#b0413e",
             "uno_fiedler": GREY}
    fig, ax = plt.subplots(figsize=(7, 4.2))
    labels = {"localized_fiedler": "ER-localized", "canonical_fiedler": "canonical, Fiedler (trapped)",
              "canonical": "canonical, FCIDUMP order (trapped)", "uno_fiedler": "UHF natural orbitals"}
    best = e6["bases"]["localized_fiedler"]["energy"]
    for k, d in e6["bases"].items():
        xs = [r["n_csf"] for r in d["rows"] if r["n_csf"] > 0]
        ys = [r["captured_weight"] for r in d["rows"] if r["n_csf"] > 0]
        ax.plot(xs, ys, "o-", color=names.get(k, GREY),
                label=f"{labels.get(k, k)}, {1e3 * (d['energy'] - best):+.0f} mEh vs localized")
    ax.set_xscale("log")
    ax.set_xlabel("CSFs with |c| above cutoff (M = 400 MPS)")
    ax.set_ylabel("Captured weight Σc²")
    ax.set_title("The lowest-energy singlet is the least compact;\nonly a trapped state looks compact",
                 loc="left", fontweight="bold")
    ax.legend(fontsize=8, frameon=False)
    ax.grid(color="#eef0f3")
    fig.tight_layout()
    fig.savefig(FIG / "prerun_csf_compactness.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    FIG.mkdir(exist_ok=True)
    for f in (fig_energy_ladder, fig_dmrg_bases, fig_structure, fig_spin_and_models, fig_compactness):
        try:
            f()
            print("ok", f.__name__)
        except Exception as exc:
            print("skip", f.__name__, exc)
