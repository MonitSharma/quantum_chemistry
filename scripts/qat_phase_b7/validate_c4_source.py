"""Fail-closed source-generation gate for a frozen C4 500-anchor artifact."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.qat_phase_b7.b7_common import load_archive_ordering, validate_control_source
from scripts.qat_phase_b7.c4_asci_cipsi import (
    ANCHOR_SIZE, CONTROL, EXPECTED_FCIDUMP_SHA256, EXPECTED_INTEGRALS_SHA256,
    INTEGRALS, NELEC, NORB, _rank_summary, det_dict, load_canonical_integrals,
    proposal_definition_hash, replay_variational_energy, sha256_path,
    source_proposal_hash,
)


def fail(message: str):
    raise SystemExit(f"REFUSED: {message}")


def validate(manifest_path: Path) -> dict:
    manifest_path = manifest_path.resolve()
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    if payload.get("control") != CONTROL:
        fail("control is not C4_ASCI_CIPSI")
    if payload.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA256:
        fail("FCIDUMP hash mismatch")
    if payload.get("canonical_integrals_npz_sha256") != EXPECTED_INTEGRALS_SHA256:
        fail("integral NPZ hash mismatch")
    if sha256_path(INTEGRALS) != EXPECTED_INTEGRALS_SHA256:
        fail("canonical integral NPZ bytes changed")
    try:
        verified = validate_control_source(manifest_path)
    except (OSError, ValueError, KeyError) as exc:
        fail(f"control source validation failed: {exc}")
    ordering = load_archive_ordering(ROOT / verified["archive"], CONTROL)
    if len(ordering) != ANCHOR_SIZE or len(set(ordering)) != ANCHOR_SIZE:
        fail("C4 archive does not contain exactly 500 unique determinants")
    for det in ordering:
        det.validate(NORB, NELEC)
    from chemistry.budget_sqd.determinants import get_hf_determinant
    if get_hf_determinant(*NELEC) not in ordering:
        fail("HF determinant is not retained")
    if payload.get("source_proposal_hash") != source_proposal_hash(ordering):
        fail("source proposal hash mismatch")
    if payload.get("proposal_definition_hash") != proposal_definition_hash(ordering):
        fail("proposal definition hash mismatch")
    if payload.get("initial_anchor_hash") != verified["verified_initial_anchor_hash"]:
        fail("initial anchor hash mismatch")
    if payload.get("rank_summary") != _rank_summary(ordering):
        fail("rank summary mismatch")
    records = payload.get("iteration_history") or []
    if not records:
        fail("iteration history missing")
    if payload.get("termination_status") not in {"converged_identical_basis", "iteration_cap"}:
        fail("invalid C4 termination status")
    replay = payload.get("independent_replay") or {}
    h1e, eri, ecore = load_canonical_integrals()
    replay_energy, replay_residual = replay_variational_energy(ordering, h1e, eri, ecore)
    if abs(replay_energy - float(replay.get("energy_Eh", float("nan")))) > 1e-10:
        fail("independent replay energy mismatch")
    if abs(replay_energy - float(replay.get("rayleigh_energy_Eh", float("nan")))) > 1e-10:
        fail("Rayleigh replay mismatch")
    if replay_residual >= 1e-9 or float(replay.get("residual_norm", float("inf"))) >= 1e-9:
        fail("independent replay residual failed")
    for key in ("provider_calls", "emulator_hqc", "physical_hqc"):
        if int(payload.get(key, 0)) != 0:
            fail("resource ledger is nonzero")
    return {"status": "PASS_SCIENTIFIC_REVIEW_REQUIRED" if payload["termination_status"] == "iteration_cap" else "PASS", "scientific_review_required": payload["termination_status"] == "iteration_cap", **verified, "replay_energy_Eh": replay_energy, "replay_residual_norm": replay_residual}


def main() -> int:
    if len(sys.argv) != 2:
        fail("usage: validate_c4_source.py C4_ASCI_CIPSI.json")
    result = validate(Path(sys.argv[1]))
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
