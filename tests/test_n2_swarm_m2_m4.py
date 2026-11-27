"""Unit tests for Milestone 2 (Gate-5 dw separation, qat-direct CLI) and Milestone 4 (EN-PT2 & chi convergence)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "n2_swarm"))

from analyze_helios_chi_convergence import analyze_chi_ladder, total_variation_distance  # noqa: E402
from n2_coo_orbitals import d2h_kappa_pairs, optimize_orbitals_for_fixed_rdms, verify_orbital_gradient_fd  # noqa: E402
from n2_high_m_campaign import fit_discarded_weight_bounds  # noqa: E402
from n2_product_vgsqd import active_valence_strings, expand_half_strings_qre  # noqa: E402


def test_fit_discarded_weight_bounds_filters_onesite_zero_dw():
    ladder = [
        {"M": 1000, "energies": [-108.98500], "discarded_weights": [2.0e-5]},
        {"M": 2000, "energies": [-108.98512], "discarded_weights": [8.0e-6]},
        {"M": 4000, "energies": [-108.98518], "discarded_weights": [2.0e-6]},
        # 1-site zero-noise sweep reports machine-zero dw (~1e-16); must NOT enter linear_last_2!
        {"M": 5000, "energies": [-108.985198], "discarded_weights": [1.75e-16]},
    ]
    res = fit_discarded_weight_bounds(ladder)
    assert len(res["points_all"]) == 4
    assert len(res["points_2site_valid_dw"]) == 3
    assert all(p["discarded_weight"] > 1e-12 for p in res["points_2site_valid_dw"])
    assert res["last_step"]["from_M"] == 4000
    assert res["last_step"]["to_M"] == 5000
    assert abs(res["linear_last_2"]["extrapolated_eh"] - (-108.98520)) < 1e-9


def test_active_valence_strings_has_20_cas6e6o_strings():
    occ = [0, 1, 2, 15, 16, 22, 25]
    strs = active_valence_strings(occ)
    assert len(strs) == 20
    assert all(bin(s).count("1") == 7 for s in strs)
    # Core 0, 1, 15, 16 always occupied
    core = (1 << 0) | (1 << 1) | (1 << 15) | (1 << 16)
    assert all((s & core) == core for s in strs)


def test_expand_half_strings_en_pt2_suppresses_high_energy_core_excitations():
    norb = 28
    h1 = np.zeros((norb, norb), dtype=np.float64)
    # Deep 1s core at -15 Eh, valence occupied at -0.5 Eh, low virtual at +0.2 Eh, high virtual at +5 Eh
    eps_init = np.linspace(0.2, 5.0, norb)
    for p in (0, 15):
        eps_init[p] = -15.0
    for p in (1, 2, 16, 22, 25):
        eps_init[p] = -0.5
    np.fill_diagonal(h1, eps_init)
    # Equal coupling for core (0 -> 3) and valence (2 -> 3); EN denominator must strongly prefer valence!
    h1[0, 3] = h1[3, 0] = 0.1
    h1[2, 3] = h1[3, 2] = 0.1
    g2 = np.zeros((norb, norb, norb, norb), dtype=np.float64)

    ref = sum(1 << p for p in (0, 1, 2, 15, 16, 22, 25))
    S0 = np.array([ref], dtype=np.int64)
    C0 = np.array([[1.0]], dtype=np.float64)
    S1 = expand_half_strings_qre(S0, C0, h1, g2, target_K=2, norb=norb)
    added = set(S1.tolist()) - {ref}
    expected_valence = (ref ^ (1 << 2)) | (1 << 3)
    assert added == {expected_valence}


def test_analyze_chi_ladder_on_harvested_receipts(tmp_path=None):
    import tempfile

    chi_dir = ROOT / "results" / "n2_swarm" / "helios_vgsqd" / "chi_ladder"
    if not list(chi_dir.glob("*_receipt.json")):
        return
    out_json = (Path(tmp_path) if tmp_path is not None else Path(tempfile.mkdtemp())) / "chi_summary.json"
    res = analyze_chi_ladder(chi_dir, out_json)
    assert res["real_qpu_submissions"] == 0
    assert res["system_name"] == "Helios-2E"
    assert res["n_completed_runs"] >= 2
    assert 0.0 <= total_variation_distance({(1, 1): 0.6, (2, 2): 0.4}, {(1, 1): 0.5, (2, 2): 0.5}) <= 1.0


def test_coo_orbital_gradient_matches_finite_difference_and_lowers_energy():
    rng = np.random.default_rng(42)
    n = 6
    orbsym = [0, 0, 0, 1, 1, 1]
    A = rng.normal(size=(n, n))
    h1 = 0.5 * (A + A.T)
    T = rng.normal(size=(n, n, n, n))
    # Full 8-fold chemist symmetry for g2 and rdm2
    g2 = (
        T + T.transpose(1, 0, 2, 3) + T.transpose(0, 1, 3, 2) + T.transpose(1, 0, 3, 2)
        + T.transpose(2, 3, 0, 1) + T.transpose(3, 2, 0, 1) + T.transpose(2, 3, 1, 0) + T.transpose(3, 2, 1, 0)
    ) / 8.0
    B = rng.normal(size=(n, n))
    rdm1 = 0.5 * (B + B.T)
    R = rng.normal(size=(n, n, n, n))
    rdm2 = (
        R + R.transpose(1, 0, 2, 3) + R.transpose(0, 1, 3, 2) + R.transpose(1, 0, 3, 2)
        + R.transpose(2, 3, 0, 1) + R.transpose(3, 2, 0, 1) + R.transpose(2, 3, 1, 0) + R.transpose(3, 2, 1, 0)
    ) / 8.0
    pairs = d2h_kappa_pairs(orbsym)
    assert len(pairs) == 6  # 3 in irrep 0 + 3 in irrep 1
    fd_err = verify_orbital_gradient_fd(h1, g2, 1.23, rdm1, rdm2, pairs)
    assert fd_err < 1e-8, f"COO analytical gradient FD mismatch: {fd_err}"
    U_step, e_after, info = optimize_orbitals_for_fixed_rdms(h1, g2, 1.23, rdm1, rdm2, orbsym, freeze_core=())
    assert info["accepted"] is True
    assert e_after < info["e_before"]
    assert np.max(np.abs(U_step.T @ U_step - np.eye(n))) < 1e-14
    # Strictly block-diagonal across irreps
    assert np.max(np.abs(U_step[:3, 3:])) < 1e-14


if __name__ == "__main__":
    test_fit_discarded_weight_bounds_filters_onesite_zero_dw()
    test_active_valence_strings_has_20_cas6e6o_strings()
    test_expand_half_strings_en_pt2_suppresses_high_energy_core_excitations()
    test_analyze_chi_ladder_on_harvested_receipts()
    test_coo_orbital_gradient_matches_finite_difference_and_lowers_energy()
    print("ALL 5 M2/M4 + COO UNIT TESTS PASSED")
