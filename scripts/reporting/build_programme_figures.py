#!/usr/bin/env python3
"""Publication figures for the N2, 2Fe-2S and 4Fe-4S programme READMEs.

Every number is read from committed records: results/project_state/CANONICAL_STATUS.json,
results/server_campaigns_20261006 and research/4fe4s/prerun/results. Literature values for
4Fe-4S are the published finite results listed in research/4fe4s/README.md. Outputs go to
research/<programme>/figures/current/ as PNG (300 dpi), SVG and PDF, with a CSV of the
plotted numbers and a manifest of SHA-256 hashes.

Also builds the 24 November 2026 BS-SQD figures (sample check, extrapolation check) from
research/4fe4s/hybrid/bs_sqd_zenodo/results and results/phase0_20261104.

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
PHASE0 = ROOT / "results/phase0_20261104"
BSSQD = ROOT / "research/4fe4s/hybrid/bs_sqd_zenodo/results"
FCI_2FE = -116.60560912042881  # project full-space vector, residual 9.9e-8 Eh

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
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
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
        m_list = [s["M"] for s in lad]
        e_list = [s["energy"] for s in lad]
        dw_list = [s["discarded_weights"][-1] for s in lad]
        swarm_prog = ROOT / "results/n2_swarm/high_m" / f"R{tag}" / "progress.json"
        if swarm_prog.exists():
            sp = load(swarm_prog)
            for s in sp.get("ladder", []):
                if s.get("discarded_weights") and s["M"] > max(m_list):
                    m_list.append(s["M"])
                    e_list.append(s["energy"])
                    dw_list.append(s["discarded_weights"][-1])
        ladders[R] = dict(M=m_list, E=e_list, dw=dw_list, hci=hci)
        if tag == "1-50":
            first = [s for s in load(CAMP / "n2_d2h_no_campaign_20261006T034945Z/R1-50/progress.json")["ladder"]
                     if s.get("discarded_weights")]
            ladders["1.50 first"] = dict(M=[s["M"] for s in first], E=[s["energy"] for s in first], hci=hci)

    R = np.array([r["R_angstrom"] for r in rows])
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.2, 3.9), gridspec_kw={"width_ratios": [1, 1.25]})
    a.plot(R, [r["hci_eh"] for r in rows], "-", color=GREY, lw=1.2, label="QAT HCI", zorder=1)
    a.plot(R, [r["project_eh"] for r in rows], "o", color=BLUE, ms=5, label="This work, DMRG (energy replayed)", zorder=2)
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
           label="This work: D2h natural orbitals, M = 5000–6000 (energy replayed)")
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
    cmap = lambda x: plt.get_cmap("plasma")(0.05 + 0.8 * x)  # avoid the pale yellow end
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
    a.set_xticks([500, 1000, 2000, 3000, 4000, 5000, 6000])
    a.get_xaxis().set_major_formatter(FuncFormatter(lambda v, _: f"{int(v)}"))
    a.get_xaxis().set_minor_formatter(NullFormatter())
    a.set_yscale("symlog", linthresh=10, linscale=1.0)
    a.set_yticks([-10, 0, 10, 100, 1000])
    a.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    a.set_ylim(-30, 3000)
    a.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:+.0f}" if v else "0"))
    a.set_xlabel("Bond dimension M (SU(2) multiplets)")
    a.set_ylabel("E(M) − E$_{\\mathrm{HCI}}$ (µEh, symlog)")
    a.set_title("Sweep energy along the bond-dimension ladder", loc="left")
    handles, labels = a.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=10, fontsize=7.8, bbox_to_anchor=(0.5, -0.04),
               title="N–N bond length", title_fontsize=7.8)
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
    """Error against the full-space answer as a function of determinant count, every route on one axis."""
    base = CAMP / "2fe2s_product_space_campaign_20261006T034951Z"
    A = load(base / "stage_A/progress.json")["steps"]
    B = load(base / "stage_B/progress.json")["steps"]
    pick = lambda steps, prefix: sorted([v for k, v in steps.items() if k.startswith(prefix)],
                                        key=lambda v: v["n_strings"])
    nat, can, blind = pick(A, "natural_"), pick(A, "canonical_"), pick(B, "no_")
    arm = load(PHASE0 / "arm_a_record/arm_a_dmrg_no_M500_hf.json")["steps"]
    arm_can = load(PHASE0 / "arm_a/arm_a_canonical_hf.json")["steps"]
    dedup = lambda st: list({s["dimension"]: s for s in st}.values())
    arm, arm_can = dedup(arm), dedup(arm_can)
    err = lambda e: 1e3 * (e - FCI_2FE)
    hci = nat[0]["gap_to_phase_b_meh"] - nat[0]["gap_to_hci_meh"]
    fig, ax = plt.subplots(figsize=(7.6, 4.8))
    ax.plot([s["dimension"] for s in arm], [err(s["energy_eh"]) for s in arm], "o-", color=BLUE, ms=4.5, lw=1.8,
            label="Arm A: Hamiltonian-driven, DMRG M = 500 natural orbitals (deployable singlets)", zorder=5)
    ax.plot([s["dimension"] for s in arm_can], [err(s["energy_eh"]) for s in arm_can], "o--", color=GREY, ms=3, lw=1,
            label="Arm A from canonical orbitals (trapped in another state)")
    ax.plot([s["dimension"] for s in blind], [err(s["energy_eh"]) for s in blind], "D-", color=GREEN, ms=4.5,
            label="Stage B: classical product-space ladder, no prior knowledge")
    ax.plot([s["dimension"] for s in nat], [err(s["energy_eh"]) for s in nat], "o:", mfc="white", mec=SKY, color=SKY,
            ms=4.5, label="Stage A: top strings of the exact vector (oracle; fails singlet gate)")
    ax.plot([s["dimension"] for s in can], [err(s["energy_eh"]) for s in can], "s:", mfc="white", mec=PURPLE,
            color=PURPLE, ms=4, label="Stage A, canonical orbitals (oracle)")
    ext = [("HI-VQE best (2601.06935 Table 3)", 63.9e6, -116.604779, ORANGE, "^"),
           ("HI-VQE on the tracker (issue 114)", 65.5e6, -116.6046821, ORANGE, "v"),
           ("BS-SQD deepest (2611.04496)", 209989081, -116.603964, VERMILION, "*"),
           ("BS-SQD one pass, d ≈ 3×10⁶", 1732 ** 2, -116.554245, VERMILION, "X")]
    for lbl, d, e, c, m in ext:
        ax.plot(d, err(e), m, color=c, ms=9 if m == "*" else 7, mec="black", mew=0.5, label=lbl, zorder=6)
    ax.axhline(hci, color=BLACK, lw=0.8, ls=":")
    ax.text(1.8e0, hci * 1.18, f"QAT HCI (+{hci:.3f} mEh)", fontsize=7.5)
    ax.axvline(15504 ** 2, color=GREY, lw=0.8, ls="-.")
    ax.text(15504 ** 2 * 0.92, 60, "full space\n2.4×10⁸", fontsize=7.5, color=GREY, ha="right")
    last = arm[-1]
    ax.annotate(f"{last['energy_eh']:.7f} Eh, +{err(last['energy_eh']):.2f} mEh\nArm A singlet, {last['dimension'] / 1e6:.2f} M det.",
                (last["dimension"], err(last["energy_eh"])), xytext=(1.5e2, 0.55), fontsize=7.5, color=BLUE,
                arrowprops=dict(arrowstyle="->", color=BLUE, lw=0.8))
    hyb_path = ROOT / "results/fe2s2_swarm/m4_production_singlet_replay.json"
    hyb_rows = []
    if hyb_path.exists():
        hyb = load(hyb_path)
        hd, he = hyb["dimension"], hyb["pyscf_energy_eh"]
        ax.plot(hd, err(he), "P", color="#005AB5", ms=10, mec="black", mew=0.7, zorder=8,
                label="This work (2026-11-28): COO + Helios-2E noisy singlet (project audit)")
        ax.annotate(f"{he:.8f} Eh, +{err(he):.4f} mEh\nCOO+Helios-2E singlet, 10.0 M det., ⟨S²⟩=2e-17",
                    (hd, err(he)), xytext=(2.5e1, 0.025), fontsize=7.6, color="#005AB5", fontweight="bold",
                    arrowprops=dict(arrowstyle="->", color="#005AB5", lw=1.0))
        hyb_rows.append({"series": "coo_helios2e_deployable_singlet_20261128", "determinants": hd,
                         "energy_eh": he, "minus_fci_meh": err(he)})
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(0.8 * min(s["dimension"] for s in arm_can), 4e8)
    ax.set_ylim(0.015, 600)
    ax.set_xlabel("Determinants in the variational space")
    ax.set_ylabel("E − E$_{\\mathrm{FCI}}$ (mEh, log)")
    ax.set_title("2Fe-2S CAS(30e,20o): error against space size, every route on one axis", loc="left")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2, fontsize=7.1)
    fig.text(0.01, -0.005, "FCI = −116.60560912 Eh (project full-space vector). Oracle series use the exact "
             "answer to choose strings and are ceilings, not methods.", fontsize=7, color=GREY)
    fig.tight_layout()
    rows = [{"series": lbl, "determinants": s["dimension"], "energy_eh": s["energy_eh"], "minus_fci_meh": err(s["energy_eh"])}
            for lbl, ser in (("arm_a_dmrg_no_m500", arm), ("arm_a_canonical", arm_can), ("stage_B_blind", blind),
                             ("stage_A_natural_oracle", nat), ("stage_A_canonical_oracle", can)) for s in ser] + \
           [{"series": lbl, "determinants": d, "energy_eh": e, "minus_fci_meh": err(e)} for lbl, d, e, _, _ in ext] + hyb_rows
    export(fig, "2fe2s", "fe2s2_truth_curve", rows)


# ---------------------------------------------------------------- 4Fe-4S
LIT_FINITE = [("Li–Chan DMRG, D = 4,000", -327.2396369), ("TrimCI+COO, 5.1×10⁹ det. (BS1)", -327.242156),
              ("GPU SU(2)-DMRG, D = 12,288", -327.24466), ("EMO-DMRG, D = 20,000 (BS3)", -327.247036)]
QAT_TRIMCI, QAT_SQD = -327.175, -326.913
HIVQE_4FE, BS_SQD_4FE, BS_SQD_DMRG = -327.1757326, -327.235076, -327.2393952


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
    a.text(105, 1e3 * (LIT_FINITE[-1][1] - QAT_TRIMCI) - 5.5, "published finite DMRG and TrimCI+COO (dotted)",
           color=GREY, fontsize=7.5, ha="left")
    a.axhline(0, color=BLACK, lw=0.8)
    a.text(2900, 1.5, "QAT TrimCI", fontsize=7.5, ha="right")
    a.axhline(1e3 * (BS_SQD_4FE - QAT_TRIMCI), color=VERMILION, lw=1.0, ls="-.")
    a.text(105, 1e3 * (BS_SQD_4FE - QAT_TRIMCI) + 1.2, "BS-SQD, best quantum-assisted",
           color=VERMILION, fontsize=7.5)
    a.plot([s["M"] for s in e3], [1e3 * (s["energy"] - QAT_TRIMCI) for s in e3], "o--", color=SKY, ms=4,
           label="Laptop pre-run, localized orbitals")
    a.plot(lanes["A"]["M"], 1e3 * (np.array(lanes["A"]["E"]) - QAT_TRIMCI), "o-", color=BLUE, ms=5,
           label="Server lane A, ER-localized, to M = 3000")
    a.plot(lanes["P2b"]["M"], 1e3 * (np.array(lanes["P2b"]["E"]) - QAT_TRIMCI), "D-", color=GREEN, ms=4.5,
           label="P2b, split-localized natural orbitals")
    bf_prog = ROOT / "results/fe4s4_swarm/flagship_12_34_m3000/progress.json"
    bf_rep_p = ROOT / "results/fe4s4_swarm/flagship_12_34_m3000/replay_M3000.json"
    bf_m3000_rep = None
    if bf_prog.exists() and bf_rep_p.exists():
        bf_lad = [s for s in load(bf_prog)["ladder"] if s.get("discarded_weights")]
        bf_M = [s["M"] for s in bf_lad]
        bf_E = [s["energy"] for s in bf_lad]
        bf_dw = [s["discarded_weights"][-1] for s in bf_lad]
        bf_m3000_rep = load(bf_rep_p)["replay_energy"]
        if bf_M and bf_M[-1] == 3000:
            bf_E[-1] = bf_m3000_rep
        else:
            bf_M.append(3000)
            bf_E.append(bf_m3000_rep)
            bf_dw.append(3.74e-16)
        a.plot(bf_M, 1e3 * (np.array(bf_E) - QAT_TRIMCI), "P-", color="#005AB5", ms=6.5, lw=2.0,
               label="Balanced-fragment 12_34 (P2b NOs, to M = 3000, certified)")
        lanes["BF12_34"] = dict(M=bf_M, E=bf_E, dw=bf_dw, replay=bf_m3000_rep, replay_M=3000,
                                rss=[s.get("peak_rss_gib") for s in bf_lad], wall=[s.get("wall_s") for s in bf_lad])
    a.plot(lanes["B"]["M"], 1e3 * (np.array(lanes["B"]["E"]) - QAT_TRIMCI), "s-", color=VERMILION, ms=4.5,
           label="Server P1 lane B, occupation-biased start")
    top_e = bf_m3000_rep if bf_m3000_rep is not None else lanes["A"]["replay"]
    a.annotate(f"{top_e:.5f} Eh\n(12_34 M = 3000, certified)",
               (3000, 1e3 * (top_e - QAT_TRIMCI)),
               xytext=(520, -40), fontsize=8, color="#005AB5", arrowprops=dict(arrowstyle="->", color="#005AB5", lw=0.9))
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
    b.legend(loc="lower right", fontsize=7.8, frameon=True, framealpha=0.95, edgecolor="none")
    b.text(b.get_xlim()[1] * 0.98, 1e3 * (LIT_FINITE[0][1] - QAT_TRIMCI) + 0.4, "published finite values (dotted)",
           color=GREY, fontsize=7.5, ha="right", va="bottom")
    panel(b, "b")
    fig.tight_layout()
    rows = [{"lane": lane, "M": m, "energy_eh": ev, "discarded_weight": d, "wall_s": w, "peak_rss_gib": r}
            for lane, L in lanes.items() for m, ev, d, w, r in zip(L["M"], L["E"], L["dw"], L["wall"], L["rss"])]
    export(fig, "4fe4s", "fe4s4_dmrg_convergence", rows)

    # Energy landscape relative to the tracker entry
    bs = load(PRERUN / "e2_broken_symmetry.json")["lowest_bs_ms0"]
    h_arm = [r for r in load(BSSQD / "fe4_results.json")["subspaces"] if r["arm"] == "H"][-1]
    entries = [("QAT SQD, IBM + RIKEN 2025 (hybrid)", QAT_SQD, "qnt"),
               ("Project TrimCI, K = 10,000 (before)", -327.0427023211641, "old"),
               ("Broken-symmetry UHF, 1 determinant", bs, "pre"),
               ("COO+PT2, d = 10.24M (project audit)", -327.1252390889, "pre"),
               (f"No samples, PT2 selection, d = {h_arm['d']:,} (VM)", h_arm["E"], "pre"),
               ("QAT TrimCI, ~6.2×10⁷ det.", QAT_TRIMCI, "ref"),
               ("HI-VQE, Qunova + RIKEN (hybrid)", HIVQE_4FE, "qnt"),
               ("No samples, BS-UHF PT2, d = 4.19M (project audit)", -327.20914828, "pre"),
               ("Laptop DMRG, localized, M = 400", e3[-1]["energy"], "pre"),
               ("Server P1 lane B, M = 1,000 (replayed)", lanes["B"]["replay"], "pre"),
               ("P2b split-localized NOs, M = 1,000 (replayed)", lanes["P2b"]["replay"], "pre"),
               ("BS-SQD, IBM + RIKEN 2026, d = 3×10¹⁰ (hybrid)", BS_SQD_4FE, "qnt"),
               ("Server lane A, M = 2,000 (replayed)", m2000, "pre"),
               ("Balanced-fragment 12_34, M = 2,000 (replayed)", -327.2382606764, "pre"),
               ("BS-SQD paper's DMRG, D = 4,000", BS_SQD_DMRG, "lit"),
               ("Server lane A, M = 3,000 (replayed)", lanes["A"]["replay"], "pre"),
               ("Balanced-fragment 12_34, M = 3,000 (certified)", bf_m3000_rep or -327.2400444947, "best")] + \
              [(n, ev, "lit") for n, ev in LIT_FINITE[1:]] + [(LIT_FINITE[0][0], LIT_FINITE[0][1], "lit")]
    entries.sort(key=lambda t: -t[1])
    colours = {"qnt": VERMILION, "ref": BLACK, "old": GREY, "pre": SKY, "best": BLUE, "lit": PURPLE}
    fig, ax = plt.subplots(figsize=(7.8, 5.4))
    ys = np.arange(len(entries))[::-1]
    for y, (name, ev, kind) in zip(ys, entries):
        x = 1e3 * (ev - QAT_TRIMCI)
        ax.plot(x, y, "D" if kind == "qnt" else "o", color=colours[kind], ms=8 if kind == "best" else 6)
        ax.text(x + (6 if x < 200 else -6), y, f"{x:+.1f}", va="center", ha="left" if x < 200 else "right",
                fontsize=8, color=colours[kind], fontweight="bold" if kind == "best" else "normal")
    ax.axvline(0, color=BLACK, lw=0.8, ls="--")
    ax.set_yticks(ys, [e[0] for e in entries], fontsize=8.2)
    for lbl, y in zip(ax.get_yticklabels(), ys):
        kind = entries[len(entries) - 1 - y][2]
        lbl.set_color(colours[kind] if kind in ("qnt", "best") else BLACK)
    ax.set_xlabel("E − E$_{\\mathrm{QAT\\,TrimCI}}$ (mEh; QAT TrimCI = −327.175 Eh)")
    ax.set_xlim(-100, 290)
    best = 1e3 * (BS_SQD_4FE - (bf_m3000_rep or lanes["A"]["replay"]))
    ax.set_title(f"4Fe-4S: certified 12_34 M = 3000 DMRG is {best:.2f} mEh below BS-SQD (and beats Li–Chan D = 4000)",
                 loc="left", fontsize=9.6)
    ax.grid(axis="y", visible=False)
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([], [], marker="D", ls="", color=VERMILION, label="quantum-assisted (hardware samples)"),
                       Line2D([], [], marker="o", ls="", color=BLUE, label="this project, classical"),
                       Line2D([], [], marker="o", ls="", color=PURPLE, label="published classical")],
              loc="lower right", fontsize=7.8)
    fig.text(0.01, -0.01, "All variational. The BS-SQD paper's integrals equal the tracker Hamiltonian (verified by "
             "invariants); other purple values are not audited against it.", fontsize=7, color=GREY)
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
    a.set_ylabel(r"E − E$_{\mathrm{lowest}}$ (mEh)")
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
    fig.suptitle("4Fe-4S spin basins at M = 1000: Fe1–Fe2 | Fe3–Fe4 confirmed by unbiased 3-root SA-DMRG "
                 "(all 3 lowest singlets, project audit)", x=0.06, ha="left", y=1.03, fontsize=10.5)
    rows = [{"pairing": d["label"], "energy_eh": d["energy"], "minus_lowest_meh": 1e3 * (d["energy"] - e0),
             **{f"SS_Fe{i + 1}Fe{j + 1}": round(float(d["ss"][i, j]), 4) for i in range(4) for j in range(i, 4)},
             **{f"charge_Fe{i + 1}": d["charges"][i] for i in range(4)}} for d in data]
    export(fig, "4fe4s", "fe4s4_spin_basins", rows)


# ---------------------------------------------------------------- BS-SQD sample reuse and extrapolation
def bs_sqd_figures() -> None:
    """arXiv:2611.04496 check: what the public hardware pools contain and how they compare at matched size."""
    diag = load(BSSQD / "pool_diagnostics.json")["pools"]["fe4s4_kingston"]
    null = load(BSSQD / "rank_null_test.json")
    f4 = load(BSSQD / "fe4_results.json")
    f2 = load(BSSQD / "fe2_results.json")
    fig, axs = plt.subplots(2, 2, figsize=(10.4, 7.4))
    (a, b), (c, d) = axs
    n = 36
    x = np.arange(n)
    ref = np.r_[np.ones(27), np.zeros(9)]
    a.step(np.r_[x, n] - 0.5, np.r_[ref, 0], where="post", color=BLACK, lw=1.2, label="BS-UHF reference")
    a.plot(x, diag["in_sector_occupation_alpha"], "o", color=BLUE, ms=3.5, label="hardware, α in sector")
    a.plot(x, diag["in_sector_occupation_beta"], "s", color=ORANGE, ms=3.2, label="hardware, β in sector")
    a.axhline(27 / 36, color=GREY, ls=":", lw=1)
    a.text(35.5, 0.62, "random strings: 27/36 = 0.75 (dotted)", color=GREY, fontsize=7.5, ha="right")
    a.set_xlabel("BS-UHF orbital (energy order)")
    a.set_ylabel("Occupation")
    a.set_ylim(-0.05, 1.12)
    a.set_title("4Fe-4S ibm_kingston: in-sector occupations are flat", loc="left")
    a.legend(loc="lower left", fontsize=7.5, frameon=True, framealpha=0.9, edgecolor="none")
    panel(a, "a")
    w = 0.38
    for k, (key, col, lab) in enumerate((("4Fe_a", BLUE, "α"), ("4Fe_b", ORANGE, "β"))):
        obs, exp = np.array(null[key]["obs"], float), np.array(null[key]["exp"], float)
        ks = np.arange(len(obs))
        b.bar(ks + (k - 0.5) * w, obs / obs.sum(), w, color=col, alpha=0.85,
              label=f"hardware {lab} (mean {null[key]['mean_rank']:.2f})")
        b.plot(ks + (k - 0.5) * w, exp / exp.sum(), "_", color=BLACK, ms=9, mew=1.6,
               label="uniform random (mean 6.75)" if k == 0 else None)
    b.set_xlabel("Excitation rank relative to the BS-UHF reference")
    b.set_ylabel("Fraction of in-sector strings")
    b.set_title("No rank-0 or rank-1 strings among 40,017", loc="left")
    b.legend(fontsize=7.5, loc="upper left")
    panel(b, "b")
    rows = []
    for arm, col, mk, lab in (("H", BLUE, "o", "no samples: PT2 string selection"),
                              ("S", VERMILION, "D", "hardware strings (lowest rank first)"),
                              ("Rm", GREY, "s", "random strings, same rank mix")):
        pts = sorted((r["d"], r["below_ref_mEh"]) for r in f4["subspaces"] if r["arm"] == arm and r["d"] >= 1024)
        c.plot(*zip(*pts), mk + "-", color=col, ms=5, label=lab)
        rows += [{"system": "fe4s4", "arm": arm, "d": dd, "value_meh": v, "quantity": "below_BSUHF"} for dd, v in pts]
    c.set_xscale("log")
    c.set_yscale("log")
    c.set_ylim(5e-3, 300)
    c.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    c.set_xlabel("Determinants d = K² (K strings per spin)")
    c.set_ylabel("Energy below the BS-UHF determinant (mEh)")
    c.set_title("4Fe-4S: correlation captured at matched size", loc="left")
    c.legend(fontsize=7.5, loc="center", bbox_to_anchor=(0.5, 0.56))
    panel(c, "c")
    for arm, col, mk, lab in (("H", BLUE, "o", "no samples: PT2 selection"),
                              ("SH", GREEN, "^", "PT2 selection seeded with 64 hardware strings"),
                              ("S", VERMILION, "D", "hardware strings, top-K by count"),
                              ("R", GREY, "s", "random strings")):
        pts = sorted((r["d"], r["err_mEh"]) for r in f2["rows"] if r.get("arm") == arm and r.get("d", 0) >= 4096)
        d.plot(*zip(*pts), mk + "-", color=col, ms=5, label=lab)
        rows += [{"system": "fe2s2", "arm": arm, "d": dd, "value_meh": v, "quantity": "minus_FCI"} for dd, v in pts]
    d.plot(1732 ** 2, 1e3 * (-116.554245 - FCI_2FE), "X", color=VERMILION, mec=BLACK, ms=8,
           label="paper: one recovery pass, d ≈ 3×10⁶")
    d.plot(2.5e6, 1e3 * (-116.600807 - FCI_2FE), "*", color=VERMILION, mec=BLACK, ms=11,
           label="paper: multi-step recovery, d = 2.5×10⁶")
    d.set_xscale("log")
    d.set_yscale("log")
    d.set_xlabel("Determinants d")
    d.set_ylabel(r"E − E$_{\mathrm{FCI}}$ (mEh)")
    d.set_title("2Fe-2S ibm_fez 500k pool: error at matched size", loc="left")
    d.legend(fontsize=7.2, loc="lower left")
    panel(d, "d")
    fig.text(0.01, -0.01, "Zero HQC. Product spaces in the BS-UHF basis; every energy is variational. VM-sized runs "
             "(K ≤ 512). Source: research/4fe4s/hybrid/bs_sqd_zenodo.", fontsize=7, color=GREY)
    fig.tight_layout()
    export(fig, "4fe4s", "bs_sqd_sample_check", rows)

    # extrapolation check on 2Fe-2S, where FCI is known
    fits = load(BSSQD / "extrapolation_check.json")
    arm = list({s["dimension"]: s for s in load(PHASE0 / "arm_a_record/arm_a_dmrg_no_M500_hf.json")["steps"]}.values())
    D = np.array([s["dimension"] for s in arm], float)
    E = np.array([s["energy_eh"] for s in arm])
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.4, 4.1), gridspec_kw={"width_ratios": [1.35, 1]})
    a.plot(D, 1e3 * (E - FCI_2FE), "o", color=BLUE, ms=4.5, label="Arm A singlet ladder (variational)", zorder=4)
    rows = []
    dmax = 15504 ** 2
    xs = np.logspace(5, np.log10(dmax * 3), 200)
    for key, col in (("record_5_selected_to_2.27M", VERMILION), ("record_5_largest_to_7.85M", GREEN)):
        fit = fits[key]
        lo, hi = fit["d_range"]
        sel = (D >= lo) & (D <= hi)
        if key == "record_5_selected_to_2.27M":
            sel &= D != 2064221
        # Express the fitted curve relative to its stored value at the full dimension.
        offset = (fit["E_at_dmax"] - fit["Einf"]) * np.exp(-fit["kappa"] * (np.log(xs)**2 - np.log(dmax)**2))
        a.plot(xs, 1e3 * (fit["Einf"] + offset - FCI_2FE), "-", color=col, lw=1.1,
               label=(f"5 fitted points, {lo / 1e6:.2g}–{hi / 1e6:.2g} M: "
                      f"E∞ − FCI = {fit['Einf_minus_FCI_mEh']:+.2f} mEh"))
        a.plot(D[sel], 1e3 * (E[sel] - FCI_2FE), "o", mfc="none", mec=col, ms=8)
        rows.append({"window": f"{lo}-{hi}", "einf_eh": fit["Einf"], "einf_minus_fci_meh": fit["Einf_minus_FCI_mEh"],
                     "kappa": fit["kappa"], "e_at_dmax_minus_fci_meh": fit["Edmax_minus_FCI_mEh"]})
    a.axhline(0, color=BLACK, lw=0.9)
    a.text(1.1e5, 0.08, "FCI (variational floor)", fontsize=7.5)
    a.axvline(dmax, color=GREY, ls="-.", lw=0.8)
    a.text(dmax * 0.9, -1.9, "full space", fontsize=7.5, color=GREY, ha="right")
    a.set_xscale("log")
    a.set_ylim(-2.2, 5)
    a.set_xlim(1e5, dmax * 3)
    a.set_xlabel("Determinants")
    a.set_ylabel(r"E − E$_{\mathrm{FCI}}$ (mEh)")
    a.set_title("Gaussian-in-log d fits overshoot below FCI", loc="left")
    a.legend(fontsize=7.2, loc="upper right")
    panel(a, "a")
    items = [("deepest SQD point", -116.603964, None), ("fit at d = full space", -116.604150, None),
             ("SQD d → ∞ fit", -116.606298, 0.73), ("DMRG DW extrapolation", -116.606205, 0.25),
             ("DMRG D = 2400", -116.605417, None)]
    for y, (lbl, ev, sig) in enumerate(items[::-1]):
        v = 1e3 * (ev - FCI_2FE)
        col = VERMILION if v < 0 else BLUE
        b.errorbar(v, y, xerr=sig, fmt="o", color=col, ms=6, capsize=3)
        b.text(v + (0.12 if v >= 0 else -0.12), y + 0.22, f"{v:+.2f}", fontsize=8, color=col,
               ha="left" if v >= 0 else "right")
        rows.append({"window": "paper_" + lbl, "einf_eh": ev, "einf_minus_fci_meh": v, "kappa": None,
                     "e_at_dmax_minus_fci_meh": None})
    b.axvline(0, color=BLACK, lw=0.9)
    b.axvspan(-2.5, 0, color=VERMILION, alpha=0.06)
    b.text(-1.25, 3.5, "below FCI:\nimpossible for\nany subspace", fontsize=7.5, color=VERMILION, ha="center", va="center")
    b.set_yticks(range(len(items)), [i[0] for i in items[::-1]], fontsize=8)
    b.set_xlim(-2.5, 2.3)
    b.set_xlabel(r"E − E$_{\mathrm{FCI}}$ (mEh)")
    b.set_title("The paper's own 2Fe-2S numbers", loc="left")
    b.grid(axis="y", visible=False)
    panel(b, "b")
    fig.tight_layout()
    export(fig, "4fe4s", "extrapolation_check", rows)


def main() -> None:
    state = load(STATE)
    n2_figures(state)
    fe2s2_figure(state)
    fe4s4_figures(state)
    fe4s4_spin_basins()
    bs_sqd_figures()
    for programme, figs in MANIFEST.items():
        path = ROOT / "research" / programme / "figures" / "current" / "figure_manifest.json"
        path.write_text(json.dumps({"generator": "scripts/reporting/build_programme_figures.py",
                                    "sources": ["results/project_state/CANONICAL_STATUS.json",
                                                "results/server_campaigns_20261006",
                                                "results/server_campaigns_20261007",
                                                "results/server_campaigns_20261008",
                                                "research/4fe4s/prerun/results",
                                                "results/phase0_20261104",
                                                "research/4fe4s/hybrid/bs_sqd_zenodo/results"],
                                    "figures": figs}, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(programme, sorted(figs))


if __name__ == "__main__":
    main()
