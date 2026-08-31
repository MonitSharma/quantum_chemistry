"""Fail-closed numerical gate for one B7 K10 control result."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
EXPECTED_FCIDUMP_SHA256 = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
from scripts.qat_phase_b7.b7_common import validate_control_source


def fail(message: str):
    raise SystemExit(f"REFUSED: {message}")


def validate(payload: dict) -> None:
    if payload.get("target_size") != 10000: fail("B7 target must be 10000")
    if payload.get("returned_basis_size") != 10000: fail("returned basis does not match K10 target")
    if float(payload.get("final_residual_norm", 1.0)) >= 1e-9: fail("residual gate failed")
    records = payload.get("records") or []
    if not records: fail("iteration history missing")
    if records[-1].get("termination_status") != "target_reached": fail("target was not reached")
    if payload.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA256: fail("Hamiltonian hash mismatch")
    control = payload.get("control")
    if control not in {"C1_G8_D32", "C2_RANK_SPIN_MATCHED_RANDOM", "C3_HAMILTONIAN_PERTURBATIVE", "C4_ASCI_CIPSI", "C5_DICE_TRAINING_ATTRIBUTION"}: fail("control is not executable")
    manifest_value = payload.get("control_manifest")
    if not manifest_value: fail("control manifest missing")
    try:
        verified = validate_control_source(ROOT / manifest_value)
    except (OSError, ValueError, KeyError) as exc:
        fail(f"control source validation failed: {exc}")
    for key in ("control", "control_manifest", "archive", "archive_sha256", "archive_candidate", "verified_initial_anchor_hash", "source_proposal_hash"):
        if payload.get(key) != verified.get(key): fail(f"result provenance mismatch: {key}")
    if not payload.get("control_manifest_sha256"): fail("control manifest SHA missing")
    if payload["control_manifest_sha256"] != verified["control_manifest_sha256"]: fail("control manifest SHA mismatch")
    if any(int(payload.get(key, 0)) != 0 for key in ("provider_calls", "emulator_hqc", "physical_hqc")): fail("resource ledger is nonzero")


def main() -> int:
    if len(sys.argv) != 2: fail("usage: validate_b7_gate.py result.json")
    path = Path(sys.argv[1])
    path = (Path.cwd() / path).resolve() if not path.is_absolute() else path.resolve()
    try:
        relative = path.relative_to(ROOT)
    except ValueError:
        fail("result path is outside repository")
    payload = json.loads(path.read_text(encoding="utf-8"))
    validate(payload)
    print(f"PASS {relative}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
