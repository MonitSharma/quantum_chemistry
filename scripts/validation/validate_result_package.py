"""Validate the committed BUDGET-SQD result package without cloud access."""
from __future__ import annotations

import csv
import json
import subprocess
from pathlib import Path

OUT = Path("results/budget_sqd_2fe2s")


def load(name: str):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def main() -> int:
    errors: list[str] = []
    required = [
        "audit_initial.json", "system_manifest.json", "system_manifest.md",
        "slater_condon_validation.json", "classical_ek_curves.csv",
        "classical_ek_curves.json", "classical_ek_summary.md",
        "circuit_pool_manifest.json", "helios_preflight.json",
        "helios_preflight.md", "helios_syntax_checker_costs.json", "augmentation_protocol.json",
        "hardware_campaign_plan.json", "completion_status.json",
        "FINAL_REPORT.md", "WORKLOG.md", "goal_initial_audit.json",
        "strong_classical_continuations.json", "strong_classical_continuations.csv",
        "strong_classical_augmentation.json", "strong_classical_augmentation.md",
        "circuit_generations.json", "chemistry_graph_sources.json",
        "angle_optimization_results.json", "local_support_growth.json",
        "local_support_growth.csv", "local_screening_results.json",
        "local_screening_summary.md", "strict_no_fallback_augmentation.json",
        "strict_no_fallback_augmentation.md", "ITERATION_LOG.md",
        "emulator_budget_ledger.json", "helios_1e_jobs.json",
        "helios_1e_analysis.json", "helios_1e_analysis.md",
        "emulator_replication.json", "final_comparison_table.csv",
        "final_comparison_table.md", "NEXT_DECISION.md",
    ]
    missing = [name for name in required if not (OUT / name).is_file()]
    errors.extend(f"missing artifact: {name}" for name in missing)
    if errors:
        result = {"schema_version": 1, "status": "fail", "errors": errors}
        (OUT / "result_package_validation.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result, indent=2))
        return 1

    manifest = load("system_manifest.json")
    if (manifest["n_qubits"], manifest["n_electrons"], manifest["n_alpha"], manifest["n_beta"]) != (40, 30, 15, 15):
        errors.append("canonical sector/qubit metadata mismatch")
    if len(manifest["files"]["canonical_npz_sha256"]) != 64 or len(manifest["files"]["generated_fcidump_sha256"]) != 64:
        errors.append("canonical file hash is not SHA-256")
    if manifest["reference"]["source"] != "canonical NPZ field e_tracker_hci":
        errors.append("reference source is not frozen to e_tracker_hci")
    if any(Path(value).is_absolute() for value in manifest["files"].values()):
        errors.append("manifest contains an absolute path")

    with (OUT / "classical_ek_curves.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    ks = {int(row["K"]) for row in rows}
    if len(rows) != 322 or ks != {25, 50, 100, 250, 500, 1000, 2000}:
        errors.append(f"unexpected classical curve shape: rows={len(rows)}, K={sorted(ks)}")
    required_methods = {
        "uniform", "hf_singles_doubles_random", "hf_singles_doubles_diagonal",
        "hf_coupling", "mp2_proxy", "denominator_proxy", "diagonal_connected", "asci",
    }
    methods = {row.get("method") for row in rows}
    if methods != required_methods:
        errors.append(f"classical baseline method set mismatch: {sorted(methods)}")
    for method in required_methods:
        method_rows = [row for row in rows if row.get("method") == method]
        if {int(row["K"]) for row in method_rows} != ks:
            errors.append(f"classical baseline {method} does not cover every requested K")
    for method in ("uniform", "hf_singles_doubles_random"):
        seed_values = {row.get("seed") for row in rows if row.get("method") == method and row.get("seed") not in ("", None)}
        if len(seed_values) != 20:
            errors.append(f"stochastic baseline {method} does not have 20 independent seeds")
    if any(row["status"] != "ok" for row in rows):
        errors.append("classical curve contains non-certified rows")
    for row in rows:
        try:
            if row.get("nonzero_count", "") not in ("", None):
                if int(row["nonzero_count"]) < 1 or int(row.get("peak_python_allocated_bytes", 0)) < 0:
                    errors.append("classical curve has invalid optional solver resource metadata")
                    break
                if row.get("resource_metadata_source") != "frozen_proposal_hamiltonian_refresh":
                    errors.append("classical curve resource metadata source is not identified")
                    break
            if row.get("structural_nonzero_count", "") not in ("", None):
                if int(row["structural_nonzero_count"]) < 1 or row.get("resource_metadata_source") != "frozen_proposal_structural_connectivity_refresh":
                    errors.append("classical curve has invalid structural solver metadata")
                    break
            if float(row["residual_norm"]) > float(row["requested_eigensolver_tolerance"]):
                errors.append("classical curve residual exceeds declared tolerance")
                break
        except (KeyError, TypeError, ValueError):
            errors.append("classical curve has invalid residual/resource metadata")
            break
    if len(load("classical_ek_curves.json")) != len(rows):
        errors.append("CSV/JSON classical curve row counts differ")

    oracle = load("slater_condon_validation.json")
    if oracle.get("status") != "passed" or float(oracle.get("tolerance", 1.0)) > 1e-10:
        errors.append("Slater–Condon oracle validation is not certified")
    augmentation = load("augmentation_protocol.json")
    if augmentation.get("hardware_submission") is not False or augmentation.get("recovery", {}).get("s_core_iterations_primary") != 1:
        errors.append("augmentation/S-CORE protocol is not frozen safely")
    score = load("score_ablation.json")
    if score.get("policy", {}).get("primary_iterations") != 1 or score.get("policy", {}).get("ablation_iterations") != [3]:
        errors.append("S-CORE primary/ablation policy is not frozen")
    if score.get("one_iteration", {}).get("stage") != "s_core_primary" or not score.get("multi_iteration_ablation"):
        errors.append("S-CORE primary and multi-iteration ablation evidence is incomplete")
    local_sampling = load("local_sampling_results.json")
    if local_sampling.get("submitted_jobs") != 0 or not {row.get("mode") for row in local_sampling.get("streams", [])}.issuperset({"ideal", "noisy"}):
        errors.append("local ideal/noisy S-CORE control streams are incomplete")
    campaign = load("hardware_campaign_plan.json")
    if campaign.get("circuits") != 8 or campaign.get("submitted_jobs") != 0 or campaign.get("approval_file_present") is not False:
        errors.append("hardware campaign plan safety invariant failed")
    if campaign.get("submission_enabled") is not False:
        errors.append("current campaign must have submission disabled")

    pool = load("circuit_pool_manifest.json")
    if pool["number_of_candidates"] != 8 or len(pool["candidates"]) != 8:
        errors.append("circuit pool does not contain exactly eight candidates")
    if any(len(candidate.get("spatial_graph_edges", [])) < 19 for candidate in pool["candidates"]):
        errors.append("circuit spatial graph is not connected by edge-count invariant")
    for candidate in pool["candidates"]:
        for field in ("source_hash", "parameter_hash"):
            value = candidate.get(field, "")
            if len(value) != 64 or any(character not in "0123456789abcdef" for character in value.lower()):
                errors.append(f"circuit candidate has invalid {field}")
        if not candidate.get("scientific_rationale") or not candidate.get("preparation_convention"):
            errors.append("circuit candidate is missing rationale or preparation convention")

    preflight = load("helios_preflight.json")
    if preflight["submitted_jobs"] != 0 or preflight["gate"] != "PASS":
        errors.append("Helios preflight submission/gate invariant failed")
    nexus = preflight.get("nexus_device_discovery", {})
    if nexus.get("status") != "available" or nexus.get("helios_1sc_present") is not True or nexus.get("compile_attempted") is not False:
        errors.append("Nexus Helios discovery boundary is not recorded safely")
    costs = load("helios_syntax_checker_costs.json")
    if costs.get("gate") != "PASS" or costs.get("submitted_jobs") != 0 or costs.get("executed_targets") != []:
        errors.append("Nexus-native costing did not pass or reports execution")
    if len(costs.get("candidates", [])) != 8 or any(
        row.get("status") != "compiled" or set(row.get("shots", {})) != {"10", "100", "200"}
        or any(value.get("status") != "ok" for value in row.get("shots", {}).values())
        or row.get("exact_xxplusyy_check", {}).get("status") != "pass"
        for row in costs.get("candidates", [])
    ):
        errors.append("Helios syntax-checker candidate costing is incomplete")
    status = load("completion_status.json")
    if status.get("validation_branch") != "codex/budget-sqd-2fe2s-final-validation":
        errors.append("completion status does not identify the final-validation branch")
    if status.get("immutable_pilot_commit") != "08f136ca5a38e0a07897fbffcd6cd8270dcd64c0":
        errors.append("completion status does not preserve the immutable pilot commit")
    pilot_commit = status.get("immutable_pilot_commit", "")
    pilot_check = subprocess.run(
        ["git", "merge-base", "--is-ancestor", pilot_commit, "HEAD"],
        capture_output=True,
        check=False,
    ) if pilot_commit else None
    if pilot_check is None or pilot_check.returncode != 0:
        errors.append("immutable pilot commit is not an ancestor of the current branch")
    if status["measured"]["hardware_jobs_submitted"] != 0:
        errors.append("completion status reports submitted hardware jobs")
    audit = load("completion_audit.json")
    audit_by_id = {item["id"]: item for item in audit.get("requirements", [])}
    if audit_by_id.get("exact_joint_solver", {}).get("status") != "complete":
        errors.append("completion audit does not certify exact-joint solver")
    expected_partial_boundaries = {
        "canonical_system": "complete_with_source_limit",
        "classical_baselines": "partial",
        "dmrg": "partial",
    }
    for requirement_id, expected_status in expected_partial_boundaries.items():
        if audit_by_id.get(requirement_id, {}).get("status") != expected_status:
            errors.append(f"completion audit boundary changed for {requirement_id}")
    if audit_by_id.get("hardware_safety", {}).get("status") != "complete_with_submission_blocked":
        errors.append("completion audit hardware boundary is not explicit")
    report = (OUT / "FINAL_REPORT.md").read_text(encoding="utf-8")
    required_limitations = (
        "Dice/SHCI is unavailable",
        "canonical CCSD diagnostic did not converge",
        "direct block2 MPS sampling is not exposed",
        "mutual-information source data are absent",
        "physical approval is absent",
        "original external FCIDUMP source was not present",
        "generated deterministically from the frozen NPZ",
        "not exact FCI",
        "No physical Helios job was submitted",
        "refuses `--execute`",
    )
    for limitation in required_limitations:
        if limitation not in report:
            errors.append(f"FINAL_REPORT.md omits required limitation: {limitation}")
    cuda = load("cuda_environment.json")
    if cuda.get("cuda_visible") is not True or cuda.get("smoke") != "pass" or cuda.get("pip_check") != "pass":
        errors.append("WSL CUDA/dependency evidence is not passing")
    sampling = load("cudaq_local_sampling.json")
    if sampling.get("submission") is not False or len(sampling.get("records", [])) != 8:
        errors.append("CUDA-Q local sampling evidence is incomplete or submitting")
    if any(record.get("analysis", {}).get("particle_valid_rate") != 1.0 for record in sampling["records"]):
        errors.append("CUDA-Q sample stream is not fully particle-valid")
    strict = load("strict_no_fallback_augmentation.json")
    if strict.get("mode") != "strict_primary" or any(row.get("fallback_used") is not False for row in strict.get("rows", [])):
        errors.append("strict augmentation artifact permits fallback")
    screening = load("local_screening_results.json")
    if len(screening.get("promotion_gates", [])) < 2 or not any(row.get("passed") for row in screening.get("promotion_gates", [])):
        errors.append("local promotion gates are incomplete")
    ledger = load("emulator_budget_ledger.json")
    if ledger.get("target") != "Helios-1E" or float(ledger.get("cumulative_predicted_hqc", 1e9)) > 250.0:
        errors.append("emulator budget ledger target/cap invariant failed")
    jobs = load("helios_1e_jobs.json")
    if jobs.get("target") != "Helios-1E" or any("Helios-1" == job.get("target") for job in jobs.get("completed_jobs", [])):
        errors.append("emulator jobs contain a physical target")
    replication = load("emulator_replication.json")
    if replication.get("target") != "Helios-1E" or replication.get("identical_hugr") is not True or replication.get("retuning") is not False:
        errors.append("independent replication provenance is incomplete")
    if (OUT / "pending_hardware_submission.json").exists() or Path("docs/operations/approvals/ALLOW_FE2S2_BUDGET_SQD_HARDWARE.txt").exists():
        errors.append("hardware approval or pending submission artifact exists")
    for helper_name in (
        "run_helios_1e_campaign.py",
        "run_helios_1e_finalists.py",
        "run_helios_1e_replication.py",
    ):
        helper_source = (Path("scripts/validation") / helper_name).read_text(encoding="utf-8")
        if "start_execute_job" in helper_source:
            errors.append(f"BUDGET Helios helper still contains a provider execution call: {helper_name}")

    result = {"schema_version": 1, "status": "pass" if not errors else "fail", "errors": errors,
              "checked": {"required_artifacts": len(required), "curve_rows": len(rows),
                          "circuit_candidates": len(pool["candidates"]), "hardware_jobs_submitted": status["measured"]["hardware_jobs_submitted"]}}
    (OUT / "result_package_validation.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
