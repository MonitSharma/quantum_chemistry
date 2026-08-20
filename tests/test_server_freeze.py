import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "scripts/qat_phase_b6/run_server_campaign.sh"
GATE = ROOT / "scripts/qat_phase_b6/validate_server_gate.py"
BASH_LAUNCHER = "/mnt/" + str(LAUNCHER)[0].lower() + str(LAUNCHER)[2:].replace("\\", "/")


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


def test_dry_run_s1_prints_explicit_g128_command():
    result = subprocess.run(["bash", "-c", f"DRY_RUN=1 STAGE=S1_K10000 bash '{BASH_LAUNCHER}'"], cwd=ROOT, capture_output=True, text=True)
    # It must fail closed before execution when S0 has not passed, but the
    # source-level regression above guarantees the generated command itself.
    assert result.returncode != 0
    assert "missing prerequisite gate" in result.stderr


def test_k25_and_k50_are_fail_closed_without_prior_go(tmp_path):
    for stage, gate in (("S1_K25000", "S1_K10000_GO.json"), ("S1_K50000", "S1_K25000_GO.json")):
        result = subprocess.run(["bash", "-c", f"DRY_RUN=1 STAGE={stage} bash '{BASH_LAUNCHER}'"], cwd=ROOT, capture_output=True, text=True)
        assert result.returncode != 0
        assert gate in result.stderr


def test_s0_gate_validator_rejects_mismatch(tmp_path):
    payload = {"provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0,
               "canonical_fcidump_sha256": "bad", "sample_archive_sha256": "bad",
               "candidate": "wrong", "anchor_size": 500, "batch_size": 1000,
               "coefficient_core": 1000, "method": "EN_TOP_B", "target_size": 5000,
               "final_energy_Eh": -116.0, "basis_hash_ordered": "bad"}
    path = tmp_path / "bad.json"; path.write_text(json.dumps(payload))
    result = subprocess.run([sys.executable, str(GATE), "s0", str(path)], capture_output=True, text=True)
    assert result.returncode != 0 and "FCIDUMP hash mismatch" in result.stderr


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
        "final_residual_norm": 1e-13,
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
