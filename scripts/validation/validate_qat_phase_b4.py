#!/usr/bin/env python3
"""Semantic zero-resource validator for the active B4 checkpoint."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(relative: str) -> dict:
    path = ROOT / relative
    if not path.is_file():
        raise AssertionError(f"missing B4 artifact: {relative}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise AssertionError(f"invalid JSON: {relative}: {exc}") from exc


def main() -> int:
    manifest = read("results/qat_phase_b4_2fe2s/backend_manifest.json")
    result = read("results/qat_phase_b4_2fe2s/dice/production_result.json")
    tracker = read("results/qat_phase_b4_2fe2s/tracker_live_snapshot.json")
    decision = read("results/qat_phase_b4_2fe2s/b4_decision_record.json")
    solver = read("results/qat_phase_b4_2fe2s/solver_validation/solver_validation.json")
    sampler = read("results/qat_phase_b4_2fe2s/sampler_audit.json")
    pyscf = read("results/qat_phase_b4_2fe2s/pyscf_selected_ci.json")
    target = read("results/qat_phase_b4_2fe2s/target_manifold.json")
    extension = read("results/qat_phase_b4_2fe2s/dice/production_extension_result.json")
    gate = read("results/qat_phase_b4_2fe2s/physical_transfer_gate.json")
    physical_seeded = read("results/qat_phase_b4_2fe2s/physical_seeded_sci_k2000.json")
    sampler_redesign = read("results/qat_phase_b4_2fe2s/sampler_redesign_local_screen.json")
    double_screen = read("results/qat_phase_b4_2fe2s/double_excitation_sampler_screen.json")
    decomposition = read("results/qat_phase_b4_2fe2s/double_gate_decomposition_estimate.json")
    resource_boundary = read("results/qat_phase_b4_2fe2s/physical_seeded_sci_h2_v2_25_k2000_abort.json")
    cross_spin_boundary = read("results/qat_phase_b4_2fe2s/cross_spin_exchange_sampler_abort.json")
    local_k500 = read("results/qat_phase_b4_2fe2s/local_sampler_k500_screen.json")
    layered_k500 = read("results/qat_phase_b4_2fe2s/layered_givens_k500_screen.json")
    marginal = read("results/qat_phase_b4_2fe2s/givens_target_marginal_optimization.json")
    compilation = read("results/qat_phase_b4_2fe2s/layered_givens_compilation.json")
    layered_boundary = read("results/qat_phase_b4_2fe2s/layered_endpoint_trajectory_abort.json")
    asymmetric = read("results/qat_phase_b4_2fe2s/spin_asymmetric_givens_k500_screen.json")
    partitioned = read("results/qat_phase_b4_2fe2s/partitioned_mixed_spin_union.json")
    weighted_doubles = read("results/qat_phase_b4_2fe2s/weighted_mixed_spin_doubles_screen.json")
    multireference = read("results/qat_phase_b4_2fe2s/multireference_givens_starts.json")
    final_disposition = read("results/qat_phase_b4_2fe2s/final_programme_disposition.json")
    if manifest["status"] != "DICE_BUILT_PRODUCTION_CALIBRATION_COMPLETE":
        raise AssertionError("Dice production calibration is not recorded complete")
    if len(manifest["build_artifact_sha256"]) != 64 or len(manifest["canonical_fcidump_sha256"]) != 64:
        raise AssertionError("backend hashes are incomplete")
    if result["variational_determinants"] < 700_000:
        raise AssertionError("production Dice determinant count is below the B4 calibration floor")
    if result["variational_energy_Eh"] <= result["tracker_hci_energy_Eh"] or result["variational_gap_to_tracker_hci_mHa"] <= 0:
        raise AssertionError("Dice/Tracker gap is invalid")
    if extension["final_variational_determinants"] < 1_500_000 or extension["final_gap_to_tracker_hci_mHa"] <= 0:
        raise AssertionError("Dice extension result is incomplete")
    if len(tracker["entries"]) < 2 or not any(entry["method"] == "HCI" for entry in tracker["entries"]):
        raise AssertionError("live Tracker snapshot lacks the HCI reference")
    if solver["internal_regression"]["failed"] or solver["independent_oracle_integration"]["failed"]:
        raise AssertionError("solver validation reports failures")
    if not sampler["rows"] or any(row["bits_per_shot"] != 40 for row in sampler["rows"]):
        raise AssertionError("sampler audit is empty or has a bit-width mismatch")
    if len(pyscf["results"]) != 3 or pyscf["results"][0]["internal_replay"]["absolute_energy_difference_Eh"] > 1e-8:
        raise AssertionError("independent PySCF selected-CI replay gate failed")
    if target["target_size"] != 1000 or target["hf_excluded"] != {"alpha": 32767, "beta": 32767}:
        raise AssertionError("target manifold definition is not HF-excluded")
    if len(target["historical_physical_streams"]) != 5:
        raise AssertionError("target manifold does not cover all five historical physical streams")
    if physical_seeded["settings"]["max_determinants"] != 2000 or len(physical_seeded["results"]) != 15:
        raise AssertionError("historical physical seeded-SCI audit is incomplete")
    if any(row["target_crossed"] for row in physical_seeded["results"]):
        raise AssertionError("historical physical audit incorrectly reports a target crossing")
    if len(sampler_redesign["results"]) < 20 or len(double_screen["results"]) != 24:
        raise AssertionError("local sampler redesign screens are incomplete")
    if decomposition["two_qubit_gate_count"] <= 0 or decomposition["structured_two_qubit_gate_count"] <= 0 or decomposition["structured_unitary_max_abs_error"] > 1e-12 or decomposition["status"] != "LOCAL_TRANSPILE_ONLY":
        raise AssertionError("double-excitation decomposition diagnostic is incomplete")
    if resource_boundary["status"] != "LOCAL_RESOURCE_BOUNDARY_INTERRUPTED" or resource_boundary["completed_output"]:
        raise AssertionError("resource-boundary diagnostic has an invalid status")
    if cross_spin_boundary["status"] != "LOCAL_RESOURCE_BOUNDARY_INTERRUPTED" or cross_spin_boundary["completed_output"]:
        raise AssertionError("cross-spin resource-boundary diagnostic has an invalid status")
    if local_k500["status"] != "LOCAL_SCREEN_ONLY_NO_PROVIDER_CALLS" or len(local_k500["results"]) != 14:
        raise AssertionError("local K=500 sampler screen is incomplete")
    hci_energy = next(entry["energy_Eh"] for entry in tracker["entries"] if entry["method"] == "HCI")
    if any(row.get("fixed_budget_K500_energy_Eh") is not None and row["fixed_budget_K500_energy_Eh"] <= hci_energy for row in local_k500["results"]):
        raise AssertionError("local K=500 sampler screen reports an unexpected QAT crossing")
    if layered_k500["status"] != "LOCAL_SCREEN_ONLY_NO_PROVIDER_CALLS" or len(layered_k500["results"]) != 24:
        raise AssertionError("layered K=500 sampler screen is incomplete")
    if any(row.get("fixed_budget_K500_energy_Eh") is not None and row["fixed_budget_K500_energy_Eh"] <= -116.605425 for row in layered_k500["results"]):
        raise AssertionError("layered K=500 sampler screen reports an unexpected QAT crossing")
    if marginal["status"] != "LOCAL_SCREEN_ONLY_NO_PROVIDER_CALLS" or marginal["endpoints"]["500"] is None:
        raise AssertionError("target-marginal sampler screen is incomplete")
    if marginal["endpoints"]["500"]["energy_Eh"] <= -116.605425:
        raise AssertionError("target-marginal screen reports an unexpected QAT crossing")
    if compilation["status"] != "LOCAL_TRANSPILE_ONLY" or len(compilation["results"]) != 3:
        raise AssertionError("layered compilation diagnostic is incomplete")
    if layered_boundary["status"] != "LOCAL_RESOURCE_BOUNDARY_INTERRUPTED" or layered_boundary["completed_output"]:
        raise AssertionError("layered endpoint resource-boundary diagnostic has an invalid status")
    for name, payload, expected_rows in (
        ("spin-asymmetric", asymmetric, 50),
        ("partitioned mixed-spin", partitioned, 12),
        ("weighted mixed-spin", weighted_doubles, 36),
        ("multi-reference", multireference, 54),
    ):
        if payload["status"] != "LOCAL_SCREEN_ONLY_NO_PROVIDER_CALLS" or len(payload["results"]) != expected_rows:
            raise AssertionError(f"{name} local screen is incomplete")
    if any(row.get("fixed_budget_K500_energy_Eh") is not None and row["fixed_budget_K500_energy_Eh"] <= hci_energy for row in asymmetric["results"] + multireference["results"]):
        raise AssertionError("new Givens screen reports an unexpected QAT crossing")
    if any(row.get("fixed_budget_K100_energy_Eh") is not None and row["fixed_budget_K100_energy_Eh"] <= hci_energy for row in weighted_doubles["results"]):
        raise AssertionError("weighted mixed-spin screen reports an unexpected QAT crossing")
    for row in partitioned["results"]:
        for endpoint in row.get("energy_endpoints", {}).values():
            if endpoint is not None and endpoint["energy_Eh"] <= hci_energy:
                raise AssertionError("partitioned union screen reports an unexpected QAT crossing")
    if final_disposition["status"] != "2FE2S_QAT_PATH_VALID_HQC_EXTENSION_REQUIRED":
        raise AssertionError("final programme disposition is invalid")
    if decision["status"] != final_disposition["status"]:
        raise AssertionError("B4 decision record is not synchronized with final disposition")
    if gate["authorization_stage"] != "B4_FINAL_RESOURCE_DISPOSITION":
        raise AssertionError("transfer gate is not synchronized with final disposition")
    for payload in (manifest, result, decision, solver, sampler, pyscf, target, extension, gate, physical_seeded, sampler_redesign, double_screen, decomposition, resource_boundary, cross_spin_boundary, local_k500, layered_k500, marginal, compilation, layered_boundary, asymmetric, partitioned, weighted_doubles, multireference, final_disposition):
        if any(payload.get(key, 0) != 0 for key in ("new_hqc", "new_emulator_hqc", "new_physical_hqc", "new_physical_jobs", "physical_jobs_submitted", "provider_calls")):
            raise AssertionError("B4 zero-resource boundary was violated")
    if gate["physical_execution_allowed"] or gate["emulator_execution_allowed"]:
        raise AssertionError("B4 execution gate is not fail-closed")
    print("QAT Phase B4 validator: PASS")
    print("  Dice production calibration: complete")
    print("  sampler streams audited:", len(sampler["rows"]))
    print("  emulator/physical/provider resource use: 0")
    print("  transfer gate: closed")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as exc:
        print(f"QAT Phase B4 validator: FAIL: {exc}")
        raise SystemExit(1)
