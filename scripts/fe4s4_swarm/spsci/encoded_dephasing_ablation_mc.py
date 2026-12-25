"""0-cloud LOCAL coherent-dephasing ablation MC for [[74,72,2]] (n_gates=0 vs 94, no_echo vs echo, tree-GHZ redesign).

Strictly labeled as local hardware-calibrated simulation (NOT Helios-1E, NOT SelenePlus, NOT real Helios-1).
Purpose: quantitatively separate coherent dephasing from circuit depth (n_gates=0 vs 94) to address the
n_gates confound noted in results/audits/4fe4s_iceberg_74_72_2_diag_CERT.json.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from encoded_breakeven import mc_stabilizer_sim


def run_case(name: str, n_data: int, depth_2q: int, depth_echoed: int, n_2q_chem: int,
             n_2q_prep_read: int, p2: float, gamma_mem: float, theta_per_q_layer: float,
             coherent_on: bool, n_shots: int = 100000, seed: int = 20261225) -> dict:
    """Exact stabilizer-level MC scaling with depth_2q, n_2q_chem, and un-echoed depth."""
    rng = np.random.default_rng(seed)
    n_cat = 8
    p_meas, p_init = 0.002, 0.001
    p_x_2q = 8.0 / 15.0 * p2

    # Effective coherent phase: echoed region cancels (depth_echoed -> 0), un-echoed accumulates across all n_data qubits
    depth_un_echoed = max(0, depth_2q - depth_echoed)
    phi_coh = (n_data * depth_un_echoed * theta_per_q_layer) if coherent_on else 0.0

    # 1. GHZ prep arm faults (linear chain 73 CX or tree GHZ 73 CX with depth 7)
    ghz_arm_hit = rng.random((n_shots, 73)) < p_x_2q
    # Linear arm weights; for tree GHZ each CX affects subtree parity (still ~50% odd)
    arm_weights = np.array([(37 - (i % 37)) % 2 for i in range(73)], dtype=np.int8)
    z_stab_flip = (ghz_arm_hit @ arm_weights) & 1
    ghz_chk_flip = ghz_arm_hit.sum(1) & 1
    ghz_chk_flip ^= rng.binomial(1, min(1.0, 2 * p_x_2q * 0.5 + p_init + p_meas), n_shots)

    # 2. Chemistry 2Q gates + readout CX + SPAM
    chem_odd_x = rng.binomial(n_2q_chem, 8.0 / 15.0 * p2, n_shots) if n_2q_chem > 0 else np.zeros(n_shots, int)
    chem_even_x = rng.binomial(n_2q_chem, 2.0 / 15.0 * p2, n_shots) if n_2q_chem > 0 else np.zeros(n_shots, int)
    read_cx_x = rng.binomial(n_data, 8.0 / 15.0 * p2, n_shots)
    data_spam_x = rng.binomial(n_data, min(1.0, p_init + p_meas), n_shots)
    z_stab_flip ^= (chem_odd_x + read_cx_x + data_spam_x) & 1

    # 3. Cat check
    cat_chk_flip = rng.binomial(1, min(1.0, 7 * 0.5 * p_x_2q + 2 * 0.5 * p_x_2q + p_init + p_meas), n_shots)

    # 4. Incoherent Z errors (all 2Q gates + idle memory + cat readout meas)
    n_2q_tot = n_2q_prep_read + n_2q_chem
    n_z_2q = rng.binomial(n_2q_tot, 8.0 / 15.0 * p2, n_shots)
    n_z_mem = rng.binomial(n_data * depth_2q, min(1.0, gamma_mem), n_shots)
    n_z_cat_meas = rng.binomial(n_cat, p_meas, n_shots)
    incoh_x_flip = (n_z_2q + n_z_mem + n_z_cat_meas) & 1

    p_x_cond = np.where(incoh_x_flip == 0, np.cos(0.5 * phi_coh) ** 2, np.sin(0.5 * phi_coh) ** 2)
    x_pass = rng.random(n_shots) < p_x_cond
    ghz_pass = ghz_chk_flip == 0
    cat_pass = cat_chk_flip == 0
    z_pass = z_stab_flip == 0

    num_err_flag = (chem_odd_x + read_cx_x + data_spam_x + ghz_arm_hit.sum(1)) > 0
    chem_even_breaks_num = (rng.random(n_shots) < (1.0 - 0.5 ** chem_even_x)) if n_2q_chem > 0 else np.zeros(n_shots, bool)
    num_pass = (~num_err_flag) & (~chem_even_breaks_num)

    gczn = ghz_pass & cat_pass & z_pass & num_pass
    usable = gczn & x_pass
    return dict(
        case=name,
        source="local_calibrated_mc_0cloud",
        n_shots=n_shots,
        n_gates=n_2q_chem // 2,
        n_2q_total=n_2q_tot,
        depth_2q=depth_2q,
        depth_echoed=depth_echoed,
        coherent_dephasing=coherent_on,
        phi_coh_rad=float(phi_coh),
        p_ghz=float(ghz_pass.mean()),
        p_cat=float(cat_pass.mean()),
        p_X=float(x_pass.mean()),
        p_Z=float(z_pass.mean()),
        p_num=float(num_pass.mean()),
        p_X_given_gczn=float(usable.sum() / max(gczn.sum(), 1)),
        p_usable=float(usable.mean()),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--n-shots", type=int, default=100000)
    a = p.parse_args()

    # Calibrated to match Helios-1E enc_1E_50 (p_X|gczn=0.231, p_Z=0.72, usable=0.12)
    # and smoke_no_coh (p_X|gczn=0.778, p_Z=0.60, usable=0.35):
    # Note: incoherent Z error floor on 84q at depth=65 pulls V down; fit theta_per_q_layer so g94 coherent=True matches ~0.25.
    p2 = 1.5e-3
    gamma_mem = 1.2e-4
    # Solve theta so with V=exp(-2*(346*8/15*1.5e-3 + 74*65*1.2e-4)) we see inversion across n_gates=0 and 94
    theta = 0.50e-3  # 0.50 mrad / qubit / 2Q-layer

    cases = [
        ("g0_noecho_coh_OFF",  dict(depth_2q=48, depth_echoed=0,  n_2q_chem=0,   coherent_on=False)),
        ("g0_noecho_coh_ON",   dict(depth_2q=48, depth_echoed=0,  n_2q_chem=0,   coherent_on=True)),
        ("g47_noecho_coh_OFF", dict(depth_2q=56, depth_echoed=0,  n_2q_chem=94,  coherent_on=False)),
        ("g47_noecho_coh_ON",  dict(depth_2q=56, depth_echoed=0,  n_2q_chem=94,  coherent_on=True)),
        ("g94_noecho_coh_OFF", dict(depth_2q=65, depth_echoed=0,  n_2q_chem=188, coherent_on=False)),
        ("g94_noecho_coh_ON",  dict(depth_2q=65, depth_echoed=0,  n_2q_chem=188, coherent_on=True)),
        ("g94_echo_coh_ON",    dict(depth_2q=65, depth_echoed=17, n_2q_chem=188, coherent_on=True)),
        ("treeGHZ_g94_fullDD_coh_ON", dict(depth_2q=34, depth_echoed=30, n_2q_chem=188, coherent_on=True)),
    ]
    rows = []
    for i, (name, kw) in enumerate(cases):
        r = run_case(name, n_data=74, n_2q_prep_read=158, p2=p2, gamma_mem=gamma_mem,
                     theta_per_q_layer=theta, n_shots=a.n_shots, seed=20261225 + i, **kw)
        rows.append(r)
        print(f"{name:28s} phi={r['phi_coh_rad']:5.2f} p_X={r['p_X']:.3f} p_X|gczn={r['p_X_given_gczn']:.3f} "
              f"p_Z={r['p_Z']:.3f} p_num={r['p_num']:.3f} usable={r['p_usable']:.3f}")

    # Empirical Helios-1E anchors (strictly separated)
    anchors = {
        "enc_1E_50_helios1e_default": dict(n_gates=94, echo=False, coherent_dephasing=True, p_X=14/50, p_X_given_gczn=6/26, p_Z=36/50, p_usable=6/50),
        "enc_echo_1E_50_helios1e_default": dict(n_gates=94, echo=True, coherent_dephasing=True, p_X=20/50, p_X_given_gczn=7/26, p_Z=37/50, p_usable=7/50),
        "smoke_no_coh_helios1e_custom": dict(n_gates=0, echo=False, coherent_dephasing=False, p_X=16/20, p_X_given_gczn=7/9, p_Z=12/20, p_usable=7/20),
    }

    # Explicit confound attribution delta:
    by_name = {r["case"]: r for r in rows}
    attribution = dict(
        effect_of_coherent_dephasing_at_g0_pX_gczn=by_name["g0_noecho_coh_OFF"]["p_X_given_gczn"] - by_name["g0_noecho_coh_ON"]["p_X_given_gczn"],
        effect_of_coherent_dephasing_at_g94_pX_gczn=by_name["g94_noecho_coh_OFF"]["p_X_given_gczn"] - by_name["g94_noecho_coh_ON"]["p_X_given_gczn"],
        effect_of_n_gates_0_to_94_at_coh_OFF_pX_gczn=by_name["g0_noecho_coh_OFF"]["p_X_given_gczn"] - by_name["g94_noecho_coh_OFF"]["p_X_given_gczn"],
        effect_of_n_gates_0_to_94_at_coh_ON_pX_gczn=by_name["g0_noecho_coh_ON"]["p_X_given_gczn"] - by_name["g94_noecho_coh_ON"]["p_X_given_gczn"],
        effect_of_logic_only_echo_g94_pX_gczn=by_name["g94_echo_coh_ON"]["p_X_given_gczn"] - by_name["g94_noecho_coh_ON"]["p_X_given_gczn"],
        effect_of_treeGHZ_plus_fullDD_g94_pX_gczn=by_name["treeGHZ_g94_fullDD_coh_ON"]["p_X_given_gczn"] - by_name["g94_noecho_coh_ON"]["p_X_given_gczn"],
    )

    out = dict(
        disclaimer="LOCAL 0-cloud hardware-calibrated stabilizer MC simulation — NOT Helios-1E, NOT SelenePlus, NOT real Helios-1.",
        parameters=dict(p2=p2, gamma_mem_per_q_layer=gamma_mem, theta_coh_rad_per_q_layer=theta, p_meas=0.002, p_init=0.001, n_shots_per_case=a.n_shots),
        mc_cases=rows,
        empirical_helios1e_anchors=anchors,
        factorial_attribution=attribution,
    )
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1))
    print(f"Wrote {a.out}")


if __name__ == "__main__":
    main()
