#!/usr/bin/env python3
"""Evaluate local sampler variants at the physical-study K=500 endpoint."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.local_sampling import sample_candidate
from chemistry.budget_sqd.determinants import Determinant
from scripts.qat_phase_b4.screen_sampler_redesign import load_candidate, variant
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

GENERATIONS = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
POOL = ROOT / "results/budget_sqd_2fe2s/circuit_pool_manifest.json"
OUT = ROOT / "results/qat_phase_b4_2fe2s/local_sampler_k500_screen.json"
SHOTS = 10000
K = 500
NOISE_LEVELS = (0.0, 0.0025)


def main() -> int:
    generation_payload = json.loads(GENERATIONS.read_text(encoding="utf-8"))
    pool_payload = json.loads(POOL.read_text(encoding="utf-8"))
    rows = generation_payload["candidates"] + pool_payload["candidates"]
    bases = {row["candidate_id"]: load_candidate(row) for row in rows}
    base = bases["generation_2_hybrid_angle_3"]
    candidates = [variant(base, f"generation_2_hybrid_angle_3_scale_{scale:g}", scale) for scale in (1.0, 1.5, 2.0, 2.5, 3.0)]
    candidates += [bases["generation_3_hybrid_sparse_plus3"], bases["fe2s2_pool_07"]]
    h1e, eri, ecore = load_integrals()
    results = []
    for candidate in candidates:
        for noise in NOISE_LEVELS:
            stream = sample_candidate(candidate, SHOTS, seed=20260813 + len(candidate.candidate_id), bit_flip_probability=noise)
            raw = np.asarray(stream["samples"], dtype=bool)
            # local_sampling emits beta-MSB..0 + alpha-MSB..0 SQD rows.
            determinants = [Determinant.from_sqd_convention(row) for row in raw]
            valid = [det for det in determinants if det.is_valid(15, 15)]
            ordering, meta = rank_quantum_samples(
                np.asarray([det.to_bool_array(20) for det in valid], dtype=bool),
                nelec=(15, 15),
            ) if valid else ([], {"valid_shots": 0, "particle_valid_rate": 0.0})
            row = {
                "candidate_id": candidate.candidate_id,
                "noise_bit_flip_probability": noise,
                "shots": SHOTS,
                "valid_shots": len(valid),
                "particle_valid_rate": len(valid) / SHOTS,
                "unique_valid_determinants": len(ordering),
                "two_qubit_gate_proxy": candidate.two_qubit_gates_before_compilation,
                "fixed_budget_K500_energy_Eh": None,
                "fixed_budget_K500_residual_norm": None,
                "support_sufficient_for_K500": len(ordering) >= K,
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
        "endpoint": "K=500 measurement-only frequency-ranked support",
        "shots_per_variant": SHOTS,
        "target_hamiltonian": "2fe_2s_30e_20o",
        "results": results,
        "new_hqc": 0,
        "new_physical_jobs": 0,
        "provider_calls": 0,
    }
    OUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
