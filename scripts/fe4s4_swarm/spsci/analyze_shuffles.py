"""Exact statistical analysis of Helios-1 vs 10 matched orbital-frequency-preserving shuffles at 12.0M dets."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

# Fixed published & verified classical reference energies (Eh)
REFS = {
    "ibm_riken_sqd_3e10_E": -327.235076,
    "prosci_ibm_phoenix_3M_E": -327.23341,
    "prosci_ibm_phoenix_3M_EP": -327.23686,
    "ibm_riken_dmrg_D4000_E": -327.239395,
    "our_su2_dmrg_M3000_E": -327.24004449465826,
    "prosci_all_strings_48M_EP": -327.24175,
}


def bootstrap_ci(diffs: np.ndarray, n_boot: int = 20000, seed: int = 20261225, alpha: float = 0.05) -> list[float]:
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(diffs), size=(n_boot, len(diffs)))
    means = diffs[idx].mean(axis=1)
    lo, hi = np.quantile(means, [alpha / 2.0, 1.0 - alpha / 2.0])
    return [float(lo), float(hi)]


def analyze_metric(h_val: float, shuf_vals: np.ndarray, name: str) -> dict:
    diffs = shuf_vals - h_val  # positive => Helios-1 is LOWER (better) than shuffle
    mean_s = float(shuf_vals.mean())
    std_s = float(shuf_vals.std(ddof=1))
    mean_d = float(diffs.mean())
    se_d = float(std_s / np.sqrt(len(shuf_vals)))
    # One-sample z-score of Helios-1 relative to the shuffle distribution (negative => better)
    z_single = float((h_val - mean_s) / std_s) if std_s > 0 else float("-inf")
    # Paired t-like z-score of mean gap (shuf - Helios-1) / SE
    z_mean_gap = float(mean_d / se_d) if se_d > 0 else float("inf")
    n_beaten = int(np.sum(h_val < shuf_vals))
    n_total = len(shuf_vals)
    # Exact one-sided permutation / rank p-value: fraction of (n+1) orderings where Helios-1 is <= as extreme
    rank = int(1 + np.sum(shuf_vals <= h_val))
    p_rank = float(rank / (n_total + 1))
    # Parametric normal one-sided p-value (complementary diagnostic, assumes Gaussian shuffles)
    from math import erfc, sqrt
    p_norm_single = float(0.5 * erfc(-z_single / sqrt(2.0)))
    # Sign test p-value (one-sided, under median = Helios-1)
    from scipy.stats import binomtest, ttest_1samp
    p_sign = float(binomtest(n_beaten, n_total, 0.5, alternative="greater").pvalue)
    t_res = ttest_1samp(diffs, 0.0, alternative="greater")
    ci95 = bootstrap_ci(diffs)
    return dict(
        metric=name,
        helios1_Eh=float(h_val),
        n_shuffles=n_total,
        shuf_mean_Eh=mean_s,
        shuf_std_Eh=std_s,
        shuf_min_Eh=float(shuf_vals.min()),
        shuf_max_Eh=float(shuf_vals.max()),
        gap_mean_mEh=1e3 * mean_d,
        gap_min_mEh=1e3 * float(diffs.min()),
        gap_max_mEh=1e3 * float(diffs.max()),
        gap_std_mEh=1e3 * float(diffs.std(ddof=1)),
        gap_bootstrap_95ci_mEh=[1e3 * ci95[0], 1e3 * ci95[1]],
        helios1_beats_n_of_m=f"{n_beaten}/{n_total}",
        rank_1_is_lowest=rank,
        exact_onesided_rank_p=p_rank,
        z_score_vs_shuf_dist=z_single,
        z_score_mean_gap=z_mean_gap,
        onesided_ttest_t=float(t_res.statistic),
        onesided_ttest_p=float(t_res.pvalue),
        onesided_sign_p=p_sign,
        normal_single_onesided_p=p_norm_single,
    )


def load_state_record(check_json: Path, s2_json: Path | None = None, grow_json: Path | None = None) -> dict:
    d = json.loads(check_json.read_text())
    rec = dict(
        check_json=str(check_json),
        state=d.get("state"),
        state_sha256=d.get("state_sha256"),
        D=d.get("D"),
        E=d.get("E"),
        EP=d.get("EP"),
        w=d.get("w"),
        s2=d.get("s2"),
        n_conf=d.get("n_conf"),
        pairs=d.get("pairs"),
        wall_check_s=d.get("wall_s"),
        dE=d.get("dE"),
        dEP=d.get("dEP"),
        dw=d.get("dw"),
    )
    if s2_json and s2_json.exists():
        s = json.loads(s2_json.read_text())
        rec["s2"] = s.get("s2")
        rec["state_sha256"] = s.get("state_sha256", rec["state_sha256"])
        if rec["w"] is not None and s.get("w") is not None:
            rec["dw_s2check"] = float(rec["w"] - s["w"])
    if grow_json and grow_json.exists():
        g = json.loads(grow_json.read_text())
        rec["grow_E"] = g.get("E")
        rec["wall_grow_s"] = g.get("wall_grow_s")
        rec["f"] = g.get("f")
        rec["f_first"] = g.get("f_first")
        rec["distinct_alpha"] = g.get("distinct_alpha")
        rec["distinct_beta"] = g.get("distinct_beta")
        rec["n_alpha"] = g.get("n_alpha")
        rec["n_beta"] = g.get("n_beta")
        if rec["dE"] is None and rec["E"] is not None and g.get("E") is not None:
            rec["dE"] = float(rec["E"] - g["E"])
    return rec


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--runs", type=Path, default=Path("runs"))
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    runs = a.runs
    v2 = runs / "verify_v2"

    helios = load_state_record(runs / "check12M_helios1.json", v2 / "s2_g12M_helios1.json", runs / "g12M_helios1.json")
    ref_sd = load_state_record(runs / "check12M_refSD.json", v2 / "s2_g12M_refSD.json", runs / "g12M_refSD.json")
    full = load_state_record(runs / "check12M_full.json", v2 / "s2_g12M_full.json", runs / "g12M_full.json")

    shufs = [load_state_record(runs / "check12M_shuffled.json", v2 / "s2_g12M_shuffled.json", runs / "g12M_shuffled.json")]
    shufs[0]["label"] = "shuf0 (seed=20261224, g12M_shuffled)"
    for s in range(1, 5):
        rec = load_state_record(runs / f"check_shuf12M_{s}.json", v2 / f"s2_shuf12M_{s}.json", runs / f"shuf12M_{s}.json")
        rec["label"] = f"shuf{s} (shuf12M_{s})"
        shufs.append(rec)
    for s in range(5, 10):
        ck = v2 / f"check_shuf12M_{s}.json"
        if ck.exists():
            rec = load_state_record(ck, None, runs / f"shuf12M_{s}.json")
            rec["label"] = f"shuf{s} (seed={2026122500 + s}, shuf12M_{s})"
            shufs.append(rec)

    E_shuf = np.array([x["E"] for x in shufs], dtype=float)
    EP_shuf = np.array([x["EP"] for x in shufs], dtype=float)
    w_shuf = np.array([x["w"] for x in shufs], dtype=float)
    s2_shuf = np.array([x["s2"] for x in shufs], dtype=float) if all(x["s2"] is not None for x in shufs) else None

    stats = {
        "E": analyze_metric(helios["E"], E_shuf, "unprojected_E"),
        "EP": analyze_metric(helios["EP"], EP_shuf, "projected_EP"),
    }
    if s2_shuf is not None:
        stats["s2"] = analyze_metric(helios["s2"], s2_shuf, "expectation_S2")
    stats["w_singlet"] = analyze_metric(-helios["w"], -w_shuf, "neg_singlet_weight")

    out = dict(
        D=12000000,
        n_shuffles=len(shufs),
        references=REFS,
        helios1=helios,
        ref_sd=ref_sd,
        all_strings=full,
        shuffles=shufs,
        statistics=stats,
        comparisons_mEh=dict(
            helios1_E_vs_ibm_riken_sqd=1e3 * (helios["E"] - REFS["ibm_riken_sqd_3e10_E"]),
            helios1_EP_vs_prosci_3M=1e3 * (helios["EP"] - REFS["prosci_ibm_phoenix_3M_EP"]),
            helios1_E_vs_refSD=1e3 * (helios["E"] - ref_sd["E"]),
            helios1_EP_vs_refSD=1e3 * (helios["EP"] - ref_sd["EP"]),
            helios1_E_vs_all_strings=1e3 * (helios["E"] - full["E"]),
            helios1_EP_vs_all_strings=1e3 * (helios["EP"] - full["EP"]),
            helios1_EP_vs_ibm_riken_dmrg=1e3 * (helios["EP"] - REFS["ibm_riken_dmrg_D4000_E"]),
            helios1_EP_vs_our_dmrg=1e3 * (helios["EP"] - REFS["our_su2_dmrg_M3000_E"]),
            n_shuffles_beating_ibm_riken_E=int(np.sum(E_shuf < REFS["ibm_riken_sqd_3e10_E"])),
            n_shuffles_beating_prosci_EP=int(np.sum(EP_shuf < REFS["prosci_ibm_phoenix_3M_EP"])),
        ),
    )
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1))
    print(f"Wrote {a.out} (n_shuffles={len(shufs)})")
    for k in ("E", "EP"):
        s = stats[k]
        print(f"  {k}: Helios-1={s['helios1_Eh']:.6f}, shuf mean={s['shuf_mean_Eh']:.6f}±{s['shuf_std_Eh']:.6f}, "
              f"beats {s['helios1_beats_n_of_m']}, rank p={s['exact_onesided_rank_p']:.4f}, "
              f"z={s['z_score_vs_shuf_dist']:.2f}, gap={s['gap_mean_mEh']:.3f} mEh CI95={np.round(s['gap_bootstrap_95ci_mEh'], 3).tolist()}")


if __name__ == "__main__":
    main()
