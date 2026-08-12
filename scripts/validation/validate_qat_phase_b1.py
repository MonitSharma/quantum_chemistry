"""Validate the Phase B.1 Hamiltonian-resolution gate."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results" / "qat_phase_b1_2fe2s2"
TOL = 1e-10
EXPECTED_TRACKER = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-clean-tree", action="store_true")
    args = parser.parse_args()
    errors = []
    tracker = BASE / "hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
    rotation = BASE / "hamiltonian/tracker_to_rhf_orbital_rotation.npy"
    required = [
        BASE / "provenance/canonical_tracker_manifest.json",
        BASE / "provenance/source_to_rhf_provenance.json",
        BASE / "provenance/provenance_graph.json",
        BASE / "hamiltonian/orbital_rotation_metadata.json",
        BASE / "hamiltonian/forward_transform_comparison.json",
        BASE / "hamiltonian/inverse_transform_comparison.json",
        BASE / "hamiltonian/orbital_equivalence_residuals.csv",
        BASE / "hamiltonian/many_body_invariant_check.json",
        BASE / "reports/PHASE_B1_FINAL_REPORT.md",
        BASE / "validation/physical_seed_basis_certificate.json",
        BASE / "validation/phase_b1_validation.json",
    ]
    for path in required:
        if not path.is_file() or path.stat().st_size == 0:
            errors.append(f"missing or empty artifact: {path.relative_to(ROOT)}")
    if git("branch", "--show-current") != "main":
        errors.append("must run on main")
    if not tracker.is_file() or sha256(tracker) != EXPECTED_TRACKER:
        errors.append("canonical Tracker source hash mismatch")
    if not rotation.is_file():
        errors.append("archived orbital rotation is absent")
    else:
        metadata = load(BASE / "hamiltonian/orbital_rotation_metadata.json")
        if metadata["shape"] != [20, 20] or metadata["max_abs_orthogonality_residual"] > TOL:
            errors.append("rotation dimensions or orthogonality gate failed")
    forward = load(BASE / "hamiltonian/forward_transform_comparison.json")
    inverse = load(BASE / "hamiltonian/inverse_transform_comparison.json")
    invariant = load(BASE / "hamiltonian/many_body_invariant_check.json")
    cert = load(BASE / "validation/physical_seed_basis_certificate.json")
    if not forward.get("passed") or not inverse.get("passed"):
        errors.append("forward/inverse tensor replay did not pass")
    if not invariant.get("status") == "PASS":
        errors.append("many-body invariant did not pass")
    if cert.get("status") != "PASS":
        errors.append("physical seed basis certificate did not pass")
    phase = load(BASE / "validation/phase_b1_validation.json")
    if phase.get("decision") != "B1_UNITARILY_EQUIVALENT":
        errors.append("B1 decision is not unitary equivalence")
    if any(phase.get(key) != 0 for key in ("new_real_hqc_spent", "new_emulator_hqc_spent", "new_physical_jobs_submitted")):
        errors.append("nonzero new HQC or physical jobs reported")
    if phase.get("submission_permitted") is not False or phase.get("hardware_authorized") is not False:
        errors.append("submission or hardware authorization is enabled")
    # The old closeout must remain byte-for-byte as committed at the B1 parent.
    old_paths = ["docs/BUDGET_SQD_SCI_QAT_PHASE_B_FINAL_REPORT.md", "results/qat_phase_b_2fe2s", "scripts/validation/validate_qat_phase_b.py"]
    for path in old_paths:
        result = subprocess.run(["git", "diff", "--quiet", "99f5d3a39a64badb1ff1c08ac4d224704d8dcf56", "--", path], cwd=ROOT)
        if result.returncode != 0:
            errors.append(f"historical Phase-B closeout changed: {path}")
    if args.require_clean_tree and git("status", "--porcelain"):
        errors.append("working tree is not clean")
    payload = {"status": "PASS" if not errors else "FAIL", "errors": errors, "decision": "B1_UNITARILY_EQUIVALENT", "new_hqc": 0, "submission_permitted": False}
    print(json.dumps(payload, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
