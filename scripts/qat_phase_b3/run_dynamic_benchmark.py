#!/usr/bin/env python3
"""Run the bounded local B3 dynamic-SCI benchmark.

This runner consumes only the frozen B1/B2 integrals, historical physical
sample arrays, and historical classical proposal lists.  It has no provider,
emulator, costing, or QPU execution path.
"""
from __future__ import annotations

import json
import resource
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.dynamic_sci import records_to_dict, run_dynamic_sci
from scripts.qat_phase_b2.run_phase_b2 import (
    HCI_EH,
    HF,
    NELEC,
    load_classical_proposals,
    load_integrals,
    load_quantum_orderings,
)

OUT = ROOT / "results" / "qat_phase_b3_2fe2s" / "production_dynamic"
MAX_DETERMINANTS = 250
BATCH_SIZE = 50
COEFFICIENT_CORE = None
MAX_ITERATIONS = 8


def run(label: str, method: str, initial, h1e, eri, ecore) -> dict:
    started = time.perf_counter()
    rss_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    dets, records, coefficients = run_dynamic_sci(
        initial,
        h1e,
        eri,
        ecore,
        NELEC,
        method=method,
        max_determinants=MAX_DETERMINANTS,
        batch_size=BATCH_SIZE,
        coefficient_core=COEFFICIENT_CORE,
        max_iterations=MAX_ITERATIONS,
    )
    final = records[-1] if records else None
    energy = float(final.energy_Eh) if final is not None and len(dets) == final.determinant_count + final.retained_candidates else None
    # The returned coefficient map is for the final selected space.  Reuse the
    # last recorded energy only when the final space was diagonalized at that
    # record; otherwise report the final-space energy explicitly below.
    from chemistry.budget_sqd.dynamic_sci import build_sparse_hamiltonian, solve_sparse_ground_state
    matrix, final_stats = build_sparse_hamiltonian(dets, h1e.shape[0], h1e, eri, ecore, NELEC)
    final_energy, _, final_residual = solve_sparse_ground_state(matrix)
    rss_after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    payload = {
        "label": label,
        "method": method,
        "initial_space_size": len(initial),
        "final_space_size": len(dets),
        "final_energy_Eh": final_energy,
        "error_vs_tracker_hci_mHa": (final_energy - HCI_EH) * 1000.0,
        "final_residual_norm": final_residual,
        "returned_coefficients": len(coefficients),
        "wall_time_s_including_final_solve": time.perf_counter() - started,
        "peak_rss_bytes": int(max(rss_before, rss_after)),
        "settings": {
            "max_determinants": MAX_DETERMINANTS,
            "batch_size": BATCH_SIZE,
            "coefficient_core": COEFFICIENT_CORE,
            "max_iterations": MAX_ITERATIONS,
            "common_nelec": list(NELEC),
            "tracker_hci_Eh": HCI_EH,
        },
        "records": records_to_dict(records),
        "final_sparse_build": {
            "raw_connected_candidates": final_stats.raw_connected_candidates,
            "stored_off_diagonal_elements": final_stats.stored_off_diagonal_elements,
            "wall_time_s": final_stats.wall_time_s,
        },
    }
    print(json.dumps({"label": label, "method": method, "final_space_size": len(dets), "energy_Eh": final_energy, "wall_time_s": payload["wall_time_s_including_final_solve"]}), flush=True)
    return payload


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    h1e, eri, ecore = load_integrals()
    orderings = load_quantum_orderings()
    proposals = load_classical_proposals()
    jobs: list[tuple[str, str, list]] = []
    jobs.append(("pure_hf", "HCI_TOP_B", [HF]))
    jobs.append(("classical_asci_seed", "HCI_TOP_B", [HF] + [d for d in proposals["asci"] if d != HF][:5]))
    for label, ordering in orderings.items():
        jobs.append((label, "HCI_TOP_B", [HF] + [d for d in ordering if d != HF][:5]))
    # Cross-method serious attempts use the same common HF starting space and
    # the same downstream cap, so the scoring rule is the only changed factor.
    for method in ("EN_TOP_B", "ASCI_STYLE_TOP_B"):
        jobs.append(("pure_hf", method, [HF]))
    results = [run(label, method, initial, h1e, eri, ecore) for label, method, initial in jobs]
    (OUT / "dynamic_benchmark.json").write_text(json.dumps({
        "schema_version": 1,
        "scope": "local_only_historical_inputs",
        "physical_execute_count": 0,
        "new_emulator_job_count": 0,
        "results": results,
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
