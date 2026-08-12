#!/usr/bin/env python3
"""Measure the required B3 frozen-ASCI-tail persistence at K=500/750/1000."""
from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.qat_phase_b2.run_phase_b2 import HF, load_classical_proposals, load_integrals, load_quantum_orderings
from chemistry.budget_sqd.dynamic_sci import build_sparse_hamiltonian, solve_sparse_ground_state

OUT = ROOT / "results" / "qat_phase_b3_2fe2s"
CHECKPOINTS = (500, 750, 1000)


def solve(dets, h1e, eri, ecore):
    started = time.perf_counter()
    matrix, stats = build_sparse_hamiltonian(dets, 20, h1e, eri, ecore)
    energy, _, residual = solve_sparse_ground_state(matrix)
    return energy, residual, stats, time.perf_counter() - started


def main() -> int:
    (OUT / "static_persistence").mkdir(parents=True, exist_ok=True)
    h1e, eri, ecore = load_integrals()
    proposals = load_classical_proposals()
    orderings = load_quantum_orderings()
    rows = []
    for checkpoint in CHECKPOINTS:
        pure_energy, pure_residual, pure_stats, pure_time = solve(proposals["asci"][:checkpoint], h1e, eri, ecore)
        rows.append({"checkpoint": checkpoint, "job": "pure_asci", "energy_Eh": pure_energy, "residual_norm": pure_residual, "margin_vs_pure_asci_mHa": 0.0, "raw_connected_candidates": pure_stats.raw_connected_candidates, "stored_off_diagonal_elements": pure_stats.stored_off_diagonal_elements, "wall_time_s": pure_time})
        for job, ordering in orderings.items():
            seed = [HF] + [det for det in ordering if det != HF][:5]
            dets = list(dict.fromkeys(seed + [det for det in proposals["asci"] if det not in seed]))[:checkpoint]
            energy, residual, stats, elapsed = solve(dets, h1e, eri, ecore)
            rows.append({"checkpoint": checkpoint, "job": job, "energy_Eh": energy, "residual_norm": residual, "margin_vs_pure_asci_mHa": (pure_energy - energy) * 1000.0, "raw_connected_candidates": stats.raw_connected_candidates, "stored_off_diagonal_elements": stats.stored_off_diagonal_elements, "wall_time_s": elapsed})
    csv_path = OUT / "static_persistence/static_tail_persistence.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    summary = {}
    for checkpoint in CHECKPOINTS:
        values = [row for row in rows if row["checkpoint"] == checkpoint and row["job"] != "pure_asci"]
        margins = [float(row["margin_vs_pure_asci_mHa"]) for row in values]
        summary[str(checkpoint)] = {"margins_mHa": {row["job"]: row["margin_vs_pure_asci_mHa"] for row in values}, "positive_jobs": sum(m > 0 for m in margins), "jobs_over_2mHa": sum(m > 2 for m in margins), "jobs_over_1mHa": sum(m > 1 for m in margins)}
    classification = "STATIC_TAIL_SIGNAL_PERSISTS_STRONGLY" if summary["500"]["jobs_over_2mHa"] >= 3 else "STATIC_TAIL_SIGNAL_PERSISTS_PARTIALLY" if summary["500"]["jobs_over_1mHa"] >= 1 else "STATIC_TAIL_SIGNAL_VANISHES"
    payload = {"schema_version": 1, "classification_at_K500": classification, "checkpoints": list(CHECKPOINTS), "summary": summary, "seed_definition": "HF plus five frozen measurement-ranked physical determinants, then frozen ASCI tail", "primary_dynamic_sci": False, "note": "Frozen-tail diagnostic only; not a replacement for iterative selected CI."}
    (OUT / "static_persistence/static_tail_persistence.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
