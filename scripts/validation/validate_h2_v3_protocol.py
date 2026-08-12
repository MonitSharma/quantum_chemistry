"""Hard-fail validator for the prospective H2-1 v3 physical campaign."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "budget_sqd_2fe2s"
V3 = OUT / "physical_h2" / "v3"
PROTOCOL_ID = "h2-physical-transfer-v3-r5-confirmation"
HUGR = "82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def git_tree_is_clean():
    """Ignore only LF/CRLF noise while failing on substantive changes."""
    tracked = subprocess.run(
        ["git", "diff", "--quiet", "--ignore-space-at-eol"],
        cwd=ROOT,
        check=False,
    ).returncode == 0
    staged = subprocess.run(
        ["git", "diff", "--cached", "--quiet"],
        cwd=ROOT,
        check=False,
    ).returncode == 0
    untracked = git("ls-files", "--others", "--exclude-standard") == ""
    return tracked and staged and untracked


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-fresh-cost", action="store_true")
    parser.add_argument("--require-clean-tree", action="store_true")
    args = parser.parse_args()
    errors = []
    protocol_path = V3 / "protocol.json"
    ledger_path = V3 / "hqc_ledger.json"
    if not protocol_path.is_file():
        errors.append("v3 protocol missing")
        print(json.dumps({"status": "FAIL", "errors": errors}))
        raise SystemExit(1)
    protocol = read(protocol_path)
    ledger = read(ledger_path) if ledger_path.is_file() else {}
    if protocol.get("protocol_id") != PROTOCOL_ID:
        errors.append("protocol identifier mismatch")
    if protocol.get("device") != "H2-1":
        errors.append("physical target is not H2-1")
    if protocol.get("candidate_id") != "generation_2_hybrid_angle_3":
        errors.append("candidate changed")
    if protocol.get("scientific_hugr_sha256") != HUGR:
        errors.append("scientific HUGR changed")
    endpoint = protocol.get("primary_endpoint", {})
    if endpoint != {"K": 100, "r": 5, "shot_count_per_job": 50}:
        errors.append("v3 endpoint or shot count changed")
    historical = protocol.get("historical_protocol", {})
    if historical.get("original_primary") != {"K": 100, "r": 10}:
        errors.append("original r10 primary history missing")
    if not historical.get("v3_does_not_rescue_or_redefine_r10"):
        errors.append("r10 rescue prohibition missing")
    frozen = protocol.get("frozen_rules", {})
    for field in ("hamiltonian_reranking", "classical_padding", "fallback", "angle_optimization", "shot_pooling", "h2_helios_pooling"):
        if frozen.get(field) is not False:
            errors.append(f"frozen rule violated: {field}")
    if ledger.get("protocol_id") != PROTOCOL_ID:
        errors.append("HQC ledger protocol mismatch")
    rows = ledger.get("rows", [])
    primary = [row for row in rows if row.get("role") == "confirmatory"]
    if len(primary) > 3:
        errors.append("more than three primary jobs")
    seen_ids = set()
    seen_job_ids = set()
    seen_names = set()
    for row in rows:
        experiment_id = row.get("experiment_id")
        if experiment_id in seen_ids:
            errors.append(f"duplicate experiment id: {experiment_id}")
        seen_ids.add(experiment_id)
        job_id = row.get("job_id")
        if job_id and job_id in seen_job_ids:
            errors.append(f"duplicate provider job id: {job_id}")
        if job_id:
            seen_job_ids.add(job_id)
        job_dir = V3 / "jobs" / str(experiment_id)
        submission_path = job_dir / "submission.json"
        if not submission_path.is_file():
            errors.append(f"submission artifact missing: {experiment_id}")
        else:
            submission = read(submission_path)
            if submission.get("job_reference") != job_id:
                errors.append(f"submission/ledger job mismatch: {experiment_id}")
            prospective_name = submission.get("prospective_name")
            if prospective_name in seen_names:
                errors.append(f"duplicate prospective job name: {prospective_name}")
            if prospective_name:
                seen_names.add(prospective_name)
        if row.get("protocol") != PROTOCOL_ID:
            errors.append(f"job missing v3 protocol: {experiment_id}")
        if row.get("device") != "H2-1":
            errors.append(f"job switched device: {experiment_id}")
        if row.get("shots") != 50:
            errors.append(f"job is not exactly 50 shots: {experiment_id}")
        if float(row.get("max_cost", 0)) > 25:
            errors.append(f"single-job cap exceeded: {experiment_id}")
        if row.get("hugr_sha256") != HUGR:
            errors.append(f"job HUGR mismatch: {experiment_id}")
        if row.get("fallback_used") is True:
            errors.append(f"fallback used: {experiment_id}")
        if row.get("pooled") is True:
            errors.append(f"shots pooled: {experiment_id}")
        if row.get("status") == "completed":
            for artifact in ("raw_result.json", "samples.npz", "analysis.json"):
                if not (job_dir / artifact).is_file():
                    errors.append(f"completed job missing immutable artifact {artifact}: {experiment_id}")
            if (job_dir / "analysis.json").is_file():
                analysis = read(job_dir / "analysis.json")
                if analysis.get("job_reference") != job_id:
                    errors.append(f"analysis/job mismatch: {experiment_id}")
                if (job_dir / "raw_result.json").is_file() and analysis.get("raw_result_sha256") != sha256(job_dir / "raw_result.json"):
                    errors.append(f"raw result hash mismatch: {experiment_id}")
                if (job_dir / "samples.npz").is_file() and analysis.get("sample_sha256") != sha256(job_dir / "samples.npz"):
                    errors.append(f"sample hash mismatch: {experiment_id}")
        if row.get("status") == "submitted" and not (job_dir / "provider_status.json").is_file():
            errors.append(f"submitted job missing provider status: {experiment_id}")
    actual = float(ledger.get("v3_incremental_actual_hqc", 0.0))
    if actual > 95:
        errors.append("absolute v3 incremental HQC ceiling exceeded")
    if actual > 70 and primary:
        errors.append("primary v3 HQC cap exceeded")
    if args.require_fresh_cost:
        costs = [item for item in ledger.get("cost_estimates", []) if item.get("fresh") is True and item.get("shots") == 50]
        primary_costs = [item for item in costs if item.get("label") == "primary_50" and item.get("hugr_sha256") == HUGR]
        near_zero_costs = [item for item in costs if item.get("label") == "near_zero_50"]
        if not primary_costs:
            errors.append("fresh 50-shot primary cost estimate missing")
        if not near_zero_costs:
            errors.append("fresh 50-shot near-zero cost estimate missing")
    robustness = V3 / "classical_robustness" / "classical_robustness.json"
    if robustness.is_file():
        robustness_data = read(robustness)
        if robustness_data.get("registered_baseline_is_unchanged") is not True:
            errors.append("registered classical baseline is not explicitly unchanged")
        for item in robustness_data.get("rows", []):
            if item.get("baseline_class") != "POST_FROZEN_ROBUSTNESS_BASELINE":
                errors.append(f"post-frozen classical row is mislabeled: {item.get('method')}")
    if args.require_clean_tree and not git_tree_is_clean():
        errors.append("working tree is not clean")
    zero_manifest = V3 / "zero_hqc_analysis" / "manifest.json"
    if zero_manifest.is_file():
        zero = read(zero_manifest)
        if zero.get("shots_pooled") is not False:
            errors.append("zero-HQC analysis pooled shots")
        if zero.get("hardware_submissions") != 0:
            errors.append("zero-HQC analysis records a submission")
    status = "PASS" if not errors else "FAIL"
    result = {"status": status, "errors": errors, "protocol": PROTOCOL_ID, "primary_jobs": len(primary), "v3_incremental_actual_hqc": actual}
    print(json.dumps(result, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
