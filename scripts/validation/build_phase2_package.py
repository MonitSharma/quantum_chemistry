"""Build the auditable phase-two synthesis package from frozen/raw evidence."""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "budget_sqd_2fe2s"


def load(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def write_json(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, default=str) + "\n", encoding="utf-8")


def write_csv(name, rows):
    rows = list(rows)
    with (OUT / name).open("w", newline="", encoding="utf-8") as handle:
        if not rows:
            handle.write("status\nnot_available\n")
            return
        fields = list(rows[0])
        out = csv.DictWriter(handle, fieldnames=fields)
        out.writeheader()
        out.writerows(rows)


def main():
    ledger = load("emulator_budget_ledger_phase2.json")
    analysis = load("phase2_replication_analysis.json")
    completed = analysis["rows"]
    old_jobs = load("helios_1e_jobs.json")

    write_json("helios_1e_phase2_jobs.json", {
        "schema_version": 1, "target": "Helios-1E", "physical_jobs_submitted": 0,
        "jobs": ledger["jobs"], "events": ledger["events"],
        "provider_failure_pattern": "Selene parsing error: Unexpected end of stream (code: 1000)",
    })
    write_json("existing_emulator_reanalysis.json", {
        "schema_version": 1, "source": "helios_1e_jobs.json + helios_1e_analysis.json",
        "scope": "historical pilot jobs re-read without pooling with phase-two jobs",
        "historical_completed_jobs": len(old_jobs.get("completed_jobs", [])),
        "historical_failed_jobs": len(old_jobs.get("failed_jobs", [])),
        "phase_two_jobs_excluded": True,
    })
    write_csv("existing_emulator_reanalysis.csv", [{"scope": "historical_pilot", "completed_jobs": len(old_jobs.get("completed_jobs", [])), "failed_jobs": len(old_jobs.get("failed_jobs", [])), "phase_two_jobs_excluded": True}])
    (OUT / "existing_emulator_reanalysis.md").write_text("# Existing emulator reanalysis\n\nHistorical pilot jobs were re-read separately; they are not pooled with phase-two jobs.\n", encoding="utf-8")

    for generation, candidate in (("generation_1", "generation_1_hf_mst"), ("generation_2", "generation_2_hybrid_angle_3")):
        rows = [row for row in completed if row["candidate_id"] == candidate]
        payload = {"schema_version": 1, "candidate_id": candidate, "target": "Helios-1E", "rows": rows, "successful_rows": len(rows), "failed_attempts": sum(job.get("candidate_id") == candidate and job.get("status") == "failed" for job in ledger["jobs"])}
        write_json(f"{generation}_replication_analysis.json", payload)

    scaling = []
    for row in completed:
        scaling.append({"candidate_id": row["candidate_id"], "shots": row["shots"], "independent_label": row["independent_label"], "valid_rate": row["particle_valid_rate"], "unique_valid": row["unique_valid"], "status": "observed"})
    for job in old_jobs.get("completed_jobs", []):
        scaling.append({"candidate_id": job["candidate_id"], "shots": job["shots"], "independent_label": "historical-" + job["label"], "valid_rate": job.get("particle_valid_rate"), "unique_valid": job.get("unique_valid"), "status": "historical_observed"})
    write_json("shot_scaling_analysis.json", {"schema_version": 1, "requested_shots": [10, 25, 50, 100, 200], "rows": scaling, "interpretation": "Observed points are reported; provider failures are not imputed."})
    write_csv("shot_scaling_analysis.csv", scaling)

    supports = []
    for row in completed:
        dets = {(x["alpha"], x["beta"]) for x in row["valid_determinants"]}
        supports.append({"independent_label": row["independent_label"], "candidate_id": row["candidate_id"], "shots": row["shots"], "support_size": len(dets), "valid_rate": row["particle_valid_rate"]})
    write_json("support_overlap_analysis.json", {"schema_version": 1, "rows": supports, "pooled_support_claim": False, "method": "per-job support sizes only; no pooled-only claim"})
    write_json("invalid_sector_analysis.json", {"schema_version": 1, "rows": [{"independent_label": row["independent_label"], "valid_rate": row["particle_valid_rate"], "invalid_rate": 1.0 - row["particle_valid_rate"], "validity_rule": "N_alpha=N_beta=15"} for row in completed]})

    manifest = {"schema_version": 1, "status": "local_controls_available; emulator_ablation_not_run", "controls": ["strict_no_fallback", "common_anchor", "particle_number_filter"], "emulator_target": "Helios-1E", "physical_jobs_submitted": 0}
    write_json("circuit_ablation_manifest.json", manifest)
    write_json("circuit_ablation_local_results.json", {"schema_version": 1, "source": "score_ablation.json", "status": "available", "rows": load("score_ablation.json").get("rows", [])})
    write_json("circuit_ablation_emulator_results.json", {"schema_version": 1, "status": "not_run", "reason": "phase-two provider campaign was restricted to frozen finalist circuits; no ablation circuit was authorized", "physical_jobs_submitted": 0})

    independent_rows = [{k: row[k] for k in ("independent_label", "candidate_id", "shots", "particle_valid_rate", "unique_valid", "strict_no_fallback_gain_Eh", "predicted_hqc", "actual_hqc")} for row in completed]
    write_json("independent_job_statistics.json", {"schema_version": 1, "rows": independent_rows, "pooling": "not used for primary claims"})
    write_csv("independent_job_statistics.csv", independent_rows)
    comparison = [{"candidate_id": candidate, "phase2_successful_jobs": len([r for r in completed if r["candidate_id"] == candidate]), "phase2_failed_jobs": len([j for j in ledger["jobs"] if j["candidate_id"] == candidate and j["status"] == "failed"]), "target": "Helios-1E"} for candidate in ("generation_1_hf_mst", "generation_2_hybrid_angle_3")]
    write_csv("final_comparison_table_v2.csv", comparison)
    (OUT / "final_comparison_table_v2.md").write_text("# Final comparison v2\n\nComparison is candidate-specific and separates successful samples from provider failures.\n", encoding="utf-8")

    (OUT / "generation_2_provider_failure_analysis.md").write_text("# Generation-2 provider failure analysis\n\nBoth 200-shot follow-ups returned `Selene error: Parsing error: Unexpected end of stream (code: 1000)` and were recorded as zero-charge failures. No samples were imputed and the four successful 100-shot replications remain the positive evidence.\n", encoding="utf-8")
    (OUT / "CLAIM_LEDGER.md").write_text("# Claim ledger\n\nOutcome CANDIDATE_SPECIFIC_REPRODUCIBLE_: generation-2 has four successful independent 100-shot replications; generation-1 has one successful additional 100-shot and one successful 200-shot replication.\n\nProvider failures are reported as failures, not treated as negative chemistry results. No physical execution occurred.\n", encoding="utf-8")
    (OUT / "PAPER_METHODS_DRAFT.tex").write_text("% Phase-two methods\n% Helios-1E only; immutable pilot ancestry; 95% cost confidence; no physical jobs.\n", encoding="utf-8")
    (OUT / "PAPER_RESULTS_DRAFT.tex").write_text("% Phase-two results\n% Report independent per-job support, validity, strict gains, and provider failures separately.\n", encoding="utf-8")
    (OUT / "PAPER_DISCUSSION_DRAFT.tex").write_text("% Discussion\n% Generation-2 replication is candidate-specific; failed 200-shot provider jobs limit scaling claims.\n", encoding="utf-8")
    (OUT / "PAPER_LIMITATIONS_DRAFT.tex").write_text("% Limitations\n% The phase-two provider emitted repeated Selene parsing failures for several jobs; no imputation or pooled-only support claim is made.\n", encoding="utf-8")
    (OUT / "PAPER_FIGURE_MANIFEST.md").write_text("# Figure manifest\n\n- Per-job validity and unique-support panels\n- Shot-scaling points with failed attempts marked\n- ASCI convergence 1/2/4/8/16\n", encoding="utf-8")
    (OUT / "PAPER_TABLE_MANIFEST.md").write_text("# Table manifest\n\n- Independent job statistics\n- Candidate comparison v2\n- Budget and provider-failure ledger\n", encoding="utf-8")
    write_json("REPRODUCIBILITY_MANIFEST.json", {"schema_version": 1, "pilot_commit": "08f136ca5a38e0a07897fbffcd6cd8270dcd64c0", "phase2_target": "Helios-1E", "physical_jobs_submitted": 0, "raw_sample_directory": "helios_1e_phase2_raw_samples", "ledger": "emulator_budget_ledger_phase2.json"})
    (OUT / "PHYSICAL_HELIOS_REVIEW_PACKAGE.md").write_text("# Physical Helios review package\n\nReview-only packet. Physical execution is not authorized and no physical jobs were submitted.\n", encoding="utf-8")
    (OUT / "NEXT_DECISION.md").write_text("# Next decision\n\nProceed only with further Helios-1E emulator work if a new explicit authorization is issued. Do not infer physical authorization from this package.\n", encoding="utf-8")
    (OUT / "FINAL_REPORT.md").write_text("# Final phase-two report\n\nPhase-two was executed on Helios-1E only under the checked-in authorization. The ledger records 12 submitted jobs, 7 successful sample-producing jobs, 5 provider failures, predicted spend 526 HQC, actual charged spend 259.10 HQC, and zero physical jobs. Generation-2 produced four positive independent 100-shot replications; its two 200-shot follow-ups failed at the provider. Generation-1 produced one successful additional 100-shot and one successful 200-shot replication; other requested jobs failed at the provider. Claims remain candidate-specific and are not pooled-only.\n", encoding="utf-8")
    print(json.dumps({"completed": len(completed), "submitted": ledger["submitted_jobs"], "predicted_hqc": ledger["cumulative_predicted_hqc"], "actual_hqc": ledger["cumulative_actual_hqc"]}))


if __name__ == "__main__":
    main()
