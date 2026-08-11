"""Capture exact Nexus job/result API payloads for a completed H2 HF control.

Read-only: this script performs no submission, retry, cancellation, or costing job.
"""
from __future__ import annotations
import hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(job_id: str) -> None:
    import qnexus as qnx
    from qnexus.client import get_nexus_client

    job = qnx.jobs.get(id=job_id)
    refs = qnx.jobs.results(job)
    if not refs:
        raise RuntimeError("completed HF job has no Nexus result reference")
    result_id = str(refs[0].id)
    client = get_nexus_client()
    job_response = client.get(f"/api/jobs/v1beta3/{job_id}")
    result_response = client.get(f"/api/results/v1beta3/{result_id}")
    job_response.raise_for_status()
    result_response.raise_for_status()
    out = CAMPAIGN / "controls" / "hf" / "provider_metadata"
    out.mkdir(parents=True, exist_ok=True)
    job_path = out / "nexus_job_response.json"
    result_path = out / "nexus_result_response.json"
    job_path.write_text(json.dumps(job_response.json(), indent=2) + "\n", encoding="utf-8")
    result_path.write_text(json.dumps(result_response.json(), indent=2) + "\n", encoding="utf-8")
    capture = {
        "schema_version": 1,
        "captured_utc": datetime.now(timezone.utc).isoformat(),
        "job_reference": job_id,
        "result_reference": result_id,
        "job_api_sha256": sha(job_path),
        "result_api_sha256": sha(result_path),
        "read_only": True,
    }
    (out / "capture_manifest.json").write_text(json.dumps(capture, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(capture))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: capture_h2_hf_provenance.py JOB_ID")
    main(sys.argv[1])
