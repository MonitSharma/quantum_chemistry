import json
import os
import subprocess
import shlex
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
B7 = ROOT / "scripts/qat_phase_b7"
GATE = B7 / "validate_b7_gate.py"
LAUNCHER = B7 / "run_server_controls.sh"


def bash_path(path: Path) -> str:
    text = str(path)
    if os.name != "nt":
        return text
    drive, rest = os.path.splitdrive(text)
    return f"/mnt/{drive[0].lower()}" + rest.replace("\\", "/") if drive else text.replace("\\", "/")


def test_c1_exact_audited_artifact_provenance():
    payload = json.loads((ROOT / "results/qat_phase_b7_2fe2s/pre_server/C1_G8_D32.json").read_text())
    assert payload["archive"] == "results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g8_d32_10k.npz"
    assert payload["archive_candidate"] == "canonical_g8_d32_s0.3"
    assert payload["archive_sha256"] == "98535891b5c3ecb98acdb5cc59c7a90fd969122a4cbd694f998f79f1eefe5ec8"
    assert payload["canonical_fcidump_sha256"] == "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"


def test_c2_seed_zero_is_deterministic_and_strata_match():
    from scripts.qat_phase_b7.b7_common import B6_K10_MANIFEST, determinants_from_manifest, excitation_key
    from scripts.qat_phase_b7.build_matched_random_control import build_control
    from chemistry.budget_sqd.determinants import get_hf_determinant

    g128 = determinants_from_manifest(B6_K10_MANIFEST)[:500]
    first = build_control(0, g128)
    second = build_control(0, g128)
    other = build_control(1, g128)
    hf = get_hf_determinant(15, 15)
    assert first == second
    assert first != other
    assert len(first) == len(set(first)) == 500
    assert sorted(excitation_key(det, hf) for det in first) == sorted(excitation_key(det, hf) for det in g128)


def test_c3_uses_hamiltonian_proposals_without_frozen_k25_input():
    source = (B7 / "build_hamiltonian_control.py").read_text(encoding="utf-8")
    assert "b6_reference/k25" not in source.replace("\\", "/")
    from scripts.qat_phase_b7.build_hamiltonian_control import build_control

    anchors, proposals = build_control()
    assert len(anchors) == len(set(anchors)) == 500
    assert len(proposals) >= 499
    assert all("score" in item and "coupling" in item and "diagonal" in item for item in proposals)
    assert all(proposals[index]["score"] >= proposals[index + 1]["score"] for index in range(len(proposals) - 1))


def test_cheap_classical_pool_is_prepared_but_not_executed():
    from scripts.qat_phase_b7.build_cheap_classical_pool import main

    output = ROOT / "results/qat_phase_b7_2fe2s/controls/.test_cheap_pool.json"
    import sys
    old = sys.argv
    try:
        sys.argv = ["build_cheap_classical_pool.py", "--c3-manifest", "results/qat_phase_b7_2fe2s/controls/C3_HAMILTONIAN_PERTURBATIVE.json", "--output", str(output), "--top-per-family", "10"]
        assert main() == 0
        payload = json.loads(output.read_text())
        assert payload["control"] == "C_CHEAP"
        assert payload["union_count"] > 0
        assert payload["provider_calls"] == payload["emulator_hqc"] == payload["physical_hqc"] == 0
    finally:
        sys.argv = old
        output.unlink(missing_ok=True)


def test_b7_launcher_is_single_stage_physical_core_and_fail_closed():
    text = LAUNCHER.read_text(encoding="utf-8")
    assert 'DRY_RUN="${DRY_RUN:-1}"' in text
    assert "numactl --physcpubind=0-17 --membind=0" in text
    assert 'OUT="${QAT_B7_OUT:-$ROOT/results/qat_phase_b7_2fe2s/server}"' in text
    assert "for seed" not in text and "for SEED" not in text
    result = subprocess.run(["bash", "-c", f"CONTROL=UNKNOWN bash {shlex.quote(bash_path(LAUNCHER))}"], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode != 0 and "unknown B7 control" in result.stderr


def _valid_result():
    return {
        "control": "C1_G8_D32", "target_size": 10000, "returned_basis_size": 10000,
        "final_residual_norm": 1e-12, "records": [{"termination_status": "target_reached"}],
        "canonical_fcidump_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
        "source_proposal_hash": "proposal", "provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0,
    }


def test_b7_gate_rejects_bad_completion_and_accepts_exact_completion():
    from scripts.qat_phase_b7.validate_b7_gate import validate

    validate(_valid_result())
    bad = _valid_result(); bad["returned_basis_size"] = 9000
    with pytest.raises(SystemExit, match="returned basis"):
        validate(bad)
    bad = _valid_result(); bad["records"] = [{"termination_status": "iteration_cap"}]
    with pytest.raises(SystemExit, match="target was not reached"):
        validate(bad)


def test_b7_path_validation_is_portable_on_posix():
    from scripts.qat_phase_b7.validate_b7_gate import ROOT as GATE_ROOT
    if os.name != "nt":
        assert str(GATE_ROOT).endswith("quantinuum-challenge")
