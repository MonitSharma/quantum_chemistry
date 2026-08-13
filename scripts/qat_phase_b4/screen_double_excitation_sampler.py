#!/usr/bin/env python3
"""Local screening of a number-preserving mixed-spin double-excitation sampler.

The gates preserve N_alpha and N_beta exactly. Their excitation patterns are
derived from the independent classical target manifold, never from quantum
outcomes. This is a design diagnostic; it does not submit or compile a QPU job.
"""
from __future__ import annotations

import hashlib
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
OUT = ROOT / "results/qat_phase_b4_2fe2s/double_excitation_sampler_screen.json"
NELEC = (15, 15)
NORB = 20
SHOTS = 2000
NOISE_LEVELS = (0.0, 0.0025)


def excitation_pattern(row: dict) -> tuple[int, int, int, int] | None:
    hf = (1 << 15) - 1
    ah = hf & ~int(row["alpha"])
    ap = int(row["alpha"]) & ~hf
    bh = hf & ~int(row["beta"])
    bp = int(row["beta"]) & ~hf
    if ah.bit_count() == ap.bit_count() == bh.bit_count() == bp.bit_count() == 1:
        return (ah.bit_length() - 1, ap.bit_length() - 1, bh.bit_length() - 1, bp.bit_length() - 1)
    return None


def apply_mixed_double(state: dict[tuple[int, int], complex], gate: tuple[int, int, int, int], theta: float) -> dict[tuple[int, int], complex]:
    ah, ap, bh, bp = gate
    ah_mask, ap_mask = 1 << ah, 1 << ap
    bh_mask, bp_mask = 1 << bh, 1 << bp
    c, s = math.cos(theta / 2.0), math.sin(theta / 2.0)
    out = dict(state)
    contexts: set[tuple[int, int]] = set()
    for alpha, beta in state:
        alpha_source = bool(alpha & ah_mask) and not bool(alpha & ap_mask)
        beta_source = bool(beta & bh_mask) and not bool(beta & bp_mask)
        alpha_target = bool(alpha & ap_mask) and not bool(alpha & ah_mask)
        beta_target = bool(beta & bp_mask) and not bool(beta & bh_mask)
        if alpha_source and beta_source:
            context = (alpha & ~(ah_mask | ap_mask), beta & ~(bh_mask | bp_mask))
            if context in contexts:
                continue
            source = (context[0] | ah_mask, context[1] | bh_mask)
            target = (context[0] | ap_mask, context[1] | bp_mask)
            a_source, a_target = state.get(source, 0j), state.get(target, 0j)
            out[source] = c * a_source - s * a_target
            out[target] = s * a_source + c * a_target
            contexts.add(context)
        elif alpha_target and beta_target:
            context = (alpha & ~(ah_mask | ap_mask), beta & ~(bh_mask | bp_mask))
            if context in contexts:
                continue
            source = (context[0] | ah_mask, context[1] | bh_mask)
            target = (context[0] | ap_mask, context[1] | bp_mask)
            a_source, a_target = state.get(source, 0j), state.get(target, 0j)
            out[source] = c * a_source - s * a_target
            out[target] = s * a_source + c * a_target
            contexts.add(context)
    return {key: value for key, value in out.items() if abs(value) > 1e-14}


def sample(gates: list[tuple[int, int, int, int]], theta: float, shots: int, noise: float, seed: int) -> np.ndarray:
    state = {((1 << 15) - 1, (1 << 15) - 1): 1.0 + 0.0j}
    for gate in gates:
        state = apply_mixed_double(state, gate, theta)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    probabilities /= probabilities.sum()
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(shots):
        alpha, beta = keys[int(rng.choice(len(keys), p=probabilities))]
        row = Determinant(alpha, beta).to_bool_array(NORB)
        if noise:
            row ^= rng.random(2 * NORB) < noise
        rows.append(row)
    return np.asarray(rows, dtype=bool)


def audit(label: str, gates: list[tuple[int, int, int, int]], theta: float, noise: float, target_ids: set[tuple[int, int]]) -> dict:
    samples = sample(gates, theta, SHOTS, noise, 20260813 + len(label))
    dets = [Determinant.from_bool_array(row) for row in samples]
    valid = [det for det in dets if det.is_valid(*NELEC)]
    ordering, _ = rank_quantum_samples(np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool), nelec=NELEC) if valid else ([], {})
    h1e, eri, ecore = load_integrals()
    result = {
        "candidate_id": label,
        "gate_count": len(gates),
        "angle": theta,
        "noise_bit_flip_probability": noise,
        "shots": SHOTS,
        "valid_shots": len(valid),
        "particle_valid_rate": len(valid) / SHOTS,
        "unique_valid_determinants": len(set(valid)),
        "unique_correlated_target_hits": len({(det.alpha, det.beta) for det in valid if (det.alpha, det.beta) in target_ids}),
        "correlated_target_hit_rate_over_valid_shots": sum((det.alpha, det.beta) in target_ids for det in valid) / len(valid) if valid else 0.0,
        "estimated_two_qubit_gate_proxy": len(gates) * 16,
        "variational_energy_K100_Eh": None,
    }
    if len(ordering) >= 100:
        projection = solve_exact_joint_subspace(ordering[:100], h1e, eri, ecore, NELEC)
        result["variational_energy_K100_Eh"] = float(projection.variational_energy)
        result["residual_norm_K100"] = float(projection.residual_norm)
    return result


def main() -> int:
    payload = json.loads(TARGET.read_text(encoding="utf-8"))
    target_ids = {(int(row["alpha"]), int(row["beta"])) for row in payload["target_determinants"]}
    gates = []
    seen = set()
    for row in payload["target_determinants"]:
        pattern = excitation_pattern(row)
        if pattern is not None and pattern not in seen:
            seen.add(pattern)
            gates.append(pattern)
    candidates = []
    for count in (4, 8, 12, 20, 40, 80):
        for theta in (0.15, 0.30):
            candidates.append((f"targeted_mixed_double_{count}_theta_{theta:g}", gates[:count], theta))
    results = [audit(label, selected, theta, noise, target_ids) for label, selected, theta in candidates for noise in NOISE_LEVELS]
    output = {
        "schema_version": 1,
        "status": "LOCAL_SCREEN_ONLY_NO_PROVIDER_CALLS",
        "design_definition": "Mixed alpha/beta double-excitation rotations preserve (N_alpha,N_beta) and use the highest-coefficient independent target-manifold rank-2 patterns. Gate decomposition is not yet frozen; the 16 two-qubit/gate proxy is optimistic planning metadata only.",
        "decomposition_diagnostic": "results/qat_phase_b4_2fe2s/double_gate_decomposition_estimate.json reports 94 CX for generic and 25 CX for a structured exact four-qubit synthesis in the local Qiskit basis; this sampler is not hardware-ready.",
        "target_source": str(TARGET.relative_to(ROOT)),
        "unique_gate_patterns_available": len(gates),
        "gate_patterns_used": [{"alpha_hole": a, "alpha_particle": b, "beta_hole": c, "beta_particle": d} for a, b, c, d in gates[:12]],
        "results": results,
        "new_hqc": 0,
        "new_physical_jobs": 0,
        "provider_calls": 0,
    }
    OUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    best = sorted((row for row in results if row["noise_bit_flip_probability"] == 0.0), key=lambda row: (row["variational_energy_K100_Eh"] if row["variational_energy_K100_Eh"] is not None else 0.0))[:5]
    print(json.dumps({"unique_gate_patterns": len(gates), "best_ideal": best}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
