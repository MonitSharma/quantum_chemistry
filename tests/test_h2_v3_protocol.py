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


def test_v3_ledger_tracks_terminal_confirmatory_job():
    ledger = json.loads((V3 / "hqc_ledger.json").read_text(encoding="utf-8"))
    assert len(ledger["rows"]) == 3
    row = next(item for item in ledger["rows"] if item["experiment_id"] == "h2_v3_r5_confirm_01")
    assert row["experiment_id"] == "h2_v3_r5_confirm_01"
    assert row["status"] == "completed"
    assert row["job_id"] == "ff8d886e-17a0-432e-8862-833de8ea2214"
    assert row["actual_hqc"] == 19.93
    assert row["scientific_result"] == "REGISTERED_CLASSICAL_STRONGER"
    assert ledger["jobs_submitted"] == 3
    assert ledger["primary_jobs_submitted"] == 3
    assert ledger["v3_incremental_actual_hqc"] == 59.79
    assert ledger["absolute_incremental_cap_hqc"] == 95.0


def test_zero_hqc_manifest_separates_strata_and_submissions():
    manifest = json.loads((V3 / "zero_hqc_analysis" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["shots_pooled"] is False
    assert manifest["hardware_submissions"] == 0
    assert manifest["emulator_generation2_100_job_count"] == 5


def test_v3_submission_metadata_is_sequential_and_protocol_safe():
    ledger = json.loads((V3 / "hqc_ledger.json").read_text(encoding="utf-8"))
    assert 1 <= len(ledger["rows"]) <= 3
    experiment_ids = {row["experiment_id"] for row in ledger["rows"]}
    assert len(experiment_ids) == len(ledger["rows"])
    for row in ledger["rows"]:
        submission_path = V3 / "jobs" / row["experiment_id"] / "submission.json"
        submission = json.loads(submission_path.read_text(encoding="utf-8"))
        assert submission["device"] == "H2-1"
        assert submission["shots"] == 50
        assert submission["pooled"] is False
        assert submission["fallback_used"] is False
        assert submission["job_reference"] == row["job_id"]
        status_path = submission_path.parent / "provider_status.json"
        if not status_path.exists():
            assert row["status"] == "submitted"
            assert row["actual_hqc"] is None
            continue
        status = json.loads(status_path.read_text(encoding="utf-8"))
        assert status["job_reference"] == submission["job_reference"]
        assert status["provider_status"] in {
            "JobStatusEnum.SUBMITTED",
            "JobStatusEnum.QUEUED",
            "JobStatusEnum.RUNNING",
            "JobStatusEnum.COMPLETED",
            "JobStatusEnum.ERROR",
            "JobStatusEnum.CANCELLED",
            "JobStatusEnum.FAILED",
        }
        if status["provider_status"] == "JobStatusEnum.QUEUED":
            assert status["actual_hqc"] is None
            assert status["cost_is_final"] is False
            assert status["observed_provider_cost_hqc"] >= 0.0
        history = submission_path.parent / "provider_status_history.jsonl"
        assert history.is_file()
        assert history.read_text(encoding="utf-8").strip()


def test_post_frozen_classical_rows_are_not_registered_rows():
    robustness = json.loads(
        (V3 / "classical_robustness" / "classical_robustness.json").read_text(encoding="utf-8")
    )
    assert robustness["registered_baseline_is_unchanged"] is True
    assert robustness["registered_source"] == "matched_classical_continuations_v3.json"
    assert all(row["baseline_class"] == "POST_FROZEN_ROBUSTNESS_BASELINE" for row in robustness["rows"])
