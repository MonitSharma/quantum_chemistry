"""Validate the zero-HQC terminal gate for QAT-compatible SCI Phase B.

The current package is intentionally terminal at the Hamiltonian-equivalence
gate.  A later continuation may replace the mismatch state only after a new,
auditable integral source is supplied and the full SCI protocol is run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PHASE = ROOT / "results" / "qat_phase_b_2fe2s"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def validate(require_clean_tree: bool) -> list[str]:
    errors: list[str] = []
    state = read_json(PHASE / "phase_b_state.json")
    equivalence = read_json(PHASE / "hamiltonian" / "hamiltonian_equivalence.json")
    hashes = read_json(PHASE / "hamiltonian" / "integral_hashes.json")
    freeze = read_json(PHASE / "manifests" / "pre_phase_b_freeze.json")
    snapshot = read_json(PHASE / "tracker_snapshot.json")

    required = [
        PHASE / "CLAIM_AUDIT.md",
        PHASE / "TRACKER_BASELINE_REPORT.md",
        PHASE / "tracker_snapshot.csv",
        PHASE / "hamiltonian" / "HAMILTONIAN_EQUIVALENCE_REPORT.md",
        PHASE / "hamiltonian" / "numerical_comparison.json",
    ]
    for path in required:
        if not path.is_file() or path.stat().st_size == 0:
            errors.append(f"missing or empty required artifact: {path.relative_to(ROOT)}")

    if git("branch", "--show-current") != "main":
        errors.append("Phase B must run on main")
    if state.get("status") != "STOPPED_MANDATORY_HAMILTONIAN_AUDIT":
        errors.append("terminal mismatch state is not recorded")
    if state.get("final_decision") != "QAT_SCI_HAMILTONIAN_MISMATCH":
        errors.append("final decision is not QAT_SCI_HAMILTONIAN_MISMATCH")
    if equivalence.get("status") != "UNRESOLVED_MISMATCH":
        errors.append("equivalence artifact does not record an unresolved mismatch")
    if hashes.get("numerical_integral_comparison", {}).get("status") != "MISMATCH":
        errors.append("numerical comparison does not record a mismatch")
    if state.get("new_hqc_spent") != 0.0:
        errors.append("Phase B reports nonzero new HQC")
    if state.get("new_physical_jobs_submitted") != 0:
        errors.append("Phase B reports a new physical job")
    if state.get("new_helios_jobs_submitted") != 0:
        errors.append("Phase B reports a new Helios job")
    if state.get("tracker_claims_allowed") is not False:
        errors.append("Tracker claims are not disabled")
    if state.get("qat_submission_prepared") is not False:
        errors.append("QAT submission is incorrectly prepared")
    if state.get("hardware_confirmation_justified") is not False:
        errors.append("hardware confirmation is incorrectly authorized")
    if len(snapshot.get("submissions", [])) != 2:
        errors.append("live Tracker snapshot does not contain the audited two submissions")
    if freeze.get("tag") != "budget-sqd-pre-qat-sci-phase-b":
        errors.append("pre-Phase-B freeze tag is not recorded")
    if sha256(ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2" / "hqc_ledger.json") != freeze["h2_ledger_sha256"]:
        errors.append("frozen H2 ledger was modified")

    if require_clean_tree and git("status", "--porcelain"):
        errors.append("working tree is not clean")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-clean-tree", action="store_true")
    args = parser.parse_args()
    errors = validate(args.require_clean_tree)
    payload = {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "decision": "QAT_SCI_HAMILTONIAN_MISMATCH",
        "new_hqc": 0.0,
        "hardware_authorized": False,
    }
    print(json.dumps(payload, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
