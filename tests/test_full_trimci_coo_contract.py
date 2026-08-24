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
