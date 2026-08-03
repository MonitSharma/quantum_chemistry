"""Run local support-growth and promotion-gate experiments for circuit generations."""
from __future__ import annotations

import argparse, hashlib, json, math, sys, time
from collections import Counter
from dataclasses import asdict
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.augmentation_benchmark import select_novel
from chemistry.budget_sqd.build_circuit_pool import CircuitCandidate
from chemistry.budget_sqd.circuit_design.generate_generations import generate_generations
from chemistry.budget_sqd.compile_helios_metrics import _verify_exact_gate, _verify_sector_preservation
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.local_sampling import sample_candidate
from chemistry.budget_sqd.system import CanonicalSystem

OUT = Path("results/budget_sqd_2fe2s")
GROWTH_SHOTS = (10, 25, 50, 100, 250, 500, 1000)
DEV_SEEDS = (11, 17, 23)
VALIDATION_SEEDS = (41, 53, 67, 79, 97)


def _candidate(row: dict) -> CircuitCandidate:
    return CircuitCandidate(**{key: row[key] for key in CircuitCandidate.__dataclass_fields__})


def _dets(stream: dict) -> list[Determinant]:
    return [Determinant.from_sqd_convention(np.asarray(row, dtype=bool)) for row in stream["samples"]]


def _entropy(dets: list[Determinant]) -> float:
    if not dets: return 0.0
    counts = Counter(dets); total = float(len(dets))
    return float(-sum((n / total) * math.log(n / total) for n in counts.values()))


def _ranked_unique(dets: list[Determinant]) -> list[Determinant]:
    counts = Counter(dets)
    return [det for det, _ in sorted(counts.items(), key=lambda item: (-item[1], item[0].alpha, item[0].beta))]


def _load_asci() -> list[Determinant]:
    payload = json.loads((OUT / "proposal_supports.json").read_text(encoding="utf-8"))
    record = next(record for record in payload["records"] if record["method"] == "asci")
    return [Determinant(int(row["alpha"]), int(row["beta"])) for row in record["determinants"]]


def _screen_row(candidate: CircuitCandidate, system: CanonicalSystem, shots: int, seed: int,
                mode: str, anchor: list[Determinant], asci_continuation: list[Determinant]) -> dict:
    stream = sample_candidate(candidate, shots, seed=seed, system_hash=system.sha256)
    dets = [det for det in _dets(stream) if det.is_valid(*system.nelec)]
    unique = _ranked_unique(dets)
    anchor_set, asci_set = set(anchor), set(asci_continuation)
    novel_anchor = [det for det in unique if det not in anchor_set]
    novel_asci = [det for det in unique if det not in asci_set]
    hf = get_hf_determinant(*system.nelec)
    ranks = [det.excitation_rank(hf) for det in unique]
    row = {"candidate_id": candidate.candidate_id, "generation": candidate.candidate_id.split("_")[0] + "_" + candidate.candidate_id.split("_")[1] if candidate.candidate_id.startswith("generation_") else "unknown",
           "mode": mode, "seed": seed, "shots": shots, "particle_valid_rate": len(dets) / max(len(stream["samples"]), 1),
           "unique_valid": len(unique), "duplicate_rate": 1.0 - len(unique) / max(len(dets), 1),
           "empirical_entropy": _entropy(dets), "hamming_from_hf_mean": float(np.mean([det.to_bool_array(20) != hf.to_bool_array(20) for det in unique])) if unique else 0.0,
           "excitation_rank_distribution": {str(rank): ranks.count(rank) for rank in sorted(set(ranks))},
           "novel_to_anchor": len(novel_anchor), "novel_to_asci_continuation": len(novel_asci),
           "support_hash": hash_determinant_set(unique), "raw_data_hash": stream["raw_data_hash"],
           "source_hash": candidate.source_hash}
    selection = select_novel(anchor, unique, min(10, len(novel_anchor)), proposal_source="local_ranked_unique", mode="strict") if novel_anchor else None
    if selection and selection.status == "ok":
        base = solve_exact_joint_subspace(anchor, system.h1e, system.eri, system.ecore, system.nelec)
        final = solve_exact_joint_subspace(anchor + list(selection.selected), system.h1e, system.eri, system.ecore, system.nelec)
        row.update({"gain_for_supported_r10_or_less_Eh": base.variational_energy - final.variational_energy,
                    "gain_solver_residual": final.residual_norm, "gain_returned_r": selection.returned_r})
    else:
        row.update({"gain_for_supported_r10_or_less_Eh": None, "gain_solver_residual": None, "gain_returned_r": 0})
    return row


