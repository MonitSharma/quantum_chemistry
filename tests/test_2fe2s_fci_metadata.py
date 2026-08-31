from pathlib import Path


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
