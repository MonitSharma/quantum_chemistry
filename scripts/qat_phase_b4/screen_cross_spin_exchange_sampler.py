#!/usr/bin/env python3
"""Local screen for a cheap cross-spin exchange sampler.

Each target rank-(1,1) pattern is approached by two cross-spin XX+YY-style
exchanges: alpha hole <-> beta particle and beta hole <-> alpha particle.
Individual exchanges leave the desired (N_alpha,N_beta) sector, but the pair
returns to it; measurements are sector-filtered exactly as in SQD.  This is a
local diagnostic, not a provider-ready circuit or authorization.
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
OUT = ROOT / "results/qat_phase_b4_2fe2s/cross_spin_exchange_sampler_screen.json"
NELEC = (15, 15)
NORB = 20
SHOTS = 2000
NOISE_LEVELS = (0.0, 0.0025)
HF_MASK = (1 << 15) - 1
MAX_LOCAL_STATE = 2_000_000


def pattern(row: dict) -> tuple[int, int, int, int] | None:
    alpha, beta = int(row["alpha"]), int(row["beta"])
    ah, ap = HF_MASK & ~alpha, alpha & ~HF_MASK
    bh, bp = HF_MASK & ~beta, beta & ~HF_MASK
    if ah.bit_count() == ap.bit_count() == bh.bit_count() == bp.bit_count() == 1:
        return ah.bit_length() - 1, ap.bit_length() - 1, bh.bit_length() - 1, bp.bit_length() - 1
    return None


def bit(det: tuple[int, int], spin: int, orbital: int) -> bool:
    return bool(det[spin] & (1 << orbital))


def flip(det: tuple[int, int], spin: int, orbital: int) -> tuple[int, int]:
    values = [det[0], det[1]]
    values[spin] ^= 1 << orbital
    return values[0], values[1]


def apply_exchange(state: dict[tuple[int, int], complex], left: tuple[int, int], right: tuple[int, int], theta: float) -> dict[tuple[int, int], complex]:
    if len(state) > MAX_LOCAL_STATE:
        raise RuntimeError(f"local state exceeded safety bound: {len(state)}")
    c, s = math.cos(theta / 2.0), math.sin(theta / 2.0)
    out = dict(state)
    seen: set[tuple[int, int]] = set()
    for det in state:
        if det in seen:
            continue
        l_occ, r_occ = bit(det, *left), bit(det, *right)
        if l_occ == r_occ:
            continue
        other = flip(flip(det, *left), *right)
        a, b = (det, other) if l_occ else (other, det)
        out[a] = c * state.get(a, 0j) - s * state.get(b, 0j)
        out[b] = s * state.get(a, 0j) + c * state.get(b, 0j)
        seen.add(det)
        seen.add(other)
    return {key: value for key, value in out.items() if abs(value) > 1e-14}


def sample(gates: list[tuple[tuple[int, int], tuple[int, int]]], theta: float, noise: float, seed: int) -> np.ndarray:
    state = {(HF_MASK, HF_MASK): 1.0 + 0.0j}
    for left, right in gates:
        state = apply_exchange(state, left, right, theta)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    probabilities /= probabilities.sum()
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(SHOTS):
        det = keys[int(rng.choice(len(keys), p=probabilities))]
        row = Determinant(*det).to_bool_array(NORB)
        if noise:
            row ^= rng.random(2 * NORB) < noise
        rows.append(row)
    return np.asarray(rows, dtype=bool)


def audit(label: str, gates: list[tuple[tuple[int, int], tuple[int, int]]], theta: float, noise: float, target_ids: set[tuple[int, int]]) -> dict:
    samples = sample(gates, theta, noise, 20260813 + len(label))
    dets = [Determinant.from_bool_array(row) for row in samples]
    valid = [det for det in dets if det.is_valid(*NELEC)]
    ordering, _ = rank_quantum_samples(np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool), nelec=NELEC) if valid else ([], {})
    result = {
        "candidate_id": label,
        "gate_count": len(gates),
        "theta": theta,
        "noise_bit_flip_probability": noise,
        "shots": SHOTS,
        "valid_shots": len(valid),
        "particle_valid_rate": len(valid) / SHOTS,
        "unique_valid_determinants": len(set(valid)),
        "unique_correlated_target_hits": len({(det.alpha, det.beta) for det in valid if (det.alpha, det.beta) in target_ids}),
        "correlated_target_hit_rate_over_valid_shots": sum((det.alpha, det.beta) in target_ids for det in valid) / len(valid) if valid else 0.0,
        "two_qubit_gate_proxy": len(gates),
        "fixed_budget_K100_energy_Eh": None,
    }
    if len(ordering) >= 100:
        h1e, eri, ecore = load_integrals()
        projected = solve_exact_joint_subspace(ordering[:100], h1e, eri, ecore, NELEC)
        result.update({"fixed_budget_K100_energy_Eh": float(projected.variational_energy), "fixed_budget_K100_residual_norm": float(projected.residual_norm)})
    return result


def main() -> int:
    payload = json.loads(TARGET.read_text(encoding="utf-8"))
    target_ids = {(int(row["alpha"]), int(row["beta"])) for row in payload["target_determinants"]}
    patterns, seen = [], set()
    for row in payload["target_determinants"]:
        item = pattern(row)
        if item is not None and item not in seen:
            seen.add(item)
            patterns.append(item)
    candidates = []
    # Keep the screen within a bounded sparse-state envelope.  Larger counts
    # were already shown to explode the intermediate spin-sector state space.
    for count in (1, 2, 3, 4, 6, 8):
        gates = []
        for ah, ap, bh, bp in patterns[:count]:
            gates.extend([((0, ah), (1, bp)), ((1, bh), (0, ap))])
        for theta in (0.15, 0.30):
            candidates.append((f"cross_spin_exchange_{count}_patterns_theta_{theta:g}", gates, theta))
    results = [audit(label, gates, theta, noise, target_ids) for label, gates, theta in candidates for noise in NOISE_LEVELS]
    output = {
        "schema_version": 1,
        "status": "LOCAL_SCREEN_ONLY_NO_PROVIDER_CALLS",
        "definition": "Two cross-spin XX+YY-style exchanges per rank-(1,1) target pattern; valid shots are sector-filtered after measurement.",
        "target_source": str(TARGET.relative_to(ROOT)),
        "unique_patterns_available": len(patterns),
        "max_local_state_entries": MAX_LOCAL_STATE,
        "results": results,
        "new_hqc": 0,
        "new_physical_jobs": 0,
        "provider_calls": 0,
    }
    OUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    best = sorted((row for row in results if row["noise_bit_flip_probability"] == 0.0), key=lambda row: (row["fixed_budget_K100_energy_Eh"] is None, row["fixed_budget_K100_energy_Eh"] or 0.0))[:5]
    print(json.dumps({"unique_patterns": len(patterns), "best_ideal": best}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
