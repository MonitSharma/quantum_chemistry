from pathlib import Path
import json

import numpy as np


SOURCE = Path(__file__).resolve().parents[1] / "chemistry" / "validate" / "run_2fe2s_fci.py"


def test_scalar_only_run_does_not_advertise_a_ci_checkpoint():
    source = SOURCE.read_text(encoding="utf-8")
    assert '"ci_checkpoint_path"] = (' in source
    assert 'str(ci_checkpoint_path) if args.save_ci_vector else None' in source
    assert '"ci_vector_path"] = None' in source


def test_vector_metadata_is_recorded_when_checkpointing_is_enabled():
    source = SOURCE.read_text(encoding="utf-8")
    for field in ("ci_vector_sha256", "ci_vector_shape", "ci_vector_dtype", "ci_vector_bytes"):
        assert f'"{field}"]' in source


def test_hpc_launcher_accepts_unconverged_ritz_exit_for_certificate():
    launcher = (
        Path(__file__).resolve().parents[1]
        / "chemistry"
        / "validate"
        / "certify_2fe2s_hpc.sh"
    ).read_text(encoding="utf-8")
    assert 'RUN_RC}" -ne 2' in launcher
    assert "certify_2fe2s_vector.py" in launcher
    assert "--save-ci-vector" in launcher


def test_best_ritz_vector_is_persisted_only_on_residual_improvement(tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location("run_2fe2s_fci", SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    vector = tmp_path / "best_ci_vector.npy"
    cycle = tmp_path / "best_cycle.json"
    digest = tmp_path / "best_vector.sha256"
    state = {"residual": None}

    assert module.record_best_ritz_vector(
        {"x0": np.asarray([[1.0, 2.0]]), "residual": [0.5], "e": [-1.0], "icyc": 3},
        state, vector, cycle, digest,
    )
    assert not module.record_best_ritz_vector(
        {"x0": np.asarray([[9.0, 9.0]]), "residual": [0.6], "e": [-2.0], "icyc": 4},
        state, vector, cycle, digest,
    )
    assert np.array_equal(np.load(vector), np.asarray([1.0, 2.0]))
    assert json.loads(cycle.read_text())["cycle"] == 3
    assert digest.read_text().startswith(state["vector_sha256"])
