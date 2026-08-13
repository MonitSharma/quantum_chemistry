#!/usr/bin/env python3
"""Fit a shallow spin-separable Givens circuit to independent target marginals."""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.local_sampling import sample_candidate
from scripts.qat_phase_b4.screen_sampler_redesign import load_candidate
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

TARGET = ROOT / "results/qat_phase_b4_2fe2s/target_manifold.json"
GENERATIONS = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
OUT = ROOT / "results/qat_phase_b4_2fe2s/givens_target_marginal_optimization.json"
NORB = 20
NOCC = 15
LAYERS = 3
SHOTS = 10000


def target_marginal() -> np.ndarray:
    payload = json.loads(TARGET.read_text(encoding="utf-8"))
    rows = payload["target_determinants"]
    weights = np.asarray([float(row["absolute_coefficient"]) ** 2 for row in rows], dtype=float)
    weights /= weights.sum()
    marginal = np.zeros(NORB, dtype=float)
    for weight, row in zip(weights, rows):
        alpha = int(row["alpha"])
        marginal += weight * np.asarray([(alpha >> orbital) & 1 for orbital in range(NORB)], dtype=float)
    return marginal


def projected_occupations(spatial_edges: list[tuple[int, int]], angles: np.ndarray) -> np.ndarray:
    coeff = np.eye(NORB, dtype=float)
    for layer in range(LAYERS):
        for edge_index, (q0, q1) in enumerate(spatial_edges):
            theta = float(angles[layer * len(spatial_edges) + edge_index])
            c, s = np.cos(theta / 2.0), np.sin(theta / 2.0)
            old0, old1 = coeff[q0].copy(), coeff[q1].copy()
            coeff[q0] = c * old0 - s * old1
            coeff[q1] = s * old0 + c * old1
    return np.sum(coeff[:, :NOCC] ** 2, axis=1)


def build_candidate(base, spatial_edges, angles):
    params = []
    for layer in range(LAYERS):
        for q0, q1 in spatial_edges:
            value = float(angles[layer * len(spatial_edges) + spatial_edges.index((q0, q1))])
            params.extend([value, value])
    digest = hashlib.sha256(json.dumps({"base": base.source_hash, "layers": LAYERS, "angles": params}, sort_keys=True).encode()).hexdigest()
    return replace(base, candidate_id="generation_2_target_marginal_3layer", graph_edges=base.graph_edges * LAYERS,
                   graph_weights=base.graph_weights * LAYERS, parameters=params,
                   depth_before_compilation=base.depth_before_compilation * LAYERS,
                   two_qubit_gates_before_compilation=len(params), source_hash=digest, parameter_hash=digest,
                   scientific_rationale="three-layer Givens angles fitted to HF-excluded independent target-manifold one-body marginal")


def main() -> int:
    payload = json.loads(GENERATIONS.read_text(encoding="utf-8"))
    base = load_candidate(next(row for row in payload["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3"))
    spatial_edges = [(int(edge[0]), int(edge[1])) for edge in base.spatial_graph_edges]
    target = target_marginal()
    initial = np.asarray([float(value) for value in base.parameters[0::2]] * LAYERS, dtype=float)
    objective = lambda angles: projected_occupations(spatial_edges, angles) - target
    fit = least_squares(objective, initial, bounds=(-np.pi, np.pi), max_nfev=120, xtol=1e-10, ftol=1e-10, gtol=1e-10)
    candidate = build_candidate(base, spatial_edges, fit.x)
    stream = sample_candidate(candidate, SHOTS, seed=20260813, bit_flip_probability=0.0)
    dets = [Determinant.from_sqd_convention(row) for row in np.asarray(stream["samples"], dtype=bool)]
    valid = [det for det in dets if det.is_valid(15, 15)]
    ordering, meta = rank_quantum_samples(np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool), nelec=(15, 15))
    h1e, eri, ecore = load_integrals()
    endpoints = {}
    for k in (100, 500):
        endpoints[str(k)] = None
        if len(ordering) >= k:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, (15, 15))
            endpoints[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm)}
    output = {
        "schema_version": 1,
        "status": "LOCAL_SCREEN_ONLY_NO_PROVIDER_CALLS",
        "target_definition": str(TARGET.relative_to(ROOT)),
        "fit_objective": "unweighted one-body alpha-marginal residual against top-1000 independent target determinants",
        "layers": LAYERS,
        "two_qubit_gate_proxy": len(candidate.graph_edges),
        "target_marginal": target.tolist(),
        "fitted_marginal": projected_occupations(spatial_edges, fit.x).tolist(),
        "initial_marginal_residual_l2": float(np.linalg.norm(objective(initial))),
        "final_marginal_residual_l2": float(np.linalg.norm(objective(fit.x))),
        "optimizer": {"success": bool(fit.success), "status": int(fit.status), "message": str(fit.message), "nfev": int(fit.nfev), "cost": float(fit.cost)},
        "parameters": [float(value) for value in candidate.parameters],
        "shots": SHOTS,
        "valid_shots": len(valid),
        "particle_valid_rate": len(valid) / SHOTS,
        "unique_valid_determinants": len(ordering),
        "endpoints": endpoints,
        "new_hqc": 0,
        "new_physical_jobs": 0,
        "provider_calls": 0,
    }
    OUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"fit": output["optimizer"], "initial_residual": output["initial_marginal_residual_l2"], "final_residual": output["final_marginal_residual_l2"], "unique_valid": len(ordering), "endpoints": endpoints}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
