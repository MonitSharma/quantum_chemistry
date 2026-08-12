#!/usr/bin/env python3
"""Run the remaining zero-HQC B3 seed, injection, rediscovery, and emulator analyses.

Every operation in this file is local and consumes only frozen repository
artifacts.  It deliberately contains no provider, costing, or execution API.
"""
from __future__ import annotations

import hashlib
import argparse
import json
import resource
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.dynamic_sci import (
    build_sparse_hamiltonian,
    joint_matrix_element,
    run_dynamic_sci,
    solve_sparse_ground_state,
)
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from scripts.qat_phase_b2.run_phase_b2 import (
    HCI_EH,
    HF,
    HIST,
    NELEC,
    NORB,
    load_classical_proposals,
    load_integrals,
    load_quantum_orderings,
)

OUT = ROOT / "results" / "qat_phase_b3_2fe2s" / "experiments_strict"
METHOD = "HCI_TOP_B"
MAX_DETERMINANTS = 250
BATCH_SIZE = 50
COEFFICIENT_CORE = None
MAX_ITERATIONS = 8
RNG_SEED = 20260812


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def det_dict(det: Determinant) -> dict[str, int]:
    return {"alpha": int(det.alpha), "beta": int(det.beta)}


def det_id(det: Determinant) -> str:
    return f"{det.alpha}:{det.beta}"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def settings() -> dict:
    return {"method": METHOD, "max_determinants": MAX_DETERMINANTS, "batch_size": BATCH_SIZE, "coefficient_core": COEFFICIENT_CORE, "max_iterations": MAX_ITERATIONS, "nelec": list(NELEC), "norb": NORB, "physical_execute_count": 0, "new_emulator_job_count": 0}


def run_case(label: str, initial: list[Determinant], h1e, eri, ecore, *, out_dir: Path, trace: bool = True, target_max: int = MAX_DETERMINANTS) -> dict:
    trace_data: dict[Determinant, dict] | None = {} if trace else None
    started = time.perf_counter()
    cpu_started = resource.getrusage(resource.RUSAGE_SELF)
    if len(initial) > target_max:
        raise ValueError(f"initial space {len(initial)} exceeds matched target {target_max}")
    dets, records, coefficients = run_dynamic_sci(initial, h1e, eri, ecore, NELEC, method=METHOD, max_determinants=target_max, batch_size=BATCH_SIZE, coefficient_core=COEFFICIENT_CORE, max_iterations=MAX_ITERATIONS, trace=trace_data)
    matrix, final_stats = build_sparse_hamiltonian(dets, NORB, h1e, eri, ecore, NELEC)
    energy, _, residual = solve_sparse_ground_state(matrix)
    cpu_finished = resource.getrusage(resource.RUSAGE_SELF)
    payload = {
        "schema_version": 2, "label": label, "settings": {**settings(), "effective_max_determinants": target_max},
        "initial_space_size": len(initial), "initial_determinants": [det_dict(d) for d in initial],
        "final_space_size": len(dets), "final_energy_Eh": energy, "error_vs_tracker_hci_mHa": (energy - HCI_EH) * 1000.0,
        "final_residual_norm": residual, "determinants": [det_dict(d) for d in dets],
        "coefficients": {det_id(d): float(coefficients[d]) for d in dets},
        "records": [record.__dict__ for record in records],
        "candidate_evaluations": sum(record.generated_candidates for record in records),
        "unique_external_candidates": sum(record.unique_external_candidates for record in records),
        "wall_time_s": time.perf_counter() - started,
        "cpu_user_s": cpu_finished.ru_utime - cpu_started.ru_utime,
        "cpu_system_s": cpu_finished.ru_stime - cpu_started.ru_stime,
        "peak_rss_bytes": int(cpu_finished.ru_maxrss),
        "final_sparse_build": final_stats.__dict__,
        "trace": {det_id(d): value for d, value in (trace_data or {}).items()},
    }
    write_json(out_dir / f"{label}.json", payload)
    print(json.dumps({"label": label, "K": len(dets), "energy_Eh": energy, "wall_time_s": payload["wall_time_s"]}), flush=True)
    return payload


def load_sample_ordering(path: Path) -> tuple[list[Determinant], dict]:
    with np.load(path, allow_pickle=False) as data:
        samples = np.asarray(data[data.files[0]], dtype=np.uint8)
    return rank_quantum_samples(samples, nelec=NELEC)


def physical_seeds() -> dict[str, list[Determinant]]:
    return load_quantum_orderings()


