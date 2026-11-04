#!/usr/bin/env python3
"""Publication figures for the N2, 2Fe-2S and 4Fe-4S programme READMEs.

Every number is read from committed records: results/project_state/CANONICAL_STATUS.json,
results/server_campaigns_20261006 and research/4fe4s/prerun/results. Literature values for
4Fe-4S are the published finite results listed in research/4fe4s/README.md. Outputs go to
research/<programme>/figures/current/ as PNG (300 dpi), SVG and PDF, with a CSV of the
plotted numbers and a manifest of SHA-256 hashes.

Usage: python scripts/reporting/build_programme_figures.py
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter, NullFormatter

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "results/project_state/CANONICAL_STATUS.json"
CAMP = ROOT / "results/server_campaigns_20261006"
PRERUN = ROOT / "research/4fe4s/prerun/results"

# Okabe-Ito colour-blind-safe palette
BLUE, ORANGE, GREEN, VERMILION, PURPLE, SKY, BLACK = ("#0072B2", "#E69F00", "#009E73", "#D55E00",
                                                      "#CC79A7", "#56B4E9", "#000000")
GREY = "#8C8C8C"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9.5, "axes.titlesize": 10.5, "axes.labelsize": 9.5,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.8,
    "xtick.direction": "out", "ytick.direction": "out", "legend.frameon": False, "legend.fontsize": 8.5,
    "axes.grid": True, "grid.color": "#E6E6E6", "grid.linewidth": 0.6, "lines.linewidth": 1.6,
    "savefig.facecolor": "white", "svg.fonttype": "none", "pdf.fonttype": 42,
})
MANIFEST: dict[str, dict] = {}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def panel(ax, letter: str) -> None:
    ax.text(-0.11, 1.04, letter, transform=ax.transAxes, fontsize=11, fontweight="bold", va="bottom")


def export(fig, programme: str, name: str, rows: list[dict] | None = None) -> None:
    out = ROOT / "research" / programme / "figures" / "current"
    out.mkdir(parents=True, exist_ok=True)
    meta = {"Creator": "scripts/reporting/build_programme_figures.py"}
    for ext in ("png", "svg", "pdf"):
        path = out / f"{name}.{ext}"
        fig.savefig(path, dpi=300, bbox_inches="tight",
                    metadata=meta if ext != "png" else {"Software": meta["Creator"]})
        if ext == "svg":
            path.write_text("\n".join(l.rstrip() for l in path.read_text(encoding="utf-8").splitlines()) + "\n",
                            encoding="utf-8", newline="\n")
    plt.close(fig)
    if rows:
        with (out / f"{name}.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    MANIFEST.setdefault(programme, {})[name] = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.glob(f"{name}.*"))}


# ---------------------------------------------------------------- N2
def n2_figures(state: dict) -> None:
    geoms = state["systems"]["n2"]["geometries"]
    rows, ladders = [], {}
    for key, rec in sorted(geoms.items(), key=lambda kv: kv[1]["geometry_angstrom"]):
        R = rec["geometry_angstrom"]
        hci, hivqe = rec["external_hci"]["energy_eh"], rec["external_hivqe"]["energy_eh"]
        new = rec["our_best_variational"]
        prev = [h for h in rec.get("historical_project_results", [])
                if h.get("superseded_by") == "results/server_campaigns_20261006"]
        prev_e = prev[-1]["energy_eh"] if prev else None
        rows.append({"R_angstrom": R, "hci_eh": hci, "hivqe_eh": hivqe, "project_eh": new["energy_eh"],
                     "project_M": new["bond_dimension"], "previous_project_eh": prev_e,
                     "project_minus_hci_ueh": 1e6 * (new["energy_eh"] - hci),
                     "hivqe_minus_hci_ueh": 1e6 * (hivqe - hci),
                     "previous_minus_hci_ueh": None if prev_e is None else 1e6 * (prev_e - hci)})
        tag = f"{R:.2f}".replace(".", "-")
        run = (CAMP / "n2_refined_no_20261006T104146Z" / f"R{tag}") if tag == "1-50" else \
              (CAMP / "n2_d2h_no_campaign_20261006T034945Z" / f"R{tag}")
        lad = [s for s in load(run / "progress.json")["ladder"] if s.get("discarded_weights")]
        ladders[R] = dict(M=[s["M"] for s in lad], E=[s["energy"] for s in lad],
                          dw=[s["discarded_weights"][-1] for s in lad], hci=hci)
        if tag == "1-50":
            first = [s for s in load(CAMP / "n2_d2h_no_campaign_20261006T034945Z/R1-50/progress.json")["ladder"]
                     if s.get("discarded_weights")]
            ladders["1.50 first"] = dict(M=[s["M"] for s in first], E=[s["energy"] for s in first], hci=hci)

    R = np.array([r["R_angstrom"] for r in rows])
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.2, 3.9), gridspec_kw={"width_ratios": [1, 1.25]})
    a.plot(R, [r["hci_eh"] for r in rows], "-", color=GREY, lw=1.2, label="QAT HCI", zorder=1)
    a.plot(R, [r["project_eh"] for r in rows], "o", color=BLUE, ms=5, label="This work, DMRG (replayed)", zorder=2)
    a.set_xlabel("N–N bond length (Å)")
    a.set_ylabel("Energy (Eh)")
    a.set_title("N$_2$ cc-pVDZ, CAS(14e,28o)", loc="left")
    a.legend(loc="upper right")
    panel(a, "a")
    b.axhline(0, color=BLACK, lw=0.8)
    b.plot(R, [r["hivqe_minus_hci_ueh"] for r in rows], "^-", color=ORANGE, ms=5, lw=1.1, label="QAT HI-VQE")
    prev = [(r["R_angstrom"], r["previous_minus_hci_ueh"]) for r in rows if r["previous_minus_hci_ueh"] is not None]
    b.plot(*zip(*prev), "o", mfc="white", mec=GREY, ms=5, label="Project before 6 Oct (canonical orbitals)")
    b.plot(R, [r["project_minus_hci_ueh"] for r in rows], "o-", color=BLUE, ms=5.5, lw=1.4,
           label="This work: D2h natural orbitals, M = 4000–5000")
    b.set_yscale("symlog", linthresh=20, linscale=1.2)
    b.set_yticks([-20, -10, 0, 10, 20, 50, 100, 200])
    b.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:+.0f}" if v else "0"))
    b.set_ylim(-25, 400)
    b.set_xlabel("N–N bond length (Å)")
    b.set_ylabel("E − E$_{\\mathrm{HCI}}$ (µEh, symlog)")
    lo, hi = min(r["project_minus_hci_ueh"] for r in rows), max(r["project_minus_hci_ueh"] for r in rows)
    b.set_title(f"All nine geometries below QAT HCI ({lo:+.1f} to {hi:+.1f} µEh)", loc="left")
    b.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3, fontsize=7.8)
    panel(b, "b")
    fig.tight_layout()
    export(fig, "n2", "n2_curve_vs_tracker", rows)

    # Bond-dimension convergence and discarded-weight extrapolation
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.2, 4.0))
    cmap = plt.get_cmap("viridis")
    keys = [k for k in ladders if not isinstance(k, str)]
    ext_rows = []
    for i, k in enumerate(sorted(keys)):
        d = ladders[k]
        c = cmap(i / (len(keys) - 1))
        gaps = 1e6 * (np.array(d["E"]) - d["hci"])
        a.plot(d["M"], gaps, "o-", color=c, ms=3.5, lw=1.2, label=f"{k:.2f} Å")
        dw, e = np.array(d["dw"]), np.array(d["E"])
        sel = np.array(d["M"]) >= 2000
        fit = np.polyfit(dw[sel], e[sel], 1)
        b.plot(dw[sel] * 1e6, 1e6 * (e[sel] - d["hci"]), "o", color=c, ms=3.5)
        xs = np.linspace(0, dw[sel].max(), 20)
        b.plot(xs * 1e6, 1e6 * (np.polyval(fit, xs) - d["hci"]), "-", color=c, lw=0.9, alpha=0.8)
        ext_rows.append({"R_angstrom": k, "M_points": "+".join(str(m) for m, s in zip(d["M"], sel) if s),
                         "last_step_change_ueh": 1e6 * (e[-1] - e[-2]),
                         "extrapolated_eh": fit[1], "extrapolated_minus_hci_ueh": 1e6 * (fit[1] - d["hci"])})
    f = ladders["1.50 first"]
    a.plot(f["M"], 1e6 * (np.array(f["E"]) - f["hci"]), "o--", color=GREY, ms=3, lw=1,
           label="1.50 Å first attempt")
    a.axhline(0, color=BLACK, lw=0.8)
    a.set_xscale("log")
    a.set_xticks([500, 1000, 2000, 3000, 4000, 5000])
    a.get_xaxis().set_major_formatter(FuncFormatter(lambda v, _: f"{int(v)}"))
    a.get_xaxis().set_minor_formatter(NullFormatter())
    a.set_yscale("symlog", linthresh=10, linscale=1.0)
    a.set_yticks([-10, 0, 10, 100, 1000])
    a.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:+.0f}" if v else "0"))
    a.set_xlabel("Bond dimension M (SU(2) multiplets)")
    a.set_ylabel("E(M) − E$_{\\mathrm{HCI}}$ (µEh, symlog)")
    a.set_title("Sweep energy along the bond-dimension ladder", loc="left")
    handles, labels = a.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=10, fontsize=7.8, bbox_to_anchor=(0.5, -0.04))
    panel(a, "a")
    b.axhline(0, color=BLACK, lw=0.8)
    b.set_xlim(left=0)
    b.set_xlabel("Discarded weight of the last sweep (×10$^{-6}$)")
    b.set_ylabel("E − E$_{\\mathrm{HCI}}$ (µEh)")
    b.set_title("Linear extrapolation in discarded weight, M ≥ 2000 (indicative)", loc="left")
    panel(b, "b")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    export(fig, "n2", "n2_bond_dimension_convergence", ext_rows)


# ---------------------------------------------------------------- 2Fe-2S
def fe2s2_figure(state: dict) -> None:
    base = CAMP / "2fe2s_product_space_campaign_20261006T034951Z"
    A = load(base / "stage_A/progress.json")["steps"]
    B = load(base / "stage_B/progress.json")["steps"]
    pick = lambda steps, prefix: sorted([v for k, v in steps.items() if k.startswith(prefix)],
                                        key=lambda v: v["n_strings"])
    nat, can, blind = pick(A, "natural_"), pick(A, "canonical_"), pick(B, "no_")
    hivqe_gap = nat[0]["gap_to_phase_b_meh"] - nat[0]["gap_to_hivqe_meh"]
    hci_gap = nat[0]["gap_to_phase_b_meh"] - nat[0]["gap_to_hci_meh"]
    fig, ax = plt.subplots(figsize=(7.4, 4.4))
    for series, colour, marker, label, ls in [
            (nat, BLUE, "o", "Stage A: top strings of the exact vector, natural orbitals", "-"),
            (can, VERMILION, "s", "Stage A: same selection, canonical orbitals", "--"),
            (blind, GREEN, "D", "Stage B: classical ladder with no prior knowledge", "-")]:
        ax.plot([s["n_strings"] for s in series], [s["gap_to_phase_b_meh"] for s in series], ls,
                marker=marker, color=colour, ms=5, label=label)
    ax.axhline(hivqe_gap, color=ORANGE, lw=1.2, ls=":")
    ax.text(1600, hivqe_gap * 1.12, f"QAT HI-VQE (+{hivqe_gap:.3f} mEh)", color=ORANGE, ha="left", fontsize=8)
    ax.axhline(hci_gap, color=PURPLE, lw=1.0, ls=":")
    ax.text(1600, hci_gap * 1.12, f"QAT HCI (+{hci_gap:.3f} mEh)", color=PURPLE, ha="left", fontsize=8)
    cross = next(s for s in nat if s["gap_to_hivqe_meh"] < 0)
    ax.annotate(f"passes HI-VQE at {cross['n_strings']:,} strings\n({cross['dimension'] / 1e6:.0f} million determinants)",
                (cross["n_strings"], cross["gap_to_phase_b_meh"]), xytext=(3300, 0.25), fontsize=8,
                arrowprops=dict(arrowstyle="->", color=BLUE, lw=0.8), color=BLUE)
    ax.set_yscale("log")
    ax.set_xlabel("Strings kept per spin (determinants = strings²)")
    ax.set_ylabel("E − E$_{\\mathrm{Phase\\,B}}$ (mEh, log)")
    ax.set_title("2Fe-2S CAS(30e,20o): product-space truth curve against the full-space record", loc="left")
    ax.legend(loc="upper right", fontsize=8)
    ax.set_xlim(1500, 10500)
    top = ax.secondary_xaxis("top", functions=(lambda s: s, lambda s: s))
    top.set_xticks([2000, 4000, 6000, 8000, 10000])
    top.set_xticklabels([f"{(s * s) / 1e6:.0f}M" for s in [2000, 4000, 6000, 8000, 10000]], fontsize=8)
    top.set_xlabel("Determinants", fontsize=8.5)
    fig.tight_layout()
    rows = [{"series": lbl, "n_strings": s["n_strings"], "determinants": s["dimension"], "energy_eh": s["energy_eh"],
             "gap_to_phase_b_meh": s["gap_to_phase_b_meh"], "gap_to_hivqe_meh": s["gap_to_hivqe_meh"]}
            for lbl, ser in (("stage_A_natural", nat), ("stage_A_canonical", can), ("stage_B_blind", blind))
            for s in ser]
    export(fig, "2fe2s", "fe2s2_truth_curve", rows)


# ---------------------------------------------------------------- 4Fe-4S
LIT_FINITE = [("Li–Chan DMRG, D = 4,000", -327.2396369), ("TrimCI+COO, 5.1×10⁹ det. (BS1)", -327.242156),
              ("GPU SU(2)-DMRG, D = 12,288", -327.24466), ("EMO-DMRG, D = 20,000 (BS3)", -327.247036)]
QAT_TRIMCI, QAT_SQD = -327.175, -326.913


def fe4s4_figures(state: dict) -> None:
    p1 = CAMP / "fe4s4_p1_dmrg_20261006T104151Z"
    ext = ROOT / "results/server_campaigns_20261008/fe4s4_ext_p2b_20261008T045424Z"
    # lane A is read from its M = 3000 extension, whose ladder repeats the P1 steps up to M = 2000
    sources = {"A": ext / "laneA_to_M3000", "B": p1 / "lane_B", "P2b": ext / "p2b_split_no_12_34"}
    lanes = {}
    for lane, src in sources.items():
        lad = [s for s in load(src / "progress.json")["ladder"] if s.get("discarded_weights")]
        rep = load(src / "replay.json")
        lanes[lane] = dict(M=[s["M"] for s in lad], E=[s["energy"] for s in lad],
                           dw=[s["discarded_weights"][-1] for s in lad], replay=rep["replay_energy"],
                           replay_M=rep["source_M"],
                           rss=[s.get("peak_rss_gib") for s in lad], wall=[s.get("wall_s") for s in lad])
    m2000 = load(p1 / "lane_A/replay.json")["replay_energy"]
    e3 = load(PRERUN / "e3_dmrg_localized_fiedler.json")["stages"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.4, 4.4))
    for name, e in LIT_FINITE:
        a.axhline(1e3 * (e - QAT_TRIMCI), color=GREY, lw=0.7, ls=":")
    a.text(105, 1e3 * (LIT_FINITE[0][1] - QAT_TRIMCI) + 1.5, "published finite DMRG and TrimCI+COO (dotted)",
           color=GREY, fontsize=7.5, ha="left")
    a.axhline(0, color=BLACK, lw=0.8)
    a.text(2900, 1.5, "QAT TrimCI", fontsize=7.5, ha="right")
    a.plot([s["M"] for s in e3], [1e3 * (s["energy"] - QAT_TRIMCI) for s in e3], "o--", color=SKY, ms=4,
           label="Laptop pre-run, localized orbitals")
    a.plot(lanes["A"]["M"], 1e3 * (np.array(lanes["A"]["E"]) - QAT_TRIMCI), "o-", color=BLUE, ms=5,
           label="Server lane A, ER-localized, to M = 3000")
    a.plot(lanes["P2b"]["M"], 1e3 * (np.array(lanes["P2b"]["E"]) - QAT_TRIMCI), "D-", color=GREEN, ms=4.5,
           label="P2b, split-localized natural orbitals")
    a.plot(lanes["B"]["M"], 1e3 * (np.array(lanes["B"]["E"]) - QAT_TRIMCI), "s-", color=VERMILION, ms=4.5,
           label="Server P1 lane B, occupation-biased start")
    a.annotate(f"{lanes['A']['replay']:.5f} Eh\n(M = {lanes['A']['replay_M']}, replayed)",
               (lanes["A"]["replay_M"], 1e3 * (lanes["A"]["replay"] - QAT_TRIMCI)),
               xytext=(700, -40), fontsize=8, color=BLUE, arrowprops=dict(arrowstyle="->", color=BLUE, lw=0.8))
    a.set_xscale("log")
    a.set_xticks([100, 200, 400, 1000, 2000, 3000])
    a.get_xaxis().set_major_formatter(FuncFormatter(lambda v, _: f"{int(v)}"))
    a.set_ylim(-80, 10)
    a.set_xlabel("Bond dimension M (SU(2) multiplets)")
    a.set_ylabel("E − E$_{\\mathrm{QAT\\,TrimCI}}$ (mEh)")
    a.set_title("4Fe-4S CAS(54e,36o): SU(2) DMRG, localized orbitals", loc="left")
    a.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, fontsize=7.8)
    panel(a, "a")
    dw, e = np.array(lanes["A"]["dw"]), np.array(lanes["A"]["E"])
    sel = np.array(lanes["A"]["M"]) >= 500
    fit = np.polyfit(dw[sel], e[sel], 1)
    xs = np.linspace(0, dw[sel].max() * 1.05, 30)
    b.plot(dw[sel] * 1e4, 1e3 * (e[sel] - QAT_TRIMCI), "o", color=BLUE, ms=5, label="Lane A, M = 500–3000")
    b.plot(xs * 1e4, 1e3 * (np.polyval(fit, xs) - QAT_TRIMCI), "-", color=BLUE, lw=1, alpha=0.7,
           label=f"linear fit → {fit[1]:.4f} Eh\n({sel.sum()} points; drifts, not quoted)")
    pb = np.array(lanes["P2b"]["M"]) >= 500
    b.plot(np.array(lanes["P2b"]["dw"])[pb] * 1e4, 1e3 * (np.array(lanes["P2b"]["E"])[pb] - QAT_TRIMCI), "D",
           color=GREEN, ms=4.5, label="P2b, M = 500–1000")
    for name, ev in LIT_FINITE:
        b.axhline(1e3 * (ev - QAT_TRIMCI), color=GREY, lw=0.7, ls=":")
    b.axhline(1e3 * (-327.248858 - QAT_TRIMCI), color=PURPLE, lw=0.9, ls="--", label="EMO-DMRG extrapolation (BS3)")
    b.set_xlim(left=0)
    b.set_xlabel("Discarded weight of the last sweep (×10$^{-4}$)")
    b.set_ylabel("E − E$_{\\mathrm{QAT\\,TrimCI}}$ (mEh)")
    b.set_title("Energy against truncation", loc="left")
    b.legend(loc="upper left", bbox_to_anchor=(0.18, 1.0), fontsize=7.8, frameon=True, framealpha=0.95,
             edgecolor="none")
    b.text(b.get_xlim()[1] * 0.98, 1e3 * (LIT_FINITE[0][1] - QAT_TRIMCI) + 0.4, "published finite values (dotted)",
           color=GREY, fontsize=7.5, ha="right", va="bottom")
    panel(b, "b")
    fig.tight_layout()
    rows = [{"lane": lane, "M": m, "energy_eh": ev, "discarded_weight": d, "wall_s": w, "peak_rss_gib": r}
            for lane, L in lanes.items() for m, ev, d, w, r in zip(L["M"], L["E"], L["dw"], L["wall"], L["rss"])]
    export(fig, "4fe4s", "fe4s4_dmrg_convergence", rows)

    # Energy landscape relative to the tracker entry
    bs = load(PRERUN / "e2_broken_symmetry.json")["lowest_bs_ms0"]
    entries = [("QAT SQD (hybrid)", QAT_SQD, "qat"), ("Project TrimCI, K = 10,000 (before)", -327.0427023211641, "old"),
               ("Broken-symmetry UHF, 1 determinant", bs, "pre"), ("QAT TrimCI, ~6.2×10⁷ det.", QAT_TRIMCI, "qat"),
               ("Laptop DMRG, localized, M = 400", e3[-1]["energy"], "pre"),
               ("Server P1 lane B, M = 1,000 (replayed)", lanes["B"]["replay"], "pre"),
               ("P2b split-localized NOs, M = 1,000 (replayed)", lanes["P2b"]["replay"], "pre"),
               ("Server lane A, M = 2,000 (replayed)", m2000, "pre"),
               ("Server lane A, M = 3,000 (replayed)", lanes["A"]["replay"], "best")] + \
              [(n, ev, "lit") for n, ev in LIT_FINITE]
    colours = {"qat": BLACK, "old": GREY, "pre": SKY, "best": BLUE, "lit": PURPLE}
    fig, ax = plt.subplots(figsize=(7.6, 4.6))
    ys = np.arange(len(entries))[::-1]
    for y, (name, ev, kind) in zip(ys, entries):
        x = 1e3 * (ev - QAT_TRIMCI)
        ax.plot(x, y, "o", color=colours[kind], ms=8 if kind == "best" else 6)
        ax.text(x + (6 if x < 200 else -6), y, f"{x:+.1f}", va="center", ha="left" if x < 200 else "right",
                fontsize=8, color=colours[kind], fontweight="bold" if kind == "best" else "normal")
    ax.axvline(0, color=BLACK, lw=0.8, ls="--")
    ax.set_yticks(ys, [e[0] for e in entries], fontsize=8.5)
    ax.set_xlabel("E − E$_{\\mathrm{QAT\\,TrimCI}}$ (mEh; QAT TrimCI = −327.175 Eh)")
    ax.set_xlim(-100, 290)
    best = 1e3 * (QAT_TRIMCI - lanes["A"]["replay"])
    ax.set_title(f"4Fe-4S: replayed server DMRG is {best:.1f} mEh below the QAT TrimCI entry", loc="left")
    ax.grid(axis="y", visible=False)
    fig.text(0.01, -0.01, "Purple: published finite values for the nominal CAS(54e,36o); integrals and spin "
             "basins not audited against the tracker FCIDUMP.", fontsize=7.2, color=GREY)
    fig.tight_layout()
    export(fig, "4fe4s", "fe4s4_energy_landscape",
           [{"entry": n, "energy_eh": ev, "minus_qat_trimci_meh": 1e3 * (ev - QAT_TRIMCI), "kind": k}
            for n, ev, k in entries])


def fe4s4_spin_basins() -> None:
    base = ROOT / "results/server_campaigns_20261007/fe4s4_p3_20261007T094824Z"
    runs = [("12_34", "Fe1–Fe2 | Fe3–Fe4"), ("14_23", "Fe1–Fe4 | Fe2–Fe3"), ("13_24", "Fe1–Fe3 | Fe2–Fe4")]
    data = []
    for tag, label in runs:
        spin = load(base / f"pair_{tag}_spin/spin_check.json")
        rep = load(base / f"pair_{tag}/replay.json")
        mat = np.array(spin["site_SS_matrix_Fe1_Fe4_ligands"])[:4, :4]
        data.append(dict(tag=tag, label=label, energy=rep["replay_energy"], ss=mat, charges=spin["site_charge"][:4]))
    e0 = min(d["energy"] for d in data)
    fig = plt.figure(figsize=(10.6, 3.6))
    gs = fig.add_gridspec(1, 4, width_ratios=[1.15, 1, 1, 1], wspace=0.35)
    a = fig.add_subplot(gs[0])
    colours = [BLUE, GREY, GREY]
    for i, d in enumerate(data):
        v = 1e3 * (d["energy"] - e0)
        a.vlines(i, 0, v, color=colours[i], lw=2)
        a.plot(i, v, "o", color=colours[i], ms=9)
        a.text(i + 0.12, v + 0.15, f"{v:.2f}", fontsize=8.5, color=colours[i])
    a.set_xlim(-0.5, 2.6)
    a.set_xticks(range(3), [d["label"].replace(" | ", "\n") for d in data], fontsize=8)
    a.set_ylabel("E − E$_{\mathrm{lowest}}$ (mEh)")
    a.set_ylim(-0.4, 6.2)
    a.set_title("Replayed singlets, M = 1000", loc="left")
    a.grid(axis="x", visible=False)
    panel(a, "a")
    for k, d in enumerate(data):
        ax = fig.add_subplot(gs[k + 1])
        off = d["ss"].copy()
        im = ax.imshow(off, cmap="RdBu_r", vmin=-6.5, vmax=6.5)
        for i in range(4):
            for j in range(4):
                ax.text(j, i, f"{off[i, j]:+.1f}" if i != j else f"{off[i, j]:.1f}", ha="center", va="center",
                        fontsize=7.5, color="white" if abs(off[i, j]) > 4 else BLACK)
        ax.set_xticks(range(4), ["Fe1", "Fe2", "Fe3", "Fe4"], fontsize=8)
        ax.set_yticks(range(4), ["Fe1", "Fe2", "Fe3", "Fe4"], fontsize=8)
        ax.grid(False)
        ax.set_title(d["label"], loc="left", fontsize=9.5)
        panel(ax, "bcd"[k])
    cb = fig.colorbar(im, ax=fig.axes[1:], fraction=0.025, pad=0.06)
    cb.set_label("⟨S$_A$·S$_B$⟩ (diagonal: ⟨S$_A^2$⟩)", fontsize=8.5)
    fig.suptitle("4Fe-4S spin basins at M = 1000: Fe1–Fe2 | Fe3–Fe4 lowest of one run each "
                 "(provisional; run-to-run spread 7.4 mEh)", x=0.06, ha="left", y=1.03, fontsize=11)
    rows = [{"pairing": d["label"], "energy_eh": d["energy"], "minus_lowest_meh": 1e3 * (d["energy"] - e0),
             **{f"SS_Fe{i + 1}Fe{j + 1}": round(float(d["ss"][i, j]), 4) for i in range(4) for j in range(i, 4)},
             **{f"charge_Fe{i + 1}": d["charges"][i] for i in range(4)}} for d in data]
    export(fig, "4fe4s", "fe4s4_spin_basins", rows)


def main() -> None:
    state = load(STATE)
    n2_figures(state)
    fe2s2_figure(state)
    fe4s4_figures(state)
    fe4s4_spin_basins()
    for programme, figs in MANIFEST.items():
        path = ROOT / "research" / programme / "figures" / "current" / "figure_manifest.json"
        path.write_text(json.dumps({"generator": "scripts/reporting/build_programme_figures.py",
                                    "sources": ["results/project_state/CANONICAL_STATUS.json",
                                                "results/server_campaigns_20261006",
                                                "results/server_campaigns_20261007",
                                                "results/server_campaigns_20261008",
                                                "research/4fe4s/prerun/results"],
                                    "figures": figs}, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(programme, sorted(figs))


if __name__ == "__main__":
    main()