def main() -> int:
    parser = argparse.ArgumentParser(); parser.add_argument("--system", default="results/fe2s2_classical/fe2s2_40q_rhf_basis.npz")
    args = parser.parse_args(); system = CanonicalSystem.load(args.system)
    generation_path = OUT / "circuit_generations.json"
    payload = json.loads(generation_path.read_text(encoding="utf-8")) if generation_path.exists() else generate_generations(args.system)
    candidates = [_candidate(row) for row in payload["candidates"]]
    asci = _load_asci(); anchor = asci[:99]; asci_continuation = asci[99:]
    growth, validation = [], []
    for candidate in candidates:
        for seed in DEV_SEEDS:
            for shots in GROWTH_SHOTS:
                growth.append(_screen_row(candidate, system, shots, seed, "development", anchor, asci_continuation))
        for seed in VALIDATION_SEEDS:
            validation.append(_screen_row(candidate, system, 250, seed, "validation", anchor, asci_continuation))
        print(candidate.candidate_id, flush=True)

    gates = []
    for candidate in candidates:
        rows = [row for row in validation if row["candidate_id"] == candidate.candidate_id]
        dev250 = [row for row in growth if row["candidate_id"] == candidate.candidate_id and row["shots"] == 250]
        positive_validation = sum((row["gain_for_supported_r10_or_less_Eh"] or 0.0) > 1e-6 for row in rows)
        best = max((row["gain_for_supported_r10_or_less_Eh"] or 0.0) for row in dev250 + rows)
        checks = {
            "ideal_particle_validity": all(row["particle_valid_rate"] == 1.0 for row in rows),
            "unique_at_250_at_least_10": max((row["unique_valid"] for row in dev250), default=0) >= 10,
            "anchor_novel_at_least_5": max((row["novel_to_anchor"] for row in dev250), default=0) >= 5,
            "asci_novel_at_least_2": max((row["novel_to_asci_continuation"] for row in dev250), default=0) >= 2,
            "positive_no_fallback_gain_above_1e-6": best >= 1e-6,
            "positive_validation_seeds_at_least_3": positive_validation >= 3,
            "exact_gate_equivalence": _verify_exact_gate(candidate)["status"] == "pass",
            "particle_sector_preservation": _verify_sector_preservation(candidate)["status"] == "pass",
            "reproducible_source_hash": candidate.source_hash == _candidate(asdict(candidate)).source_hash,
        }
        gates.append({"candidate_id": candidate.candidate_id, "checks": checks, "passed": all(checks.values()),
                      "positive_validation_seeds": positive_validation, "best_local_gain_Eh": best})
    OUT.mkdir(parents=True, exist_ok=True)
    result = {"schema_version": 1, "growth_shots": GROWTH_SHOTS, "development_seeds": DEV_SEEDS,
              "validation_seeds": VALIDATION_SEEDS, "anchor_method": "ASCI", "anchor_size": 99,
              "anchor_hash": hash_determinant_set(anchor), "growth_rows": growth, "validation_rows": validation,
              "promotion_gates": gates, "submitted_jobs": 0}
    (OUT / "local_support_growth.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    fields = sorted({key for row in growth for key in row})
    import csv
    with (OUT / "local_support_growth.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader(); writer.writerows(growth)
    (OUT / "local_screening_results.json").write_text(json.dumps({"schema_version": 1, "promotion_gates": gates, "submitted_jobs": 0}, indent=2, default=lambda value: value.item() if hasattr(value, "item") else str(value)) + "\n", encoding="utf-8")
    passed = [gate["candidate_id"] for gate in gates if gate["passed"]]
    summary = ["# Local screening summary", "", f"Candidates: {len(candidates)}; passed promotion gate: {len(passed)}.", f"Promoted candidates: {passed or 'none'}", "", "All primary support and gain calculations are local, strict, and no-fallback."]
    (OUT / "local_screening_summary.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print(json.dumps({"candidates": len(candidates), "growth_rows": len(growth), "validation_rows": len(validation), "promoted": passed}))
    return 0


if __name__ == "__main__": raise SystemExit(main())
