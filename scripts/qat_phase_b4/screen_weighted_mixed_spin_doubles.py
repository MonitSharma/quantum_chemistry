#!/usr/bin/env python3
"""Screen signed coefficient-weighted mixed-spin double excitations locally.

The earlier mixed-spin screen used one common angle for every excitation.  This
diagnostic keeps the same target-derived patterns but assigns each gate a signed
angle proportional to the independent SCI coefficient magnitude.  It is a
zero-HQC design screen, not a provider submission.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

TARGET = ROOT / "results/qat_phase_b4_2fe2s/target_manifold.json"
OUT = ROOT / "results/qat_phase_b4_2fe2s/weighted_mixed_spin_doubles_screen.json"
HF = (1 << 15) - 1
NELEC = (15, 15)
NORB = 20
SHOTS = 2000
NOISE_LEVELS = (0.0, 0.0025)
COUNTS = (4, 8, 12, 20, 40, 80)
ANGLE_SCALES = (1.0, 2.0, 3.0)


def excitation_pattern(row: dict) -> tuple[int, int, int, int] | None:
    alpha, beta = int(row["alpha"]), int(row["beta"])
    ah, ap = HF & ~alpha, alpha & ~HF
    bh, bp = HF & ~beta, beta & ~HF
    if ah.bit_count() == ap.bit_count() == bh.bit_count() == bp.bit_count() == 1:
        return ah.bit_length() - 1, ap.bit_length() - 1, bh.bit_length() - 1, bp.bit_length() - 1
    return None


def apply_mixed_double(state, gate, theta):
    ah, ap, bh, bp = gate
    ah_mask, ap_mask, bh_mask, bp_mask = 1 << ah, 1 << ap, 1 << bh, 1 << bp
    c, s = math.cos(theta / 2.0), math.sin(theta / 2.0)
    out = dict(state)
    contexts = set()
    for alpha, beta in state:
        source = bool(alpha & ah_mask) and not bool(alpha & ap_mask) and bool(beta & bh_mask) and not bool(beta & bp_mask)
        target = bool(alpha & ap_mask) and not bool(alpha & ah_mask) and bool(beta & bp_mask) and not bool(beta & bh_mask)
        if not (source or target):
            continue
        context = (alpha & ~(ah_mask | ap_mask), beta & ~(bh_mask | bp_mask))
        if context in contexts:
            continue
        source_key = (context[0] | ah_mask, context[1] | bh_mask)
        target_key = (context[0] | ap_mask, context[1] | bp_mask)
        source_amp, target_amp = state.get(source_key, 0j), state.get(target_key, 0j)
        out[source_key] = c * source_amp - s * target_amp
        out[target_key] = s * source_amp + c * target_amp
        contexts.add(context)
    return {key: value for key, value in out.items() if abs(value) > 1e-14}


def sample(gates, noise, seed):
    state = {(HF, HF): 1.0 + 0.0j}
    for gate, theta in gates:
        state = apply_mixed_double(state, gate, theta)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    probabilities /= probabilities.sum()
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(SHOTS):
        alpha, beta = keys[int(rng.choice(len(keys), p=probabilities))]
        row = Determinant(alpha, beta).to_bool_array(NORB)
        if noise:
            row ^= rng.random(2 * NORB) < noise
        rows.append(Determinant.from_bool_array(row))
    return rows


def summarize(label, dets, target_ids, h1e, eri, ecore, count, angle_scale, gate_angles):
    valid = [det for det in dets if det.is_valid(*NELEC)]
    ordering, _ = rank_quantum_samples(
        np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool), nelec=NELEC
    ) if valid else ([], {})
    result = {
        "candidate_id": label,
        "pattern_count": count,
        "angle_scale": angle_scale,
        "shots": len(dets),
        "valid_shots": len(valid),
        "particle_valid_rate": len(valid) / len(dets) if dets else 0.0,
        "unique_valid_determinants": len(set(valid)),
        "unique_correlated_target_hits": len({(det.alpha, det.beta) for det in valid if (det.alpha, det.beta) in target_ids}),
        "correlated_target_hit_rate_over_valid_shots": sum((det.alpha, det.beta) in target_ids for det in valid) / len(valid) if valid else 0.0,
        "two_qubit_gate_proxy": count * 16,
        "angle_min": float(min(gate_angles)) if gate_angles else 0.0,
        "angle_max": float(max(gate_angles)) if gate_angles else 0.0,
        "fixed_budget_K100_energy_Eh": None,
        "fixed_budget_K100_residual_norm": None,
    }
    if len(ordering) >= 100:
        projection = solve_exact_joint_subspace(ordering[:100], h1e, eri, ecore, NELEC)
        result["fixed_budget_K100_energy_Eh"] = float(projection.variational_energy)
        result["fixed_budget_K100_residual_norm"] = float(projection.residual_norm)
        result["fixed_budget_K100_variational"] = bool(projection.converged)
    return result


def main() -> int:
    target = json.loads(TARGET.read_text(encoding="utf-8"))
    target_ids = {(int(row["alpha"]), int(row["beta"])) for row in target["target_determinants"]}
    patterns = []
    seen = set()
    for row in target["target_determinants"]:
        pattern = excitation_pattern(row)
        if pattern is None or pattern in seen:
            continue
        seen.add(pattern)
        coefficient = float(row["coefficient"])
        patterns.append((pattern, coefficient))
    h1e, eri, ecore = load_integrals()
    results = []
    for count in COUNTS:
        for angle_scale in ANGLE_SCALES:
            selected = patterns[:count]
            gate_angles = [
                float(2.0 * math.asin(np.clip(angle_scale * abs(coefficient), 0.0, 0.99)) * np.sign(coefficient))
                for _, coefficient in selected
            ]
            gates = list(zip((pattern for pattern, _ in selected), gate_angles))
            label = f"weighted_mixed_double_{count}_scale_{angle_scale:g}"
            for noise in NOISE_LEVELS:
                row = summarize(label, sample(gates, noise, 20260813 + count), target_ids, h1e, eri, ecore, count, angle_scale, gate_angles)
                row["noise_bit_flip_probability"] = noise
                results.append(row)
                print(json.dumps(row, sort_keys=True), flush=True)
    output = {
        "schema_version": 1,
        "status": "LOCAL_SCREEN_ONLY_NO_PROVIDER_CALLS",
        "definition": "Target-derived rank-2 mixed-spin double excitations with signed angles 2 asin(scale*coefficient magnitude).",
        "target_source": str(TARGET.relative_to(ROOT)),
        "shots_per_variant": SHOTS,
        "counts": list(COUNTS),
        "angle_scales": list(ANGLE_SCALES),
        "results": results,
        "new_hqc": 0,
        "new_physical_jobs": 0,
        "provider_calls": 0,
    }
    OUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    ideal = sorted((row for row in results if row["noise_bit_flip_probability"] == 0.0 and row["fixed_budget_K100_energy_Eh"] is not None), key=lambda row: row["fixed_budget_K100_energy_Eh"])
    print(json.dumps({"best_ideal": ideal[:8]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
