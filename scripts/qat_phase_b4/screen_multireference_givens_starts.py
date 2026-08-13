#!/usr/bin/env python3
"""Screen shallow Givens sampling from independent classical determinant starts.

This is a diagnostic of the HF-initialization bottleneck.  Starts are selected
from the independent, HF-excluded target manifold and are never mixed with
physical outcomes.  No provider or emulator call is made.
"""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.local_sampling import _apply_givens, sample_candidate
from scripts.qat_phase_b2.run_phase_b2 import load_integrals
from scripts.qat_phase_b4.screen_sampler_redesign import load_candidate

TARGET = ROOT / "results/qat_phase_b4_2fe2s/target_manifold.json"
GENERATIONS = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
OUT = ROOT / "results/qat_phase_b4_2fe2s/multireference_givens_starts.json"
NORB = 20
NOCC = 15
SHOTS = 5000
K = 500
NOISE_LEVELS = (0.0, 0.0025)
SCALES = (1.5, 2.0, 2.5)


def sector_state(initial: int, candidate, block: int) -> dict[int, complex]:
    state = {initial: 1.0 + 0.0j}
    for (q0, q1), theta in zip(candidate.graph_edges, candidate.parameters):
        if q0 // NORB != block or q1 // NORB != block:
            continue
        state = _apply_givens(state, q0 % NORB, q1 % NORB, theta)
    norm = np.sqrt(sum(abs(value) ** 2 for value in state.values()))
    if not np.isclose(norm, 1.0, atol=1e-10):
        raise RuntimeError(f"sector norm drift: {norm}")
    return {bits: amplitude / norm for bits, amplitude in state.items()}


def sample_from_start(candidate, alpha_start: int, beta_start: int, noise: float, seed: int):
    rng = np.random.default_rng(seed)
    alpha = sector_state(alpha_start, candidate, 0)
    beta = sector_state(beta_start, candidate, 1)
    alpha_keys = np.asarray(list(alpha), dtype=np.uint32)
    alpha_prob = np.asarray([abs(alpha[key]) ** 2 for key in alpha_keys], dtype=float)
    alpha_prob /= alpha_prob.sum()
    beta_keys = np.asarray(list(beta), dtype=np.uint32)
    beta_prob = np.asarray([abs(beta[key]) ** 2 for key in beta_keys], dtype=float)
    beta_prob /= beta_prob.sum()
    rows = []
    for _ in range(SHOTS):
        a = int(rng.choice(alpha_keys, p=alpha_prob))
        b = int(rng.choice(beta_keys, p=beta_prob))
        row = np.asarray(
            [(b >> i) & 1 for i in range(19, -1, -1)]
            + [(a >> i) & 1 for i in range(19, -1, -1)],
            dtype=bool,
        )
        if noise:
            row ^= rng.random(40) < noise
        rows.append(row)
    return np.asarray(rows, dtype=bool)


def candidate_for_scale(base, scale: float):
    digest = hashlib.sha256(json.dumps({"base": base.source_hash, "layers": 2, "scale": scale}, sort_keys=True).encode()).hexdigest()
    return replace(
        base,
        candidate_id=f"generation_2_layers_2_scale_{scale:g}_multireference",
        graph_edges=base.graph_edges * 2,
        graph_weights=base.graph_weights * 2,
        parameters=[float(scale * value) for value in base.parameters] * 2,
        depth_before_compilation=base.depth_before_compilation * 2,
        two_qubit_gates_before_compilation=len(base.graph_edges) * 2,
        source_hash=digest,
        parameter_hash=digest,
    )


def main() -> int:
    target = json.loads(TARGET.read_text(encoding="utf-8"))
    starts = [{"label": "HF", "alpha": (1 << NOCC) - 1, "beta": (1 << NOCC) - 1, "rank": 0}]
    for row in target["target_determinants"][:8]:
        starts.append({
            "label": f"target_{len(starts):02d}_rank_{row['excitation_rank_from_hf']}",
            "alpha": int(row["alpha"]),
            "beta": int(row["beta"]),
            "rank": int(row["excitation_rank_from_hf"]),
        })
    target_ids = {(int(row["alpha"]), int(row["beta"])) for row in target["target_determinants"]}
    generation = json.loads(GENERATIONS.read_text(encoding="utf-8"))
    base = load_candidate(next(row for row in generation["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3"))
    h1e, eri, ecore = load_integrals()
    results = []
    for scale in SCALES:
        candidate = candidate_for_scale(base, scale)
        for start in starts:
            for noise in NOISE_LEVELS:
                raw = sample_from_start(candidate, start["alpha"], start["beta"], noise, 20260813 + len(results))
                dets = [Determinant.from_sqd_convention(row) for row in raw]
                valid = [det for det in dets if det.is_valid(15, 15)]
                ordering, _ = rank_quantum_samples(np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool), nelec=(15, 15)) if valid else ([], {})
                row = {
                    "candidate_id": candidate.candidate_id,
                    "start_label": start["label"],
                    "start_alpha": start["alpha"],
                    "start_beta": start["beta"],
                    "start_excitation_rank": start["rank"],
                    "scale": scale,
                    "noise_bit_flip_probability": noise,
                    "shots": SHOTS,
                    "valid_shots": len(valid),
                    "particle_valid_rate": len(valid) / SHOTS,
                    "unique_valid_determinants": len(ordering),
                    "unique_target_hits": len({(det.alpha, det.beta) for det in valid if (det.alpha, det.beta) in target_ids}),
                    "two_qubit_gate_proxy": candidate.two_qubit_gates_before_compilation,
                    "fixed_budget_K500_energy_Eh": None,
                    "fixed_budget_K500_residual_norm": None,
                }
                if len(ordering) >= K:
                    projection = solve_exact_joint_subspace(ordering[:K], h1e, eri, ecore, (15, 15))
                    row["fixed_budget_K500_energy_Eh"] = float(projection.variational_energy)
                    row["fixed_budget_K500_residual_norm"] = float(projection.residual_norm)
                    row["fixed_budget_K500_variational"] = bool(projection.converged)
                results.append(row)
                print(json.dumps(row, sort_keys=True), flush=True)
    output = {
        "schema_version": 1,
        "status": "LOCAL_SCREEN_ONLY_NO_PROVIDER_CALLS",
        "definition": "Two-layer generation-2 Givens sampler initialized from independent classical determinant starts; HF is included only as a baseline.",
        "target_source": str(TARGET.relative_to(ROOT)),
        "shots_per_variant": SHOTS,
        "starts": starts,
        "scales": list(SCALES),
        "results": results,
        "new_hqc": 0,
        "new_physical_jobs": 0,
        "provider_calls": 0,
    }
    OUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    best = sorted((row for row in results if row["noise_bit_flip_probability"] == 0.0 and row["fixed_budget_K500_energy_Eh"] is not None), key=lambda row: row["fixed_budget_K500_energy_Eh"])
    print(json.dumps({"best_ideal": best[:10]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
