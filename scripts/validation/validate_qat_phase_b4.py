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
    for payload in (manifest, result, decision, solver, sampler, pyscf, target, extension, gate):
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
