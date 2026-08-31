import itertools
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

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

    monkeypatch.setattr(c4, "generate_candidate_partials", lambda *args, **kwargs: ({candidate: (1.0, 1.5)}, {"generated": 2, "coupling_evaluations": 2, "candidate_generation_s": 0.0, "merge_s": 0.0}))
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
    monkeypatch.setattr(c4, "accumulate_external_importance", lambda *args, **kwargs: ({}, {"raw_connected_candidates": 0, "unique_external_candidates": 0, "passing_candidates": 0, "coupling_evaluations": 0, "diagonal_requests": 0, "diagonal_cache_hits": 0, "diagonal_evaluations_actual": 0, "diagonal_evaluations": 0, "parent_determinants_processed": 1}, {"candidate_generation_s": 0.0, "merge_s": 0.0, "score_s": 0.0}))
    monkeypatch.setattr(c4, "select_next_basis", lambda *_args, **_kwargs: basis)
    converged = c4.generate_c4(np.zeros((20, 20)), np.zeros((20, 20, 20, 20)), 0.0, max_iterations=2)
    assert converged.termination_status == "converged_identical_basis"
    monkeypatch.setattr(c4, "select_next_basis", lambda *_args, **_kwargs: basis[1:] + [basis[0]])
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
    payload.update({"canonical_fcidump_sha256": c4.EXPECTED_FCIDUMP_SHA256, "canonical_integrals_npz_sha256": c4.EXPECTED_INTEGRALS_SHA256, "proposal_definition_hash": c4.proposal_definition_hash(basis), "rank_summary": c4._rank_summary(basis), "iteration_history": [{"iteration": 1, "termination_status": "converged_identical_basis"}], "termination_status": "converged_identical_basis", "provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0, "independent_replay": {"energy_Eh": 0.0, "rayleigh_energy_Eh": 0.0, "residual_norm": 0.0}})
    try:
        manifest.write_text(json.dumps(payload), encoding="utf-8")
        verified = validate_control_source(manifest)
        assert "\\" not in payload["archive"]
        assert verified["archive_sha256"] == payload["archive_sha256"]
        assert verified["verified_initial_anchor_hash"] == payload["initial_anchor_hash"]
        import scripts.qat_phase_b7.validate_c4_source as source_gate
        monkeypatch = pytest.MonkeyPatch()
        monkeypatch.setattr(source_gate, "replay_variational_energy", lambda *args: (0.0, 0.0))
        assert source_gate.validate(manifest)["status"] == "PASS"
        monkeypatch.undo()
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


def test_c4_source_launcher_is_dry_run_and_never_chains_k10(tmp_path):
    source_launcher = ROOT / "scripts/qat_phase_b7/run_c4_source_generation.sh"
    result = subprocess.run(["bash", "-c", "DRY_RUN=1 C4_SOURCE_OUT=\"$PWD/.c4-source-test\" bash scripts/qat_phase_b7/run_c4_source_generation.sh"], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0
    assert "DRY-RUN:" in result.stdout
    assert "--workers 18" in result.stdout
    assert "numactl --physcpubind=0-17 --membind=0" in result.stdout
    assert "run_server_controls.sh" not in result.stdout
    assert source_launcher.exists()
    bad_sha = subprocess.run(["bash", "-c", "DRY_RUN=1 C4_EXPECTED_EXECUTION_SHA=not-the-current-sha bash scripts/qat_phase_b7/run_c4_source_generation.sh"], cwd=ROOT, capture_output=True, text=True)
    assert bad_sha.returncode != 0 and "execution SHA mismatch" in bad_sha.stderr


def test_c4_source_launcher_refuses_overwrite(tmp_path):
    output = ROOT / ".test_c4_source_overwrite"
    output.mkdir()
    try:
        (output / "C4_ASCI_CIPSI.npz").write_bytes(b"existing")
        result = subprocess.run(["bash", "-c", "DRY_RUN=1 C4_SOURCE_OUT=\"$PWD/.test_c4_source_overwrite\" bash scripts/qat_phase_b7/run_c4_source_generation.sh"], cwd=ROOT, capture_output=True, text=True)
        assert result.returncode != 0 and "refusing overwrite" in result.stderr
    finally:
        for path in output.iterdir():
            path.unlink()
        output.rmdir()


def test_c4_k10_launcher_accepts_frozen_source_in_dry_run(tmp_path):
    result = subprocess.run(["bash", "-c", "CONTROL=C4_ASCI_CIPSI SEED=0 TARGET=10000 QAT_B7_OUT=\"$PWD/.c4-k10-test\" bash scripts/qat_phase_b7/run_server_controls.sh"], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0
    assert "DRY-RUN:" in result.stdout
    assert "run_control_recovery.py" in result.stdout


def test_c4_integral_sha_is_fail_closed(monkeypatch, tmp_path):
    from scripts.qat_phase_b7 import c4_asci_cipsi as c4

    h1e, eri, ecore = c4.load_canonical_integrals()
    assert h1e.shape == (20, 20) and eri.shape == (20, 20, 20, 20)
    altered = tmp_path / "fake_integrals.npz"
    np.savez(altered, h1e=h1e, eri=eri, ecore=ecore + 1.0)
    monkeypatch.setattr(c4, "INTEGRALS", altered)
    with pytest.raises(ValueError, match="integral NPZ SHA256"):
        c4.load_canonical_integrals()


def test_c4_workers_one_and_two_are_exactly_equivalent():
    from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
    from scripts.qat_phase_b7 import c4_asci_cipsi as c4

    hf = get_hf_determinant(15, 15)
    source = Determinant(hf.alpha ^ 1 | (1 << 15), hf.beta)
    h1e = np.arange(400, dtype=float).reshape(20, 20) / 100.0
    eri = np.zeros((20, 20, 20, 20), dtype=float)
    sources = [(0, hf, 0.8), (1, source, -0.3)]
    serial, serial_stats = c4.generate_candidate_partials(sources, 20, h1e, eri, 0.0, workers=1, current={hf, source})
    parallel, parallel_stats = c4.generate_candidate_partials(sources, 20, h1e, eri, 0.0, workers=2, current={hf, source})
    assert serial == parallel
    assert serial_stats["generated"] == parallel_stats["generated"]
    assert serial_stats["coupling_evaluations"] == parallel_stats["coupling_evaluations"]


def test_c4_persistent_diagonal_cache_preserves_scores_and_counts():
    from chemistry.budget_sqd.determinants import get_hf_determinant
    from scripts.qat_phase_b7 import c4_asci_cipsi as c4

    cache = {}
    hf = get_hf_determinant(15, 15)
    args = ([hf], np.array([1.0]), -1.0, np.zeros((20, 20)), np.zeros((20, 20, 20, 20)), 0.0)
    first, first_counts, _ = c4.accumulate_external_importance(*args, diagonal_cache=cache)
    second, second_counts, _ = c4.accumulate_external_importance(*args, diagonal_cache=cache)
    assert first == second
    assert first_counts["diagonal_requests"] == first_counts["diagonal_evaluations_actual"]
    assert second_counts["diagonal_requests"] == second_counts["diagonal_cache_hits"]
    assert second_counts["diagonal_evaluations_actual"] == 0


def test_c4_checkpoint_resume_matches_continuous_fixture(monkeypatch, tmp_path):
    from scripts.qat_phase_b7 import c4_asci_cipsi as c4

    basis = _basis()
    monkeypatch.setattr(c4, "build_sparse_hamiltonian", lambda *args, **kwargs: (object(), type("Stats", (), {"wall_time_s": 0.0})()))
    monkeypatch.setattr(c4, "solve_sparse_ground_state", lambda *_args, **_kwargs: (-1.0, np.ones(1), 0.0))
    empty_counts = {"raw_connected_candidates": 0, "unique_external_candidates": 0, "passing_candidates": 0, "coupling_evaluations": 0, "diagonal_requests": 0, "diagonal_cache_hits": 0, "diagonal_evaluations_actual": 0, "diagonal_evaluations": 0, "parent_determinants_processed": 1}
    monkeypatch.setattr(c4, "accumulate_external_importance", lambda *args, **kwargs: ({}, empty_counts, {"candidate_generation_s": 0.0, "merge_s": 0.0, "score_s": 0.0}))
    monkeypatch.setattr(c4, "select_next_basis", lambda *_args, **_kwargs: basis)
    checkpoint = tmp_path / "c4.checkpoint.json"
    continuous = c4.generate_c4(np.zeros((20, 20)), np.zeros((20, 20, 20, 20)), 0.0, max_iterations=2, progress=False)
    checkpoint.write_text(json.dumps(c4._checkpoint_payload(basis, [continuous.records[0]], continuous.proposal_cost, {}, 1, continuous.energy, continuous.residual, 1, None, 2)))
    resumed = c4.generate_c4(np.zeros((20, 20)), np.zeros((20, 20, 20, 20)), 0.0, max_iterations=2, checkpoint_path=checkpoint, resume=True, progress=False)
    assert continuous.determinants == resumed.determinants
    assert [r["basis_hash"] for r in continuous.records] == [r["basis_hash"] for r in resumed.records]
    assert continuous.energy == resumed.energy and continuous.residual == resumed.residual
    payload = json.loads(checkpoint.read_text())
    assert payload["basis_hash"] == resumed.records[-1]["basis_hash"]
    payload["canonical_fcidump_sha256"] = "bad"
    checkpoint.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="canonical_fcidump_sha256"):
        c4.generate_c4(np.zeros((20, 20)), np.zeros((20, 20, 20, 20)), 0.0, max_iterations=2, checkpoint_path=checkpoint, resume=True, progress=False)
    for field, value in (("canonical_integrals_npz_sha256", "bad-integrals"), ("denominator_floor", 0.5), ("anchor_size", 499)):
        compatible = c4._checkpoint_payload(basis, [continuous.records[0]], continuous.proposal_cost, {}, 1, continuous.energy, continuous.residual, 1, None, 2)
        compatible[field] = value
        checkpoint.write_text(json.dumps(compatible))
        with pytest.raises(ValueError, match=field):
            c4.generate_c4(np.zeros((20, 20)), np.zeros((20, 20, 20, 20)), 0.0, max_iterations=2, checkpoint_path=checkpoint, resume=True, progress=False)


def test_c4_source_hash_contracts_are_distinct_and_recomputable():
    from scripts.qat_phase_b7 import c4_asci_cipsi as c4

    basis = _basis()
    assert c4.source_proposal_hash(basis) == c4.canonical_sha256([{"alpha": d.alpha, "beta": d.beta} for d in basis])
    assert c4.proposal_definition_hash(basis) != c4.source_proposal_hash(basis)
    assert c4.EXPECTED_INTEGRALS_SHA256 == "60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba"


def test_c4_rank_summary_uses_rank_four_plus_bucket():
    from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
    from scripts.qat_phase_b7 import c4_asci_cipsi as c4

    hf = get_hf_determinant(15, 15)
    # A rank-5 fixture is possible only when both spin strings differ by the
    # appropriate number of substitutions; it must land in bucket 4.
    det = Determinant(((1 << 10) - 1) | (1 << 15) | (1 << 16) | (1 << 17) | (1 << 18) | (1 << 19), ((1 << 10) - 1) | (1 << 15) | (1 << 16) | (1 << 17) | (1 << 18) | (1 << 19))
    summary = c4._rank_summary([hf, det])
    assert sum(summary["rank_counts"].values()) == 2
    assert summary["rank_counts"]["4"] == 1
    assert summary["rank_3_plus_count"] == 1


def test_c4_independent_dense_replay_fixture():
    from scripts.qat_phase_b7 import c4_asci_cipsi as c4

    energy, residual = c4.replay_variational_energy(_basis(2), np.zeros((20, 20)), np.zeros((20, 20, 20, 20)), 0.0)
    assert abs(energy) <= 1e-12
    assert residual <= 1e-12
