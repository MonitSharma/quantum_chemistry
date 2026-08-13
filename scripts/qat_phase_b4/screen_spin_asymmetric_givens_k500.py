#!/usr/bin/env python3
"""Screen two-layer Givens circuits with independent alpha/beta strengths.

The frozen generation-2 family uses identical parameters in the alpha and beta
sectors.  This diagnostic keeps the same graph, ordering, and number-preserving
gate family but scales the two spin blocks independently.  It is local-only:
no provider, emulator, or HQC resource is used.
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
from chemistry.budget_sqd.local_sampling import sample_candidate
from scripts.qat_phase_b4.screen_sampler_redesign import load_candidate
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

GENERATIONS = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
OUT = ROOT / "results/qat_phase_b4_2fe2s/spin_asymmetric_givens_k500_screen.json"
SHOTS = 5000
LAYERS = 2
K = 500
NOISE_LEVELS = (0.0, 0.0025)
SCALES = (0.75, 1.0, 1.5, 2.0, 2.5)


def build_candidate(base, alpha_scale: float, beta_scale: float):
    parameters: list[float] = []
    for _ in range(LAYERS):
        for index, value in enumerate(base.parameters):
            scale = alpha_scale if index % 2 == 0 else beta_scale
            parameters.append(float(value) * scale)
    digest = hashlib.sha256(json.dumps({
        "base": base.source_hash,
        "layers": LAYERS,
        "alpha_scale": alpha_scale,
        "beta_scale": beta_scale,
        "parameters": parameters,
    }, sort_keys=True).encode()).hexdigest()
    return replace(
        base,
        candidate_id=(
            f"generation_2_spin_asymmetric_layers_{LAYERS}_"
            f"alpha_{alpha_scale:g}_beta_{beta_scale:g}"
        ),
        graph_edges=base.graph_edges * LAYERS,
        graph_weights=base.graph_weights * LAYERS,
        parameters=parameters,
        depth_before_compilation=base.depth_before_compilation * LAYERS,
        two_qubit_gates_before_compilation=len(parameters),
        source_hash=digest,
        parameter_hash=digest,
        scientific_rationale=(
            "two-layer generation-2 Givens screen with independently scaled "
            "alpha and beta parameters"
        ),
    )


def audit(candidate, noise: float, h1e, eri, ecore) -> dict:
    stream = sample_candidate(
        candidate,
        SHOTS,
        seed=20260813 + len(candidate.candidate_id),
        bit_flip_probability=noise,
    )
    raw = np.asarray(stream["samples"], dtype=bool)
    dets = [Determinant.from_sqd_convention(row) for row in raw]
    valid = [det for det in dets if det.is_valid(15, 15)]
    ordering, _ = rank_quantum_samples(
        np.asarray([det.to_bool_array(20) for det in valid], dtype=bool),
        nelec=(15, 15),
    ) if valid else ([], {})
    row = {
        "candidate_id": candidate.candidate_id,
        "layers": LAYERS,
        "alpha_scale": float(candidate.candidate_id.rsplit("_alpha_", 1)[1].split("_beta_", 1)[0]),
        "beta_scale": float(candidate.candidate_id.rsplit("_beta_", 1)[1]),
        "noise_bit_flip_probability": noise,
        "shots": SHOTS,
        "valid_shots": len(valid),
        "particle_valid_rate": len(valid) / SHOTS,
        "unique_valid_determinants": len(ordering),
        "two_qubit_gate_proxy": candidate.two_qubit_gates_before_compilation,
        "support_sufficient_for_K500": len(ordering) >= K,
        "fixed_budget_K500_energy_Eh": None,
        "fixed_budget_K500_residual_norm": None,
    }
    if len(ordering) >= K:
        projection = solve_exact_joint_subspace(ordering[:K], h1e, eri, ecore, (15, 15))
        row["fixed_budget_K500_energy_Eh"] = float(projection.variational_energy)
        row["fixed_budget_K500_residual_norm"] = float(projection.residual_norm)
        row["fixed_budget_K500_variational"] = bool(projection.converged)
    return row


def main() -> int:
    payload = json.loads(GENERATIONS.read_text(encoding="utf-8"))
    base = load_candidate(next(
        row for row in payload["candidates"]
        if row["candidate_id"] == "generation_2_hybrid_angle_3"
    ))
    h1e, eri, ecore = load_integrals()
    candidates = [
        build_candidate(base, alpha_scale, beta_scale)
        for alpha_scale in SCALES
        for beta_scale in SCALES
    ]
    results = []
    for candidate in candidates:
        for noise in NOISE_LEVELS:
            row = audit(candidate, noise, h1e, eri, ecore)
            results.append(row)
            print(json.dumps(row, sort_keys=True), flush=True)
    output = {
        "schema_version": 1,
        "status": "LOCAL_SCREEN_ONLY_NO_PROVIDER_CALLS",
        "definition": (
            "Two-layer generation-2 hybrid Givens circuits with independent "
            "alpha/beta angle scales; same 40-qubit graph and 152-CX local "
            "compilation envelope as the symmetric two-layer family."
        ),
        "endpoint": "K=500 measurement-only frequency-ranked support",
        "shots_per_variant": SHOTS,
        "layers": LAYERS,
        "scales": list(SCALES),
        "results": results,
        "new_hqc": 0,
        "new_physical_jobs": 0,
        "provider_calls": 0,
    }
    OUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    best = sorted(
        (row for row in results
         if row["noise_bit_flip_probability"] == 0.0
         and row["fixed_budget_K500_energy_Eh"] is not None),
        key=lambda row: row["fixed_budget_K500_energy_Eh"],
    )[:5]
    print(json.dumps({"best_ideal": best}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
