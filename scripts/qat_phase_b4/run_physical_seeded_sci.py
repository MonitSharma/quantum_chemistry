#!/usr/bin/env python3
"""Bounded zero-HQC production-SCI reanalysis of the five physical streams.

This is deliberately separate from the historical B3 outputs.  It applies the
same deterministic HCI_TOP_B selector to measurement-only quantum orderings,
matched classical ASCI additions, and pure HF at a larger K cap.  It does not
call a provider or use the quantum samples to rerank determinants.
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
    run_dynamic_sci,
    solve_sparse_ground_state,
)
from scripts.qat_phase_b2.run_phase_b2 import (
    HCI_EH,
    load_classical_proposals,
    load_integrals,
    load_quantum_orderings,
    NELEC,
    NORB,
)

OUT = ROOT / "results/qat_phase_b4_2fe2s/physical_seeded_sci_k2000_cap.json"
HF = get_hf_determinant(*NELEC)
MAX_DETERMINANTS = 2000
BATCH_SIZE = 50
MAX_ITERATIONS = 10


def det_dict(det: Determinant) -> dict[str, int]:
    return {"alpha": int(det.alpha), "beta": int(det.beta)}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run_case(label: str, initial: list[Determinant], h1e, eri, ecore) -> dict:
    if len(initial) > MAX_DETERMINANTS:
        raise ValueError(f"initial space exceeds K cap: {len(initial)}")
    started = time.perf_counter()
    cpu_start = resource.getrusage(resource.RUSAGE_SELF)
    dets, records, coefficients = run_dynamic_sci(
        initial,
        h1e,
        eri,
        ecore,
        NELEC,
        method="HCI_TOP_B",
        max_determinants=MAX_DETERMINANTS,
        batch_size=BATCH_SIZE,
        coefficient_core=None,
        max_iterations=MAX_ITERATIONS,
        trace=None,
    )
    matrix, stats = build_sparse_hamiltonian(dets, NORB, h1e, eri, ecore, NELEC)
    energy, _, residual = solve_sparse_ground_state(matrix)
    cpu_end = resource.getrusage(resource.RUSAGE_SELF)
    return {
        "label": label,
        "initial_space_size": len(initial),
        "initial_determinants": [det_dict(det) for det in initial],
        "final_space_size": len(dets),
        "final_energy_Eh": float(energy),
        "error_vs_tracker_hci_mHa": float((energy - HCI_EH) * 1000.0),
        "target_crossed": bool(energy < HCI_EH),
        "final_residual_norm": float(residual),
        "candidate_evaluations": int(sum(record.generated_candidates for record in records)),
        "unique_external_candidates": int(sum(record.unique_external_candidates for record in records)),
        "iterations": len(records),
        "wall_time_s": float(time.perf_counter() - started),
        "cpu_user_s": float(cpu_end.ru_utime - cpu_start.ru_utime),
        "cpu_system_s": float(cpu_end.ru_stime - cpu_start.ru_stime),
        "peak_rss_bytes": int(cpu_end.ru_maxrss),
        "sparse_stats": stats.__dict__,
        "coefficients_recorded": len(coefficients),
    }


def main() -> int:
    global MAX_ITERATIONS, OUT
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", nargs="+", default=list(__import__("scripts.qat_phase_b2.run_phase_b2", fromlist=["JOB_PATHS"]).JOB_PATHS))
    parser.add_argument("--max-iterations", type=int, default=MAX_ITERATIONS)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    MAX_ITERATIONS = args.max_iterations
    OUT = ROOT / args.output if not args.output.is_absolute() else args.output
    h1e, eri, ecore = load_integrals()
    orderings = load_quantum_orderings()
    proposals = load_classical_proposals()
    classical = [det for det in proposals["asci"] if det != HF][:5]
    rows: list[dict] = []
    for job, ordering in orderings.items():
        if job not in args.jobs:
            continue
        quantum = [det for det in ordering if det != HF][:5]
        if len(quantum) < 5:
            raise ValueError(f"{job} has fewer than five usable measured additions")
        rows.append(run_case(f"{job}_pure_hf", [HF], h1e, eri, ecore))
        rows.append(run_case(f"{job}_quantum_r5", [HF] + quantum, h1e, eri, ecore))
        rows.append(run_case(f"{job}_classical_asci_r5", [HF] + classical, h1e, eri, ecore))
        print(json.dumps({"job": job, "latest": rows[-3:]}, sort_keys=True), flush=True)
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_COMPLETE",
        "hamiltonian": "2fe_2s_30e_20o",
        "hci_reference_Eh": HCI_EH,
        "settings": {
            "method": "HCI_TOP_B",
            "max_determinants": MAX_DETERMINANTS,
            "batch_size": BATCH_SIZE,
            "max_iterations": MAX_ITERATIONS,
            "cap_interpretation": "K=2000 is a hard cap; achieved K depends on the explicit iteration limit and must be reported from each row.",
            "nelec": list(NELEC),
            "norb": NORB,
        },
        "quantum_seed_ordering": "measurement_only_frequency_then_first_seen; no Hamiltonian reranking",
        "source_provenance": {
            "quantum_seed_provenance": "results/qat_phase_b2_2fe2s/seeds/quantum/quantum_seed_provenance.json",
            "canonical_hamiltonian_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
            "physical_sample_sha256": {
                job: sha256(path)
                for job, path in __import__("scripts.qat_phase_b2.run_phase_b2", fromlist=["JOB_PATHS"]).JOB_PATHS.items()
            },
        },
        "provider_calls": 0,
        "new_hqc": 0,
        "results": rows,
    }
    OUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(OUT.relative_to(ROOT)), "rows": len(rows), "target_crossings": sum(row["target_crossed"] for row in rows)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
