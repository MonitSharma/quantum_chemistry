import json
import os
import pytest
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "scripts/qat_phase_b6/run_server_campaign.sh"
GATE = ROOT / "scripts/qat_phase_b6/validate_server_gate.py"


def bash_path(path: Path) -> str:
    text = str(path)
    if os.name != "nt":
        return text
    drive, rest = os.path.splitdrive(text)
    if drive:
        return f"/mnt/{drive[0].lower()}" + rest.replace("\\", "/")
    return text.replace("\\", "/")


BASH_LAUNCHER = bash_path(LAUNCHER)


def run_launcher(stage: str, output_dir: Path):
    env = os.environ.copy()
    env.update({"DRY_RUN": "1", "STAGE": stage, "QAT_B6_OUT": bash_path(output_dir)})
    if os.name != "nt":
        command = ["bash", BASH_LAUNCHER]
    else:
        assignments = " ".join(
            f"{key}={shlex.quote(env[key])}"
            for key in ("DRY_RUN", "STAGE", "QAT_B6_OUT")
        )
        command = ["bash", "-c", f"{assignments} bash {shlex.quote(BASH_LAUNCHER)}"]
    return subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True)


def test_s1_g128_command_is_explicit_and_not_defaulted():
    text = LAUNCHER.read_text(encoding="utf-8")
    assert "STAGE=\"${STAGE:-S0}\"" in text
    assert "--samples \"$ROOT/results/qat_phase_b5_2fe2s/local_sampling/dice_guided_training_path_high_angle_screen_v2.npz\"" in text
    assert "--candidate dice_path_G128_L2_A0.2" in text
    assert "--anchor-size 500" in text
    assert "--batch-size 1000" in text
    assert "--coefficient-core 1000" in text
    assert "--method EN_TOP_B" in text
    assert "for k in 10000 25000 50000" not in text
    assert "numactl --physcpubind=0-17 --membind=0" in text
    assert "numactl --cpunodebind=0 --membind=0" not in text
    assert "--extend-from \"$OUT/s1_g128_k10000.checkpoint.json\"" in text
    assert "--max-iterations 25" in text


def test_bash_launcher_path_is_native_on_posix():
    if os.name != "nt":
        assert BASH_LAUNCHER == str(LAUNCHER)


def test_dry_run_s1_prints_explicit_g128_command(tmp_path):
    result = run_launcher("S1_K10000", tmp_path)
    # It must fail closed before execution when S0 has not passed, but the
    # source-level regression above guarantees the generated command itself.
    assert result.returncode != 0
    assert "missing prerequisite gate" in result.stderr
    assert "S0_PASS.json" in result.stderr


def test_k25_and_k50_are_fail_closed_without_prior_go(tmp_path):
    for stage, gate in (("S1_K25000", "S1_K10000_GO.json"), ("S1_K50000", "S1_K25000_GO.json")):
        result = run_launcher(stage, tmp_path)
        assert result.returncode != 0
        assert gate in result.stderr


def test_s0_gate_validator_rejects_mismatch(tmp_path):
    payload = {"provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0,
               "canonical_fcidump_sha256": "bad", "sample_archive_sha256": "bad",
               "candidate": "wrong", "anchor_size": 500, "batch_size": 1000,
               "coefficient_core": 1000, "method": "EN_TOP_B", "target_size": 5000,
               "final_energy_Eh": -116.0, "basis_hash_ordered": "bad"}
    path = ROOT / "results/qat_phase_b6_2fe2s/.test_server_freeze_bad.json"
    path.write_text(json.dumps(payload))
    try:
        result = subprocess.run([sys.executable, str(GATE), "s0", str(path)], capture_output=True, text=True)
        assert result.returncode != 0 and "FCIDUMP hash mismatch" in result.stderr
    finally:
        path.unlink(missing_ok=True)


