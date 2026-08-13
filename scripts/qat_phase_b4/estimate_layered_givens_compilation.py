#!/usr/bin/env python3
"""Compile the layered Givens candidates locally and record gate counts."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from qiskit import transpile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.build_circuit_pool import build_qiskit_circuit
from scripts.qat_phase_b4.screen_layered_givens_k500 import layered
from scripts.qat_phase_b4.screen_sampler_redesign import load_candidate

GENERATIONS = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
OUT = ROOT / "results/qat_phase_b4_2fe2s/layered_givens_compilation.json"


def main() -> int:
    payload = json.loads(GENERATIONS.read_text(encoding="utf-8"))
    base = load_candidate(next(row for row in payload["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3"))
    results = []
    for layers in (1, 2, 3):
        candidate = layered(base, layers, 2.0)
        circuit = build_qiskit_circuit(candidate, measure=False)
        compiled = transpile(circuit, basis_gates=["rz", "sx", "x", "cx"], optimization_level=3)
        results.append({
            "candidate_id": candidate.candidate_id,
            "layers": layers,
            "logical_two_qubit_givens": len(candidate.graph_edges),
            "compiled_operations": {str(key): int(value) for key, value in compiled.count_ops().items()},
            "compiled_two_qubit_cx": int(compiled.count_ops().get("cx", 0)),
            "compiled_depth": int(compiled.depth()),
            "basis_gates": ["rz", "sx", "x", "cx"],
        })
    output = {"schema_version": 1, "status": "LOCAL_TRANSPILE_ONLY", "results": results, "new_hqc": 0, "new_physical_jobs": 0, "provider_calls": 0}
    OUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(output, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
