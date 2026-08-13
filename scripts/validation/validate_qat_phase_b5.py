"""Fail-closed integrity and execution-gate validator for the B5 2Fe-2S attack."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXPECTED_FCIDUMP_SHA = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
EXPECTED_CHECKPOINT = "aac0c8072f090fb27351ea617820d18b2d53aa8d"


def read_json(path: Path, errors: list[str]) -> dict:
    if not path.exists() or path.stat().st_size == 0:
        errors.append(f"missing or empty JSON: {path.relative_to(ROOT)}")
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # pragma: no cover - diagnostic path
        errors.append(f"invalid JSON {path.relative_to(ROOT)}: {exc}")
        return {}
    if not isinstance(value, dict):
        errors.append(f"JSON object required: {path.relative_to(ROOT)}")
        return {}
    return value


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    errors: list[str] = []
    state_path = ROOT / "results/qat_phase_b5_2fe2s/global_state.json"
    env_path = ROOT / "results/qat_phase_b5_2fe2s/phase_a_environment.json"
    inventory_path = ROOT / "results/qat_phase_b5_2fe2s/reference/REFERENCE_INVENTORY.json"
    diagnostic_path = ROOT / "results/qat_phase_b5_2fe2s/correlations/dmrg_partial_correlation_diagnostic.json"
    extraction_path = ROOT / "results/qat_phase_b5_2fe2s/dmrg/dmrg_reference_extraction.json"
    state = read_json(state_path, errors)
    env = read_json(env_path, errors)
    inventory = read_json(inventory_path, errors)
    diagnostic = read_json(diagnostic_path, errors)
    extraction = read_json(extraction_path, errors)

    fcidump = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
    if not fcidump.exists() or sha256(fcidump) != EXPECTED_FCIDUMP_SHA:
        errors.append("canonical FCIDUMP is missing or has the wrong SHA-256")
    if state.get("checkpoint") != EXPECTED_CHECKPOINT:
        errors.append("B5 state is not anchored to the frozen B4 checkpoint")
    if state.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("B5 state carries the wrong canonical FCIDUMP hash")

    required_state = {
        "REFERENCE_INCOMPLETE",
        "CORRELATION_STRUCTURE_READY",
        "LOCAL_RECOVERY_READY",
        "EMULATOR_AUTHORIZED",
        "PHYSICAL_AUTHORIZED",
        "CLOSED_NO_CROSSING",
    }
    if state.get("state") not in required_state:
        errors.append(f"unknown B5 state: {state.get('state')!r}")
    gate = state.get("execution_gate", {})
    for key in ("emulator_execution_allowed", "physical_execution_allowed"):
        if not isinstance(gate.get(key), bool):
            errors.append(f"execution gate {key} must be boolean")
    if int(gate.get("emulator_hqc_spent_phase_b5", 0)) > 120:
        errors.append("B5 emulator HQC exceeds hard cap")
    if int(gate.get("physical_hqc_spent_phase_b5", 0)) > 150:
        errors.append("B5 physical HQC exceeds hard cap")

    if inventory.get("status") != "REFERENCE_INCOMPLETE":
        errors.append("reference inventory must remain explicitly incomplete until a certified reference exists")
    if extraction.get("status") != "PARTIAL_MPS_ANALYSIS_COMPLETE":
        errors.append("DMRG extraction status is missing or falsely promoted")
    if diagnostic.get("occupation", {}).get("spin_resolved_status") != "UNAVAILABLE_FROM_SU2_EXPORT":
        errors.append("spin-resolved DMRG rank data must remain unavailable for the SU(2) export")

    sampler = ROOT / "chemistry/budget_sqd/correlated_sampler.py"
    if not sampler.exists() or sampler.stat().st_size == 0:
        errors.append("correlated sampler implementation is missing")
    protocol = ROOT / "docs/BUDGET_SQD_2FE2S_B5_MASTER_PROTOCOL.md"
    support_report = ROOT / "docs/BUDGET_SQD_2FE2S_B5_TARGET_SUPPORT_GAP_REPORT.md"
    for path in (protocol, support_report):
        if not path.exists() or path.stat().st_size < 500:
            errors.append(f"missing or undersized B5 document: {path.relative_to(ROOT)}")

    report = {
        "schema_version": 1,
        "status": "PASS" if not errors else "FAIL",
        "integrity_validated": not errors,
        "execution_authorized": bool(gate.get("emulator_execution_allowed") or gate.get("physical_execution_allowed")) and not errors,
        "errors": errors,
        "warnings": [
            "A PASS here means the B5 package is internally consistent; it does not certify a QAT crossing.",
            "Emulator and physical execution remain disabled while global_state.state is REFERENCE_INCOMPLETE.",
        ],
        "state": state.get("state"),
        "provider_calls": int(gate.get("provider_calls_phase_b5", 0)),
        "emulator_hqc": int(gate.get("emulator_hqc_spent_phase_b5", 0)),
        "physical_hqc": int(gate.get("physical_hqc_spent_phase_b5", 0)),
    }
    out = ROOT / "results/qat_phase_b5_2fe2s/validation/b5_validation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
