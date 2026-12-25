"""Analytic + Monte-Carlo break-even model for [[74,72,2]] (Iceberg) vs bare 72q SPSCI.

Models:
  1. Exact gate counts and HQC costs from Dec 24 Helios-1 hardware & Helios-1SC quotes:
       - Bare 72q:      72 qubits, 188 2Q gates, depth_2q=22, 0.6744 HQC/shot (337.20 / 500),
                        measured valid=384/500 (76.8%) -> 0.878 HQC/valid shot.
       - Encoded 84q:   84 qubits (74 data + 1 ghz_chk + 8 cat + 1 cat_chk), 346 2Q gates,
                        depth_2q=65 (48 prep+readout + 17 chemistry),
                        Helios-1SC quote 548/500 = 1.096 HQC/shot (1.625x bare).
  2. Error channels:
       - Two-qubit depolarizing error p2 per 2Q gate (splits into X/Y/Z fault channels).
       - Incoherent idle/memory Z dephasing rate gamma_mem per qubit per 2Q layer.
       - Coherent collective Z dephasing angle theta_coh per qubit per 2Q layer:
         for a 74-qubit GHZ state, phases ADD coherently -> Phi = N_eff * depth_eff * theta_coh,
         giving P(X=+1) = (1 + V * cos(Phi)) / 2, which is the ONLY channel that can push
         P(X=+1) strictly BELOW 0.50 (as observed: 13/52 = 0.250 on Helios-1E!).
       - SPAM (p_init, p_meas) per qubit.
  3. Break-even metrics:
       - Metric A (raw valid-shot HQC): HQC_enc / P_acc_enc <= HQC_bare / P_valid_bare.
         Since HQC_enc / HQC_bare = 1.625 > 1 / 0.768 = 1.302, raw valid-shot cost break-even
         is algebraically IMPOSSIBLE unless HQC overhead drops or bare valid rate < 1/1.625 = 61.5%.
       - Metric B (clean/error-free shot HQC): HQC_enc / P_clean_enc <= HQC_bare / P_clean_bare.
         NOTE: This requires P_clean_enc >= 1.625 * P_clean_bare — which is ALSO hard because
         every extra gate in the 346-gate encoded circuit lowers P_clean_enc unless errors on bare
         corrupt shots faster than the extra encoding gates fail! Wait: for an error-DETECTING code
         with NO active correction, P_clean_enc = exp(-lambda_enc) <= exp(-lambda_bare) = P_clean_bare
         for identical physical error rates; detection improves PURITY P(clean|accepted) = P_clean / P_accepted,
         NOT raw P_clean! We quantify BOTH purity gain and effective HQC per clean shot honestly.
       - Metric C (purity / undetected error rate): P(err | accepted, enc) vs P(err | valid, bare),
         and HQC per usable shot needed to achieve a target infidelity epsilon_target (assuming
         bare requires post-hoc classical filtering/mitigation or extra circuit repetitions).
"""
import argparse
import json
from pathlib import Path

import numpy as np

# Measured / quoted constants (Dec 24, 2026)
BARE = dict(n_qubits=72, n_data=72, n_2q=188, depth_2q=22, hqc_per_shot=337.20 / 500.0, valid_hw=384 / 500.0, valid_1e=350 / 500.0)
ENC = dict(n_qubits=84, n_data=74, n_cat=8, n_2q=346, n_2q_prep_read=158, n_2q_chem=188, depth_2q=65, depth_2q_prep_read=48, depth_2q_chem=17,
           hqc_per_shot=548.0 / 500.0)
HQC_RATIO = ENC["hqc_per_shot"] / BARE["hqc_per_shot"]


