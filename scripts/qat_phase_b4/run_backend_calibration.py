#!/usr/bin/env python3
"""Calibrate the internal dynamic-SCI path against the local Dice checkpoint.

This script is strictly local: it reads the frozen B1 Hamiltonian, performs
no provider calls, and writes only B4 calibration evidence.
"""
from __future__ import annotations

import json
import resource
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.dynamic_sci import build_sparse_hamiltonian, run_dynamic_sci, solve_sparse_ground_state
from scripts.qat_phase_b2.run_phase_b2 import HCI_EH, HF, NELEC, NORB, load_integrals

OUT = ROOT / "results/qat_phase_b4_2fe2s/backend_calibration.json"
CAPS = (250, 500, 1000, 2000)


def run_case(cap: int, h1e, eri, ecore) -> dict:
    started = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    dets, records, coefficients = run_dynamic_sci(
        [HF], h1e, eri, ecore, NELEC,
        method="HCI_TOP_B",
        max_determinants=cap,
        batch_size=50,
        coefficient_core=None,
        max_iterations=20,
    )
    matrix, stats = build_sparse_hamiltonian(dets, NORB, h1e, eri, ecore, NELEC)
    energy, _, residual = solve_sparse_ground_state(matrix)
    after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {
        "requested_max_determinants": cap,
        "final_determinants": len(dets),
        "final_energy_Eh": energy,
        "error_vs_tracker_hci_mHa": (energy - HCI_EH) * 1000.0,
        "final_residual_norm": residual,
        "records": [record.__dict__ for record in records],
        "returned_coefficients": len(coefficients),
        "final_sparse_build": stats.__dict__,
        "wall_time_s": time.perf_counter() - started,
        "peak_rss_bytes": int(max(before, after)),
    }


def main() -> int:
    h1e, eri, ecore = load_integrals()
    results = [run_case(cap, h1e, eri, ecore) for cap in CAPS]
    payload = {
        "schema_version": 1,
        "phase": "B4_MATURE_BACKEND_CALIBRATION",
        "scope": "local_only_frozen_hamiltonian",
        "method": "HCI_TOP_B",
        "initial_space": "HF",
        "nelec": list(NELEC),
        "norb": NORB,
        "tracker_hci_Eh": HCI_EH,
        "dice_reference": "results/qat_phase_b4_2fe2s/dice/production_result.json",
        "results": results,
        "new_hqc": 0,
        "new_physical_jobs": 0,
        "provider_calls": 0,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"caps": CAPS, "final_energies": [r["final_energy_Eh"] for r in results]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
