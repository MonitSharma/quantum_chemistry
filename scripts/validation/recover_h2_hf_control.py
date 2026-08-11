"""Recover and analyze the submitted H2-1 HF control; never submits or retries."""
from __future__ import annotations
import hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from scripts.validation.h2_campaign_controller import wilson_interval, hf_gate_decision


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def samples_from(data) -> np.ndarray:
    if hasattr(data, "to_pytket"):
        converted = data.to_pytket()
        if hasattr(converted, "get_shots"):
            return np.asarray(converted.get_shots(), dtype=np.uint8)
    if hasattr(data, "get_shots"):
        return np.asarray(data.get_shots(), dtype=np.uint8)
    raise TypeError(f"cannot decode result type {type(data).__name__}")


def main(job_id: str) -> None:
    auth_path = CAMPAIGN / "controls" / "hf" / "authorization.json"
    cost = json.loads((CAMPAIGN / "controls" / "hf" / "costing.json").read_text(encoding="utf-8"))
    auth = json.loads(auth_path.read_text(encoding="utf-8"))
    if auth.get("job_reference") != job_id:
        raise RuntimeError("job id does not match the authorized HF control")
    import qnexus as qnx
    job = qnx.jobs.get(id=job_id)
    status = qnx.jobs.status(job)
    status_name = str(getattr(status, "status", status))
    terminal = {"COMPLETED", "ERROR", "CANCELLED", "FAILED", "JobStatusEnum.COMPLETED", "JobStatusEnum.ERROR", "JobStatusEnum.CANCELLED", "JobStatusEnum.FAILED"}
    if status_name not in terminal:
        print(json.dumps({"status": "HF_NOT_TERMINAL", "job_reference": job_id, "provider_status": status_name, "actual_hqc": float(getattr(status, "cost", 0.0) or 0.0)}))
        return
    result_ref = qnx.jobs.results(job)[0]
    data = result_ref.download_result()
    samples = samples_from(data)
    downloaded = datetime.now(timezone.utc).isoformat()
    out = CAMPAIGN / "controls" / "hf"
    (out / "raw_result.json").write_text(json.dumps({"result_type": type(data).__name__, "repr": repr(data), "result_ref": repr(result_ref)}, indent=2, default=str) + "\n", encoding="utf-8")
    np.savez_compressed(out / "samples.npz", samples=samples)
    hf = get_hf_determinant(15, 15)
    hf_bits = hf.to_bool_array(20)
    dets = [Determinant.from_bool_array(np.asarray(row, dtype=bool)) for row in samples]
    valid = [det for det in dets if det.is_valid(15, 15)]
    invalid_rows = []
    for index, (row, det) in enumerate(zip(samples, dets)):
        if det.is_valid(15, 15):
            continue
        alpha_count = int(np.asarray(row[:20], dtype=bool).sum())
        beta_count = int(np.asarray(row[20:], dtype=bool).sum())
        invalid_rows.append({"shot_index": index, "alpha_count": alpha_count, "beta_count": beta_count, "delta_n_alpha": alpha_count - 15, "delta_n_beta": beta_count - 15, "hamming_distance_from_hf": int(np.count_nonzero(np.asarray(row, dtype=bool) != hf_bits))})
    sector_low, sector_high = wilson_interval(len(valid), len(dets))
    hf_count = sum(det == hf for det in dets)
    hf_low, hf_high = wilson_interval(hf_count, len(dets))
    analysis = {
        "schema_version": 1,
        "experiment_id": "h2_hf_control_100",
        "stage": "HF_CONTROL",
        "hardware_stratum": "H2-1",
        "device": "H2-1",
        "job_reference": job_id,
        "circuit_reference": cost["circuit_reference"],
        "primary_frozen_hugr_lineage_sha256": cost["primary_frozen_hugr_lineage_sha256"],
        "control_hugr_sha256": cost["control_hugr_sha256"],
        "uploaded_circuit_sha256": cost["uploaded_circuit_sha256"],
        "requested_shots": 100,
        "returned_shots": int(len(samples)),
        "bits_per_shot": int(samples.shape[1]) if samples.ndim == 2 and len(samples) else 0,
        "alpha_beta_layout": "classical c00..c19 alpha, c20..c39 beta; pytket get_shots ordering",
        "particle_valid_shots": len(valid),
        "particle_invalid_shots": len(dets) - len(valid),
        "particle_validity": len(valid) / len(dets) if dets else 0.0,
        "particle_validity_wilson_95": {"low": sector_low, "high": sector_high},
        "hf_exact_recovery_count": hf_count,
        "hf_exact_recovery_rate": hf_count / len(dets) if dets else 0.0,
        "hf_exact_recovery_wilson_95": {"low": hf_low, "high": hf_high},
        "invalid_sector_rows": invalid_rows,
        "valid_determinant_frequencies": {f"{det.alpha}:{det.beta}": valid.count(det) for det in sorted(set(valid), key=lambda item: (item.alpha, item.beta))},
        "actual_hqc": float(getattr(status, "cost", 0.0) or 0.0),
        "predicted_hqc": cost["predicted_hqc"],
        "provider_status": status_name,
        "downloaded_utc": downloaded,
        "decoding_reproducible": samples.ndim == 2 and samples.shape == (100, 40),
        "gate_decision": hf_gate_decision({"returned_shots": len(samples), "particle_valid_shots": len(valid), "hf_exact_recovery_count": hf_count}),
        "physical_jobs_submitted": 1,
    }
    (out / "analysis.json").write_text(json.dumps(analysis, indent=2) + "\n", encoding="utf-8")
    auth.update({"state": "HF_CONTROL_COMPLETED", "physical_execution_allowed": False, "physical_execution_submitted": True, "actual_hqc": analysis["actual_hqc"], "provider_status": status_name, "result_returned": True, "gate_decision": analysis["gate_decision"]})
    auth_path.write_text(json.dumps(auth, indent=2) + "\n", encoding="utf-8")
    ledger_path = CAMPAIGN / "hqc_ledger.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    for row in ledger["rows"]:
        if row.get("experiment_id") == "h2_hf_control_100":
            row.update({"status": "completed", "actual_hqc": analysis["actual_hqc"], "cumulative_actual_hqc": float(ledger["cumulative_actual_hqc"]) + analysis["actual_hqc"], "gate_result": analysis["gate_decision"]})
    ledger["cumulative_actual_hqc"] = float(ledger["cumulative_actual_hqc"]) + analysis["actual_hqc"]
    ledger_path.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "HF_ANALYZED", "job_reference": job_id, "returned_shots": len(samples), "particle_validity": analysis["particle_validity"], "hf_recovery": analysis["hf_exact_recovery_rate"], "actual_hqc": analysis["actual_hqc"], "gate_decision": analysis["gate_decision"], "provider_status": status_name}))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: recover_h2_hf_control.py JOB_ID")
    main(sys.argv[1])
