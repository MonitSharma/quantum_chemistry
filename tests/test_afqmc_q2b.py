import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from chemistry.afqmc_bridge.q2b_protocol import (
    EXPECTED_HAMILTONIAN_SHA256, EXPECTED_CHOL_SHA256, EXPECTED_TRIAL_SHA256, PRIMARY_SEEDS,
    assert_actual_k, can_freeze_protocol, imaginary_time, resumed_calibration_ks,
    walker_layout,
)
from chemistry.afqmc_bridge.q2b_analysis import (
    adaptive_extension, analyze_seed, autocorrelation_stats, classify,
    frozen_protocol_text, pair_compatible, population_diagnostics, seed_group,
    suggests_flattening, trigger_2048, weighted_slope, window_summary,
)


def test_global_walker_accounting():
    assert walker_layout(1024, 8) == {"total_walkers": 1024, "ranks": 8, "walkers_per_rank": 128}


def test_walker_count_rejects_nondivisible_or_invalid():
    with pytest.raises(ValueError): walker_layout(1024, 3)
    with pytest.raises(ValueError): walker_layout(0, 1)


def test_actual_vs_requested_total_walkers():
    layout = walker_layout(1024, 4)
    assert layout["walkers_per_rank"] * layout["ranks"] == layout["total_walkers"]


def test_q2_trial_hashes_and_hamiltonian_remain_frozen():
    assert EXPECTED_HAMILTONIAN_SHA256 == "60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba"
    for k, expected in EXPECTED_TRIAL_SHA256.items():
        path = ROOT / "results/afqmc_q2_2fe2s/inputs" / f"trial_reoptimized_topK_k{k}.json"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
        trial = json.loads(path.read_text())
        assert trial["K"] == k and len(trial["determinants"]) == k
        assert len(trial["coefficients"]) == k
    chol = ROOT / "results/afqmc_q2_2fe2s/inputs/chol_vectors.npy"
    assert hashlib.sha256(chol.read_bytes()).hexdigest() == EXPECTED_CHOL_SHA256


def test_actual_determinant_count_guard():
    assert_actual_k(100, 100)
    assert_actual_k(1000, 1000)
    with pytest.raises(ValueError): assert_actual_k(1000, 100)


def test_trial_quality_fields_are_present_for_primary_trials():
    data = json.loads((ROOT / "results/afqmc_q2_2fe2s/trial_quality.json").read_text())
    rows = [r for r in data["trials"] if r["family"] == "reoptimized_topK" and r["K"] in (100, 1000)]
    assert {r["K"] for r in rows} == {100, 1000}
    for r in rows:
        assert r["loaded_trial"]["actual_ndets"] == r["K"]
        assert all(math.isfinite(r[k]) for k in ("E_var_Eh", "variance_Eh2", "participation_ratio"))
        assert len(r["support_sha256"]) == 64


def test_tau_conversion_uses_steps_times_dt():
    assert imaginary_time(800, 5, 0.005) == pytest.approx(20.0)
    assert imaginary_time(1200, 5, 0.005) == pytest.approx(30.0)


def test_window_slicing_and_pair_compatibility():
    t = np.arange(0.25, 20.25, 0.25)
    e = -116.0 + 1e-4 * np.sin(t)
    w = window_summary(t, e, 5.0, 2.5)
    assert len(w) == 6
    assert pair_compatible(w[-2], w[-1])["compatible"]


def test_weighted_slope_reports_uncertainty_and_zero_test():
    windows = [{"start_tau": i*2.5, "end_tau": (i+1)*2.5,
                "mean_Eh": -116.0 + i*1e-5, "se_iid_Eh": 2e-4, "n_blocks": 100}
               for i in range(4)]
    fit = weighted_slope(windows)
    assert fit["slope_Eh_per_tau"] is not None
    assert fit["slope_se_Eh_per_tau"] > 0
    assert fit["compatible_with_zero"]


def test_candidate_burnin_selects_smallest_stationary_value():
    rng = np.random.default_rng(55)
    e = np.r_[-116.0, -116.0 + rng.normal(0, 1e-4, 80)]
    run = {"energy_series_Eh": e.tolist(), "steps_per_block": 1, "dt": 0.25,
           "seed": 1, "K": 100}
    result = analyze_seed(run)
    passing = [c["burn_tau"] for c in result["candidates"] if c.get("pass")]
    if passing:
        assert result["selected_burn_tau"] == min(passing)


