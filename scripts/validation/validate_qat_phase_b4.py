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
    gate = read("results/qat_phase_b4_2fe2s/physical_transfer_gate.json")
    if manifest["status"] != "DICE_BUILT_PRODUCTION_CALIBRATION_COMPLETE":
        raise AssertionError("Dice production calibration is not recorded complete")
    if len(manifest["build_artifact_sha256"]) != 64 or len(manifest["canonical_fcidump_sha256"]) != 64:
        raise AssertionError("backend hashes are incomplete")
    if result["variational_determinants"] < 700_000:
        raise AssertionError("production Dice determinant count is below the B4 calibration floor")
    if result["variational_energy_Eh"] <= result["tracker_hci_energy_Eh"] or result["variational_gap_to_tracker_hci_mHa"] <= 0:
        raise AssertionError("Dice/Tracker gap is invalid")
    if len(tracker["entries"]) < 2 or not any(entry["method"] == "HCI" for entry in tracker["entries"]):
        raise AssertionError("live Tracker snapshot lacks the HCI reference")
    if solver["internal_regression"]["failed"] or solver["independent_oracle_integration"]["failed"]:
        raise AssertionError("solver validation reports failures")
    if not sampler["rows"] or any(row["bits_per_shot"] != 40 for row in sampler["rows"]):
        raise AssertionError("sampler audit is empty or has a bit-width mismatch")
    for payload in (manifest, result, decision, solver, sampler, gate):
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
