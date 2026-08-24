from __future__ import annotations

import ast
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts/full_trimci_coo/run_upstream_reproduction.py"


def test_reproduction_script_requires_full_coo_phases():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    source = SCRIPT.read_text(encoding="utf-8")
    assert "enable_phase1" in source
    assert "enable_phase2" in source
    assert 'WORKFLOW_LABEL = "FULL_COO"' in source
    assert "FULL_COO invariant violated" in source
    assert "wavefunction.npz" in source
    assert "orbital_rotation.npy" in source


def test_reference_gate_is_predeclared():
    source = SCRIPT.read_text(encoding="utf-8")
    assert "DOCUMENTED_TARGET_EH = -2.1027484" in source
    assert "TARGET_TOLERANCE_EH = 1.0e-6" in source
    assert "UPSTREAM_REPRODUCTION_FAILED" in source


def test_replay_certificate_is_independent_project_side():
    replay = (SCRIPT.parent / "certify_reproduction.py").read_text(encoding="utf-8")
    assert "build_hamiltonian_matrix" in replay
    assert "INDEPENDENT_REPLAY.json" in replay
    assert "WAVEFUNCTION_CERTIFICATE.json" in replay
    assert "ORBITAL_CERTIFICATE.json" in replay
    assert "trimci.ground_state" not in replay


def test_generic_qat_runner_preserves_full_coo_and_input_hash():
    runner = (SCRIPT.parent / "run_full_coo_case.py").read_text(encoding="utf-8")
    cert = (SCRIPT.parent / "certify_fcidump_case.py").read_text(encoding="utf-8")
    assert 'WORKFLOW_LABEL = "FULL_COO"' in runner
    assert "enable_phase1" in runner and "enable_phase2" in runner
    assert "fcidump_sha256" in runner and "SHA256SUMS.txt" in runner
    assert "public_ground_state_split" in runner
    assert "pt2_only_last=True" in runner
    assert "build_hamiltonian_matrix" in cert


def test_compactness_analysis_reports_required_mass_metrics():
    analysis = (SCRIPT.parent / "analyze_compactness.py").read_text(encoding="utf-8")
    assert "coefficient_mass_W_k" in analysis
    assert "determinants_for_mass" in analysis
    assert "mixed_spin_excitation_count" in analysis


def test_production_manifest_contains_execution_and_resource_provenance():
    runner = (SCRIPT.parent / "run_full_coo_case.py").read_text(encoding="utf-8")
    for field in (
        '"pid"',
        '"command"',
        '"cpu_affinity"',
        '"numa_policy"',
        '"checkpoint_path"',
        '"resource_ledger"',
        '"provider_calls": 0',
        '"emulator_hqc": 0',
        '"physical_hqc": 0',
    ):
        assert field in runner


def test_generic_certificate_restores_compact_fcidump_eris():
    cert = (SCRIPT.parent / "certify_fcidump_case.py").read_text(encoding="utf-8")
    assert "ao2mo.restore(1" in cert
