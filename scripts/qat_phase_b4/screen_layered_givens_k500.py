#!/usr/bin/env python3
"""Screen repeated shallow Givens layers at the physical-study K=500 endpoint."""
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
from chemistry.budget_sqd.local_sampling import sample_candidate
from scripts.qat_phase_b4.screen_sampler_redesign import load_candidate
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

GENERATIONS = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
OUT = ROOT / "results/qat_phase_b4_2fe2s/layered_givens_k500_screen.json"
SHOTS = 10000
K = 500
NOISE_LEVELS = (0.0, 0.0025)


def layered(base, layers: int, scale: float):
    edges = base.graph_edges * layers
    params = [float(scale * value) for value in base.parameters] * layers
    weights = base.graph_weights * layers
    label = f"generation_2_hybrid_angle_3_layers_{layers}_scale_{scale:g}"
    digest = hashlib.sha256(json.dumps({"base": base.source_hash, "layers": layers, "scale": scale}, sort_keys=True).encode()).hexdigest()
    return replace(base, candidate_id=label, graph_edges=edges, parameters=params, graph_weights=weights,
                   depth_before_compilation=base.depth_before_compilation * layers,
                   two_qubit_gates_before_compilation=len(edges), source_hash=digest, parameter_hash=digest,
                   scientific_rationale=f"local repeated-Givens layer screen: layers={layers}, scale={scale:g}")


def main() -> int:
    payload = json.loads(GENERATIONS.read_text(encoding="utf-8"))
    base = load_candidate(next(row for row in payload["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3"))
    candidates = [layered(base, layers, scale) for layers in (1, 2, 3) for scale in (0.75, 1.0, 1.5, 2.0)]
    h1e, eri, ecore = load_integrals()
    results = []
    for candidate in candidates:
        for noise in NOISE_LEVELS:
            stream = sample_candidate(candidate, SHOTS, seed=20260813 + len(candidate.candidate_id), bit_flip_probability=noise)
            raw = np.asarray(stream["samples"], dtype=bool)
            dets = [Determinant.from_sqd_convention(row) for row in raw]
            valid = [det for det in dets if det.is_valid(15, 15)]
            ordering, _ = rank_quantum_samples(np.asarray([det.to_bool_array(20) for det in valid], dtype=bool), nelec=(15, 15)) if valid else ([], {})
            row = {
                "candidate_id": candidate.candidate_id,
                "layers": candidate.depth_before_compilation // base.depth_before_compilation,
                "scale": float(candidate.candidate_id.rsplit("scale_", 1)[1]),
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
    OUT.write_text(json.dumps({
        "schema_version": 1,
        "status": "LOCAL_SCREEN_ONLY_NO_PROVIDER_CALLS",
        "endpoint": "K=500 measurement-only frequency-ranked support",
        "shots_per_variant": SHOTS,
        "results": results,
        "new_hqc": 0,
        "new_physical_jobs": 0,
        "provider_calls": 0,
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