def analytic_rates(p2: float, gamma_mem: float, theta_coh: float = 0.0, p_meas: float = 0.002, p_init: float = 0.001,
                   n_data_enc: int = 74, n_data_bare: int = 72) -> dict:
    """Analytic acceptance, clean-shot, and purity rates for bare vs [[74,72,2]]."""
    # Bare 72q: X/Y bit-flips change particle number (caught by (27,27) filter with prob ~1 for odd flips;
    # ~50% for two flips). Z flips are invisible in computational basis except inside the 94 Givens rotations.
    # For a single 2Q depolarizing gate (15 non-identity Paulis):
    #   prob of any error = p2
    #   prob of at least one X or Y on either qubit = 12/15 * p2 = 0.8 * p2
    #   prob of pure Z-type error (IZ, ZI, ZZ) = 3/15 * p2 = 0.2 * p2
    p_xy_2q = 0.8 * p2
    p_z_2q = 0.2 * p2

    # Bare: approximate surviving (27,27) fraction from 2Q XY + SPAM X flips
    lam_bare_xy = BARE["n_2q"] * p_xy_2q + BARE["n_data"] * (p_init + p_meas)
    lam_bare_z = BARE["n_2q"] * p_z_2q + BARE["n_data"] * BARE["depth_2q"] * gamma_mem
    # Exact parity of Poisson(lam_bare_xy) is (1+e^-2lam)/2; being in (27,27) requires even # flips AND balanced +/-1
    # Use clean binomial/Poisson approximation: 0-flip clean + ~1/4 of 2-flip that conserve (27,27)
    p_clean_bare = float(np.exp(-lam_bare_xy - 0.5 * BARE["n_2q"] * p_z_2q))  # Z only harms if inside active Givens lightcone
    p_zero_xy_bare = float(np.exp(-lam_bare_xy))
    # Approximate corrupted-but-(27,27)-valid rate (2-flip events conserving (Na, Nb) + active Z events)
    p_2flip_conserve = 0.5 * (lam_bare_xy ** 2) * np.exp(-lam_bare_xy) * 0.25  # ~1/4 of random 2-flip pairs conserve Na, Nb
    p_valid_bare = min(1.0, p_zero_xy_bare + p_2flip_conserve)
    purity_bare = p_clean_bare / p_valid_bare if p_valid_bare > 0 else 0.0
    eps_bare = max(0.0, 1.0 - purity_bare)

    # Encoded [[74,72,2]]:
    # - Z-stabilizer catches ALL odd-weight X/Y data errors; (27,27) additionally catches non-conserving even flips.
    # - GHZ ancilla check catches X flips during arm fanout.
    # - Cat ancilla check catches X flips on the 8-qubit cat state.
    # - X-stabilizer catches ALL odd-weight Z errors (AND shifts by coherent phase Phi!).
    lam_enc_z_err = ENC["n_2q"] * (8.0 / 15.0 * p2) + n_data_enc * ENC["depth_2q"] * gamma_mem  # any Z or Y on data/cat
    lam_enc_x_err = ENC["n_2q"] * (8.0 / 15.0 * p2) + (n_data_enc + ENC["n_cat"] + 2) * (p_init + p_meas)
    # Wait: total fault-free probability (no gate/idle/SPAM error anywhere):
    lam_enc_tot = ENC["n_2q"] * p2 + n_data_enc * ENC["depth_2q"] * gamma_mem + ENC["n_qubits"] * (p_init + p_meas)
    p_clean_enc = float(np.exp(-lam_enc_tot))

    # Incoherent X-stabilizer visibility from random Z/Y errors: V = exp(-2 * lam_enc_z_err)
    # Coherent phase accumulation on the 74-qubit GHZ state:
    # Phi_coh = n_data_enc * depth_eff * theta_coh (echo reduces depth_eff from ~65 to ~48)
    phi_coh = n_data_enc * ENC["depth_2q"] * theta_coh
    V_x = float(np.exp(-2.0 * lam_enc_z_err))
    p_X_enc = 0.5 * (1.0 + V_x * float(np.cos(phi_coh)))

    # Z-stabilizer + (27,27) + ancilla checks (approximate independence for analytic curve)
    lam_ghz_err = 73 * 0.5 * p_xy_2q + 2 * p_xy_2q + p_init + p_meas
    lam_cat_err = 7 * 0.5 * p_xy_2q + 2 * p_xy_2q + ENC["n_cat"] * p_meas
    p_ghz_enc = float(0.5 * (1.0 + np.exp(-2.0 * lam_ghz_err)))
    p_cat_enc = float(0.5 * (1.0 + np.exp(-2.0 * lam_cat_err)))
    p_z_enc = float(0.5 * (1.0 + np.exp(-2.0 * lam_enc_x_err)))
    # Acceptance (all 4 stabilizer/check tests + (27,27) number conservation)
    p_acc_checks = p_X_enc * p_z_enc * p_ghz_enc * p_cat_enc
    # Conditional on passing checks, fraction with (27,27):
    p_num_given_z = float(np.exp(-0.5 * lam_enc_x_err))  # weight-0 + small even-weight fraction
    p_acc_enc = max(p_clean_enc * (0.5 * (1.0 + np.cos(phi_coh))), p_acc_checks * min(1.0, p_num_given_z + 0.1 * (1.0 - p_num_given_z)))
    # Exact upper bound on purity: undetected faults are weight-2 faults of identical Pauli type (both X or both Z)
    # on two data qubits — O(n_2q * p2^2) plus single-2Q-gate XX/YY/ZZ faults on chemistry gates (~p2 * p_chem_frac / 15)
    p_undetected_2q = ENC["n_2q_chem"] * (1.0 / 15.0) * p2  # e.g., ZZ or XX/YY from a single chemistry 2Q gate
    p_undetected_enc = float(min(p_acc_enc, p_clean_enc * (np.exp(p_undetected_2q) - 1.0) + 0.5 * (lam_enc_x_err ** 2) * p_clean_enc * 0.25))
    # Cap clean <= acc
    p_clean_eff_enc = min(p_acc_enc, p_clean_enc * (0.5 * (1.0 + np.cos(phi_coh))))
    purity_enc = (p_clean_eff_enc / (p_clean_eff_enc + p_undetected_enc)) if (p_clean_eff_enc + p_undetected_enc) > 0 else 0.0
    eps_enc = max(0.0, 1.0 - purity_enc)

    return dict(
        p2=p2,
        gamma_mem=gamma_mem,
        theta_coh=theta_coh,
        phi_coh_rad=phi_coh,
        p_valid_bare=p_valid_bare,
        p_clean_bare=p_clean_bare,
        eps_bare=eps_bare,
        hqc_per_valid_bare=BARE["hqc_per_shot"] / max(p_valid_bare, 1e-12),
        hqc_per_clean_bare=BARE["hqc_per_shot"] / max(p_clean_bare, 1e-12),
        p_X_enc=p_X_enc,
        p_Z_enc=p_z_enc,
        p_ghz_enc=p_ghz_enc,
        p_cat_enc=p_cat_enc,
        p_acc_enc=p_acc_enc,
        p_clean_enc=p_clean_eff_enc,
        eps_enc=eps_enc,
        hqc_per_acc_enc=ENC["hqc_per_shot"] / max(p_acc_enc, 1e-12),
        hqc_per_clean_enc=ENC["hqc_per_shot"] / max(p_clean_eff_enc, 1e-12),
        purity_gain_factor=float(eps_bare / eps_enc) if eps_enc > 0 else None,
        beats_bare_on_raw_valid_hqc=bool((ENC["hqc_per_shot"] / max(p_acc_enc, 1e-12)) < (BARE["hqc_per_shot"] / max(p_valid_bare, 1e-12))),
        beats_bare_on_clean_hqc=bool((ENC["hqc_per_shot"] / max(p_clean_eff_enc, 1e-12)) < (BARE["hqc_per_shot"] / max(p_clean_bare, 1e-12))),
        beats_bare_on_purity=bool(eps_enc < eps_bare),
    )


