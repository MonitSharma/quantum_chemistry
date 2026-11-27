"""Build publication-grade figures for Milestone 1: BS-SQD full-pool attribution & extrapolation audit.

Reads:
- `results/fe4s4_swarm/bs_sqd_attribution_v1/records.jsonl` (full-pool SMU K=64..2048+ records)
- `results/fe4s4_swarm/bs_sqd_attribution_v1/replay_receipt.json` (fresh-process Rayleigh/S2 replay)
- `research/4fe4s/hybrid/bs_sqd_zenodo/results/extrapolation_check.json`

Produces PNG (300 dpi), SVG, PDF, and CSV in `research/4fe4s/figures/current/`:
- `bs_sqd_fullpool_attribution.{png,svg,pdf,csv}` (4-panel: 4Fe-4S REC vs REC_SHUF vs H, 2Fe-2S REC vs REC_SHUF vs S vs H, exact <S^2> spin contamination across K, and REC vs REC_SHUF iteration trajectory)
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter

BLUE, ORANGE, GREEN, VERMILION, PURPLE, SKY, BLACK, GREY = (
    "#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#000000", "#8C8C8C"
)
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9.5, "axes.titlesize": 10.5, "axes.labelsize": 9.5,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.8,
    "xtick.direction": "out", "ytick.direction": "out", "legend.frameon": False, "legend.fontsize": 8.0,
    "axes.grid": True, "grid.color": "#E6E6E6", "grid.linewidth": 0.6, "lines.linewidth": 1.6,
    "savefig.facecolor": "white", "svg.fonttype": "none", "pdf.fonttype": 42,
})

FCI_2FE = -116.60560912042881
DMRG_4FE = -327.2395754389692
BSUHF_4FE = -327.08091697
BS_SQD_4FE = -327.235076
QAT_TRIMCI = -327.175
HIVQE_4FE = -327.1757326


def panel(ax, letter: str) -> None:
    ax.text(-0.12, 1.04, letter, transform=ax.transAxes, fontsize=11, fontweight="bold", va="bottom")


def load_records(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if "arm" in r and "E" in r:
            rows.append(r)
    return rows


def best_final_iter(rows: list[dict], system: str, arm: str) -> dict[int, list[dict]]:
    """Group final-iteration (iteration==2 or -1) records by K."""
    by_k = defaultdict(list)
    for r in rows:
        if r.get("system") != system or r.get("arm") != arm:
            continue
        it = int(r.get("iteration", -1))
        if arm in ("REC", "REC_SHUF") and it != 2:
            continue
        by_k[int(r["K"])].append(r)
    return dict(sorted(by_k.items()))


def build_figures(records_path: Path, outdir: Path) -> dict:
    rows = load_records(records_path)
    outdir.mkdir(parents=True, exist_ok=True)

    fig, axs = plt.subplots(2, 2, figsize=(11.0, 8.2))
    (ax_a, ax_b), (ax_c, ax_d) = axs

    csv_rows = []

    # Panel (a): 4Fe-4S correlation captured below BS-UHF vs d = K^2
    for arm, col, mk, lab in [
        ("H", BLUE, "o", "Zero-sample PT2 (H)"),
        ("REC", VERMILION, "D", "Hardware recovery (REC, ibm_kingston)"),
        ("REC_SHUF", GREY, "s", "Bit-shuffled noise recovery (REC_SHUF, mean ± sd)"),
    ]:
        grp = best_final_iter(rows, "fe4s4", arm)
        if not grp:
            continue
        ds, ys, yerr = [], [], []
        for K, recs in grp.items():
            if K < 64:
                continue
            vals = [r["below_BSUHF_mEh"] for r in recs]
            ds.append(recs[0]["d"])
            ys.append(float(np.mean(vals)))
            yerr.append(float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0)
            csv_rows.append(dict(
                system="fe4s4", arm=arm, K=K, d=recs[0]["d"], n_seeds=len(vals),
                mean_E=float(np.mean([r["E"] for r in recs])),
                mean_metric_mEh=ys[-1], sd_metric_mEh=yerr[-1],
                mean_S2=float(np.mean([r["S2"] for r in recs])),
                max_resid=float(max(r["resid"] for r in recs)),
            ))
        if any(e > 0 for e in yerr):
            ax_a.errorbar(ds, ys, yerr=yerr, fmt=mk + "-", color=col, ms=5.5, capsize=3, label=lab, zorder=4)
        else:
            ax_a.plot(ds, ys, mk + "-", color=col, ms=5.5, label=lab, zorder=5 if arm == "H" else 4)

    # Reference lines on Panel (a)
    ax_a.axhline((BSUHF_4FE - QAT_TRIMCI) * 1e3, color=BLACK, ls=":", lw=0.9)
    ax_a.text(5e3, (BSUHF_4FE - QAT_TRIMCI) * 1e3 * 1.04, "QAT TrimCI / HI-VQE (225M dets)", fontsize=7.5, color=BLACK)
    ax_a.axhline((BSUHF_4FE - DMRG_4FE) * 1e3, color=PURPLE, ls="--", lw=0.9)
    ax_a.text(5e3, (BSUHF_4FE - DMRG_4FE) * 1e3 * 1.03, "Project DMRG M=3000 (−327.2396 Eh)", fontsize=7.5, color=PURPLE)
    ax_a.set_xscale("log")
    ax_a.set_yscale("log")
    ax_a.set_xlabel("Product-space dimension $d = K^2$ (BS-UHF basis)")
    ax_a.set_ylabel(r"Correlation energy $E_{\mathrm{BS\text{-}UHF}} - E$ (mEh)")
    ax_a.set_title("4Fe–4S (1.77M ibm_kingston pool): REC vs shuffled noise vs PT2", loc="left")
    ax_a.legend(loc="lower right", fontsize=7.6)
    panel(ax_a, "a")

    # Panel (b): 2Fe-2S error above FCI vs d = K^2
    for arm, col, mk, lab in [
        ("H", BLUE, "o", "Zero-sample PT2 (H)"),
        ("REC", VERMILION, "D", "Hardware recovery (REC, ibm_fez 500k)"),
        ("REC_SHUF", GREY, "s", "Bit-shuffled noise recovery (REC_SHUF)"),
        ("S", ORANGE, "^", "Raw in-sector hardware strings (S)"),
    ]:
        grp = best_final_iter(rows, "fe2s2", arm)
        if not grp:
            continue
        ds, ys, yerr = [], [], []
        for K, recs in grp.items():
            if K < 64:
                continue
            vals = [r["err_vs_FCI_mEh"] for r in recs]
            ds.append(recs[0]["d"])
            ys.append(float(np.mean(vals)))
            yerr.append(float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0)
            csv_rows.append(dict(
                system="fe2s2", arm=arm, K=K, d=recs[0]["d"], n_seeds=len(vals),
                mean_E=float(np.mean([r["E"] for r in recs])),
                mean_metric_mEh=ys[-1], sd_metric_mEh=yerr[-1],
                mean_S2=float(np.mean([r["S2"] for r in recs])),
                max_resid=float(max(r["resid"] for r in recs)),
            ))
        if any(e > 0 for e in yerr):
            ax_b.errorbar(ds, ys, yerr=yerr, fmt=mk + "-", color=col, ms=5.5, capsize=3, label=lab)
        else:
            ax_b.plot(ds, ys, mk + "-", color=col, ms=5.5, label=lab)

    ax_b.set_xscale("log")
    ax_b.set_yscale("log")
    ax_b.set_xlabel("Product-space dimension $d = K^2$ (BS-UHF basis)")
    ax_b.set_ylabel(r"$E - E_{\mathrm{FCI}}$ (mEh)")
    ax_b.set_title("2Fe–2S (ibm_fez 500k pool): error above exact FCI", loc="left")
    ax_b.legend(loc="lower left", fontsize=7.6)
    panel(ax_b, "b")

    # Panel (c): Exact UHF <S^2> spin contamination across K for 4Fe-4S
    for arm, col, mk, lab in [
        ("H", BLUE, "o", "4Fe–4S PT2 (H)"),
        ("REC", VERMILION, "D", "4Fe–4S REC (ibm_kingston)"),
        ("REC_SHUF", GREY, "s", "4Fe–4S REC_SHUF (noise)"),
    ]:
        grp = best_final_iter(rows, "fe4s4", arm)
        if not grp:
            continue
        ds, s2s = [], []
        for K, recs in grp.items():
            if K < 64:
                continue
            ds.append(recs[0]["d"])
            s2s.append(float(np.mean([r["S2"] for r in recs])))
        ax_c.plot(ds, s2s, mk + "-", color=col, ms=5.5, label=lab)
    ax_c.axhline(8.877, color=BLACK, ls=":", lw=0.9, label="BS-UHF reference (<S²> = 8.877)")
    ax_c.axhline(0.0, color=GREEN, ls="--", lw=0.9, label="Exact singlet (<S²> = 0, DMRG)")
    ax_c.set_xscale("log")
    ax_c.set_ylim(-0.5, 9.6)
    ax_c.set_xlabel("Product-space dimension $d = K^2$")
    ax_c.set_ylabel(r"Exact spin expectation $\langle \hat{S}^2 \rangle$")
    ax_c.set_title("4Fe–4S spin contamination in BS-UHF spaces", loc="left")
    ax_c.legend(loc="center left", fontsize=7.5)
    panel(ax_c, "c")

    # Panel (d): REC vs REC_SHUF gap (E_REC_SHUF - E_REC in mEh; positive = hardware beats shuffled noise)
    grp_rec = best_final_iter(rows, "fe4s4", "REC")
    grp_shuf = best_final_iter(rows, "fe4s4", "REC_SHUF")
    common_ks = sorted(set(grp_rec) & set(grp_shuf))
    if common_ks:
        ds_g = [grp_rec[k][0]["d"] for k in common_ks]
        gaps = [1e3 * (float(np.mean([r["E"] for r in grp_shuf[k]])) - grp_rec[k][0]["E"]) for k in common_ks]
        errs = [1e3 * (float(np.std([r["E"] for r in grp_shuf[k]], ddof=1)) if len(grp_shuf[k]) > 1 else 0.0) for k in common_ks]
        ax_d.errorbar(ds_g, gaps, yerr=errs, fmt="o-", color=VERMILION, ms=6, capsize=3,
                      label=r"4Fe–4S $E(\mathrm{REC\_SHUF}) - E(\mathrm{REC})$ (>0 favors hw)")
    grp_rec2 = best_final_iter(rows, "fe2s2", "REC")
    grp_shuf2 = best_final_iter(rows, "fe2s2", "REC_SHUF")
    common_ks2 = sorted(set(grp_rec2) & set(grp_shuf2))
    if common_ks2:
        ds_g2 = [grp_rec2[k][0]["d"] for k in common_ks2]
        gaps2 = [1e3 * (float(np.mean([r["E"] for r in grp_shuf2[k]])) - grp_rec2[k][0]["E"]) for k in common_ks2]
        errs2 = [1e3 * (float(np.std([r["E"] for r in grp_shuf2[k]], ddof=1)) if len(grp_shuf2[k]) > 1 else 0.0) for k in common_ks2]
        ax_d.errorbar(ds_g2, gaps2, yerr=errs2, fmt="s--", color=BLUE, ms=5.5, capsize=3,
                      label=r"2Fe–2S $E(\mathrm{REC\_SHUF}) - E(\mathrm{REC})$ (>0 favors hw)")
    ax_d.axhline(0.0, color=BLACK, lw=1.0)
    ax_d.set_xscale("log")
    ax_d.set_ylim(-4.2, 13.8)
    ax_d.set_xlabel("Product-space dimension $d = K^2$")
    ax_d.set_ylabel("Hardware advantage over shuffled noise (mEh)")
    ax_d.set_title("Attribution contrast: hardware minus bit-shuffled recovery", loc="left")
    ax_d.legend(loc="upper right", fontsize=7.5)
    panel(ax_d, "d")

    fig.tight_layout(w_pad=2.2, h_pad=1.8)
    stem = outdir / "bs_sqd_fullpool_attribution"
    for ext in ("png", "svg", "pdf"):
        fig.savefig(f"{stem}.{ext}", dpi=300, bbox_inches="tight")
    plt.close(fig)

    if csv_rows:
        with open(f"{stem}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(csv_rows[0]))
            w.writeheader()
            w.writerows(csv_rows)
    return {"n_csv_rows": len(csv_rows), "stem": str(stem)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", required=True, type=Path)
    ap.add_argument("--outdir", required=True, type=Path)
    args = ap.parse_args()
    info = build_figures(args.records, args.outdir)
    print(json.dumps(info, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
