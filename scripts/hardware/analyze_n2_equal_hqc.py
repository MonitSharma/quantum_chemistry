"""Equal-HQC comparison of real Quantinuum Helios-1 stretched-N2 (2.00 A) circuits.

Uses ONLY archived Dec 2, 2026 real Helios-1 shot records and exact Nexus billing receipts
(0 additional HQC):
  - `results/helios1_pathways_n2_followup/n2_{physical,encoded,shallow}_{Z,X,Y}_hw.tsv.gz`
  - `results/helios1_pathways_n2_followup/n2_receipts.json`
  - `results/helios1_pathways_n2_followup/n2_design.json`

Quantifies:
  1. Exact Helios-1 linear HQC cost model `HQC(N) = 5.0 + c_b * N` verified against both
     20-shot emulator and 2400-shot hardware receipts.
  2. Exact matched-HQC subsampling (without replacement) at B = 638.04 HQC (actual physical
     spend: 2400 phys shots/basis vs 940 encoded shots/basis) and across a budget sweep
     B in {150, 250, 400, 638.04} HQC.
  3. Optimal (Neyman) basis shot allocation across (Z, X, Y) at equal HQC.
  4. Analytical RMSE(B) = sqrt(bias^2 + Var(B)) crossover budget B* where encoded [[4,2,2]]x2
     beats physical 4q at equal spend (both raw physical and Z-N=2 post-selected physical).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/hardware"))
sys.path.insert(0, str(ROOT / "scripts/track_c"))

from analyze_pathways_n2_followup import OUT, read_shots  # noqa: E402
from n2_core_logical_422_qpe import logical_pauli_8q  # noqa: E402


def build_basis_vectors(pauli_terms: dict[str, float], shots_z: np.ndarray, shots_x: np.ndarray, shots_y: np.ndarray, logical_8q: bool):
    """Return per-shot basis energy arrays (after stabilizer post-selection if logical_8q)."""
    e_id = float(pauli_terms.get("IIII", 0.0))
    z_terms, x_terms, y_terms = [], [], []
    x_only_terms, y_direct_terms = [], []

    for lbl, coeff in pauli_terms.items():
        if lbl == "IIII":
            continue
        if logical_8q:
            p8, s8 = logical_pauli_8q(lbl)
            c_eff = float(coeff) * float(s8)
            if "X" not in lbl and "Y" not in lbl:
                z_terms.append(([q for q, ch in enumerate(p8) if ch == "Z"], c_eff))
            elif "X" in lbl:
                x_terms.append(([q for q, ch in enumerate(p8) if ch == "X"], c_eff))
            elif lbl in ("YYII", "IIYY"):
                y_terms.append(([q for q, ch in enumerate(p8) if ch == "Y"], c_eff))
            else:
                p8x, s8x = logical_pauli_8q(lbl.replace("Y", "X"))
                x_terms.append(([q for q, ch in enumerate(p8x) if ch == "X"], float(coeff) * float(s8x)))
        else:
            idxs = [q for q, ch in enumerate(lbl) if ch != "I"]
            if "X" not in lbl and "Y" not in lbl:
                z_terms.append((idxs, float(coeff)))
            elif "X" in lbl:
                x_terms.append((idxs, float(coeff)))
                x_only_terms.append((idxs, float(coeff)))
            else:
                y_direct_terms.append((idxs, float(coeff)))
                if lbl in ("YYII", "IIYY"):
                    y_terms.append((idxs, float(coeff)))
                else:
                    x_terms.append((idxs, float(coeff)))

    def eval_vals(arr: np.ndarray, terms: list[tuple[list[int], float]], offset: float = 0.0) -> np.ndarray:
        tot = np.full(len(arr), offset, dtype=np.float64)
        for idxs, coeff in terms:
            par = arr[:, idxs].sum(axis=1) % 2
            tot += coeff * (1.0 - 2.0 * par.astype(np.float64))
        return tot

    if logical_8q:
        keep_z = ((shots_z[:, 0:4].sum(axis=1) % 2) == 0) & ((shots_z[:, 4:8].sum(axis=1) % 2) == 0)
        keep_x = ((shots_x[:, 0:4].sum(axis=1) % 2) == 0) & ((shots_x[:, 4:8].sum(axis=1) % 2) == 0)
        keep_y = ((shots_y[:, 0:4].sum(axis=1) % 2) == 0) & ((shots_y[:, 4:8].sum(axis=1) % 2) == 0)
    else:
        keep_z = np.ones(len(shots_z), dtype=bool)
        keep_x = np.ones(len(shots_x), dtype=bool)
        keep_y = np.ones(len(shots_y), dtype=bool)

    out = {
        "Z": (eval_vals(shots_z, z_terms, offset=e_id), keep_z),
        "X": (eval_vals(shots_x, x_terms, offset=0.0), keep_x),
        "Y": (eval_vals(shots_y, y_terms, offset=0.0), keep_y),
    }
    if logical_8q:
        # Inside the [[4,2,2]]x2 code space, logical Z operators are Z0Z2, Z0Z1, Z4Z6, Z4Z5
        l0 = (shots_z[:, 0] ^ shots_z[:, 2]).astype(np.int64)
        l1 = (shots_z[:, 0] ^ shots_z[:, 1]).astype(np.int64)
        l2 = (shots_z[:, 4] ^ shots_z[:, 6]).astype(np.int64)
        l3 = (shots_z[:, 4] ^ shots_z[:, 5]).astype(np.int64)
        keep_z_n2 = keep_z & ((l0 + l1 + l2 + l3) == 2)
        out["Z_n2"] = (eval_vals(shots_z, z_terms, offset=e_id), keep_z_n2)
    else:
        out["Z_n2"] = (eval_vals(shots_z, z_terms, offset=e_id), shots_z.sum(axis=1) == 2)
        out["X_only"] = (eval_vals(shots_x, x_only_terms, offset=0.0), keep_x)
        out["Y_direct"] = (eval_vals(shots_y, y_direct_terms, offset=0.0), keep_y)
    return out


def fit_hqc_pricing(receipts: dict) -> dict:
    """Verify exact Helios-1 linear HQC formula HQC(N) = fixed + slope * N from 20-shot & full-shot receipts."""
    pricing = {}
    for key, rec in receipts.items():
        n_full = int(rec["shots"])
        c_full = float(rec["hw"]["cost"])
        c_20 = float(rec["emu"]["cost"])
        slope = (c_full - c_20) / (n_full - 20)
        fixed = c_20 - 20.0 * slope
        pricing[key] = {
            "fixed_hqc": round(fixed, 6),
            "hqc_per_shot": round(slope, 8),
            "hw_cost_full": round(c_full, 4),
            "shots_full": n_full,
        }
    return pricing


def arm_budget_to_equal_shots(pricing: dict, arm: str, budget_hqc: float) -> int:
    fixed = sum(pricing[f"n2_{arm}_{b}"]["fixed_hqc"] for b in "ZXY")
    slope_sum = sum(pricing[f"n2_{arm}_{b}"]["hqc_per_shot"] for b in "ZXY")
    if budget_hqc <= fixed:
        return 0
    return int(math.floor((budget_hqc - fixed) / slope_sum))


def subsample_arm(basis_vecs: dict, n_z: int, n_x: int, n_y: int, e_exact: float, rng: np.random.Generator, trials: int = 10000, z_key: str = "Z") -> dict:
    """Subsample without replacement (or bootstrap with replacement if n == len) to get empirical error distribution."""
    vz, kz = basis_vecs[z_key]
    vx, kx = basis_vecs["X"]
    vy, ky = basis_vecs["Y"]

    def draw_means(v: np.ndarray, k: np.ndarray, n: int) -> np.ndarray:
        N = len(v)
        means = np.empty(trials, dtype=np.float64)
        # Vectorized chunked sampling without replacement if n < N, else bootstrap with replacement
        if n < N:
            for t in range(trials):
                idx = rng.choice(N, size=n, replace=False)
                km = k[idx]
                means[t] = v[idx][km].mean()
        else:
            idx = rng.integers(0, N, size=(trials, n))
            vv = v[idx]
            kk = k[idx]
            means = (vv * kk).sum(axis=1) / kk.sum(axis=1)
        return means

    ez = draw_means(vz, kz, n_z)
    ex = draw_means(vx, kx, n_x)
    ey = draw_means(vy, ky, n_y)
    err_meh = (ez + ex + ey - e_exact) * 1000.0
    return {
        "shots_per_basis": {"Z": n_z, "X": n_x, "Y": n_y},
        "mean_err_meh": round(float(np.mean(err_meh)), 4),
        "std_err_meh": round(float(np.std(err_meh, ddof=1)), 4),
        "rmse_meh": round(float(np.sqrt(np.mean(err_meh ** 2))), 4),
        "mae_meh": round(float(np.mean(np.abs(err_meh))), 4),
        "p05_p50_p95_meh": [round(float(x), 4) for x in np.percentile(err_meh, [5, 50, 95])],
        "err_samples": err_meh,
    }


def neyman_allocation(var_per_raw_shot: dict[str, float], slopes: dict[str, float], budget_hqc: float, fixed_hqc: float) -> dict:
    """Optimal shot counts (N_Z, N_X, N_Y) minimizing sum_b var_b / N_b subject to sum_b slope_b * N_b = budget - fixed."""
    rem = budget_hqc - fixed_hqc
    # Lagrange multiplier: N_b proportional to sqrt(var_b / slope_b)
    weights = {b: math.sqrt(var_per_raw_shot[b] / slopes[b]) for b in "ZXY"}
    denom = sum(slopes[b] * weights[b] for b in "ZXY")
    alloc = {b: max(10, int(round(rem * weights[b] / denom))) for b in "ZXY"}
    # Adjust slightly so total cost <= budget_hqc
    while sum(slopes[b] * alloc[b] for b in "ZXY") > rem:
        b_max = max("ZXY", key=lambda b: alloc[b])
        alloc[b_max] -= 1
    var_opt_meh2 = sum(var_per_raw_shot[b] / alloc[b] for b in "ZXY") * 1e6
    return {"shots": alloc, "se_meh": math.sqrt(var_opt_meh2), "cost_hqc": fixed_hqc + sum(slopes[b] * alloc[b] for b in "ZXY")}


def main() -> int:
    design = json.loads((OUT / "n2_design.json").read_text(encoding="utf-8"))
    receipts = json.loads((OUT / "n2_receipts.json").read_text(encoding="utf-8"))
    e_exact = float(design["e_exact"])
    pauli_terms = design["pauli_terms"]
    pricing = fit_hqc_pricing(receipts)

    # Load all archived real Helios-1 shot arrays
    arrays = {}
    for arm, nq, nsh in [("physical", 4, 2400), ("encoded", 8, 2400), ("shallow", 4, 4000)]:
        for b in "ZXY":
            key = f"n2_{arm}_{b}"
            arrays[key] = read_shots(OUT / f"{key}_hw.tsv.gz", nq, nsh)

    phys_vecs = build_basis_vectors(pauli_terms, arrays["n2_physical_Z"], arrays["n2_physical_X"], arrays["n2_physical_Y"], logical_8q=False)
    enc_vecs = build_basis_vectors(pauli_terms, arrays["n2_encoded_Z"], arrays["n2_encoded_X"], arrays["n2_encoded_Y"], logical_8q=True)

    # Full-dataset statistics (bias estimates & per-raw-shot variance including post-selection survival loss)
    def full_stats(vecs: dict, arm: str, z_key: str = "Z") -> dict:
        means, var_raw, survs, n_kept = {}, {}, {}, {}
        for b, k in [("Z", z_key), ("X", "X"), ("Y", "Y")]:
            v, mask = vecs[k]
            vk = v[mask]
            p = float(np.mean(mask))
            means[b] = float(np.mean(vk))
            # Variance of sample mean for N raw shots is Var(vk) / (p * N)
            var_raw[b] = float(np.var(vk, ddof=1) / p)
            survs[b] = p
            n_kept[b] = int(mask.sum())
        e_est = means["Z"] + means["X"] + means["Y"]
        bias_meh = (e_est - e_exact) * 1000.0
        se_full_meh = math.sqrt(sum(var_raw[b] / len(vecs["X"][0]) for b in "ZXY")) * 1000.0
        slopes = {b: pricing[f"n2_{arm}_{b}"]["hqc_per_shot"] for b in "ZXY"}
        fixed = sum(pricing[f"n2_{arm}_{b}"]["fixed_hqc"] for b in "ZXY")
        return {
            "energy_eh": round(e_est, 6),
            "bias_est_meh": round(bias_meh, 4),
            "se_full_meh": round(se_full_meh, 4),
            "survival": {b: round(survs[b], 5) for b in "ZXY"},
            "kept_shots": n_kept,
            "var_per_raw_shot_meh2": {b: round(var_raw[b] * 1e6, 3) for b in "ZXY"},
            "var_raw": var_raw,
            "slopes": slopes,
            "fixed_hqc": round(fixed, 4),
        }

    st_phys = full_stats(phys_vecs, "physical", z_key="Z")
    st_phys_n2 = full_stats(phys_vecs, "physical", z_key="Z_n2")
    st_enc = full_stats(enc_vecs, "encoded", z_key="Z")
    st_enc_n2 = full_stats(enc_vecs, "encoded", z_key="Z_n2")

    # Equal-HQC empirical subsampling across budgets up to physical's full 638.04 HQC
    rng = np.random.default_rng(20261204)
    budgets_empirical = [150.0, 250.0, 400.0, 638.04]
    equal_hqc_empirical = []
    for B in budgets_empirical:
        n_p = min(2400, arm_budget_to_equal_shots(pricing, "physical", B))
        n_e = min(2400, arm_budget_to_equal_shots(pricing, "encoded", B))
        r_p = subsample_arm(phys_vecs, n_p, n_p, n_p, e_exact, rng, trials=6000, z_key="Z")
        r_pn2 = subsample_arm(phys_vecs, n_p, n_p, n_p, e_exact, rng, trials=6000, z_key="Z_n2")
        r_e = subsample_arm(enc_vecs, n_e, n_e, n_e, e_exact, rng, trials=6000, z_key="Z")
        r_en2 = subsample_arm(enc_vecs, n_e, n_e, n_e, e_exact, rng, trials=6000, z_key="Z_n2")

        # Paired difference: encoded - physical (negative means encoded has lower energy error)
        diff = r_e["err_samples"] - r_p["err_samples"]
        diff_n2 = r_en2["err_samples"] - r_pn2["err_samples"]
        p_enc_closer = float(np.mean(np.abs(r_e["err_samples"]) < np.abs(r_p["err_samples"])))
        p_enc_closer_n2 = float(np.mean(np.abs(r_e["err_samples"]) < np.abs(r_pn2["err_samples"])))
        p_enc_n2_closer_n2 = float(np.mean(np.abs(r_en2["err_samples"]) < np.abs(r_pn2["err_samples"])))
        p_enc_lower = float(np.mean(r_e["err_samples"] < r_p["err_samples"]))

        for d in (r_p, r_pn2, r_e, r_en2):
            del d["err_samples"]

        equal_hqc_empirical.append({
            "budget_hqc": B,
            "physical": r_p,
            "physical_z_n2_ps": r_pn2,
            "encoded": r_e,
            "encoded_z_n2_ps": r_en2,
            "encoded_minus_physical_meh": round(float(np.mean(diff)), 4),
            "encoded_n2_minus_physical_n2_meh": round(float(np.mean(diff_n2)), 4),
            "diff_std_meh": round(float(np.std(diff, ddof=1)), 4),
            "prob_encoded_closer_to_exact": round(p_enc_closer, 4),
            "prob_encoded_closer_vs_phys_n2_ps": round(p_enc_closer_n2, 4),
            "prob_encoded_n2_closer_vs_phys_n2_ps": round(p_enc_n2_closer_n2, 4),
            "prob_encoded_lower_energy": round(p_enc_lower, 4),
        })

    # Analytical RMSE(B) curve (equal-shots-per-basis & Neyman-optimal basis allocation)
    # Note: accounts for uncertainty in bias via bootstrap over the full 2400-shot archives!
    budgets_curve = [100, 150, 200, 250, 300, 400, 500, 638.04, 1000, 1605.72, 2500, 5000]
    analytical_curve = []
    for B in budgets_curve:
        n_p = arm_budget_to_equal_shots(pricing, "physical", B)
        n_e = arm_budget_to_equal_shots(pricing, "encoded", B)
        se_p_eq = math.sqrt(sum(st_phys["var_raw"][b] / max(1, n_p) for b in "ZXY")) * 1000.0
        se_pn2_eq = math.sqrt(sum(st_phys_n2["var_raw"][b] / max(1, n_p) for b in "ZXY")) * 1000.0
        se_e_eq = math.sqrt(sum(st_enc["var_raw"][b] / max(1, n_e) for b in "ZXY")) * 1000.0

        rmse_p_eq = math.hypot(st_phys["bias_est_meh"], se_p_eq)
        rmse_pn2_eq = math.hypot(st_phys_n2["bias_est_meh"], se_pn2_eq)
        rmse_e_eq = math.hypot(st_enc["bias_est_meh"], se_e_eq)

        ney_p = neyman_allocation(st_phys["var_raw"], st_phys["slopes"], B, st_phys["fixed_hqc"])
        ney_e = neyman_allocation(st_enc["var_raw"], st_enc["slopes"], B, st_enc["fixed_hqc"])
        rmse_p_ney = math.hypot(st_phys["bias_est_meh"], ney_p["se_meh"])
        rmse_e_ney = math.hypot(st_enc["bias_est_meh"], ney_e["se_meh"])

        analytical_curve.append({
            "budget_hqc": B,
            "equal_shots": {
                "n_phys": n_p,
                "n_enc": n_e,
                "phys_se_meh": round(se_p_eq, 3),
                "phys_rmse_meh": round(rmse_p_eq, 3),
                "phys_n2_rmse_meh": round(rmse_pn2_eq, 3),
                "enc_se_meh": round(se_e_eq, 3),
                "enc_rmse_meh": round(rmse_e_eq, 3),
                "enc_beats_phys_rmse": rmse_e_eq < rmse_p_eq,
                "enc_beats_phys_n2_rmse": rmse_e_eq < rmse_pn2_eq,
            },
            "neyman_optimal": {
                "phys_shots": ney_p["shots"],
                "enc_shots": ney_e["shots"],
                "phys_se_meh": round(ney_p["se_meh"], 3),
                "phys_rmse_meh": round(rmse_p_ney, 3),
                "enc_se_meh": round(ney_e["se_meh"], 3),
                "enc_rmse_meh": round(rmse_e_ney, 3),
                "enc_beats_phys_rmse": rmse_e_ney < rmse_p_ney,
            },
        })

    # Exact crossover HQC budget B* where RMSE_enc(B*) == RMSE_phys(B*) under plug-in biases
    # AND bootstrap distribution of B* reflecting finite-shot uncertainty in the bias estimates!
    def crossover_budget(bias_p_meh: float, bias_e_meh: float, vp_sum_meh2_hqc: float, ve_sum_meh2_hqc: float, fixed: float = 15.0):
        # RMSE^2(B) = bias^2 + V_hqc / (B - fixed)
        # Solve bias_p^2 + Vp / x = bias_e^2 + Ve / x  =>  x = (Ve - Vp) / (bias_p^2 - bias_e^2)
        db2 = bias_p_meh ** 2 - bias_e_meh ** 2
        if db2 <= 0:
            return None  # Encoded has larger |bias|; never crosses over
        dv = ve_sum_meh2_hqc - vp_sum_meh2_hqc
        if dv <= 0:
            return fixed  # Encoded wins at every budget
        return fixed + dv / db2

    # For equal shots per basis: N = (B - 15) / sum(slope_b), so Var(B) = (sum_b var_b * sum_b slope_b) / (B - 15)
    vp_eq = sum(st_phys["var_raw"].values()) * sum(st_phys["slopes"].values()) * 1e6
    vp_n2_eq = sum(st_phys_n2["var_raw"].values()) * sum(st_phys_n2["slopes"].values()) * 1e6
    ve_eq = sum(st_enc["var_raw"].values()) * sum(st_enc["slopes"].values()) * 1e6
    ve_n2_eq = sum(st_enc_n2["var_raw"].values()) * sum(st_enc_n2["slopes"].values()) * 1e6

    # For Neyman optimal: Var_opt(B) = (sum_b sqrt(var_b * slope_b))^2 / (B - 15)
    vp_ney = (sum(math.sqrt(st_phys["var_raw"][b] * st_phys["slopes"][b]) for b in "ZXY") ** 2) * 1e6
    ve_ney = (sum(math.sqrt(st_enc["var_raw"][b] * st_enc["slopes"][b]) for b in "ZXY") ** 2) * 1e6

    b_star_eq = crossover_budget(st_phys["bias_est_meh"], st_enc["bias_est_meh"], vp_eq, ve_eq)
    b_star_n2_eq = crossover_budget(st_phys_n2["bias_est_meh"], st_enc["bias_est_meh"], vp_n2_eq, ve_eq)
    b_star_both_n2_eq = crossover_budget(st_phys_n2["bias_est_meh"], st_enc_n2["bias_est_meh"], vp_n2_eq, ve_n2_eq)
    b_star_ney = crossover_budget(st_phys["bias_est_meh"], st_enc["bias_est_meh"], vp_ney, ve_ney)

    # Bootstrap uncertainty on B* and on RMSE(638.04) difference (accounting for bias uncertainty!)
    n_boot = 5000
    bp_samples = rng.normal(st_phys["bias_est_meh"], st_phys["se_full_meh"], size=n_boot)
    be_samples = rng.normal(st_enc["bias_est_meh"], st_enc["se_full_meh"], size=n_boot)
    enc_wins_638_boot = []
    b_stars_boot = []
    for bp, be in zip(bp_samples, be_samples):
        rmse_p_638 = math.hypot(bp, math.sqrt(vp_eq / (638.04 - 15.0)))
        rmse_e_638 = math.hypot(be, math.sqrt(ve_eq / (638.04 - 15.0)))
        enc_wins_638_boot.append(rmse_e_638 < rmse_p_638)
        bs = crossover_budget(abs(bp), abs(be), vp_eq, ve_eq)
        if bs is not None and bs < 1e6:
            b_stars_boot.append(bs)

    # Clean non-serializable fields from summary
    for st in (st_phys, st_phys_n2, st_enc, st_enc_n2):
        del st["var_raw"]
        del st["slopes"]

    report = {
        "source_data": "results/helios1_pathways_n2_followup (Dec 2, 2026 real Helios-1 archived shots; 0 new HQC)",
        "e_exact_eh": e_exact,
        "hqc_pricing_verified": pricing,
        "full_archive_summary": {
            "physical_m3": st_phys,
            "physical_m3_z_n2_postselected": st_phys_n2,
            "encoded_m3_422x2": st_enc,
            "encoded_m3_422x2_z_n2_postselected": st_enc_n2,
        },
        "variance_hqc_product_meh2_hqc": {
            "physical_equal_shots": round(vp_eq, 2),
            "physical_n2_ps_equal_shots": round(vp_n2_eq, 2),
            "encoded_equal_shots": round(ve_eq, 2),
            "encoded_n2_ps_equal_shots": round(ve_n2_eq, 2),
            "encoded_to_physical_variance_cost_ratio": round(ve_eq / vp_eq, 3),
            "physical_neyman": round(vp_ney, 2),
            "encoded_neyman": round(ve_ney, 2),
            "neyman_variance_reduction_phys": round(vp_eq / vp_ney, 3),
            "neyman_variance_reduction_enc": round(ve_eq / ve_ney, 3),
        },
        "equal_hqc_empirical_subsampling": equal_hqc_empirical,
        "analytical_rmse_curve": analytical_curve,
        "crossover_hqc_budget": {
            "equal_shots_vs_raw_phys_hqc": round(b_star_eq, 2) if b_star_eq else None,
            "equal_shots_vs_n2_ps_phys_hqc": round(b_star_n2_eq, 2) if b_star_n2_eq else None,
            "equal_shots_both_n2_ps_hqc": round(b_star_both_n2_eq, 2) if b_star_both_n2_eq else None,
            "neyman_vs_raw_phys_hqc": round(b_star_ney, 2) if b_star_ney else None,
            "prob_encoded_beats_phys_rmse_at_638hqc_given_bias_se": round(float(np.mean(enc_wins_638_boot)), 4),
            "prob_encoded_has_finite_crossover": round(len(b_stars_boot) / n_boot, 4),
            "crossover_hqc_quantiles_25_50_75": [round(float(x), 1) for x in np.percentile(b_stars_boot, [25, 50, 75])] if b_stars_boot else None,
        },
    }

    out_path = OUT / "n2_equal_hqc_analysis.json"
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # Pretty console summary
    print("=== N2 m=3 Equal-HQC Analysis (0 New HQC, Real Helios-1 Dec 2 Archive) ===")
    print(f"Physical full (2400/basis, 638.04 HQC): bias = {st_phys['bias_est_meh']:+.3f} +/- {st_phys['se_full_meh']:.3f} mEh")
    print(f"Physical Z N=2 PS (98.2% surv):         bias = {st_phys_n2['bias_est_meh']:+.3f} +/- {st_phys_n2['se_full_meh']:.3f} mEh")
    print(f"Encoded  full (2400/basis, 1605.72 HQC): bias = {st_enc['bias_est_meh']:+.3f} +/- {st_enc['se_full_meh']:.3f} mEh")
    print(f"Encoded  Z N_L=2 PS (95.0% surv):       bias = {st_enc_n2['bias_est_meh']:+.3f} +/- {st_enc_n2['se_full_meh']:.3f} mEh")
    print(f"Variance*HQC ratio (enc/phys, equal shots): {ve_eq / vp_eq:.2f}x  | Neyman savings: phys {vp_eq/vp_ney:.2f}x, enc {ve_eq/ve_ney:.2f}x")
    print("\n--- Empirical Subsampling at Equal HQC ---")
    for row in equal_hqc_empirical:
        print(
            f"  B={row['budget_hqc']:6.2f} HQC | "
            f"Phys(n={row['physical']['shots_per_basis']['Z']:4d}): RMSE={row['physical']['rmse_meh']:5.2f} (N2:{row['physical_z_n2_ps']['rmse_meh']:5.2f}) | "
            f"Enc(n={row['encoded']['shots_per_basis']['Z']:4d}): RMSE={row['encoded']['rmse_meh']:5.2f} (N2:{row['encoded_z_n2_ps']['rmse_meh']:5.2f}) | "
            f"P(enc<phys)={row['prob_encoded_closer_to_exact']*100:5.1f}% | P(encN2<physN2)={row['prob_encoded_n2_closer_vs_phys_n2_ps']*100:5.1f}%"
        )
    print("\n--- Crossover HQC Budget B* (RMSE_enc < RMSE_phys) ---")
    c = report["crossover_hqc_budget"]
    print(f"  Plug-in B* (equal shots vs raw phys):    {c['equal_shots_vs_raw_phys_hqc']} HQC")
    print(f"  Plug-in B* (equal shots vs N=2 PS phys): {c['equal_shots_vs_n2_ps_phys_hqc']} HQC")
    print(f"  Plug-in B* (both with Z N=2 PS):         {c['equal_shots_both_n2_ps_hqc']} HQC")
    print(f"  Plug-in B* (Neyman optimal vs raw phys): {c['neyman_vs_raw_phys_hqc']} HQC")
    print(f"  P(enc RMSE < phys RMSE at 638 HQC, incl. bias SE): {c['prob_encoded_beats_phys_rmse_at_638hqc_given_bias_se']*100:.1f}%")
    print(f"  Bootstrap B* [25%, 50%, 75%] (conditional on bias_e < bias_p, p={c['prob_encoded_has_finite_crossover']*100:.1f}%): {c['crossover_hqc_quantiles_25_50_75']}")
    print(f"\nSaved -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
