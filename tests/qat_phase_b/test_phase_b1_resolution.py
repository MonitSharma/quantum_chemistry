import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results/qat_phase_b1_2fe2s2"


def load(path):
    return json.loads((BASE / path).read_text(encoding="utf-8"))


def test_b1_unitary_resolution_and_zero_hqc():
    phase = load("validation/phase_b1_validation.json")
    assert phase["decision"] == "B1_UNITARILY_EQUIVALENT"
    assert phase["new_real_hqc_spent"] == 0
    assert phase["new_emulator_hqc_spent"] == 0
    assert phase["new_physical_jobs_submitted"] == 0
    assert phase["submission_permitted"] is False


def test_b1_replay_and_invariants_pass():
    forward = load("hamiltonian/forward_transform_comparison.json")
    inverse = load("hamiltonian/inverse_transform_comparison.json")
    invariant = load("hamiltonian/many_body_invariant_check.json")
    assert forward["passed"] is True
    assert inverse["passed"] is True
    assert invariant["status"] == "PASS"
    assert invariant["spectral_comparison"]["max_abs_eigenvalue_difference_Eh"] <= 1e-10


def test_physical_seed_certificate_passes_without_rewriting_h2():
    cert = load("validation/physical_seed_basis_certificate.json")
    assert cert["status"] == "PASS"
    assert cert["rotation_is_signed_permutation"] is False
    assert len(cert["jobs_checked"]) == 5
