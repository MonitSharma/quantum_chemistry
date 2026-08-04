"""Validate the completed phase-two result package and scientific claims."""
from __future__ import annotations

import csv
import json
import re
import subprocess
from pathlib import Path

import sys
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.phase2_protocol import HARD_CAP_HQC, TARGET, load_authorization, verify_pilot_ancestry

OUT = Path("results/budget_sqd_2fe2s")


def _load(name: str):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def main() -> int:
    errors = []
    try:
        auth = load_authorization()
        verify_pilot_ancestry(auth["immutable_pilot_commit"])
    except Exception as exc:
        errors.append(f"authorization/ancestry: {exc}")
        auth = {}
    required = [
        "account_balance_reconciliation.json", "matched_classical_continuations_v2.json",
        "matched_classical_continuations_v2.csv", "matched_classical_continuations_v2.md",
        "asci_convergence_study.json", "asci_convergence_study.csv", "asci_convergence_study.md",
        "existing_emulator_reanalysis.json", "existing_emulator_reanalysis.csv", "existing_emulator_reanalysis.md",
        "generation_2_provider_failure_analysis.md", "emulator_budget_ledger_phase2.json",
        "helios_1e_phase2_jobs.json", "generation_1_replication_analysis.json",
        "generation_2_replication_analysis.json", "shot_scaling_analysis.json", "shot_scaling_analysis.csv",
        "support_overlap_analysis.json", "invalid_sector_analysis.json", "circuit_ablation_manifest.json",
        "circuit_ablation_local_results.json", "circuit_ablation_emulator_results.json",
        "independent_job_statistics.json", "independent_job_statistics.csv", "final_comparison_table_v2.csv",
        "final_comparison_table_v2.md", "CLAIM_LEDGER.md", "PAPER_METHODS_DRAFT.tex",
        "PAPER_RESULTS_DRAFT.tex", "PAPER_DISCUSSION_DRAFT.tex", "PAPER_LIMITATIONS_DRAFT.tex",
        "PAPER_FIGURE_MANIFEST.md", "PAPER_TABLE_MANIFEST.md", "REPRODUCIBILITY_MANIFEST.json",
        "PHYSICAL_HELIOS_REVIEW_PACKAGE.md", "NEXT_DECISION.md", "FINAL_REPORT.md",
    ]
    for name in required:
        if not (OUT / name).exists():
            errors.append(f"missing phase-two artifact: {name}")
    continuation_path = OUT / "matched_classical_continuations_v2.json"
    if continuation_path.exists():
        payload = _load("matched_classical_continuations_v2.json")
        required_families = {"common_asci_anchor", "common_hf_coupling_anchor", "same_method_anchor"}
        required_grid = {(k, r) for k in (100, 250, 500, 1000) for r in (1, 2, 5, 10)}
        for family in required_families:
            rows = [row for row in payload.get("rows", []) if row.get("family") == family]
            if {(int(row["K"]), int(row["r"])) for row in rows} != required_grid:
                errors.append(f"classical continuation grid incomplete for {family}")
            if any(row.get("status") not in {"ok", "support_shortfall"} for row in rows):
                errors.append(f"invalid continuation status for {family}")
            if any(row.get("status") == "ok" and row.get("final_cardinality") != int(row["K"]) for row in rows):
                errors.append(f"continuation cardinality mismatch for {family}")
    asci_path = OUT / "asci_convergence_study.json"
    if asci_path.exists():
        asci = _load("asci_convergence_study.json")
        if [row.get("iterations") for row in asci.get("rows", [])] != [1, 2, 4, 8, 16]:
            errors.append("ASCI convergence study does not contain the required iteration sequence")
        if asci.get("rows") and asci["rows"][-1].get("label") == "converged_asci" and not all(row.get("convergence_criterion_met") for row in asci["rows"][-1:]):
            errors.append("ASCI convergence label is inconsistent with its criterion")
    ledger_path = OUT / "emulator_budget_ledger_phase2.json"
    if ledger_path.exists():
        ledger = _load("emulator_budget_ledger_phase2.json")
        if ledger.get("target") != TARGET or float(ledger.get("cumulative_predicted_hqc", 0.0)) > HARD_CAP_HQC:
            errors.append("phase-two ledger target or hard budget cap failed")
        if ledger.get("physical_jobs_submitted", 0) != 0:
            errors.append("phase-two ledger reports a physical job")
        for job in ledger.get("jobs", []):
            requires_raw = job.get("status") == "completed"
            if job.get("target", TARGET) != TARGET or (requires_raw and not job.get("raw_response_sha256")) or not job.get("hugr_sha256"):
                errors.append("phase-two job is missing target or raw/HUGR hash provenance")
    claim_path = OUT / "CLAIM_LEDGER.md"
    if claim_path.exists():
        claim_text = claim_path.read_text(encoding="utf-8")
        if not re.search(r"Outcome [A-E]|CANDIDATE_SPECIFIC|REPRODUCIBLE_", claim_text):
            errors.append("claim ledger does not state a permitted scientific outcome")
    result = {"schema_version": 1, "status": "pass" if not errors else "fail", "errors": errors,
              "required_artifacts": len(required), "target": auth.get("target", TARGET)}
    (OUT / "phase2_result_package_validation.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
