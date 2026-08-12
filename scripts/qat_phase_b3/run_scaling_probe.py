#!/usr/bin/env python3
"""Bounded sparse selected-space scaling probe at K=500..5000.

This is a resource audit, not a production convergence claim: it builds and
diagonalizes frozen ASCI selected spaces without changing the B3 protocol or
submitting jobs.
"""
from __future__ import annotations

import json
import resource
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.dynamic_sci import build_sparse_hamiltonian, solve_sparse_ground_state
from scripts.qat_phase_b2.run_phase_b2 import load_classical_proposals, load_integrals


def main() -> int:
    h1e, eri, ecore = load_integrals()
    proposals = load_classical_proposals()["asci"]
    rows = []
    for k in (500, 750, 1000, 2500, 5000):
        dets = proposals[:k]
        started = time.perf_counter(); cpu0 = resource.getrusage(resource.RUSAGE_SELF)
        matrix, stats = build_sparse_hamiltonian(dets, 20, h1e, eri, ecore, (15, 15))
        energy, _, residual = solve_sparse_ground_state(matrix)
        cpu1 = resource.getrusage(resource.RUSAGE_SELF)
        rows.append({"requested_K": k, "actual_K": len(dets), "energy_Eh": energy, "residual_norm": residual, "raw_connected_candidates": stats.raw_connected_candidates, "stored_off_diagonal_elements": stats.stored_off_diagonal_elements, "build_wall_time_s": stats.wall_time_s, "total_wall_time_s": time.perf_counter()-started, "cpu_user_s": cpu1.ru_utime-cpu0.ru_utime, "cpu_system_s": cpu1.ru_stime-cpu0.ru_stime, "peak_rss_bytes": int(cpu1.ru_maxrss), "status": "completed" if len(dets) == k else "support_shortfall"})
        print(json.dumps(rows[-1]), flush=True)
    out = ROOT / "results/qat_phase_b3_2fe2s/scaling"
    out.mkdir(parents=True, exist_ok=True)
    (out / "sparse_scaling_probe.json").write_text(json.dumps({"schema_version": 1, "scope": "frozen_ASCI_selected_space_resource_probe", "rows": rows, "dynamic_production": False, "physical_execute_count": 0, "new_emulator_job_count": 0}, indent=2, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