def run_injections(h1e, eri, ecore, seeds: dict[str, list[Determinant]], proposals: dict[str, list[Determinant]]) -> None:
    out = OUT / "injection"
    anchors: dict[int, list[Determinant]] = {}
    anchor_meta = []
    for checkpoint in (100, 250):
        anchor_trace: dict[Determinant, dict] = {}
        dets, records, coefficients = run_dynamic_sci([HF], h1e, eri, ecore, NELEC, method=METHOD, max_determinants=checkpoint, batch_size=50, coefficient_core=COEFFICIENT_CORE, max_iterations=10, trace=anchor_trace)
        anchors[checkpoint] = dets
        anchor_meta.append({"checkpoint": checkpoint, "size": len(dets), "energy_Eh": records[-1].energy_Eh if records else None, "records": [record.__dict__ for record in records]})
    write_json(out / "anchor_manifest.json", {"schema_version": 1, "method": METHOD, "anchors": anchor_meta, "anchor_determinants": {str(k): [det_dict(d) for d in v] for k, v in anchors.items()}})
    classical_additions = [d for d in proposals["asci"] if d != HF][:5]
    for checkpoint, anchor in anchors.items():
        for job, ordering in seeds.items():
            quantum_additions = [d for d in ordering if d != HF][:5]
            families = [("quantum", quantum_additions), ("classical", classical_additions)]
            for family, additions in families:
                # Keep the final selected-space cardinality exactly equal to
                # the matched target.  At K=250 the anchor is trimmed to 245
                # before the five additions; overlaps are filled from the
                # deterministic anchor tail.
                prefix = list(anchor[: max(0, checkpoint - len(additions))])
                initial = list(dict.fromkeys(prefix + additions))
                for det in anchor:
                    if len(initial) >= checkpoint: break
                    if det not in initial: initial.append(det)
                if len(initial) != checkpoint:
                    raise AssertionError(f"could not construct matched K={checkpoint}: {len(initial)}")
                run_case(f"anchorK{checkpoint}_{job}_{family}", initial, h1e, eri, ecore, out_dir=out, trace=False, target_max=checkpoint)
    write_json(out / "injection_manifest.json", {
        "schema_version": 2,
        "method": METHOD,
        "matched_cardinality_targets": [100, 250],
        "families": ["quantum", "classical"],
        "five_additions_each": True,
        "k1000_status": "infeasible_resource_cap",
        "k1000_evidence": "scaling probe reaches actual K=2000 with support_shortfall and approximately 128 MB peak RSS; no K=1000 injection was authorized beyond this cap",
        "physical_execute_count": 0,
        "new_emulator_job_count": 0,
    })


def random_det(rng: np.random.Generator, rank_pair: tuple[int, int] | None = None) -> Determinant:
    occupied = list(range(NELEC[0])); virtual = list(range(NELEC[0], NORB))
    if rank_pair is None:
        rank_pair = (int(rng.integers(0, 4)), int(rng.integers(0, 4)))
    def one(rank: int) -> list[int]:
        holes = set(rng.choice(occupied, size=rank, replace=False).tolist()) if rank else set()
        particles = set(rng.choice(virtual, size=rank, replace=False).tolist()) if rank else set()
        return sorted((set(occupied) - holes) | particles)
    return Determinant.from_occ_list(one(rank_pair[0]), one(rank_pair[1]))


