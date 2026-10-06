#!/usr/bin/env python3
"""Reference-blind stationarity and scaling analysis for Q2b AFQMC runs."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from chemistry.afqmc_bridge.q2b_protocol import can_freeze_protocol, resumed_calibration_ks


def window_summary(times, values, start_tau, width_tau=2.5):
    times = np.asarray(times, float)
    values = np.asarray(values, float)
    bins = []
    lo = float(start_tau)
    while lo < times[-1] + 1e-12:
        mask = (times >= lo - 1e-12) & (times < lo + width_tau - 1e-12)
        x = values[mask]
        if len(x) >= max(5, int(width_tau / max(np.median(np.diff(times)), 1e-12)) // 2):
            corr = autocorrelation_stats(x)
            bins.append({"start_tau": lo, "end_tau": lo + width_tau,
                         "mean_Eh": float(np.mean(x)),
                         "se_iid_Eh": corr["se_Eh"],
                         "tau_int_blocks": corr["tau_int_blocks"],
                         "n_blocks": int(len(x))})
        lo += width_tau
    return bins


def pair_compatible(a, b, tolerance_mEh=1.0):
    combined = math.hypot(a["se_iid_Eh"], b["se_iid_Eh"])
    delta = abs(a["mean_Eh"] - b["mean_Eh"])
    return {"delta_Eh": delta, "combined_se_Eh": combined,
            "limit_Eh": max(tolerance_mEh / 1000.0, 2.0 * combined),
            "compatible": delta <= max(tolerance_mEh / 1000.0, 2.0 * combined)}


def weighted_slope(windows):
    if len(windows) < 3:
        return {"slope_Eh_per_tau": None, "slope_se_Eh_per_tau": None,
                "z_score": None, "compatible_with_zero": False}
    x = np.asarray([(w["start_tau"] + w["end_tau"]) / 2 for w in windows])
    y = np.asarray([w["mean_Eh"] for w in windows])
    se = np.asarray([max(w["se_iid_Eh"], 1e-12) for w in windows])
    X = np.column_stack((np.ones_like(x), x))
    W = 1.0 / (se * se)
    cov = np.linalg.inv(X.T @ (W[:, None] * X))
    beta = cov @ X.T @ (W * y)
    corr = autocorrelation_stats(y - X @ beta)
    inflation = max(1.0, 2.0 * corr["tau_int_blocks"])
    slope, slope_se = float(beta[1]), float(math.sqrt(cov[1, 1] * inflation))
    z = slope / slope_se if slope_se else math.inf
    return {"slope_Eh_per_tau": slope, "slope_se_Eh_per_tau": slope_se,
            "z_score": z, "window_residual_tau_int": corr["tau_int_blocks"],
            "correlation_variance_inflation": inflation,
            "compatible_with_zero": abs(z) <= 2.0}


def autocorrelation_stats(values):
    x = np.asarray(values, float)
    n = len(x)
    if n < 4 or np.var(x) == 0:
        return {"tau_int_blocks": 0.5, "effective_samples": float(n), "se_Eh": 0.0}
    x = x - np.mean(x)
    f = np.fft.rfft(x, n=2*n)
    ac = np.fft.irfft(f * np.conjugate(f))[:n]
    ac /= ac[0]
    tau = 0.5
    for k in range(1, n - 1, 2):
        pair = ac[k] + ac[k + 1]
        if pair <= 0:
            break
        tau += pair
    tau = max(0.5, float(tau))
    ess = max(1.0, n / (2.0 * tau))
    return {"tau_int_blocks": tau, "effective_samples": ess,
            "se_Eh": float(np.std(values, ddof=1) / math.sqrt(ess))}


def analyze_seed(run, candidate_burns=(2.5, 5, 7.5, 10, 12.5), window_tau=2.5):
    e = np.asarray(run["energy_series_Eh"], float)
    dtblock = run["steps_per_block"] * run["dt"]
    # ipie writes one initial estimator at tau=0, excluded from propagation tests.
    e = e[1:]
    times = np.arange(1, len(e) + 1, dtype=float) * dtblock
    candidates = []
    for burn in candidate_burns:
        if burn >= times[-1]:
            continue
        wins = window_summary(times, e, burn, window_tau)
        if len(wins) < 4:
            candidates.append({"burn_tau": burn, "pass": False, "reason": "fewer than 4 late windows (3 adjacent comparisons unavailable)"})
            continue
        adjacent = [pair_compatible(wins[i], wins[i + 1]) for i in range(len(wins) - 1)]
        late = wins[-max(3, math.ceil(len(wins) / 2)):]
        slope = weighted_slope(late)
        early_late = pair_compatible(wins[max(0, len(wins)//2 - 1)], wins[-1])
        running = []
        subset = e[times >= burn]
        cumulative = np.cumsum(subset) / np.arange(1, len(subset) + 1)
        q = max(2, len(cumulative)//4)
        run_delta = float(abs(np.mean(cumulative[-q:]) - np.mean(cumulative[-2*q:-q]))) if len(cumulative) >= 2*q else math.inf
        run_se = autocorrelation_stats(subset)["se_Eh"]
        running_ok = run_delta <= max(0.001, 2 * run_se)
        passed = (all(x["compatible"] for x in adjacent[-3:]) and slope["compatible_with_zero"]
                  and early_late["compatible"] and running_ok)
        stats = autocorrelation_stats(subset)
        candidates.append({"burn_tau": burn, "pass": bool(passed), "windows": wins,
                           "last_three_adjacent": adjacent[-3:], "late_half_slope": slope,
                           "middle_vs_final": early_late, "running_mean_delta_Eh": run_delta,
                           "running_mean_limit_Eh": max(0.001, 2 * run_se),
                           "running_mean_stable": running_ok, "post_burn_mean_Eh": float(np.mean(subset)),
                           "post_burn_iid_se_Eh": float(np.std(subset, ddof=1)/math.sqrt(len(subset))),
                           "post_burn_autocorrelation": stats, "post_burn_tau": float(times[-1]) - burn})
    selected = next((x for x in candidates if x["pass"]), None)
    return {"seed": run["seed"], "K": run["K"], "tau": float(times[-1]),
            "candidates": candidates, "selected_burn_tau": None if selected is None else selected["burn_tau"],
            "stationary": selected is not None, "selected": selected}


def seed_group(results):
    if len(results) < 3:
        return {"stationary": False, "seed_compatible": False, "useful_precision": False,
                "selected_burn_tau": None, "seed_pair_tests": []}
    pass_sets = [{c["burn_tau"] for c in x["candidates"] if c.get("pass")} for x in results]
    common = sorted(set.intersection(*pass_sets)) if pass_sets else []
    if not common:
        return {"stationary": False, "seed_compatible": False, "useful_precision": False,
                "selected_burn_tau": None, "seed_pair_tests": []}
    burn = common[0]
    for run in results:
        run["selected_burn_tau"] = burn
        run["selected"] = next(c for c in run["candidates"] if c.get("burn_tau") == burn and c.get("pass"))
        run["stationary"] = True
    compatible = []
    for i, a in enumerate(results):
        for b in results[i+1:]:
            sa, sb = a["selected"]["post_burn_autocorrelation"]["se_Eh"], b["selected"]["post_burn_autocorrelation"]["se_Eh"]
            delta = abs(a["selected"]["post_burn_mean_Eh"] - b["selected"]["post_burn_mean_Eh"])
            lim = max(0.001, 2*math.hypot(sa, sb))
            compatible.append({"seeds": [a["seed"], b["seed"]], "delta_Eh": delta,
                               "combined_se_Eh": math.hypot(sa, sb), "limit_Eh": lim,
                               "compatible": delta <= lim})
    ok = all(x["compatible"] for x in compatible)
    means = [x["selected"]["post_burn_mean_Eh"] for x in results]
    ses = [x["selected"]["post_burn_autocorrelation"]["se_Eh"] for x in results]
    # Report within-seed pooled SE and independent-seed SEM separately.
    pooled = float(math.sqrt(sum(s*s for s in ses)) / len(ses))
    between = float(np.std(means, ddof=1) / math.sqrt(len(means)))
    return {"stationary": bool(ok), "seed_compatible": bool(ok),
            "useful_precision": bool(max(pooled, between) <= 0.001),
            "selected_burn_tau": burn, "seed_pair_tests": compatible,
            "seed_means_Eh": means, "seed_autocorrelation_se_Eh": ses,
            "group_mean_Eh": float(np.mean(means)),
            "combined_within_seed_se_Eh": pooled, "between_seed_sem_Eh": between,
            "reported_group_se_Eh": max(pooled, between)}


def adaptive_extension(stationarity_pass, flattening, current_tau, max_tau=40.0):
    if stationarity_pass:
        return {"action": "STOP_STABLE"}
    if flattening and current_tau < max_tau:
        return {"action": "EXTEND", "target_tau": min(max_tau, current_tau + 10.0)}
    return {"action": "STOP_NO_GO"}


def suggests_flattening(candidates):
    slope = next((c.get("late_half_slope") for c in reversed(candidates)
                  if c.get("late_half_slope", {}).get("z_score") is not None), None)
    return bool(slope is not None and abs(slope["z_score"]) < 4.0
                and abs(slope["slope_Eh_per_tau"]) < 0.001)


def trigger_2048(population_unstable=False, seed_divergence=False, population_shift=False, diagnostic_gain=False):
    return bool(population_unstable or seed_divergence or population_shift or diagnostic_gain)


def population_diagnostics(weights, total_walkers):
    x = np.asarray(weights, dtype=float)
    if total_walkers <= 0 or not len(x) or not np.all(np.isfinite(x)):
        return {"finite": False, "population_unstable": True}
    rel = np.abs(x / total_walkers - 1.0)
    material_fraction = float(np.mean(rel > 0.20))
    return {"finite": True, "mean_global_weight": float(np.mean(x)),
            "min_global_weight": float(np.min(x)), "max_global_weight": float(np.max(x)),
            "max_relative_deviation": float(np.max(rel)),
            "fraction_blocks_over_20pct_deviation": material_fraction,
            "population_unstable": bool(material_fraction > 0.05)}


def classify(k100, k1000):
    s100 = bool(k100.get("stationary"))
    s1000 = bool(k1000.get("stationary"))
    if s100 and s1000:
        return "Q2B_PLATEAU_GO" if k100.get("useful_precision") and k1000.get("useful_precision") else "Q2B_STABLE_BUT_UNDERRESOLVED"
    if not s100 and s1000:
        return "Q2B_STRONG_TRIAL_GO" if k1000.get("useful_precision") else "Q2B_STABLE_BUT_UNDERRESOLVED"
    if s100 and not s1000:
        return "Q2B_STABLE_BUT_UNDERRESOLVED" if not k100.get("useful_precision") else "Q2B_STANDARD_AFQMC_NO_GO"
    return "Q2B_STANDARD_AFQMC_NO_GO"


def frozen_protocol_text(classification, groups):
    if not can_freeze_protocol(classification):
        raise ValueError("cannot freeze an AFQMC production protocol without a Q2b GO classification")
    ks = resumed_calibration_ks(classification)
    g100 = groups.get(100, groups.get("100", {}))
    g1000 = groups.get(1000, groups.get("1000", {}))
    burns = [g.get("selected_burn_tau") for k, g in ((100, g100), (1000, g1000))
             if g.get("selected_burn_tau") is not None]
    burn = max(burns)
    max_tau = max(g100.get("longest_tau", 20.0), g1000.get("longest_tau", 20.0))
    return ("# Q2B frozen production AFQMC protocol\n\n"
            f"**Classification:** `{classification}`\n\n"
            "This protocol was frozen after reference-blind Q2b stationarity gates passed. "
            "No reference energy was read to choose these settings. The reference energy may be loaded only for post-hoc bias analysis after this file exists.\n\n"
            "- Hamiltonian: frozen CAS(30e,20o), 15α/15β; reuse Q2a Hamiltonian and Cholesky hashes.\n"
            "- Trial family: reoptimized_topK; calibration K values: " + ", ".join(map(str, ks)) + ".\n"
            "- Timestep: dt=0.005.\n"
            "- Global population: 1024 walkers, 8 MPI ranks, 128 walkers/rank.\n"
            "- Placement: two ranks per NUMA node, nodes 0–3; Hydra `-bind-to core -map-by numa`; `numactl` binds CPU and memory to nodes 0–3.\n"
            "- Threads: OMP=1, MKL=1, OpenBLAS=1, Numba=1.\n"
            f"- Common burn-in: discard τ≤{burn:g}; use the smallest Q2b common accepted burn-in.\n"
            f"- Minimum total imaginary time: τ={max_tau:g}; steps/block=5; blocks=`ceil(τ/(5×0.005))`.\n"
            "- Three fresh calibration seeds: 2901, 2902, 2903.\n"
            "- Analysis: same reference-blind window, autocorrelation, weighted-slope, running-mean, and seed-compatibility procedure as Q2b. Do not tune on AFQMC bias.\n"
            "- Target production SE: ≤0.5 mEh; aim for 0.2–0.3 mEh if attainable under reasonable resources.\n"
            "- Extension: only extend prospectively after cost review; preserve shorter runs and never concatenate independent restarts.\n"
            "- Separate resumed-calibration resource budget: 100 aggregate physical-core-hours, documented independently from the Q2b rescue.\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    p.add_argument("--label", default="equilibration")
    a = p.parse_args()
    base = a.root / "results/afqmc_q2b_2fe2s" / a.label
    runs = [json.loads(p.read_text()) for p in sorted(base.rglob("completed.json"))]
    eligible = [r for r in runs if r["K"] in (100, 1000) and r["total_walkers"] == 1024 and r["dt"] == 0.005]
    latest = {}
    for r in eligible:
        key = (r["K"], r["seed"])
        if key not in latest or r["tau"] > latest[key]["tau"]:
            latest[key] = r
    primary = list(latest.values())
    seeds = {k: [analyze_seed(r) for r in primary if r["K"] == k] for k in (100, 1000)}
    groups = {k: seed_group(v) for k, v in seeds.items()}
    for k in (100, 1000):
        groups[k]["longest_tau"] = max((x["tau"] for x in seeds[k]), default=0.0)
    classification = classify(groups[100], groups[1000])
    ext = {}
    for k in (100, 1000):
        traces = [r.get("population_control", {}) for r in primary if r["K"] == k]
        pop_bad = any(t.get("population_unstable", False) for t in traces)
        seed_bad = (len(seeds[k]) >= 3 and all(x.get("stationary") for x in seeds[k])
                    and not groups[k].get("seed_compatible", False))
        flattening = bool(seeds[k]) and all(suggests_flattening(x["candidates"]) for x in seeds[k])
        ext[k] = adaptive_extension(groups[k].get("stationary", False),
                                    flattening=flattening,
                                    current_tau=max((x["tau"] for x in seeds[k]), default=20.0))
        ext[k]["trigger_2048"] = trigger_2048(population_unstable=pop_bad, seed_divergence=seed_bad)
    doc = {"analysis": "Q2b reference-blind stationarity only; no Eref input is accepted or read",
           "classification": classification, "groups": groups,
           "protocol_may_be_frozen": can_freeze_protocol(classification),
           "resumed_calibration_K": list(resumed_calibration_ks(classification)),
           "adaptive_extension_and_2048_decisions": ext,
           "runs": seeds, "n_runs": len(primary)}
    out = a.root / "results/afqmc_q2b_2fe2s/convergence/q2b_equilibration.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=2, sort_keys=True, allow_nan=False) + "\n")
    if can_freeze_protocol(classification):
        frozen = a.root / "research/2fe2s/sqd_afqmc/Q2B_FROZEN_AFQMC_PROTOCOL.md"
        frozen.parent.mkdir(parents=True, exist_ok=True)
        content = frozen_protocol_text(classification, groups)
        if frozen.exists() and frozen.read_text() != content:
            raise RuntimeError("refusing to overwrite an existing frozen Q2b production protocol")
        frozen.write_text(content)
    print(json.dumps({"classification": classification, "groups": groups, "output": str(out)}, indent=2))


if __name__ == "__main__":
    main()
