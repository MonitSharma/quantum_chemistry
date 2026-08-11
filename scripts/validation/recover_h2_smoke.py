"""Recover and decode the already-submitted H2-1 smoke job; never submits."""
from __future__ import annotations
import hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "budget_sqd_2fe2s" / "physical_phase4"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _samples_from_backend_result(data) -> np.ndarray:
    """Prefer pytket's canonical classical-bit ordering, with a raw fallback."""
    if hasattr(data, "to_pytket"):
        backend_result = data.to_pytket()
        if hasattr(backend_result, "get_shots"):
            return np.asarray(backend_result.get_shots(), dtype=np.uint8)
    if hasattr(data, "get_shots"):
        return np.asarray(data.get_shots(), dtype=np.uint8)
    rows = []
    for shot in getattr(data, "results", data):
        entries = dict(getattr(shot, "entries", shot))
        row = []
        for index in range(40):
            keys = (f"c{index:02d}", f"q{index:02d}", f"c[{index}]", str(index))
            value = next((entries[key] for key in keys if key in entries), 0)
            row.append(int(value))
        rows.append(row)
    return np.asarray(rows, dtype=np.uint8)


def main(job_id: str) -> None:
    auth_path = OUT / "authorization" / "h2_smoke_authorization.json"
    auth = json.loads(auth_path.read_text(encoding="utf-8"))
    if auth.get("h2_job_reference") != job_id:
        raise RuntimeError("job id does not match the authorized H2 job")
    import qnexus as qnx
    job = qnx.jobs.get(id=job_id)
    status = qnx.jobs.status(job)
    status_name = str(getattr(status, "status", status))
    terminal = {"COMPLETED", "ERROR", "CANCELLED", "FAILED", "JobStatusEnum.COMPLETED", "JobStatusEnum.ERROR", "JobStatusEnum.CANCELLED", "JobStatusEnum.FAILED"}
    if status_name not in terminal:
        print(json.dumps({"status": "H2_NOT_TERMINAL", "job_reference": job_id, "provider_status": status_name, "actual_hqc": float(getattr(status, "cost", 0.0) or 0.0)}))
        return
    result_ref = qnx.jobs.results(job)[0]
    data = result_ref.download_result()
    downloaded = datetime.now(timezone.utc).isoformat()
    job_dir = OUT / "jobs" / "H2"
    job_dir.mkdir(parents=True, exist_ok=True)
    raw_payload = {"result_type": type(data).__name__, "repr": repr(data), "result_ref": repr(result_ref)}
    (job_dir / "raw_result.json").write_text(json.dumps(raw_payload, indent=2, default=str) + "\n", encoding="utf-8")
    samples = _samples_from_backend_result(data)
    np.savez_compressed(job_dir / "samples.npz", samples=samples)
    dets = [Determinant.from_bool_array(np.asarray(row, dtype=bool)) for row in samples]
    valid = [det for det in dets if det.is_valid(15, 15)]
    unique = set(valid)
    hf = Determinant((1 << 15) - 1, (1 << 15) - 1)
    counts = {f"{det.alpha}:{det.beta}": sum(item == det for item in valid) for det in unique}
    actual = float(getattr(status, "cost", 0.0) or 0.0)
    analysis = {
        "schema_version": 1,
        "stage": "H2_physical_smoke",
        "candidate_id": "generation_2_hybrid_angle_3",
        "target": "H2-1",
        "job_reference": job_id,
        "circuit_reference": auth["costing_record"]["circuit_reference"],
        "circuit_sha256": auth["costing_record"]["circuit_sha256"],
        "hugr_sha256_lineage": auth["costing_record"]["hugr_sha256"],
        "requested_shots": 10,
        "returned_shots": int(len(samples)),
        "bits_per_shot": int(samples.shape[1]) if samples.ndim == 2 and len(samples) else 0,
        "alpha_beta_layout": "classical c00..c19 alpha, c20..c39 beta; pytket get_shots ordering",
        "particle_valid_shots": len(valid),
        "particle_invalid_shots": len(dets) - len(valid),
        "particle_validity": len(valid) / len(dets) if dets else 0.0,
        "unique_valid_determinants": len(unique),
        "unique_invalid_determinants": len(set(dets) - unique),
        "hf_exact_recovery_count": sum(det == hf for det in dets),
        "hf_exact_recovery_rate": sum(det == hf for det in dets) / len(dets) if dets else 0.0,
        "valid_determinant_frequencies": counts,
        "actual_hqc": actual,
        "provider_status": status_name,
        "raw_result_sha256": sha(job_dir / "raw_result.json"),
        "sample_sha256": sha(job_dir / "samples.npz"),
        "downloaded_utc": downloaded,
        "decoding_reproducible": samples.ndim == 2 and samples.shape == (10, 40),
        "physical_jobs_submitted": 1,
    }
    (job_dir / "analysis.json").write_text(json.dumps(analysis, indent=2) + "\n", encoding="utf-8")
    (OUT / "statistics" / "h2_smoke_result.json").parent.mkdir(parents=True, exist_ok=True)
    (OUT / "statistics" / "h2_smoke_result.json").write_text(json.dumps(analysis, indent=2) + "\n", encoding="utf-8")
    auth.update({"authorization_stage": "H2_SMOKE_COMPLETED", "physical_execution_allowed": False, "physical_jobs_submitted": 1, "h2_actual_hqc": actual, "h2_provider_status": status_name, "h2_result_returned": True})
    auth_path.write_text(json.dumps(auth, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "H2_ANALYZED", "job_reference": job_id, "returned_shots": len(samples), "bits_per_shot": analysis["bits_per_shot"], "particle_validity": analysis["particle_validity"], "unique_valid_determinants": analysis["unique_valid_determinants"], "actual_hqc": actual, "provider_status": status_name}))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: recover_h2_smoke.py JOB_ID")
    main(sys.argv[1])