def _flat_seed(seed, shift=0.0):
    noise = np.tile(np.asarray([-1e-5, 1e-5]), 40)
    return {"energy_series_Eh": [-116.0] + (-116.0 + shift + noise).tolist(),
            "steps_per_block": 1, "dt": 0.25, "seed": seed, "K": 100}


def test_seed_consistency_and_stationarity_analysis():
    analyzed = [analyze_seed(_flat_seed(s, shift=(s-2801)*1e-5)) for s in (2801, 2802, 2803)]
    group = seed_group(analyzed)
    assert group["stationary"]
    assert group["seed_compatible"]
    assert group["selected_burn_tau"] in (2.5, 5, 7.5, 10, 12.5)


def test_autocorrelation_uncertainty_exposes_ess():
    x = np.random.default_rng(9).normal(size=1000)
    stat = autocorrelation_stats(x)
    assert stat["effective_samples"] <= len(x)
    assert stat["se_Eh"] > 0


def test_stationarity_classification_and_frozen_protocol_gate():
    good = {"stationary": True, "useful_precision": True}
    weak = {"stationary": True, "useful_precision": False}
    fail = {"stationary": False, "useful_precision": False}
    assert classify(good, good) == "Q2B_PLATEAU_GO"
    assert classify(fail, good) == "Q2B_STRONG_TRIAL_GO"
    assert classify(good, weak) == "Q2B_STABLE_BUT_UNDERRESOLVED"
    assert classify(fail, fail) == "Q2B_STANDARD_AFQMC_NO_GO"
    assert can_freeze_protocol("Q2B_PLATEAU_GO")
    assert not can_freeze_protocol("Q2B_STANDARD_AFQMC_NO_GO")
    assert resumed_calibration_ks("Q2B_PLATEAU_GO") == (100, 250, 500, 1000)
    assert resumed_calibration_ks("Q2B_STRONG_TRIAL_GO") == (250, 500, 1000)
    assert resumed_calibration_ks("Q2B_STANDARD_AFQMC_NO_GO") == ()
    protocol = frozen_protocol_text("Q2B_PLATEAU_GO", {
        100: {"selected_burn_tau": 5, "longest_tau": 20},
        1000: {"selected_burn_tau": 7.5, "longest_tau": 30},
    })
    assert "common burn-in: discard τ≤7.5" in protocol.lower()
    assert "2901, 2902, 2903" in protocol
    with pytest.raises(ValueError): frozen_protocol_text("Q2B_STANDARD_AFQMC_NO_GO", {})


def test_adaptive_extension_stops_or_extends_only_to_tau40():
    assert adaptive_extension(True, False, 20)["action"] == "STOP_STABLE"
    assert adaptive_extension(False, True, 20) == {"action": "EXTEND", "target_tau": 30.0}
    assert adaptive_extension(False, True, 30) == {"action": "EXTEND", "target_tau": 40.0}
    assert adaptive_extension(False, True, 40)["action"] == "STOP_NO_GO"


def test_flattening_uses_last_diagnostic_with_slope_not_too_short_window():
    c = [{"late_half_slope": {"z_score": 2.5, "slope_Eh_per_tau": 0.0004}},
         {"reason": "too few windows"}]
    assert suggests_flattening(c)
    assert not suggests_flattening([{"late_half_slope": {"z_score": 5.0, "slope_Eh_per_tau": 0.0002}}])


def test_2048_escalation_gate_is_not_automatic():
    assert not trigger_2048()
    assert trigger_2048(seed_divergence=True)
    assert trigger_2048(diagnostic_gain=True)


def test_population_control_metrics_trigger_only_material_instability():
    stable = population_diagnostics([1024, 990, 1030, 1010], 1024)
    assert stable["finite"] and not stable["population_unstable"]
    unstable = population_diagnostics([1024, 700, 680, 700], 1024)
    assert unstable["population_unstable"]
    assert population_diagnostics([1, float("nan")], 1024)["population_unstable"]


def test_reference_energy_isolated_from_q2b_decision_code():
    for path in (ROOT / "scripts/afqmc_q2b/run_q2b.py", ROOT / "chemistry/afqmc_bridge/q2b_analysis.py"):
        source = path.read_text().lower()
        assert "e_ref" not in source
        assert "reference_energy" not in source


def test_primary_seeds_are_fresh_and_frozen():
    assert PRIMARY_SEEDS == (2801, 2802, 2803)
    assert not set(PRIMARY_SEEDS) & set(range(701, 804))
