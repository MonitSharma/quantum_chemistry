#!/usr/bin/env python3
"""Validate B3 provenance, solver, budget, and artifact gates."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results" / "qat_phase_b3_2fe2s"


def fail(message: str) -> None:
    raise AssertionError(message)


def main() -> int:
    protocol = (ROOT / "docs/BUDGET_SQD_SCI_QAT_PHASE_B3_PRODUCTION_PROTOCOL.md").read_text()
    if "FROZEN_LOCAL_ONLY" not in protocol or "physical execution is forbidden" not in protocol:
        fail("B3 protocol is not frozen local-only")
    dynamic_source = (ROOT / "chemistry/budget_sqd/dynamic_sci.py").read_text()
    for token in ("connected_determinants", "HCI_THRESHOLD", "EN_TOP_B", "ASCI_STYLE_TOP_B", "build_sparse_hamiltonian"):
        if token not in dynamic_source:
            fail(f"dynamic solver missing {token}")
    if "build_hamiltonian_matrix" in dynamic_source or "joint_hamiltonian_matvec" in dynamic_source:
        fail("B3 dynamic solver calls legacy all-pairs path")
    persistence = json.loads((BASE / "static_persistence/static_tail_persistence.json").read_text())
    if persistence["classification_at_K500"] != "STATIC_TAIL_SIGNAL_PERSISTS_STRONGLY":
        fail("static persistence classification changed unexpectedly")
    if any(persistence["summary"][str(k)]["jobs_over_2mHa"] < 3 for k in (500, 750, 1000)):
        fail("required static persistence checkpoints are incomplete")
    benchmark = json.loads((BASE / "production_dynamic/dynamic_benchmark.json").read_text())
    if benchmark["physical_execute_count"] != 0 or benchmark["new_emulator_job_count"] != 0:
        fail("B3 execution boundary violated")
    if len(benchmark["results"]) < 9:
        fail("bounded dynamic benchmark is incomplete")
    for result in benchmark["results"]:
        if result["final_space_size"] != 250 or result["final_residual_norm"] >= 1e-7:
            fail(f"dynamic result failed final-space/residual gate: {result['label']} {result['method']}")
        if not all(record["generated_candidates"] >= record["unique_external_candidates"] >= record["retained_candidates"] for record in result["records"]):
            fail(f"candidate accounting is inconsistent: {result['label']} {result['method']}")
    dice = (BASE / "dice/DICE_SHCI_BUILD_ATTEMPT.md").read_text()
    if "DICE_SHCI_UNAVAILABLE" not in dice or "unsupported option '-fopenmp'" not in dice:
        fail("Dice attempt evidence missing")
    emulator = json.loads((BASE / "emulator_existing/existing_emulator_reanalysis.json").read_text())
    if emulator["new_emulator_job_count"] != 0 or emulator["physical_execute_count"] != 0 or emulator["reusable_completed_npz_count"] != 22:
        fail("historical emulator inventory/budget gate failed")
    required = [BASE / "figures/static_tail_persistence.png", BASE / "figures/dynamic_endpoint_errors.png", ROOT / "docs/BUDGET_SQD_SCI_QAT_PHASE_B3_FINAL_REPORT.md"]
    for path in required:
        if not path.is_file():
            fail(f"required artifact missing: {path}")
    print("QAT Phase B3 validator: PASS")
    print("  physical execute count: 0")
    print("  new emulator job count: 0")
    print("  static persistence: strong at K=500/750/1000")
    print("  dynamic benchmark results: 9")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as exc:
        print(f"QAT Phase B3 validator: FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
