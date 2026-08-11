"""Freeze the completed H2 smoke evidence into the dedicated physical stratum."""
from __future__ import annotations
import hashlib, json, shutil, subprocess, sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PHASE4 = ROOT / "results" / "budget_sqd_2fe2s" / "physical_phase4"
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def git_commit() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def _prior_emulator_support() -> tuple[set[Determinant], list[str]]:
    ledger_path = ROOT / "results" / "budget_sqd_2fe2s" / "emulator_budget_ledger_phase3.json"
    payload = load(ledger_path)
    support: set[Determinant] = set()
    sources = []
    for job in payload.get("jobs", []):
        if job.get("status") != "completed" or not job.get("sample_path"):
            continue
        path = ROOT / job["sample_path"]
        if not path.exists():
            continue
        samples = np.asarray(np.load(path)["samples"], dtype=bool)
        for row in samples:
            det = Determinant.from_bool_array(row)
            if det.is_valid(15, 15):
                support.add(det)
        sources.append(str(path.relative_to(ROOT)))
    return support, sources


def main() -> None:
    src = PHASE4 / "jobs" / "H2"
    required = [src / "raw_result.json", src / "samples.npz", src / "analysis.json", src / "submission.json"]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise FileNotFoundError(f"missing smoke evidence: {missing}")
    summary = load(src / "analysis.json")
    submission = load(src / "submission.json")
    cost = load(PHASE4 / "costing" / "h2_1_10_shot_cost.json")
    auth = load(PHASE4 / "authorization" / "h2_smoke_authorization.json")
    protocol = load(CAMPAIGN / "protocol.json")
    samples = np.asarray(np.load(src / "samples.npz")["samples"], dtype=bool)
    if samples.shape != (10, 40):
        raise ValueError(f"unexpected smoke sample shape: {samples.shape}")
    asci_rows = load(ROOT / "results" / "budget_sqd_2fe2s" / "proposal_supports.json")
    asci_data = next(row for row in asci_rows["records"] if row["method"] == "asci")["determinants"]
    anchor = {Determinant(int(row["alpha"]), int(row["beta"])) for row in asci_data[:99]}
    emulator_support, emulator_sources = _prior_emulator_support()
    ordering, rank_meta = rank_quantum_samples(samples)
    counts = Counter(Determinant.from_bool_array(row) for row in samples if Determinant.from_bool_array(row).is_valid(15, 15))
    first_seen = {}
    for index, row in enumerate(samples):
        det = Determinant.from_bool_array(row)
        if det.is_valid(15, 15):
            first_seen.setdefault(det, index)
    hf = get_hf_determinant(15, 15)
    valid_rows = []
    for det in ordering:
        valid_rows.append({
            "alpha": det.alpha,
            "beta": det.beta,
            "count": counts[det],
            "first_seen_shot": first_seen[det],
            "is_hf": det == hf,
            "in_asci_anchor": det in anchor,
            "anchor_novel": det not in anchor,
            "in_prior_emulator_support": det in emulator_support,
            "outside_prior_emulator_support": det not in emulator_support,
            "excitation_rank_from_hf": det.excitation_rank(hf),
        })
    raw_dir = CAMPAIGN / "smoke" / "raw"
    decoded_dir = CAMPAIGN / "smoke" / "decoded"
    analysis_dir = CAMPAIGN / "smoke" / "analysis"
    provider_dir = CAMPAIGN / "smoke" / "provider_metadata"
    environment_dir = CAMPAIGN / "smoke" / "environment"
    for directory in (raw_dir, decoded_dir, analysis_dir, provider_dir, environment_dir):
        directory.mkdir(parents=True, exist_ok=True)
    for name in ("raw_result.json", "submission.json"):
        shutil.copy2(src / name, raw_dir / name)
    shutil.copy2(src / "samples.npz", decoded_dir / "samples.npz")
    shutil.copy2(src / "analysis.json", decoded_dir / "phase4_analysis.json")
    shutil.copy2(PHASE4 / "costing" / "h2_1_10_shot_cost.json", raw_dir / "costing.json")
    shutil.copy2(PHASE4 / "authorization" / "h2_smoke_authorization.json", raw_dir / "authorization.json")
    try:
        import qnexus as qnx
        from qnexus.client import get_nexus_client
        job = qnx.jobs.get(id=summary["job_reference"])
        refs = qnx.jobs.results(job)
        result_id = str(refs[0].id)
        client = get_nexus_client()
        job_response = client.get(f"/api/jobs/v1beta3/{summary['job_reference']}")
        result_response = client.get(f"/api/results/v1beta3/{result_id}")
        job_response.raise_for_status(); result_response.raise_for_status()
        (provider_dir / "nexus_job_response.json").write_text(json.dumps(job_response.json(), indent=2) + "\n", encoding="utf-8")
        (provider_dir / "nexus_result_response.json").write_text(json.dumps(result_response.json(), indent=2) + "\n", encoding="utf-8")
        result_record = {"result_id": result_id, "job_api_sha256": sha(provider_dir / "nexus_job_response.json"), "result_api_sha256": sha(provider_dir / "nexus_result_response.json")}
    except Exception as exc:
        result_record = {"status": "raw_api_capture_failed", "error": f"{type(exc).__name__}: {exc}"}
    environment = {"captured_utc": datetime.now(timezone.utc).isoformat(), "git_commit": git_commit(), "package_versions": cost.get("package_versions", {})}
    (environment_dir / "versions.json").write_text(json.dumps(environment, indent=2) + "\n", encoding="utf-8")
    raw_hashes = {str(path.relative_to(CAMPAIGN)): sha(path) for path in raw_dir.rglob("*") if path.is_file()}
    decoded_hashes = {str(path.relative_to(CAMPAIGN)): sha(path) for path in decoded_dir.rglob("*") if path.is_file()}
    smoke_summary = {
        "schema_version": 1,
        "protocol_version": protocol["protocol_version"],
        "analysis_commit": git_commit(),
        "hardware_stratum": "H2-1",
        "job_reference": summary["job_reference"],
        "circuit_reference": summary["circuit_reference"],
        "candidate_id": summary["candidate_id"],
        "frozen_hugr_sha256": protocol["frozen_hugr_sha256"],
        "uploaded_circuit_sha256": summary["circuit_sha256"],
        "requested_shots": int(summary["requested_shots"]),
        "returned_shots": int(summary["returned_shots"]),
        "valid_shots": int(summary["particle_valid_shots"]),
        "valid_fraction": float(summary["particle_validity"]),
        "unique_valid": int(summary["unique_valid_determinants"]),
        "hf_count": int(summary["hf_exact_recovery_count"]),
        "nonhf_valid_count": sum(not row["is_hf"] for row in valid_rows),
        "anchor_novel_count": sum(row["anchor_novel"] for row in valid_rows),
        "prior_emulator_overlap_count": sum(row["in_prior_emulator_support"] for row in valid_rows),
        "actual_hqc": float(summary["actual_hqc"]),
        "predicted_hqc": float(cost["predicted_hqc"]),
        "provider_status": summary["provider_status"],
        "valid_determinants": valid_rows,
        "rank_metadata": rank_meta,
        "anchor_size": len(anchor),
        "prior_emulator_support_size": len(emulator_support),
        "prior_emulator_support_sources": emulator_sources,
        "provider_api_capture": result_record,
        "raw_artifact_sha256": raw_hashes,
        "decoded_artifact_sha256": decoded_hashes,
        "smoke_interpretation": "successful physical engineering transfer; scientific determinant-discovery support not established",
    }
    (analysis_dir / "h2_smoke_summary.json").write_text(json.dumps(smoke_summary, indent=2) + "\n", encoding="utf-8")
    (analysis_dir / "h2_smoke_summary.md").write_text(
        "# H2-1 smoke summary\n\n"
        f"- Job: `{summary['job_reference']}`\n- Shots: `{summary['returned_shots']}` returned of `{summary['requested_shots']}`\n"
        f"- Sector-valid: `{summary['particle_valid_shots']}/{summary['returned_shots']}` ({summary['particle_validity']:.1%})\n"
        f"- Unique valid determinants: `{summary['unique_valid_determinants']}`\n- HF outcomes: `{summary['hf_exact_recovery_count']}`\n"
        f"- Non-HF valid outcomes: `{sum(not row['is_hf'] for row in valid_rows)}`\n- Anchor-novel valid determinants: `{sum(row['anchor_novel'] for row in valid_rows)}`\n"
        f"- Actual cost: `{summary['actual_hqc']}` HQC\n\n"
        "This is a successful physical engineering transfer smoke test, not a scientific fixed-budget replication.\n", encoding="utf-8")
    (analysis_dir / "lineage_manifest.json").write_text(json.dumps({"schema_version": 1, "protocol": str((CAMPAIGN / "protocol.json").relative_to(ROOT)), "raw": raw_hashes, "decoded": decoded_hashes, "analysis": {"h2_smoke_summary.json": sha(analysis_dir / "h2_smoke_summary.json")}}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "H2_SMOKE_PACKAGED", "job_reference": summary["job_reference"], "valid_fraction": summary["particle_validity"], "unique_valid": len(valid_rows), "anchor_novel": sum(row["anchor_novel"] for row in valid_rows), "provider_api_capture": result_record}))


if __name__ == "__main__":
    main()
