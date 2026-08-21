import itertools
import json
import subprocess
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
C4 = ROOT / "scripts/qat_phase_b7/c4_asci_cipsi.py"
LAUNCHER = ROOT / "scripts/qat_phase_b7/run_server_controls.sh"


def _basis(count=500):
    from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant

    hf = get_hf_determinant(15, 15)
    result = [hf]
    for alpha_occ in itertools.combinations(range(20), 15):
        det = Determinant(sum(1 << i for i in alpha_occ), hf.beta)
        if det != hf:
            result.append(det)
        if len(result) == count:
            return result
    raise AssertionError("could not build fixture basis")


def test_c4_module_has_clean_proposal_boundary_and_fixed_parameters():
    from scripts.qat_phase_b7 import c4_asci_cipsi as c4

    source = C4.read_text(encoding="utf-8")
    assert "G128_ARCHIVE" not in source
    assert "b6_reference" not in source
    assert "dice_guided" not in source.lower()
    assert c4.CONTROL == "C4_ASCI_CIPSI"
    assert c4.MAX_ITERATIONS == 12
    assert c4.DENOMINATOR_FLOOR == 1e-12
    assert c4.NELEC == (15, 15)
    assert c4.ANCHOR_SIZE == 500


def test_c4_external_importance_accumulates_multiple_parents(monkeypatch):
    from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
    from scripts.qat_phase_b7 import c4_asci_cipsi as c4

    hf = get_hf_determinant(15, 15)
    parent = Determinant(hf.alpha ^ 1 | (1 << 15), hf.beta)
    candidate = Determinant(hf.alpha ^ 1 | (1 << 16), hf.beta)

    class Excitation:
        def __init__(self, target):
            self.target = target

    monkeypatch.setattr(c4, "iter_connected_excitations", lambda *_args, **_kwargs: iter([Excitation(candidate)]))
    monkeypatch.setattr(c4, "joint_matrix_element", lambda *_args, **_kwargs: 2.0)
    monkeypatch.setattr(c4, "_diagonal", lambda *_args, **_kwargs: 0.0)
    scores, counts, _ = c4.accumulate_external_importance([hf, parent], np.array([0.5, 0.25]), -2.0, np.zeros((20, 20)), np.zeros((20, 20, 20, 20)), 0.0)
    assert counts["raw_connected_candidates"] == 2
    assert counts["coupling_evaluations"] == 2
    assert scores[candidate] == 1.5 / 2.0


def test_c4_denominator_floor_and_deterministic_tie_breaking():
    from chemistry.budget_sqd.determinants import get_hf_determinant
    from scripts.qat_phase_b7 import c4_asci_cipsi as c4

    assert c4.safe_importance(2.0, 1.0, 1.0) == 2.0e12
    basis = _basis()
    selected = c4.select_next_basis([basis[0]], np.array([1.0]), {det: 1.0 for det in basis[1:]})
    assert selected == [basis[0]] + sorted(basis[1:], key=lambda det: (det.alpha, det.beta))
    assert get_hf_determinant(15, 15) in selected


def test_c4_convergence_and_iteration_cap_are_fail_closed(monkeypatch):
    from scripts.qat_phase_b7 import c4_asci_cipsi as c4

    basis = _basis()
    monkeypatch.setattr(c4, "build_sparse_hamiltonian", lambda *args, **kwargs: (object(), type("Stats", (), {"wall_time_s": 0.0})()))
    monkeypatch.setattr(c4, "solve_sparse_ground_state", lambda *_args, **_kwargs: (-1.0, np.ones(1), 0.0))
    monkeypatch.setattr(c4, "accumulate_external_importance", lambda *args, **kwargs: ({}, {"raw_connected_candidates": 0, "unique_external_candidates": 0, "passing_candidates": 0, "coupling_evaluations": 0, "diagonal_evaluations": 0}, {"candidate_generation_s": 0.0, "score_s": 0.0}))
    monkeypatch.setattr(c4, "select_next_basis", lambda *_args, **_kwargs: basis)
    converged = c4.generate_c4(np.zeros((20, 20)), np.zeros((20, 20, 20, 20)), 0.0, max_iterations=2)
    assert converged.termination_status == "converged_identical_basis"
    monkeypatch.setattr(c4, "select_next_basis", lambda *_args, **_kwargs: basis[:-1] + [basis[-1]])
    capped = c4.generate_c4(np.zeros((20, 20)), np.zeros((20, 20, 20, 20)), 0.0, max_iterations=1)
    assert capped.termination_status == "iteration_cap"


def test_c4_manifest_path_hash_and_archive_binding(tmp_path):
    from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
    from scripts.qat_phase_b7 import c4_asci_cipsi as c4
    from scripts.qat_phase_b7.b7_common import canonical_sha256, validate_control_source

    basis = _basis()
    archive = tmp_path / "C4_ASCI_CIPSI.npz"
    manifest = ROOT / "results/qat_phase_b7_2fe2s/controls/.test_c4_manifest.json"
    np.savez_compressed(archive, C4_ASCI_CIPSI=np.asarray([det.to_sqd_convention(20) for det in basis], dtype=np.uint8))
    # The validator intentionally requires an in-repository manifest/archive.
    repo_archive = ROOT / "results/qat_phase_b7_2fe2s/controls/.test_C4_ASCI_CIPSI.npz"
    repo_archive.write_bytes(archive.read_bytes())
    payload = {"control": "C4_ASCI_CIPSI", "archive": "results/qat_phase_b7_2fe2s/controls/.test_C4_ASCI_CIPSI.npz", "archive_candidate": "C4_ASCI_CIPSI", "archive_sha256": c4.sha256_path(repo_archive), "initial_anchor_hash": ordered_determinant_hash(basis), "source_proposal_hash": canonical_sha256([{"alpha": d.alpha, "beta": d.beta} for d in basis]), "determinants": [{"alpha": d.alpha, "beta": d.beta} for d in basis]}
    try:
        manifest.write_text(json.dumps(payload), encoding="utf-8")
        verified = validate_control_source(manifest)
        assert "\\" not in payload["archive"]
        assert verified["archive_sha256"] == payload["archive_sha256"]
        assert verified["verified_initial_anchor_hash"] == payload["initial_anchor_hash"]
    finally:
        manifest.unlink(missing_ok=True)
        repo_archive.unlink(missing_ok=True)


def test_c4_launcher_contract_and_fail_closed_arguments():
    text = LAUNCHER.read_text(encoding="utf-8")
    assert "C4_ASCI_CIPSI" in text
    assert "--workers 18" in text
    assert "numactl --physcpubind=0-17 --membind=0" in text
    for assignment, message in (("CONTROL=C4_ASCI_CIPSI SEED=1", "SEED is only meaningful"), ("CONTROL=C4_ASCI_CIPSI TARGET=25000", "target must be 10000")):
        result = subprocess.run(["bash", "-c", f"{assignment} bash scripts/qat_phase_b7/run_server_controls.sh"], cwd=ROOT, capture_output=True, text=True)
        assert result.returncode != 0 and message in result.stderr