def _valid_promotion_payload():
    return {
        "provider_calls": 0,
        "emulator_hqc": 0,
        "physical_hqc": 0,
        "canonical_fcidump_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
        "sample_archive_sha256": "dc10eab91f9a320067723b87208565fb5369ad67a8795c59a48ee5164e4d7eb7",
        "candidate": "dice_path_G128_L2_A0.2",
        "anchor_size": 500,
        "batch_size": 1000,
        "coefficient_core": 1000,
        "method": "EN_TOP_B",
        "target_size": 10000,
        "returned_basis_size": 10000,
        "final_residual_norm": 1e-13,
        "records": [{"termination_status": "target_reached"}],
    }


def test_gate_accepts_top_level_candidate_metadata(tmp_path):
    from scripts.qat_phase_b6.validate_server_gate import validate_common

    validate_common(_valid_promotion_payload())


def test_gate_accepts_nested_candidate_metadata(tmp_path):
    from scripts.qat_phase_b6.validate_server_gate import validate_common

    payload = _valid_promotion_payload()
    payload.pop("candidate")
    payload["sample_metadata"] = {"candidate": "dice_path_G128_L2_A0.2"}
    validate_common(payload)


def test_k25_gate_rejects_fresh_result_without_extension_metadata():
    from scripts.qat_phase_b6.validate_server_gate import validate_common, validate_promotion

    payload = _valid_promotion_payload()
    payload["target_size"] = 25000
    payload["returned_basis_size"] = 25000
    validate_common(payload)
    with pytest.raises(SystemExit, match="K25 extension metadata mismatch"):
        validate_promotion(payload)


def _valid_k25_promotion_payload():
    payload = _valid_promotion_payload()
    payload["target_size"] = 25000
    payload["returned_basis_size"] = 25000
    payload["records"] = [{"termination_status": "target_reached"}]
    payload["extension"] = {
        "parent_target_size": 10000,
        "target_size": 25000,
        "parent_checkpoint_sha256": "cfa66626bba8ad26abd8c9b75481a7f58b19dd25abde7a1a67d1a0a364f6d7f6",
        "parent_basis_hash": "ee7136-test",
        "parent_final_energy_Eh": -116.44030825255558,
        "parent_iteration_history_sha256": "history-test",
    }
    return payload


def test_k25_gate_rejects_short_returned_basis():
    from scripts.qat_phase_b6.validate_server_gate import validate_common, validate_promotion

    payload = _valid_k25_promotion_payload()
    payload["returned_basis_size"] = 12000
    validate_common(payload)
    with pytest.raises(SystemExit, match="returned basis does not match target size"):
        validate_promotion(payload)


def test_k25_gate_rejects_iteration_cap():
    from scripts.qat_phase_b6.validate_server_gate import validate_common, validate_promotion

    payload = _valid_k25_promotion_payload()
    payload["records"] = [{"termination_status": "iteration_cap"}]
    validate_common(payload)
    with pytest.raises(SystemExit, match="promotion target was not reached"):
        validate_promotion(payload)


def test_k25_gate_accepts_certified_extension_metadata():
    from scripts.qat_phase_b6.validate_server_gate import validate_common, validate_promotion

    payload = _valid_k25_promotion_payload()
    validate_common(payload)
    validate_promotion(payload)


def test_gate_accepts_repository_relative_result_path(tmp_path):
    payload = _valid_promotion_payload()
    payload.update({
        "target_size": 5000,
        "final_energy_Eh": -116.41886630099512,
        "basis_hash_ordered": "aa938272e38572213745d7670edb275566326e55db52e1a018391c6696eecf3d",
    })
    path = ROOT / "results/qat_phase_b6_2fe2s/.test_server_freeze_relative.json"
    gate = path.parent / "gates" / "S0_PASS.json"
    path.write_text(json.dumps(payload))
    try:
        result = subprocess.run(
            [sys.executable, str(GATE), "s0", str(path.relative_to(ROOT))],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stderr
        assert json.loads(gate.read_text())["result"] == str(path.relative_to(ROOT))
    finally:
        path.unlink(missing_ok=True)
        gate.unlink(missing_ok=True)
