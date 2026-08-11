"""Semantic validator and machine table builder for the H2-1 campaign."""
from __future__ import annotations
import csv, hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
PHASE4 = ROOT / "results" / "budget_sqd_2fe2s" / "physical_phase4"


def load(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []
    protocol = load(CAMPAIGN / "protocol.json", {})
    state = load(CAMPAIGN / "campaign_state.json", {})
    ledger = load(CAMPAIGN / "hqc_ledger.json", {})
    smoke = load(CAMPAIGN / "smoke" / "analysis" / "h2_smoke_summary.json")
    smoke_phase4 = load(CAMPAIGN / "smoke" / "decoded" / "phase4_analysis.json")
    hf_cost = load(CAMPAIGN / "controls" / "hf" / "costing.json")
    hf_auth = load(CAMPAIGN / "controls" / "hf" / "authorization.json")
    hf_submission = load(CAMPAIGN / "controls" / "hf" / "submission.json")
    hf_analysis = load(CAMPAIGN / "controls" / "hf" / "analysis.json")
    forensic = CAMPAIGN / "forensics_v1"
    forensic_decision = load(forensic / "PHASE_A_FORENSIC_DECISION.json")
    reanalysis = load(forensic / "reanalysis_reproducibility.json")
    v1_closeout = load(CAMPAIGN / "protocol_v1_closeout.json")
    v2_protocol = load(CAMPAIGN / "protocol_v2.json")
    v2_readiness = load(CAMPAIGN / "v2_readiness.json")
    v2_cost_summary = load(CAMPAIGN / "v2" / "costing" / "V2_COST_SUMMARY.json")
    v2_authorization = load(CAMPAIGN / "v2" / "authorization" / "discovery_25_authorization.json")
    v2_submission = load(CAMPAIGN / "v2" / "discovery" / "primary_25" / "submission.json")
    v2_analysis = load(CAMPAIGN / "v2" / "discovery" / "primary_25" / "analysis.json")
    v2_50_authorization = load(CAMPAIGN / "v2" / "authorization" / "discovery_50_authorization.json")
    v2_50_submission = load(CAMPAIGN / "v2" / "discovery" / "primary_50" / "submission.json")
    v2_50_analysis = load(CAMPAIGN / "v2" / "discovery" / "primary_50" / "analysis.json")
    v2_50_duplicate_audit = load(CAMPAIGN / "v2" / "discovery" / "primary_50" / "duplicate_submission_audit.json")
    v2_closeout = load(CAMPAIGN / "v2" / "discovery_closeout.json")
    support_manifest = load(CAMPAIGN / "provider_support_package" / "support_manifest.json")
    if not protocol:
        errors.append("missing protocol")
    if protocol.get("candidate_id") != "generation_2_hybrid_angle_3":
        errors.append("candidate identity mismatch")
    if protocol.get("primary_endpoint") != {"K": 100, "r": 10} or protocol.get("secondary_endpoint") != {"K": 100, "r": 5}:
        errors.append("fixed-budget endpoint mismatch")
    if protocol.get("frozen_hugr_sha256") != "82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b":
        errors.append("primary frozen HUGR lineage mismatch")
    if protocol.get("pooling_policy", "").find("not pooled") < 0 and "separate" not in protocol.get("pooling_policy", ""):
        errors.append("H2/Helios pooling policy missing")
    if not smoke or smoke.get("hardware_stratum") != "H2-1":
        errors.append("missing H2 smoke summary")
    else:
        if smoke.get("requested_shots") != 10 or smoke.get("returned_shots") != 10:
            errors.append("smoke shot count mismatch")
        if smoke.get("valid_shots") != 7 or smoke.get("unique_valid") != 2:
            warnings.append("smoke summary differs from expected 7-valid/2-unique diagnostic")
        if smoke.get("anchor_novel_count", 0) != 1:
            warnings.append("smoke anchor-novel count is not one; inspect evidence")
        if not smoke.get("provider_api_capture", {}).get("result_id"):
            errors.append("missing raw Nexus result identifier")
    if not smoke_phase4 or smoke_phase4.get("bits_per_shot") != 40:
        errors.append("smoke bit-width evidence missing or not 40")
    raw_files = [CAMPAIGN / "smoke" / "raw" / name for name in ("raw_result.json", "submission.json", "costing.json", "authorization.json")]
    errors.extend(f"missing raw artifact: {path.relative_to(ROOT)}" for path in raw_files if not path.exists())
    if not hf_cost or hf_cost.get("status") != "fresh_cost_only":
        errors.append("missing fresh HF cost record")
    else:
        if hf_cost.get("device") != "H2-1" or hf_cost.get("syntax_checker") != "H2-1SC" or hf_cost.get("shots") != 100:
            errors.append("HF cost target/shot mismatch")
        if float(hf_cost.get("recommended_max_cost_hqc", 999)) > float(protocol["cost_guards_hqc"]["max_single_physical_job"]):
            errors.append("HF cost exceeds single-job cap")
        if hf_cost.get("primary_frozen_hugr_lineage_sha256") != protocol.get("frozen_hugr_sha256"):
            errors.append("HF cost record primary HUGR lineage mismatch")
    if hf_submission:
        if not hf_auth or hf_auth.get("job_reference") != hf_submission.get("job_reference"):
            errors.append("HF authorization/submission job mismatch")
        if hf_submission.get("requested_shots") != 100 or hf_submission.get("device") != "H2-1":
            errors.append("HF submission target/shot mismatch")
        if hf_auth.get("physical_execution_allowed") is not False:
            errors.append("physical execution gate was not closed after submission")
    if hf_analysis:
        if hf_analysis.get("returned_shots") != 100 or hf_analysis.get("bits_per_shot") != 40:
            errors.append("HF analysis shot count or bit width mismatch")
        if hf_analysis.get("provider_status") not in {"COMPLETED", "JobStatusEnum.COMPLETED"}:
            errors.append("HF analysis is not from a completed provider result")
        if hf_analysis.get("gate_decision") != "HF_CONTROL_INVESTIGATE":
            errors.append("HF analysis gate decision mismatch")
        if abs(float(hf_analysis.get("actual_hqc", -1)) - 13.6) > 1e-9:
            errors.append("HF analysis actual HQC mismatch")
        if not hf_analysis.get("invalid_sector_rows"):
            errors.append("HF invalid-sector analysis is empty")
        hf_provider = CAMPAIGN / "controls" / "hf" / "provider_metadata"
        for name in ("nexus_job_response.json", "nexus_result_response.json", "capture_manifest.json"):
            if not (hf_provider / name).exists():
                errors.append(f"missing HF provider provenance: {name}")
    rows = ledger.get("rows", [])
    job_ids = [row.get("job_id") for row in rows if row.get("job_id")]
    duplicates = sorted({job_id for job_id in job_ids if job_ids.count(job_id) > 1})
    if duplicates:
        errors.append(f"duplicate provider job IDs: {duplicates}")
    if any(row.get("device") != "H2-1" for row in rows):
        errors.append("non-H2 device pooled into H2 ledger")
    actual_total = sum(float(row["actual_hqc"]) for row in rows if row.get("actual_hqc") not in (None, ""))
    if abs(actual_total - float(ledger.get("cumulative_actual_hqc", -1))) > 1e-9:
        errors.append("ledger cumulative actual HQC mismatch")
    running_total = 0.0
    for row in rows:
        if row.get("actual_hqc") not in (None, ""):
            running_total += float(row["actual_hqc"])
        if row.get("cumulative_actual_hqc") not in (None, "") and abs(float(row["cumulative_actual_hqc"]) - running_total) > 1e-9:
            errors.append(f"ledger per-row cumulative HQC mismatch: {row.get('experiment_id')}")
    csv_ledger_path = CAMPAIGN / "hqc_ledger.csv"
    if not csv_ledger_path.exists():
        errors.append("missing CSV HQC ledger")
    else:
        with csv_ledger_path.open(newline="", encoding="utf-8") as handle:
            csv_rows = list(csv.DictReader(handle))
        if len(csv_rows) != len(rows):
            errors.append("JSON and CSV ledger row counts differ")
        by_id = {row.get("experiment_id"): row for row in csv_rows}
        for row in rows:
            csv_row = by_id.get(row.get("experiment_id"))
            if not csv_row:
                errors.append(f"missing CSV ledger experiment: {row.get('experiment_id')}")
                continue
            if csv_row.get("status") != row.get("status") or csv_row.get("gate_result") != row.get("gate_result"):
                errors.append(f"CSV ledger status mismatch: {row.get('experiment_id')}")
            csv_actual = csv_row.get("actual_hqc")
            json_actual = row.get("actual_hqc")
            if (csv_actual in (None, "")) != (json_actual in (None, "")):
                errors.append(f"CSV ledger actual HQC mismatch: {row.get('experiment_id')}")
            elif csv_actual not in (None, "") and abs(float(csv_actual) - float(json_actual)) > 1e-9:
                errors.append(f"CSV ledger actual HQC mismatch: {row.get('experiment_id')}")
    if actual_total > float(protocol["cost_guards_hqc"]["max_new_campaign"]):
        errors.append("campaign HQC cap exceeded")
    if state.get("submission_permitted") is not False:
        errors.append("controller submission_permitted must be false after HF submission")
    expected_job_ids = {"6c2ebece-c382-4539-806d-14ab8889056d", "5a3607ce-662d-4513-a087-f8659e0411e1"}
    baseline_job_ids = set(job_ids) & expected_job_ids
    new_rows = [row for row in rows if row.get("job_id") not in expected_job_ids]
    if not expected_job_ids.issubset(set(job_ids)):
        errors.append("frozen physical job IDs are missing from the H2 ledger")
    if len(new_rows) > 2:
        errors.append("more than the authorized 25-shot plus one optional 50-shot H2 physical jobs are present")
    if not new_rows and abs(actual_total - 21.58) > 1e-9:
        errors.append("zero-HQC forensic audit must preserve the frozen 21.58 HQC campaign total before discovery submission")
    if new_rows:
        discovery = new_rows[0]
        for discovery in new_rows:
            if discovery.get("experiment_id") not in {"h2_v2_discovery_25", "h2_v2_discovery_50"} or discovery.get("device") != "H2-1" or discovery.get("shots") not in {25, 50}:
                errors.append("post-v1 H2 row is not an authorized 25/50-shot discovery job")
            if discovery.get("status") not in {"submitted", "completed", "error", "failed", "cancelled"}:
                errors.append("post-v1 discovery row has an invalid provider status")
            discovery_actual = discovery.get("actual_hqc")
            if discovery_actual not in (None, "") and float(discovery_actual) > 50:
                errors.append("post-v1 discovery job exceeds the 50 HQC incremental envelope")
            if discovery.get("experiment_id") == "h2_v2_discovery_25" and v2_authorization and discovery.get("job_id") != v2_authorization.get("job_reference"):
                errors.append("25-shot discovery ledger row does not match its authorization")
            if discovery.get("experiment_id") == "h2_v2_discovery_50" and v2_50_authorization and discovery.get("job_id") != v2_50_authorization.get("job_reference"):
                errors.append("50-shot discovery ledger row does not match its authorization")
    elif v2_submission:
        errors.append("discovery submission artifact exists without a ledger row")
    required_forensic = [
        forensic / name for name in (
            "bit_order_interpretation_comparison.csv", "measurement_map.csv", "measurement_map.json",
            "hf_invalid_bit_events.csv", "hf_invalid_bit_events.json", "hf_per_bit_error_summary.csv",
            "smoke_vs_hf_error_overlap.json", "spam_reference_model.json", "spam_reference_simulation.csv",
            "circuit_lineage.json", "reanalysis_reproducibility.json", "PHASE_A_FORENSIC_DECISION.json",
            "PHASE_A_FORENSIC_REPORT.md",
        )
    ]
    errors.extend(f"missing forensic artifact: {path.relative_to(ROOT)}" for path in required_forensic if not path.exists() or path.stat().st_size == 0)
    if not forensic_decision or forensic_decision.get("final_status") != "WAIT_FOR_QUANTINUUM_RESPONSE":
        errors.append("Phase A decision must be WAIT_FOR_QUANTINUUM_RESPONSE")
    if forensic_decision and (forensic_decision.get("new_real_hqc_spent") != 0.0 or forensic_decision.get("new_physical_jobs_submitted") != 0):
        errors.append("forensic decision records nonzero new physical spend")
    if not reanalysis or not reanalysis.get("hf_reanalysis_matches") or not reanalysis.get("smoke_reanalysis_matches") or reanalysis.get("differences"):
        errors.append("raw-result reanalysis is not reproducible")
    if reanalysis:
        for relative, expected_hash in reanalysis.get("immutable_raw_file_sha256", {}).items():
            path = ROOT / relative
            if not path.exists() or sha256(path) != expected_hash:
                errors.append(f"immutable raw evidence hash changed: {relative}")
        frozen_inputs = load(PHASE4 / "frozen_inputs.json", {})
        decoder_record = frozen_inputs.get("frozen_files", {}).get("decoder", {})
        decoder_path = ROOT / "scripts" / "validation" / "run_helios_1e_campaign.py"
        if decoder_record and (not decoder_path.exists() or sha256(decoder_path) != decoder_record.get("sha256")):
            errors.append("decoder changed without provenance")
    if not v1_closeout or v1_closeout.get("status") != "CLOSED_CONSERVATIVELY":
        errors.append("protocol v1 closeout missing or not conservative")
    else:
        protocol_sha = sha256(CAMPAIGN / "protocol.json")
        if protocol_sha != v1_closeout.get("protocol_sha256"):
            errors.append("protocol v1 artifact hash changed after closeout")
        closeout_gate = v1_closeout.get("hf_gate", {})
        for key, value in protocol.get("hf_gate", {}).items():
            if closeout_gate.get(key) != value:
                errors.append(f"protocol v1 HF threshold changed after closeout: {key}")
    if not v2_protocol or v2_protocol.get("status") not in {"READY_FOR_FRESH_COSTING_ONLY", "READY_FOR_FRESH_COSTING", "AUTHORIZED_DISCOVERY_25", "DISCOVERY_25_SUBMITTED", "DISCOVERY_25_COMPLETED", "AUTHORIZED_DISCOVERY_50", "DISCOVERY_50_SUBMITTED", "DISCOVERY_50_COMPLETED"}:
        errors.append("protocol v2 must have an explicit costing or DISCOVERY_25 authorization state")
    if v2_protocol and (v2_protocol.get("fresh_cost_required") is not True or v2_protocol.get("discovery_stage_budget_hqc", {}).get("maximum_incremental_physical_spend_before_replication_review") != 50):
        errors.append("protocol v2 cost gate is invalid")
    if not v2_readiness or v2_readiness.get("forensic_clearance") is not True or v2_readiness.get("next_proposed_stage") not in {"DISCOVERY_25", "DISCOVERY_50", "DISCOVERY_50_ANALYZED_STOP_OR_REVIEW", "REPLICATION_100_REVIEW"}:
        errors.append("v2 readiness forensic clearance or next stage is invalid")
    if v2_authorization:
        auth_status = v2_authorization.get("status")
        if auth_status not in {"AUTHORIZED_NOT_SUBMITTED", "SUBMITTED", "COMPLETED", "FAILED"} or v2_authorization.get("shots") != 25 or v2_authorization.get("maximum_jobs") != 1:
            errors.append("v2 authorization is not exactly one 25-shot job")
        if v2_authorization.get("no_50_or_100_shot_authorization") is not True or float(v2_authorization.get("maximum_cost_hqc", 999)) > 20:
            errors.append("v2 authorization exceeds the 25-shot gate or authorizes other shot counts")
        if auth_status == "AUTHORIZED_NOT_SUBMITTED" and v2_authorization.get("physical_execution_allowed") is not True:
            errors.append("v2 pre-submission authorization is not execution-enabled")
        if auth_status != "AUTHORIZED_NOT_SUBMITTED" and v2_authorization.get("physical_execution_allowed") is not False:
            errors.append("v2 execution gate was not closed after discovery submission")
        if auth_status != "AUTHORIZED_NOT_SUBMITTED" and not new_rows:
            errors.append("v2 authorization says submitted but the ledger has no discovery row")
        if auth_status != "AUTHORIZED_NOT_SUBMITTED" and not v2_50_authorization and (v2_protocol.get("submission_permitted") is not False or v2_readiness.get("submission_permitted") is not False):
            errors.append("v2 protocol/readiness remained open after discovery submission")
    elif v2_protocol.get("submission_permitted") is not False or v2_readiness.get("submission_permitted") is not False:
        errors.append("v2 must remain non-authorizing before the discovery authorization exists")
    if v2_50_authorization:
        auth50_status = v2_50_authorization.get("status")
        if auth50_status not in {"AUTHORIZED_NOT_SUBMITTED", "SUBMITTED", "COMPLETED", "FAILED"} or v2_50_authorization.get("shots") != 50 or v2_50_authorization.get("maximum_jobs") != 1:
            errors.append("v2 50-shot authorization is not exactly one 50-shot job")
        if v2_50_authorization.get("no_25_or_100_shot_authorization") is not True or float(v2_50_authorization.get("maximum_cost_hqc", 999)) > 50:
            errors.append("v2 50-shot authorization exceeds the discovery envelope or authorizes another shot count")
        if auth50_status == "AUTHORIZED_NOT_SUBMITTED" and v2_50_authorization.get("physical_execution_allowed") is not True:
            errors.append("v2 50-shot pre-submission authorization is not execution-enabled")
        if auth50_status != "AUTHORIZED_NOT_SUBMITTED" and v2_50_authorization.get("physical_execution_allowed") is not False:
            errors.append("v2 50-shot execution gate was not closed after submission")
        if auth50_status != "AUTHORIZED_NOT_SUBMITTED" and not v2_50_submission and not any(row.get("experiment_id") == "h2_v2_discovery_50" for row in new_rows):
            errors.append("v2 50-shot authorization says submitted but no 50-shot ledger/submission exists")
        if auth50_status == "AUTHORIZED_NOT_SUBMITTED" and (v2_protocol.get("submission_permitted") is not True or v2_readiness.get("submission_permitted") is not True):
            errors.append("v2 protocol/readiness did not open for the authorized 50-shot job")
    if v2_50_duplicate_audit:
        if v2_50_duplicate_audit.get("duplicate_provider_status") != "CANCELLED" or float(v2_50_duplicate_audit.get("duplicate_actual_hqc", -1)) != 0.0 or v2_50_duplicate_audit.get("effective_physical_jobs") != 1:
            errors.append("50-shot duplicate submission was not cancelled at zero HQC")
        if v2_50_submission and v2_50_submission.get("job_reference") != v2_50_duplicate_audit.get("canonical_job_reference"):
            errors.append("50-shot submission artifact does not identify the canonical job")
    if v2_closeout:
        if v2_closeout.get("status") != "CLOSED_AFTER_DISCOVERY_50" or abs(float(v2_closeout.get("actual_hqc_total", -1)) - actual_total) > 1e-9:
            errors.append("v2 discovery closeout status or total is invalid")
        if v2_closeout.get("primary_r10_support_feasible") is not False or v2_closeout.get("secondary_r5_utility_positive") is not True or v2_closeout.get("hundred_shot_jobs_submitted") != 0:
            errors.append("v2 discovery closeout does not encode the support-limited stop gate")
    else:
        errors.append("v2 discovery closeout artifact is missing")
    if not v2_cost_summary or v2_cost_summary.get("costing_status") != "FRESH_H2_1SC_COSTS_CAPTURED":
        errors.append("fresh v2 H2-1SC cost summary is missing")
    else:
        if v2_cost_summary.get("primary_25_cost_gate_pass") is not True or float(v2_cost_summary.get("primary_25_cost_gate_maximum_hqc", 0)) != 20:
            errors.append("v2 primary 25-shot cost gate failed")
        if v2_cost_summary.get("physical_jobs_submitted") != 0 or v2_cost_summary.get("real_hqc_spent_by_cost_only_planning") != 0:
            errors.append("v2 cost-only planning records physical spend")
        if len(v2_cost_summary.get("records", [])) != 4:
            errors.append("v2 cost summary does not contain primary 25/50/100 and near-zero 100 records")
        for record_summary in v2_cost_summary.get("records", []):
            record = load(CAMPAIGN / "v2" / "costing" / record_summary.get("file", ""), {})
            if record.get("cost_checker") != "H2-1SC" or record.get("device") != "H2-1SC" or record.get("cost_only") is not True or record.get("physical_jobs_submitted") != 0:
                errors.append(f"invalid v2 cost-only record: {record_summary.get('file')}")
    if v2_50_authorization:
        followup_cost = load(CAMPAIGN / "v2" / "costing" / "primary_50_followup_cost.json")
        if followup_cost.get("device") != "H2-1SC" or followup_cost.get("cost_checker") != "H2-1SC" or followup_cost.get("shot_count") != 50 or followup_cost.get("cost_only") is not True or followup_cost.get("physical_jobs_submitted") != 0:
            errors.append("fresh 50-shot follow-up cost record is invalid")
    if not support_manifest or support_manifest.get("secret_scan", {}).get("status") != "PASS" or support_manifest.get("contains_credentials") is not False:
        errors.append("provider support package secret-scan/credential declaration failed")
    claim_file = CAMPAIGN / "claim_audit.json"
    if claim_file.exists():
        claim_payload = load(claim_file, {})
        claims_payload = claim_payload.get("claims", {})
        if "quantum_advantage" not in claims_payload or claims_payload["quantum_advantage"].get("status") == "SUPPORTED":
            errors.append("quantum-advantage claim must remain unsupported")
    table_rows = []
    if smoke:
        table_rows.append({"job": "h2_smoke_10", "device": "H2-1", "shots": smoke.get("returned_shots"), "valid_fraction": smoke.get("valid_fraction"), "hf_fraction": (smoke.get("hf_count", 0) / smoke.get("returned_shots", 1)), "unique_valid": smoke.get("unique_valid"), "anchor_novel": smoke.get("anchor_novel_count"), "supports_r5": False, "supports_r10": False, "GQ_K100_r5": None, "deltaGbest_K100_r5": None, "GQ_K100_r10": None, "deltaGbest_K100_r10": None, "predicted_hqc": smoke.get("predicted_hqc"), "actual_hqc": smoke.get("actual_hqc"), "status": "smoke_only"})
    if hf_analysis:
        table_rows.append({"job": "h2_hf_control_100", "device": "H2-1", "shots": hf_analysis.get("returned_shots"), "valid_fraction": hf_analysis.get("particle_validity"), "hf_fraction": hf_analysis.get("hf_exact_recovery_rate"), "unique_valid": None, "anchor_novel": None, "supports_r5": None, "supports_r10": None, "GQ_K100_r5": None, "deltaGbest_K100_r5": None, "GQ_K100_r10": None, "deltaGbest_K100_r10": None, "predicted_hqc": hf_analysis.get("predicted_hqc"), "actual_hqc": hf_analysis.get("actual_hqc"), "status": "hf_control_completed"})
    elif hf_submission:
        table_rows.append({"job": "h2_hf_control_100", "device": "H2-1", "shots": 100, "valid_fraction": None, "hf_fraction": None, "unique_valid": None, "anchor_novel": None, "supports_r5": None, "supports_r10": None, "GQ_K100_r5": None, "deltaGbest_K100_r5": None, "GQ_K100_r10": None, "deltaGbest_K100_r10": None, "predicted_hqc": hf_cost.get("predicted_hqc"), "actual_hqc": None, "status": "submitted_pending_analysis"})
    if v2_analysis or v2_submission:
        discovery = v2_analysis or v2_submission
        r5 = (discovery.get("fixed_budget_metrics") or {}).get("r5", {})
        r10 = (discovery.get("fixed_budget_metrics") or {}).get("r10", {})
        table_rows.append({
            "job": "h2_v2_discovery_25", "device": "H2-1", "shots": discovery.get("returned_shots", discovery.get("requested_shots", 25)),
            "valid_fraction": discovery.get("particle_validity"), "hf_fraction": discovery.get("hf_exact_recovery_rate"),
            "unique_valid": discovery.get("unique_valid_determinants"), "anchor_novel": discovery.get("unique_anchor_novel_r10"),
            "supports_r5": (discovery.get("unique_anchor_novel_r5") >= 5) if discovery.get("unique_anchor_novel_r5") is not None else None,
            "supports_r10": (discovery.get("unique_anchor_novel_r10") >= 10) if discovery.get("unique_anchor_novel_r10") is not None else None,
            "GQ_K100_r5": r5.get("GQ_K100_r5"), "deltaGbest_K100_r5": r5.get("deltaGbest_Eh"),
            "GQ_K100_r10": r10.get("GQ_K100_r10"), "deltaGbest_K100_r10": r10.get("deltaGbest_Eh"),
            "predicted_hqc": v2_authorization.get("predicted_hqc") if v2_authorization else None,
            "actual_hqc": discovery.get("actual_hqc"),
            "status": "discovery_25_completed" if v2_analysis else "discovery_25_submitted_pending_analysis",
        })
    if v2_50_analysis or v2_50_submission:
        discovery = v2_50_analysis or v2_50_submission
        table_rows.append({
            "job": "h2_v2_discovery_50", "device": "H2-1", "shots": discovery.get("returned_shots", discovery.get("requested_shots", 50)),
            "valid_fraction": discovery.get("particle_validity"), "hf_fraction": discovery.get("hf_exact_recovery_rate"),
            "unique_valid": discovery.get("unique_valid_determinants"), "anchor_novel": discovery.get("unique_anchor_novel_r10"),
            "supports_r5": (discovery.get("unique_anchor_novel_r5") >= 5) if discovery.get("unique_anchor_novel_r5") is not None else None,
            "supports_r10": (discovery.get("unique_anchor_novel_r10") >= 10) if discovery.get("unique_anchor_novel_r10") is not None else None,
            "GQ_K100_r5": ((discovery.get("fixed_budget_metrics") or {}).get("r5", {}).get("GQ_K100_r5")),
            "deltaGbest_K100_r5": ((discovery.get("fixed_budget_metrics") or {}).get("r5", {}).get("deltaGbest_Eh")),
            "GQ_K100_r10": ((discovery.get("fixed_budget_metrics") or {}).get("r10", {}).get("GQ_K100_r10")),
            "deltaGbest_K100_r10": ((discovery.get("fixed_budget_metrics") or {}).get("r10", {}).get("deltaGbest_Eh")),
            "predicted_hqc": v2_50_authorization.get("predicted_hqc") if v2_50_authorization else None,
            "actual_hqc": discovery.get("actual_hqc"),
            "status": "discovery_50_completed" if v2_50_analysis else "discovery_50_submitted_pending_analysis",
        })
    table_path = CAMPAIGN / "physical_experiment_table.csv"
    fields = ["job", "device", "shots", "valid_fraction", "hf_fraction", "unique_valid", "anchor_novel", "supports_r5", "supports_r10", "GQ_K100_r5", "deltaGbest_K100_r5", "GQ_K100_r10", "deltaGbest_K100_r10", "predicted_hqc", "actual_hqc", "status"]
    with table_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader(); writer.writerows(table_rows)
    if v2_analysis:
        r10_support = int(v2_analysis.get("unique_anchor_novel_r10", 0))
        r5_support = int(v2_analysis.get("unique_anchor_novel_r5", 0))
        r10_delta = ((v2_analysis.get("fixed_budget_metrics") or {}).get("r10", {}).get("deltaGbest_Eh"))
        r5_delta = ((v2_analysis.get("fixed_budget_metrics") or {}).get("r5", {}).get("deltaGbest_Eh"))
        discovery_status = "SUPPORTED" if r10_support >= 10 else ("PARTIALLY_SUPPORTED" if r5_support >= 5 else "UNSUPPORTED")
        fixed_status = "SUPPORTED" if r10_delta is not None and r10_delta > 0 else ("PARTIALLY_SUPPORTED" if r5_delta is not None and r5_delta > 0 else "UNSUPPORTED")
        classical_status = "SUPPORTED" if r10_delta is not None and r10_delta > 0 else "UNSUPPORTED"
        v2_decision = str(v2_analysis.get("gate_result", "DISCOVERY_25_ANALYZED"))
    elif v2_submission:
        discovery_status = "PENDING_ANALYSIS"
        fixed_status = "PENDING_ANALYSIS"
        classical_status = "PENDING_ANALYSIS"
        v2_decision = "DISCOVERY_25_SUBMITTED_PENDING_ANALYSIS"
    else:
        discovery_status = "PARTIALLY_SUPPORTED"
        fixed_status = "UNSUPPORTED"
        classical_status = "UNSUPPORTED"
        v2_decision = "V2_READY_FOR_FRESH_COSTING"
    if v2_50_submission and not v2_50_analysis:
        v2_decision = "DISCOVERY_50_SUBMITTED_PENDING_ANALYSIS"
    if v2_50_analysis:
        r50_support = int(v2_50_analysis.get("unique_anchor_novel_r10", 0))
        r50_r5_support = int(v2_50_analysis.get("unique_anchor_novel_r5", 0))
        r50_delta = ((v2_50_analysis.get("fixed_budget_metrics") or {}).get("r5", {}).get("deltaGbest_Eh"))
        discovery_status = "SUPPORTED" if r50_support >= 10 else ("PARTIALLY_SUPPORTED" if r50_r5_support >= 5 else "UNSUPPORTED")
        fixed_status = "PARTIALLY_SUPPORTED" if r50_delta is not None and r50_delta > 0 else "UNSUPPORTED"
        classical_status = "UNSUPPORTED"  # the primary r10 endpoint is support-short and has no valid primary delta
        v2_decision = "DISCOVERY_50_ANALYZED_STOP_OR_REVIEW" if r50_support < 10 else "REPLICATION_100_REVIEW"
    claims = {
        "physical_hardware_execution": {"status": "SUPPORTED", "basis": "completed H2-1 smoke and provider metadata"},
        "reproducible_physical_determinant_discovery": {"status": discovery_status, "basis": "v2 DISCOVERY_50 support gate and immutable decoded result" if v2_50_analysis else ("v2 DISCOVERY_25 support gate and immutable decoded result" if v2_analysis else ("one authorized 25-shot H2-1 job is submitted; analysis pending" if v2_submission else "one non-HF anchor-novel determinant in a 10-shot smoke; no replication"))},
        "physical_fixed_budget_improvement": {"status": fixed_status, "basis": "v2 fixed-budget utility metrics" if v2_50_analysis or v2_analysis else ("v2 DISCOVERY_25 result is pending" if v2_submission else "smoke has only one anchor-novel determinant and no strict K=100 endpoint")},
        "beats_strongest_matched_classical_continuation": {"status": classical_status, "basis": "primary r10 endpoint is support-short; secondary r5 utility is positive but not the preregistered primary claim" if v2_50_analysis else ("v2 deltaGbest metric" if v2_analysis else ("v2 DISCOVERY_25 result is pending" if v2_submission else "no supported physical fixed-budget endpoint"))},
        "chemistry_informed_design_causes_improvement": {"status": "FUTURE_WORK", "basis": "no physical attribution campaign"},
        "emulator_predicts_hardware": {"status": "UNSUPPORTED", "basis": "H2 smoke is a separate transfer stratum"},
        "forensic_decoder_and_mapping": {"status": "SUPPORTED", "basis": "provider payload reversal, source map, circuit audit, and deterministic raw reanalysis agree"},
        "provider_job_time_calibration": {"status": "UNRESOLVED", "basis": "representative H2 snapshot is available but job-time calibration was not captured; support query prepared"},
        "hf_control_baseline": {"status": "PARTIALLY_SUPPORTED", "basis": "100-shot HF control completed at 90% validity and 90% exact-HF recovery; Wilson lower bound 0.826 makes the gate intermediate"},
        "hardware_robustness": {"status": "PARTIALLY_SUPPORTED", "basis": "HF control completed, but the 90% point estimate and 0.826 Wilson lower bound require investigation before discovery"},
        "quantum_advantage": {"status": "UNSUPPORTED", "basis": "explicitly prohibited claim"},
    }
    (CAMPAIGN / "claim_audit.json").write_text(json.dumps({"schema_version": 1, "updated_utc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(), "phase_a_decision": "WAIT_FOR_QUANTINUUM_RESPONSE", "v2_decision": v2_decision, "new_real_hqc_spent": max(0.0, actual_total - 21.58), "new_physical_jobs_submitted": len(new_rows), "claims": claims}, indent=2) + "\n", encoding="utf-8")
    report = {"schema_version": 1, "status": "PASS" if not errors else "FAIL", "errors": errors, "warnings": warnings, "controller_state": state.get("state"), "cumulative_actual_hqc": actual_total, "rows": len(table_rows), "claims": claims}
    (CAMPAIGN / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