def mc_stabilizer_sim(p2: float, gamma_mem: float, phi_coh_total: float, n_shots: int = 50000, seed: int = 42,
                      p_meas: float = 0.002, p_init: float = 0.001) -> dict:
    """Fast vectorized Monte-Carlo Pauli-frame fault injection on the [[74,72,2]] stabilizer checks.

    Tracks exact X/Z fault parities through:
      - 73 GHZ fanout CX gates (arm length 36 each side) + 2 GHZ-check CX gates
      - 188 chemistry 2Q gates (94 Givens rotations on 72 logical qubits inside the 74-qubit code)
      - 7 cat prep CX gates + 2 cat-check CX gates + 74 X-stabilizer readout CX gates
      - Per-qubit idle Z dephasing (incoherent gamma_mem across depth=65) + coherent GHZ phase phi_coh_total
      - Measurement & initialization bit-flips
    """
    rng = np.random.default_rng(seed)
    n_data = 74
    n_cat = 8
    # Data qubits X and Z error parity vectors (only need global parities + arm-propagation weights)
    # 1. GHZ prep: a single Z error on ANY qubit propagates to the global X stabilizer;
    #    an X error at step j in [1..36] on either arm flips remaining (37-j) qubits + the GHZ end check!
    #    So an X error on the arm flips GHZ-check p with prob 1, and flips Z-stab parity iff (37-j) is odd.
    p_x_2q = 8.0 / 15.0 * p2  # X or Y on a qubit (simplified symmetric split: 4/15 per qubit + 4/15 correlated)
    p_z_2q = 8.0 / 15.0 * p2

    # GHZ prep faults (73 CX gates along two arms of length ~36)
    ghz_arm_hit = rng.random((n_shots, 73)) < (p2 * 8.0 / 15.0)
    arm_weights = np.array([(37 - (i % 37)) % 2 for i in range(73)], dtype=np.int8)
    z_stab_flip = (ghz_arm_hit @ arm_weights) & 1
    ghz_chk_flip = ghz_arm_hit.sum(1) & 1  # single end-to-end arm bit flip caught by p

    # GHZ check (2 CX + 1 meas + 1 init)
    ghz_chk_flip ^= rng.binomial(1, min(1.0, 2 * p_x_2q * 0.5 + p_init + p_meas), n_shots)

    # X errors during chemistry (188 2Q gates), readout (74 CX), SPAM
    # Each 2Q gate creates a 1-qubit X-type error (odd Z-parity) with prob 8/15 * p2, and 2-qubit XX/YY (even Z-parity) with prob 2/15 * p2
    chem_odd_x = rng.binomial(188, 8.0 / 15.0 * p2, n_shots)
    chem_even_x = rng.binomial(188, 2.0 / 15.0 * p2, n_shots)  # undetectable by Z stabilizer!
    read_cx_x = rng.binomial(74, 8.0 / 15.0 * p2, n_shots)
    data_spam_x = rng.binomial(n_data, min(1.0, p_init + p_meas), n_shots)
    z_stab_flip ^= (chem_odd_x + read_cx_x + data_spam_x) & 1

    # Cat prep & check (7 prep CX + 2 check CX + 8 meas + 1 init)
    cat_chk_flip = rng.binomial(1, min(1.0, 7 * 0.5 * p_x_2q + 2 * 0.5 * p_x_2q + p_init + p_meas), n_shots)
    # Incoherent Z errors causing X-stabilizer parity flip (from all 346 2Q gates + idle memory + cat readout meas)
    n_z_2q = rng.binomial(346, 8.0 / 15.0 * p2, n_shots)
    n_z_mem = rng.binomial(n_data * ENC["depth_2q"], min(1.0, gamma_mem), n_shots)
    n_z_cat_meas = rng.binomial(n_cat, p_meas, n_shots)
    incoh_x_flip = (n_z_2q + n_z_mem + n_z_cat_meas) & 1

    # Coherent phase rotation rotates |0..0> + |1..1> -> |0..0> + e^{i phi} |1..1>
    # In X-stabilizer measurement, incoherent parity flips invert the sign of cos(phi):
    p_x_pass_given_incoh = np.where(incoh_x_flip == 0, np.cos(0.5 * phi_coh_total) ** 2, np.sin(0.5 * phi_coh_total) ** 2)
    x_stab_pass = rng.random(n_shots) < p_x_pass_given_incoh

    ghz_pass = ghz_chk_flip == 0
    cat_pass = cat_chk_flip == 0
    z_pass = z_stab_flip == 0
    # Number conservation: any odd_x or data_spam_x breaks (27,27); even 2-qubit XX/YY breaks it with ~0.5 prob
    num_err_flag = (chem_odd_x + read_cx_x + data_spam_x + ghz_arm_hit.sum(1)) > 0
    chem_even_breaks_num = rng.random(n_shots) < (1.0 - 0.5 ** chem_even_x)
    num_pass = (~num_err_flag) & (~chem_even_breaks_num)

    accepted_all = ghz_pass & cat_pass & x_stab_pass & z_pass
    accepted_usable = accepted_all & num_pass

    # Clean = zero faults of any kind
    clean = (
        (ghz_arm_hit.sum(1) == 0)
        & (chem_odd_x == 0)
        & (chem_even_x == 0)
        & (read_cx_x == 0)
        & (data_spam_x == 0)
        & (cat_chk_flip == 0)
        & (n_z_2q == 0)
        & (n_z_mem == 0)
        & (n_z_cat_meas == 0)
    )
    accepted_clean = accepted_usable & clean
    accepted_corrupt = accepted_usable & (~clean)

    return dict(
        n_shots=n_shots,
        p2=p2,
        gamma_mem=gamma_mem,
        phi_coh_total=phi_coh_total,
        p_ghz=float(ghz_pass.mean()),
        p_cat=float(cat_pass.mean()),
        p_X=float(x_stab_pass.mean()),
        p_Z=float(z_pass.mean()),
        p_num=float(num_pass.mean()),
        p_acc_checks=float(accepted_all.mean()),
        p_acc_usable=float(accepted_usable.mean()),
        p_acc_clean=float(accepted_clean.mean()),
        p_corrupt_given_usable=float(accepted_corrupt.sum() / max(accepted_usable.sum(), 1)),
        hqc_per_usable=float(ENC["hqc_per_shot"] / max(accepted_usable.mean(), 1e-12)),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--diag-dir", type=Path, default=None, help="Optional dir with Helios-1E encoded_diag JSONs to fit/overlay")
    p.add_argument("--n-mc", type=int, default=50000)
    a = p.parse_args()

    # 1. Parameter sweep over p2 and gamma_mem (with coherent drift = 0 vs inferred)
    p2_grid = [1e-4, 3e-4, 5e-4, 1e-3, 1.5e-3, 2e-3, 3e-3, 5e-3]
    mem_grid = [0.0, 1e-5, 5e-5, 1e-4, 2e-4, 3e-4, 5e-4, 1e-3]
    analytic_grid = []
    for p2 in p2_grid:
        for gm in mem_grid:
            analytic_grid.append(analytic_rates(p2=p2, gamma_mem=gm, theta_coh=0.0))

    # 2. Solve exact coherent phase angle reproducing observed P(X|gczn) = 13/52 = 0.250
    # Under P(X=+1) = (1 + V * cos(Phi))/2: for V in [0.5, 1.0], compute implied Phi_coh (rad)
    phi_table = []
    for V in [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]:
        target_pX = 13.0 / 52.0
        cos_phi = (2.0 * target_pX - 1.0) / V
        if abs(cos_phi) <= 1.0:
            phi = float(np.arccos(cos_phi))
            phi_table.append(dict(visibility=V, target_pX=target_pX, phi_coh_rad=phi, phi_coh_pi=phi / np.pi,
                                  theta_per_qubit_total_mrad=1e3 * phi / 74.0,
                                  theta_per_qubit_per_layer_mrad=1e3 * phi / (74.0 * 65.0)))

    # 3. Monte-Carlo verification at representative regimes
    mc_points = [
        ("near_term_helios_1e_zero_coh", dict(p2=1.5e-3, gamma_mem=2.5e-4, phi_coh_total=0.0)),
        ("near_term_helios_1e_with_coh", dict(p2=1.5e-3, gamma_mem=2.5e-4, phi_coh_total=2.1)),
        ("improved_2q_1e3_zero_coh", dict(p2=1e-3, gamma_mem=1e-4, phi_coh_total=0.0)),
        ("improved_2q_5e4_zero_coh", dict(p2=5e-4, gamma_mem=3e-5, phi_coh_total=0.0)),
        ("ftqc_bridge_2e4_zero_coh", dict(p2=2e-4, gamma_mem=1e-5, phi_coh_total=0.0)),
        ("high_fid_1e4_zero_coh", dict(p2=1e-4, gamma_mem=5e-6, phi_coh_total=0.0)),
    ]
    mc_results = []
    for label, kw in mc_points:
        r = mc_stabilizer_sim(n_shots=a.n_mc, **kw)
        r["label"] = label
        mc_results.append(r)

    # 4. Find minimum (p2, gamma_mem) at theta_coh=0 for target acceptance >= {0.5, 0.7, 0.85}
    targets = {}
    for tgt in (0.50, 0.70, 0.85, 0.90):
        # Set gamma_mem = p2 / 10 (typical ion-trap ratio) and find largest p2 giving p_acc_usable >= tgt
        lo, hi = 1e-6, 1e-2
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            if analytic_rates(mid, mid / 10.0, 0.0)["p_acc_enc"] >= tgt:
                lo = mid
            else:
                hi = mid
        targets[f"p_acc_ge_{int(tgt*100)}pct"] = dict(
            max_p2_at_gamma_eq_p2_over_10=lo,
            fidelity_2q_needed=1.0 - lo,
            gamma_mem_per_qubit_layer=lo / 10.0,
            hqc_per_acc_shot=ENC["hqc_per_shot"] / tgt,
        )

    # 5. Raw HQC break-even threshold on bare valid rate
    bare_valid_ceiling_for_raw_breakeven = BARE["hqc_per_shot"] / ENC["hqc_per_shot"]

    # 6. Overlay empirical Helios-1E diagnostics if provided
    empirical = []
    if a.diag_dir and a.diag_dir.exists():
        for fp in sorted(a.diag_dir.glob("*.json")):
            if fp.name == a.out.name:
                continue
            d = json.loads(fp.read_text())
            if "passed_X" in d and "total" in d:
                empirical.append({k: d.get(k) for k in ("tag", "device", "error_model", "shots", "cost_hqc", "passed_ghz",
                                                        "passed_cat", "passed_X", "passed_Z", "accepted", "accepted_right_number",
                                                        "right_number", "p_X", "p_X_given_Z", "p_X_given_gcz", "p_X_given_gczn")})

    out = dict(
        bare_constants=BARE,
        encoded_constants=ENC,
        hqc_ratio_enc_over_bare=HQC_RATIO,
        raw_valid_hqc_breakeven_condition=dict(
            formula="P_acc_enc / P_valid_bare >= HQC_enc / HQC_bare = 1.625",
            bare_hw_valid=BARE["valid_hw"],
            required_p_acc_enc_to_beat_bare_hw=HQC_RATIO * BARE["valid_hw"],
            impossible_if_required_gt_1=bool(HQC_RATIO * BARE["valid_hw"] > 1.0),
            max_bare_valid_rate_where_breakeven_is_possible=bare_valid_ceiling_for_raw_breakeven,
        ),
        coherent_phase_inversion_baseline_13_of_52=phi_table,
        acceptance_thresholds_zero_coherent=targets,
        mc_regimes=mc_results,
        analytic_grid_summary=[r for r in analytic_grid if r["p2"] in (1e-4, 5e-4, 1e-3, 2e-3) and r["gamma_mem"] in (0.0, 1e-4, 5e-4)],
        empirical_helios1e=empirical,
    )
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1))
    print(f"Wrote {a.out}")
    print(f"HQC ratio enc/bare = {HQC_RATIO:.3f}; required P_acc_enc to beat bare HW (76.8%) = {HQC_RATIO * BARE['valid_hw']:.3f} (>1 => raw valid-shot cost break-even impossible at current HQC ratio!)")
    for k, v in targets.items():
        print(f"  {k}: 2Q fidelity >= {v['fidelity_2q_needed']:.5f} (p2 <= {v['max_p2_at_gamma_eq_p2_over_10']:.2e}), HQC/acc={v['hqc_per_acc_shot']:.3f}")


if __name__ == "__main__":
    main()
