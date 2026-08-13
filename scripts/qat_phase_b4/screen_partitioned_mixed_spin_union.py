#!/usr/bin/env python3
"""Screen a compiler-aware union of compact mixed-spin double-excitation circuits.

The top 40 independent rank-2 target patterns are partitioned into four fixed
10-pattern circuits.  Each circuit is simulated locally at 2,000 shots and the
four measurement-only supports are unioned before fixed-K SCI ranking.  This is
a zero-HQC diagnostic; it does not submit or cost provider jobs.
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
from chemistry.budget_sqd.local_sampling import sample_candidate
from scripts.qat_phase_b2.run_phase_b2 import load_integrals
from scripts.qat_phase_b4.screen_sampler_redesign import load_candidate

TARGET = ROOT / "results/qat_phase_b4_2fe2s/target_manifold.json"
GENERATIONS = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
OUT = ROOT / "results/qat_phase_b4_2fe2s/partitioned_mixed_spin_union.json"
NELEC = (15, 15)
NORB = 20
HF = (1 << 15) - 1
SHOTS = 2000
THETA = 0.30
NOISE_LEVELS = (0.0, 0.0025)
PARTITIONS = 4
PATTERNS_PER_PARTITION = 10
STRUCTURED_CX_PER_PATTERN = 25


def excitation_pattern(row: dict) -> tuple[int, int, int, int] | None:
    alpha, beta = int(row["alpha"]), int(row["beta"])
    ah = HF & ~alpha
    ap = alpha & ~HF
    bh = HF & ~beta
    bp = beta & ~HF
    if ah.bit_count() == ap.bit_count() == bh.bit_count() == bp.bit_count() == 1:
        return (
            ah.bit_length() - 1,
            ap.bit_length() - 1,
            bh.bit_length() - 1,
            bp.bit_length() - 1,
        )
    return None


def apply_mixed_double(
    state: dict[tuple[int, int], complex],
    gate: tuple[int, int, int, int],
    theta: float,
) -> dict[tuple[int, int], complex]:
    ah, ap, bh, bp = gate
    ah_mask, ap_mask = 1 << ah, 1 << ap
    bh_mask, bp_mask = 1 << bh, 1 << bp
    c, s = math.cos(theta / 2.0), math.sin(theta / 2.0)
    out = dict(state)
    contexts: set[tuple[int, int]] = set()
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


def sample(gates: list[tuple[int, int, int, int]], noise: float, seed: int) -> list[Determinant]:
    state = {(HF, HF): 1.0 + 0.0j}
    for gate in gates:
        state = apply_mixed_double(state, gate, THETA)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    probabilities /= probabilities.sum()
    rng = np.random.default_rng(seed)
    output = []
    for _ in range(SHOTS):
        alpha, beta = keys[int(rng.choice(len(keys), p=probabilities))]
        row = Determinant(alpha, beta).to_bool_array(NORB)
        if noise:
            row ^= rng.random(2 * NORB) < noise
        output.append(Determinant.from_bool_array(row))
    return output


def summarize(label: str, dets: list[Determinant], target_ids: set[tuple[int, int]], h1e, eri, ecore) -> dict:
    valid = [det for det in dets if det.is_valid(*NELEC)]
    ordering, _ = rank_quantum_samples(
        np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool),
        nelec=NELEC,
    ) if valid else ([], {})
    row = {
        "label": label,
        "shots_total": len(dets),
        "valid_shots": len(valid),
        "particle_valid_rate": len(valid) / len(dets) if dets else 0.0,
        "unique_valid_determinants": len(set(valid)),
        "unique_target_hits": len({(det.alpha, det.beta) for det in valid if (det.alpha, det.beta) in target_ids}),
        "target_hits_over_valid_shots": sum((det.alpha, det.beta) in target_ids for det in valid) / len(valid) if valid else 0.0,
        "support_size_after_frequency_ranking": len(ordering),
        "energy_endpoints": {},
    }
    for k in (100, 500):
        if len(ordering) < k:
            row["energy_endpoints"][str(k)] = None
            continue
        projection = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
        row["energy_endpoints"][str(k)] = {
            "energy_Eh": float(projection.variational_energy),
            "residual_norm": float(projection.residual_norm),
            "variational": bool(projection.converged),
        }
    return row


def main() -> int:
    target = json.loads(TARGET.read_text(encoding="utf-8"))
    target_ids = {(int(row["alpha"]), int(row["beta"])) for row in target["target_determinants"]}
    gates = []
    seen = set()
    for row in target["target_determinants"]:
        pattern = excitation_pattern(row)
        if pattern is not None and pattern not in seen:
            seen.add(pattern)
            gates.append(pattern)
        if len(gates) >= PARTITIONS * PATTERNS_PER_PARTITION:
            break
    if len(gates) != PARTITIONS * PATTERNS_PER_PARTITION:
        raise RuntimeError("target manifold does not contain the requested rank-2 patterns")
    partitions = [gates[i:i + PATTERNS_PER_PARTITION] for i in range(0, len(gates), PATTERNS_PER_PARTITION)]
    h1e, eri, ecore = load_integrals()
    results = []
    for noise in NOISE_LEVELS:
        streams = [sample(partition, noise, 20260813 + index) for index, partition in enumerate(partitions)]
        for index, (partition, stream) in enumerate(zip(partitions, streams), start=1):
            result = summarize(f"partition_{index}", stream, target_ids, h1e, eri, ecore)
            result["noise_bit_flip_probability"] = noise
            result["pattern_count"] = len(partition)
            result["structured_cx_estimate"] = len(partition) * STRUCTURED_CX_PER_PATTERN
            results.append(result)
            print(json.dumps(result, sort_keys=True), flush=True)
        union = [det for stream in streams for det in stream]
        result = summarize("union_of_four_partitions", union, target_ids, h1e, eri, ecore)
        result["noise_bit_flip_probability"] = noise
        result["pattern_count"] = len(gates)
        result["structured_cx_estimate_per_partition"] = PATTERNS_PER_PARTITION * STRUCTURED_CX_PER_PATTERN
        result["total_shots_across_partitions"] = len(union)
        results.append(result)
        print(json.dumps(result, sort_keys=True), flush=True)
        generation_payload = json.loads(GENERATIONS.read_text(encoding="utf-8"))
        base = load_candidate(next(
            row for row in generation_payload["candidates"]
            if row["candidate_id"] == "generation_2_hybrid_angle_3"
        ))
        # The strongest local Givens screen: two layers, scale 2, sampled at
        # the same 2,000-shot stream size as each mixed-spin partition.
        from dataclasses import replace
        givens_edges = base.graph_edges * 2
        givens_params = [2.0 * value for value in base.parameters] * 2
        givens = replace(
            base,
            candidate_id="generation_2_hybrid_angle_3_layers_2_scale_2_union_component",
            graph_edges=givens_edges,
            graph_weights=base.graph_weights * 2,
            parameters=givens_params,
            depth_before_compilation=base.depth_before_compilation * 2,
            two_qubit_gates_before_compilation=len(givens_edges),
        )
        givens_stream = sample_candidate(
            givens, SHOTS, seed=20260901, bit_flip_probability=noise
        )
        givens_dets = [
            Determinant.from_sqd_convention(row)
            for row in np.asarray(givens_stream["samples"], dtype=bool)
        ]
        hybrid = union + givens_dets
        hybrid_result = summarize(
            "mixed_spin_union_plus_two_layer_givens", hybrid, target_ids, h1e, eri, ecore
        )
        hybrid_result["noise_bit_flip_probability"] = noise
        hybrid_result["mixed_spin_partition_shots"] = len(union)
        hybrid_result["givens_component_shots"] = len(givens_dets)
        hybrid_result["givens_component_two_qubit_gate_proxy"] = len(givens_edges)
        hybrid_result["total_shots_across_components"] = len(hybrid)
        results.append(hybrid_result)
        print(json.dumps(hybrid_result, sort_keys=True), flush=True)
    output = {
        "schema_version": 1,
        "status": "LOCAL_SCREEN_ONLY_NO_PROVIDER_CALLS",
        "definition": "Four fixed 10-pattern mixed-spin rank-2 circuits; supports are unioned using measurement-only frequency ranking.",
        "target_source": str(TARGET.relative_to(ROOT)),
        "partitions": PARTITIONS,
        "patterns_per_partition": PATTERNS_PER_PARTITION,
        "patterns": [
            {"alpha_hole": ah, "alpha_particle": ap, "beta_hole": bh, "beta_particle": bp}
            for ah, ap, bh, bp in gates
        ],
        "theta": THETA,
        "shots_per_partition": SHOTS,
        "structured_cx_estimate_per_pattern": STRUCTURED_CX_PER_PATTERN,
        "results": results,
        "new_hqc": 0,
        "new_physical_jobs": 0,
        "provider_calls": 0,
    }
    OUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"union_results": [row for row in results if row["label"] == "union_of_four_partitions"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
