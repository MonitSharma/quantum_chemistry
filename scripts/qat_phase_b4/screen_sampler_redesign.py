#!/usr/bin/env python3
"""Local-only screening of shallow sampler variants against the fixed target set."""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.build_circuit_pool import CircuitCandidate
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.local_sampling import sample_candidate
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

TARGET = ROOT / "results/qat_phase_b4_2fe2s/target_manifold.json"
GENERATIONS = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
POOL = ROOT / "results/budget_sqd_2fe2s/circuit_pool_manifest.json"
OUT = ROOT / "results/qat_phase_b4_2fe2s/sampler_redesign_local_screen.json"
SHOTS = 2000
NOISE_LEVELS = (0.0, 0.0025)


def load_candidate(row: dict) -> CircuitCandidate:
    return CircuitCandidate(
        candidate_id=row["candidate_id"],
        graph_edges=[[int(x) for x in edge] for edge in row["graph_edges"]],
        spatial_graph_edges=[[int(x) for x in edge] for edge in row["spatial_graph_edges"]],
        graph_weights=[float(x) for x in row["graph_weights"]],
        parameters=[float(x) for x in row["parameters"]],
        seed=int(row["seed"]),
        preparation_convention=row["preparation_convention"],
        depth_before_compilation=int(row["depth_before_compilation"]),
        two_qubit_gates_before_compilation=int(row["two_qubit_gates_before_compilation"]),
        source_hash=row["source_hash"],
        parameter_hash=row["parameter_hash"],
        scientific_rationale=row.get("scientific_rationale", "historical candidate"),
        backend_status="local_screening_candidate",
    )


def variant(base: CircuitCandidate, label: str, scale: float) -> CircuitCandidate:
    params = [float(scale * value) for value in base.parameters]
    payload = {"base": base.source_hash, "candidate_id": label, "parameters": params}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return replace(base, candidate_id=label, parameters=params, parameter_hash=digest, source_hash=digest,
                   scientific_rationale=f"local angle-scale screening variant of {base.candidate_id}")


def audit(candidate: CircuitCandidate, samples: int, noise: float, target_ids: set[tuple[int, int]]) -> dict:
    stream = sample_candidate(candidate, samples, seed=20260813 + len(candidate.candidate_id), bit_flip_probability=noise)
    raw = np.asarray(stream["samples"], dtype=bool)
    # local_sampling emits SQD convention rows (beta MSB..0 then alpha MSB..0)
    determinants = [Determinant.from_sqd_convention(row) for row in raw]
    valid = [det for det in determinants if det.is_valid(15, 15)]
    target_hits = [det for det in valid if (det.alpha, det.beta) in target_ids]
    ordering, meta = rank_quantum_samples(np.asarray([det.to_bool_array(20) for det in valid], dtype=bool), nelec=(15, 15)) if valid else ([], {"frequency": {}})
    unique_target = {(det.alpha, det.beta) for det in target_hits}
    result = {
        "candidate_id": candidate.candidate_id,
        "noise_bit_flip_probability": noise,
        "shots": samples,
        "valid_shots": len(valid),
        "particle_valid_rate": len(valid) / samples,
        "unique_valid_determinants": len(set(valid)),
        "unique_correlated_target_hits": len(unique_target),
        "correlated_target_hit_rate_over_valid_shots": len(target_hits) / len(valid) if valid else 0.0,
        "correlated_target_hit_rate_over_unique_valid": len(unique_target) / len(set(valid)) if valid else 0.0,
        "support_ordering_rule": "frequency_descending,first_seen_ascending,alpha_ascending,beta_ascending",
        "two_qubit_gate_proxy": candidate.two_qubit_gates_before_compilation,
        "depth_proxy": candidate.depth_before_compilation,
    }
    if len(ordering) >= 100:
        h1e, eri, ecore = load_integrals()
        projected = solve_exact_joint_subspace(ordering[:100], h1e, eri, ecore, (15, 15))
        result.update({
            "fixed_budget_K100_energy_Eh": float(projected.variational_energy),
            "fixed_budget_K100_residual_norm": float(projected.residual_norm),
            "fixed_budget_K100_variational": bool(projected.converged),
        })
    else:
        result["fixed_budget_K100_energy_Eh"] = None
    return result


def main() -> int:
    target_payload = json.loads(TARGET.read_text(encoding="utf-8"))
    target_ids = {(int(row["alpha"]), int(row["beta"])) for row in target_payload["target_determinants"]}
    generation_payload = json.loads(GENERATIONS.read_text(encoding="utf-8"))
    pool_payload = json.loads(POOL.read_text(encoding="utf-8"))
    rows = generation_payload["candidates"] + pool_payload["candidates"]
    bases = {row["candidate_id"]: load_candidate(row) for row in rows}
    selected = [bases[name] for name in ("generation_2_hybrid_angle_1", "generation_2_hybrid_angle_2", "generation_2_hybrid_angle_3", "generation_3_hybrid_sparse_plus3", "fe2s2_pool_07")]
    # Scan a modest predeclared scale grid; this remains a local development
    # diagnostic and does not tune against any future quantum outcome.
    candidates = selected + [variant(bases["generation_2_hybrid_angle_3"], f"generation_2_hybrid_angle_3_scale_{scale:g}", scale) for scale in (0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0)]
    results = [audit(candidate, SHOTS, noise, target_ids) for candidate in candidates for noise in NOISE_LEVELS]
    payload = {
        "schema_version": 1,
        "status": "LOCAL_SCREEN_ONLY_NO_PROVIDER_CALLS",
        "target_definition": str(TARGET.relative_to(ROOT)),
        "target_size": len(target_ids),
        "shots_per_variant": SHOTS,
        "noise_levels": list(NOISE_LEVELS),
        "candidates": [{"candidate_id": candidate.candidate_id, "source_hash": candidate.source_hash, "two_qubit_gate_proxy": candidate.two_qubit_gates_before_compilation, "depth_proxy": candidate.depth_before_compilation} for candidate in candidates],
        "results": results,
        "interpretation": "This is a local screening diagnostic. It compares the frozen generation-2 family with graph/angle variants under ideal and calibrated-bit-flip proxy noise. It does not authorize emulator or physical execution and does not replace compilation validation.",
        "new_hqc": 0,
        "new_physical_jobs": 0,
        "provider_calls": 0,
    }
    OUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    best = sorted(results, key=lambda row: (-row["correlated_target_hit_rate_over_valid_shots"], row["two_qubit_gate_proxy"]))[:5]
    print(json.dumps({"variants": len(candidates), "best": best}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
