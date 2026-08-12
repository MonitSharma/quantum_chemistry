import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
V3 = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2" / "v3"


def test_v3_protocol_freezes_r5_without_rescuing_r10():
    protocol = json.loads((V3 / "protocol.json").read_text(encoding="utf-8"))
    assert protocol["protocol_id"] == "h2-physical-transfer-v3-r5-confirmation"
    assert protocol["primary_endpoint"] == {"K": 100, "r": 5, "shot_count_per_job": 50}
    assert protocol["historical_protocol"]["original_primary"] == {"K": 100, "r": 10}
    assert protocol["historical_protocol"]["v3_does_not_rescue_or_redefine_r10"] is True
    assert protocol["scientific_hugr_sha256"] == "82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b"


def test_v3_ledger_tracks_submitted_job_without_finalized_spend():
    ledger = json.loads((V3 / "hqc_ledger.json").read_text(encoding="utf-8"))
    assert len(ledger["rows"]) == 1
    row = ledger["rows"][0]
    assert row["experiment_id"] == "h2_v3_r5_confirm_01"
    assert row["status"] == "submitted"
    assert row["job_id"] == "ff8d886e-17a0-432e-8862-833de8ea2214"
    assert row["actual_hqc"] is None
    assert ledger["jobs_submitted"] == 1
    assert ledger["primary_jobs_submitted"] == 1
    assert ledger["v3_incremental_actual_hqc"] == 0.0
    assert ledger["absolute_incremental_cap_hqc"] == 95.0


def test_zero_hqc_manifest_separates_strata_and_submissions():
    manifest = json.loads((V3 / "zero_hqc_analysis" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["shots_pooled"] is False
    assert manifest["hardware_submissions"] == 0
    assert manifest["emulator_generation2_100_job_count"] == 5
