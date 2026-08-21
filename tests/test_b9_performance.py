import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_b9_gate_and_terminal_result_are_frozen():
    decision = json.loads((ROOT / "results/qat_phase_b9_2fe2s/B9_FINAL_DECISION.json").read_text())
    result = json.loads((ROOT / "results/qat_phase_b9_2fe2s/B9_K10_RESULT.json").read_text())
    assert decision["status"] == "B9_PRIMARY_STOPPED_K25_NOT_AUTHORIZED"
    assert decision["improvement_mHa"] < 10.0
    assert result["returned_basis_size"] == 10000
    assert result["residual_norm"] < 1e-9
    assert result["provider_calls"] == result["emulator_hqc"] == result["physical_hqc"] == 0


def test_b9_basis_is_unique_and_matches_frozen_baseline():
    result = json.loads((ROOT / "results/qat_phase_b9_2fe2s/B9_K10_RESULT.json").read_text())
    manifest = json.loads((ROOT / result["determinant_manifest"]).read_text())
    pairs = [(int(x["alpha"]), int(x["beta"])) for x in manifest["determinants"]]
    assert len(pairs) == len(set(pairs)) == 10000
    assert result["basis_hash_ordered"] == "4e081649a6702d6328ea3231e5614c54bb5ad3fd38cd55a72d11e9d60a8a5258"


def test_b9_primary_has_no_automatic_k25_or_k50_path():
    decision = json.loads((ROOT / "results/qat_phase_b9_2fe2s/B9_FINAL_DECISION.json").read_text())
    assert decision["status"].endswith("K25_NOT_AUTHORIZED")
    assert not (ROOT / "results/qat_phase_b9_2fe2s/B9_K25_RESULT.json").exists()
    source = (ROOT / "scripts/qat_phase_b9/run_productivity_aware_recovery.py").read_text().lower()
    assert "qpu" not in source and "quantinuum" not in source


def test_b9_gate_boundaries_are_strictly_encoded():
    prereg = json.loads((ROOT / "results/qat_phase_b9_2fe2s/B9_PRE_REGISTRATION.json").read_text())
    gate = prereg["gate"]
    assert gate["less_than_10_mHa"] == "stop primary"
    assert gate["10_to_30_mHa"] == "one K25 extension may be authorized"
    assert gate["greater_than_30_mHa"] == "K25 GO"