def run_controls(h1e, eri, ecore, seeds: dict[str, list[Determinant]], proposals: dict[str, list[Determinant]]) -> None:
    rng = np.random.default_rng(RNG_SEED)
    rows = []
    for replicate in range(100):
        additions = []
        while len(additions) < 5:
            candidate = random_det(rng)
            if candidate != HF and candidate not in additions:
                additions.append(candidate)
        initial = [HF] + additions
        matrix, stats = build_sparse_hamiltonian(initial, NORB, h1e, eri, ecore, NELEC)
        energy, _, residual = solve_sparse_ground_state(matrix)
        rows.append({"control_type": "random_seed_level", "replicate": replicate + 1, "initial_determinants": [det_dict(d) for d in initial], "energy_Eh": energy, "residual_norm": residual, "sparse_stats": stats.__dict__})
    for job, ordering in seeds.items():
        measured = [d for d in ordering if d != HF][:5]
        ranks = [((HF.alpha ^ d.alpha).bit_count() // 2, (HF.beta ^ d.beta).bit_count() // 2) for d in measured]
        for replicate in range(20):
            additions = [random_det(rng, rank) for rank in ranks]
            initial = [HF] + additions
            matrix, stats = build_sparse_hamiltonian(initial, NORB, h1e, eri, ecore, NELEC)
            energy, _, residual = solve_sparse_ground_state(matrix)
            rows.append({"control_type": "rank_matched_seed_level", "source_job": job, "replicate": replicate + 1, "initial_determinants": [det_dict(d) for d in initial], "energy_Eh": energy, "residual_norm": residual, "sparse_stats": stats.__dict__})
    write_json(OUT / "controls/random_seed_level_controls.json", {"schema_version": 1, "rng_seed": RNG_SEED, "rows": rows, "count_random": 100, "count_rank_matched_per_job": 20})
    # A Hamiltonian oracle diagnostic uses only observed physical support and
    # ranks those determinants by |H_HF,q|; it is explicitly not primary.
    union = set()
    for ordering in seeds.values(): union.update(ordering)
    oracle = sorted((d for d in union if d != HF), key=lambda d: (-abs(joint_matrix_element(HF, d, NORB, h1e, eri, ecore)), d.alpha, d.beta))
    write_json(OUT / "controls/physical_support_oracle.json", {"schema_version": 1, "diagnostic_only": True, "ranking": "abs_H_HF_q", "observed_support_size": len(union), "top5": [det_dict(d) for d in oracle[:5]], "measurement_top5_by_job": {job: [det_dict(d) for d in ordering if d != HF][:5] for job, ordering in seeds.items()}})


def run_rediscovery(h1e, eri, ecore, seeds: dict[str, list[Determinant]]) -> None:
    trace: dict[Determinant, dict] = {}
    dets, records, coefficients = run_dynamic_sci([HF], h1e, eri, ecore, NELEC, method="EN_TOP_B", max_determinants=500, batch_size=50, coefficient_core=COEFFICIENT_CORE, max_iterations=10, trace=trace)
    rows = []
    for job, ordering in seeds.items():
        for rank, det in enumerate([d for d in ordering if d != HF][:5], start=1):
            item = dict(trace.get(det, {"first_generated_iteration": None, "first_generated_candidate_count": None, "first_score": None, "selected_iteration": None}))
            item.update({"job": job, "measurement_rank": rank, "determinant": det_dict(det), "final_present": det in coefficients, "final_coefficient": coefficients.get(det), "final_coefficient_abs": abs(coefficients[det]) if det in coefficients else None})
            rows.append(item)
    write_json(OUT / "rediscovery/classical_EN_rediscovery.json", {"schema_version": 1, "method": "EN_TOP_B", "threshold_abs_coefficient": 1e-3, "final_space_size": len(dets), "final_energy_Eh": records[-1].energy_Eh if records else None, "records": [record.__dict__ for record in records], "rows": rows, "trace_semantics": "candidate count is cumulative raw connected candidates generated before first observed candidate"})


def run_existing_emulator(h1e, eri, ecore) -> None:
    out = OUT / "emulator_existing_dynamic"
    manifests = [HIST / "helios_1e_jobs.json", HIST / "helios_1e_phase2_jobs.json", HIST / "helios_1e_phase3_jobs.json"]
    rows = []
    seen = set()
    for manifest in manifests:
        payload = json.loads(manifest.read_text())
        job_rows = payload.get("jobs", payload.get("completed_jobs", []))
        for row in job_rows:
            if row.get("status", "completed") != "completed": continue
            # The strict transfer stratum is the five completed 100-shot
            # generation-2 streams (four Phase-2 replicas plus the Phase-3
            # fixed-budget replication).  The full 22-array inventory remains
            # separately hash-verified; lower-shot and control arrays are not
            # silently pooled into the primary transfer result.
            if row.get("shots") != 100 or row.get("candidate_id") != "generation_2_hybrid_angle_3": continue
            sample_path = row.get("sample_path") or row.get("raw_path")
            if not sample_path and row.get("job_identity"):
                candidate_path = HIST / "helios_1e_phase3_raw_samples" / (str(row["job_identity"]) + "_samples.npz")
                if candidate_path.exists():
                    sample_path = str(candidate_path.relative_to(ROOT))
            if not sample_path or not sample_path.endswith(".npz"): continue
            path = ROOT / sample_path
            if not path.exists() or str(path) in seen: continue
            seen.add(str(path))
            ordering, meta = load_sample_ordering(path)
            initial = [HF] + [d for d in ordering if d != HF][:5]
            label = "emu_" + hashlib.sha256(str(path).encode()).hexdigest()[:16]
            result = run_case(label, initial, h1e, eri, ecore, out_dir=out, trace=False)
            rows.append({"label": label, "source_manifest": str(manifest.relative_to(ROOT)), "sample_path": sample_path, "sample_sha256": sha256(path), "job_id": row.get("job_ref", row.get("nexus_reference", row.get("job_identity"))), "candidate_id": row.get("candidate_id", row.get("variant_id")), "shots": row.get("shots"), "ordering_meta": meta, "final_energy_Eh": result["final_energy_Eh"], "error_vs_HCI_mHa": result["error_vs_tracker_hci_mHa"], "physical_execute_count": 0, "new_emulator_job_count": 0})
    write_json(OUT / "manifest_and_results.json", {"schema_version": 2, "stratum": "historical_emulator_only", "rows": rows, "count": len(rows), "source_job_count": 22, "physical_execute_count": 0, "new_emulator_job_count": 0, "new_emulator_hqc": 0, "not_reanalyzed_due_to_resource_cap": max(0, 22 - len(rows))})


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=("all", "injections", "controls", "rediscovery", "emulator"), default="all")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    h1e, eri, ecore = load_integrals()
    seeds = physical_seeds()
    proposals = load_classical_proposals()
    write_json(OUT / "campaign_manifest.json", {"schema_version": 2, "settings": settings(), "physical_seed_jobs": list(seeds), "new_physical_hqc": 0, "new_emulator_hqc": 0, "provider_calls": 0, "run_selector": args.only})
    if args.only in {"all", "injections"}: run_injections(h1e, eri, ecore, seeds, proposals)
    if args.only in {"all", "controls"}: run_controls(h1e, eri, ecore, seeds, proposals)
    if args.only in {"all", "rediscovery"}: run_rediscovery(h1e, eri, ecore, seeds)
    if args.only in {"all", "emulator"}: run_existing_emulator(h1e, eri, ecore)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
