#!/usr/bin/env python3
"""Validate B3 provenance, solver, budget, and artifact gates."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results" / "qat_phase_b3_2fe2s"


def fail(message: str) -> None:
    raise AssertionError(message)


def main() -> int:
    protocol = (ROOT / "docs/BUDGET_SQD_SCI_QAT_PHASE_B3_PRODUCTION_PROTOCOL.md").read_text()
    if "FROZEN_LOCAL_ONLY" not in protocol or "physical execution is forbidden" not in protocol or "coefficient_core=None" not in protocol:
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
    if len(benchmark["results"]) < 9 or any(result["settings"].get("coefficient_core") is not None for result in benchmark["results"]):
        fail("bounded dynamic benchmark is incomplete")
    for result in benchmark["results"]:
        if result["final_space_size"] != 250 or result["final_residual_norm"] >= 1e-7:
            fail(f"dynamic result failed final-space/residual gate: {result['label']} {result['method']}")
        if "peak_rss_bytes" not in result or not all(record["generated_candidates"] >= record["unique_external_candidates"] >= record["retained_candidates"] for record in result["records"]):
            fail(f"candidate accounting is inconsistent: {result['label']} {result['method']}")
        if not all("coupling_evaluations" in record and record["coupling_evaluations"] <= record["generated_candidates"] for record in result["records"]):
            fail(f"coupling accounting is incomplete: {result['label']} {result['method']}")
    dice = (BASE / "dice/DICE_SHCI_BUILD_ATTEMPT.md").read_text()
    if "DICE_SHCI_UNAVAILABLE" not in dice or "unsupported option '-fopenmp'" not in dice:
        fail("Dice attempt evidence missing")
    emulator = json.loads((BASE / "emulator_existing/existing_emulator_reanalysis.json").read_text())
    if emulator["new_emulator_job_count"] != 0 or emulator["physical_execute_count"] != 0 or emulator["reusable_completed_npz_count"] != 22:
        fail("historical emulator inventory/budget gate failed")
    decision = json.loads((BASE / "b3_decision_record.json").read_text())
    for key, choices in {
        "programme_classification": {"B3_CLASSICAL_BACKEND_BLOCKED", "B3_NO_QUANTUM_SEED_BENEFIT_ADVANCE_TO_N2", "B3_TRACKER_IMPROVEMENT_WITHOUT_ADVANTAGE"},
        "production_backend_classification": {"B3_PRODUCTION_BACKEND_GOLD", "B3_PRODUCTION_BACKEND_SILVER", "B3_PRODUCTION_BACKEND_BRONZE", "B3_PRODUCTION_BACKEND_FAILED"},
        "quantum_seed_classification": {"B3_QUANTUM_SEED_CONVERGENCE_ACCELERATION_STRONG", "B3_QUANTUM_SEED_CONVERGENCE_ACCELERATION_MIXED", "B3_QUANTUM_DETERMINANT_DISCOVERY_ADVANTAGE_CANDIDATE", "B3_QUANTUM_SEED_EARLY_EFFECT_ONLY", "B3_NO_PRODUCTION_QUANTUM_SEED_BENEFIT", "B3_QUANTUM_SEED_QUESTION_UNRESOLVED"},
        "ranking_support_classification": {"RANKING_BOTTLENECK", "SUPPORT_BOTTLENECK", "CLASSICAL_SEARCH_ERASES_QUANTUM_EFFECT", "SUPPORT_AND_RANKING_COMPETITIVE", "UNRESOLVED"},
    }.items():
        if decision.get(key) not in choices: fail(f"invalid required classification {key}: {decision.get(key)}")
    if decision["hardware_readiness"] != "NO_FURTHER_2FE2S_QPU_RECOMMENDED" or decision["physical_job_submitted"] != "NO":
        fail("hardware readiness decision is not fail-closed")
    ledger = json.loads((BASE / "emulator_budget_ledger.json").read_text())
    if ledger["new_emulator_hqc"] != 0 or ledger["new_emulator_jobs"] != 0 or ledger["provider_calls"] != 0:
        fail("new emulator/provider budget gate failed")
    scaling = json.loads((BASE / "scaling/sparse_scaling_probe.json").read_text())
    if not any(row["requested_K"] == 2500 and row["actual_K"] >= 2000 for row in scaling["rows"]):
        fail("K=2500 scaling probe missing")
    required_figures = [BASE / "figures" / name for name in (
        "01_static_K250_K500_persistence.png", "02_production_classical_convergence.png", "03_dynamic_HCI_EN_ASCI_convergence.png", "04_quantum_vs_classical_seed_convergence.png", "05_late_injection_comparisons.png", "06_candidate_evaluations_to_target.png", "07_determinant_counts_to_target.png", "08_classical_rediscovery_rank.png", "09_coefficient_vs_rediscovery_effort.png", "10_quantum_seed_survival.png", "11_existing_emulator_vs_physical_utility.png", "12_oracle_vs_measurement_support.png", "13_resource_tradeoff_summary.png")]
    required = required_figures + [ROOT / "docs/BUDGET_SQD_SCI_QAT_PHASE_B3_FINAL_REPORT.md", ROOT / "docs/N2_PHASE_C_READINESS.md", BASE / "emulator_existing/EXISTING_EMULATOR_MANIFEST.json"]
    for path in required:
        if not path.is_file():
            fail(f"required artifact missing: {path}")
    for name in ("table_1_mature_backend_comparison.csv", "table_2_production_classical_convergence.csv", "table_3_static_K_persistence.csv", "table_4_start_seeded_quantum_comparison.csv", "table_5_injected_seed_comparison.csv", "table_6_classical_rediscovery.csv", "table_7_existing_emulator_reanalysis.csv", "table_8_optional_new_emulator_results.csv", "table_9_claim_ledger.csv", "table_10_physical_readiness.csv"):
        if not (BASE / "tables" / name).is_file(): fail(f"required table missing: {name}")
    inventory = json.loads((BASE / "emulator_existing/EXISTING_EMULATOR_MANIFEST.json").read_text())
    if inventory.get("completed_archive_count") != 22 or len(inventory.get("rows", [])) != 22:
        fail("existing emulator manifest does not enumerate all 22 reusable arrays")
    strict_root = BASE / "experiments_strict"
    injection = list((strict_root / "injection").glob("anchorK*.json"))
    if len(injection) != 20 or not (strict_root / "injection/injection_manifest.json").is_file():
        fail("strict matched-cardinality injection campaign is incomplete")
    if any(json.loads(path.read_text())["initial_space_size"] != json.loads(path.read_text())["final_space_size"] for path in injection):
        fail("injection cardinality was not matched exactly")
    transfer = json.loads((strict_root / "emulator_existing_dynamic/manifest_and_results.json").read_text())
    if transfer.get("count") != 5 or transfer.get("new_emulator_job_count") != 0:
        fail("strict historical emulator transfer stratum is incomplete")
    print("QAT Phase B3 validator: PASS")
    print("  physical execute count: 0")
    print("  new emulator job count: 0")
    if any(token not in (ROOT / "docs/BUDGET_SQD_SCI_QAT_PHASE_B3_FINAL_REPORT.md").read_text() for token in ("B3_PRODUCTION_BACKEND_FAILED", "B3_QUANTUM_SEED_EARLY_EFFECT_ONLY", "UNRESOLVED", "NO_FURTHER_2FE2S_QPU_RECOMMENDED")):
        fail("final report omits required exact classifications")
    status = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, text=True, capture_output=True, check=True).stdout.strip()
    if status:
        fail("repository is not clean; commit all validated B3 artifacts before final validation")
    print("  static persistence: strong at K=500/750/1000")
    print("  dynamic benchmark results: 9")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as exc:
        print(f"QAT Phase B3 validator: FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
