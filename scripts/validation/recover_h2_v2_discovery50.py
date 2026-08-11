"""Recover, decode, and gate the canonical H2 v2 50-shot job; never submit."""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
V2 = CAMPAIGN / "v2"
DISCOVERY = V2 / "discovery" / "primary_50"
AUTH_PATH = V2 / "authorization" / "discovery_50_authorization.json"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from scripts.validation.recover_h2_v2_discovery25 import energy_metrics, rank_quantum_samples, update_ledger


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def samples_from(data) -> np.ndarray:
    if hasattr(data, "to_pytket"):
        converted = data.to_pytket()
        if hasattr(converted, "get_shots"):
            return np.asarray(converted.get_shots(), dtype=np.uint8)
    if hasattr(data, "get_shots"):
        return np.asarray(data.get_shots(), dtype=np.uint8)
    rows = []
    for shot in getattr(data, "results", data):
        entries = dict(getattr(shot, "entries", shot))
        rows.append([int(next((entries[key] for key in (f"c{index:02d}", f"q{index:02d}", f"c[{index}]", str(index)) if key in entries), 0)) for index in range(40)])
    return np.asarray(rows, dtype=np.uint8)


def main(job_id: str) -> None:
    auth = load(AUTH_PATH)
    if auth.get("job_reference") != job_id:
        raise RuntimeError("job id does not match the canonical 50-shot authorization")
    import qnexus as qnx

    job = qnx.jobs.get(id=job_id)
    status = qnx.jobs.status(job)
    status_name = str(getattr(status, "status", status))
    terminal = {"COMPLETED", "ERROR", "CANCELLED", "FAILED", "JobStatusEnum.COMPLETED", "JobStatusEnum.ERROR", "JobStatusEnum.CANCELLED", "JobStatusEnum.FAILED"}
    actual = float(getattr(status, "cost", 0.0) or 0.0)
    if status_name not in terminal:
        print(json.dumps({"status": "DISCOVERY_50_NOT_TERMINAL", "job_reference": job_id, "provider_status": status_name, "actual_hqc": actual}))
        return

    DISCOVERY.mkdir(parents=True, exist_ok=True)
    provider_status = {"job_reference": job_id, "provider_status": status_name, "status_repr": repr(status), "actual_hqc": actual, "captured_utc": datetime.now(timezone.utc).isoformat()}
    (DISCOVERY / "provider_status.json").write_text(json.dumps(provider_status, indent=2) + "\n", encoding="utf-8")
    if status_name not in {"COMPLETED", "JobStatusEnum.COMPLETED"}:
        update_ledger(job_id, "failed", actual, "provider_terminal_failure")
        auth.update({"status": "FAILED", "physical_execution_allowed": False, "submission_permitted": False, "provider_status": status_name, "actual_hqc": actual, "result_returned": False})
        AUTH_PATH.write_text(json.dumps(auth, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": "DISCOVERY_50_PROVIDER_FAILURE", "job_reference": job_id, "provider_status": status_name, "actual_hqc": actual}))
        return

    result_ref = qnx.jobs.results(job)[0]
    data = result_ref.download_result()
    (DISCOVERY / "raw_result.json").write_text(json.dumps({"result_type": type(data).__name__, "repr": repr(data), "result_ref": repr(result_ref), "provider_status": provider_status}, indent=2, default=str) + "\n", encoding="utf-8")
    samples = samples_from(data)
    np.savez_compressed(DISCOVERY / "samples.npz", samples=samples)
    if samples.ndim != 2 or samples.shape[1] != 40:
        raise RuntimeError(f"decoded result is not 40-bit: {samples.shape}")
    hf = get_hf_determinant(15, 15)
    hf_bits = hf.to_bool_array(20)
    dets = [Determinant.from_bool_array(np.asarray(row, dtype=bool)) for row in samples]
    valid = [det for det in dets if det.is_valid(15, 15)]
    ordering, rank_meta = rank_quantum_samples(samples)
    proposal = load(ROOT / "results" / "budget_sqd_2fe2s" / "proposal_supports.json")
    asci = [Determinant(int(item["alpha"]), int(item["beta"])) for item in next(row for row in proposal["records"] if row["method"] == "asci")["determinants"]]
    anchor_r10 = set(asci[:90])
    anchor_r5 = set(asci[:95])
    unique_valid = set(valid)
    novel_r10 = sorted(unique_valid - anchor_r10, key=lambda d: (d.alpha, d.beta))
    novel_r5 = sorted(unique_valid - anchor_r5, key=lambda d: (d.alpha, d.beta))
    frequencies = Counter(valid)
    first_seen = {}
    for index, det in enumerate(dets):
        if det.is_valid(15, 15):
            first_seen.setdefault(det, index)
    support_rows = [{
        "alpha": det.alpha, "beta": det.beta, "count": frequencies[det], "first_seen_shot": first_seen[det],
        "is_hf": det == hf, "anchor_novel_r10": det not in anchor_r10, "anchor_novel_r5": det not in anchor_r5,
        "excitation_rank_from_hf": det.excitation_rank(hf),
    } for det in ordering]
    metrics = energy_metrics(ordering)
    support_count = len(novel_r10)
    if support_count >= 10:
        gate = "H3_PRIMARY_SUPPORT_FEASIBLE_REPLICATION_REVIEW"
    elif support_count >= 5:
        gate = "H2_R5_SUPPORTED_R10_UNSUPPORTED_EVALUATE_UTILITY"
    else:
        gate = "H1_PHYSICAL_SUPPORT_LIMITED_ON_H2_1"
    r5_delta = metrics["r5"].get("deltaGbest_Eh")
    gate_result = "r5_utility_positive" if gate.startswith("H2_") and r5_delta is not None and r5_delta > 0 else gate
    hamming_histogram = Counter(int(np.count_nonzero(np.asarray(row, dtype=bool) != hf_bits)) for row in samples)
    invalid_sector_rows = []
    for index, (row, det) in enumerate(zip(samples, dets)):
        if det.is_valid(15, 15):
            continue
        bits = np.asarray(row, dtype=bool)
        invalid_sector_rows.append({"shot_index": index, "alpha_count": int(bits[:20].sum()), "beta_count": int(bits[20:].sum()), "delta_n_alpha": int(bits[:20].sum()) - 15, "delta_n_beta": int(bits[20:].sum()) - 15, "hamming_distance_from_hf": int(np.count_nonzero(bits != hf_bits))})
    analysis = {
        "schema_version": 1, "protocol_version": "h2-physical-transfer-v2", "stage": "DISCOVERY_50",
        "candidate_id": auth["candidate_id"], "device": "H2-1", "job_reference": job_id,
        "circuit_reference": auth["circuit_reference"], "uploaded_circuit_sha256": auth["uploaded_circuit_sha256"], "scientific_hugr_lineage": auth["scientific_hugr_lineage"],
        "requested_shots": 50, "returned_shots": int(len(samples)), "bits_per_shot": int(samples.shape[1]),
        "alpha_beta_layout": "c00..c19 alpha and c20..c39 beta, canonical pytket get_shots ordering",
        "particle_valid_shots": len(valid), "particle_invalid_shots": len(dets) - len(valid), "particle_validity": len(valid) / len(dets) if dets else 0.0,
        "unique_valid_determinants": len(unique_valid), "unique_anchor_novel_r10": len(novel_r10), "unique_anchor_novel_r5": len(novel_r5), "anchor_sizes": {"r10": 90, "r5": 95},
        "hf_exact_recovery_count": sum(det == hf for det in dets), "hf_exact_recovery_rate": sum(det == hf for det in dets) / len(dets) if dets else 0.0,
        "hamming_distance_from_hf_histogram": {str(distance): count for distance, count in sorted(hamming_histogram.items())}, "invalid_sector_rows": invalid_sector_rows,
        "valid_determinant_frequencies": {f"{det.alpha}:{det.beta}": int(frequencies[det]) for det in ordering}, "support_rows": support_rows, "rank_metadata": rank_meta,
        "fixed_budget_metrics": metrics, "gate": gate, "gate_result": gate_result, "actual_hqc": actual, "provider_status": status_name,
        "raw_result_sha256": sha(DISCOVERY / "raw_result.json"), "sample_sha256": sha(DISCOVERY / "samples.npz"), "decoded_utc": datetime.now(timezone.utc).isoformat(),
        "decoding_reproducible": samples.shape == (50, 40), "physical_jobs_submitted": 1, "follow_up_jobs_submitted": 0,
    }
    (DISCOVERY / "analysis.json").write_text(json.dumps(analysis, indent=2) + "\n", encoding="utf-8")
    update_ledger(job_id, "completed", actual, gate_result)
    auth.update({"status": "COMPLETED", "physical_execution_allowed": False, "submission_permitted": False, "provider_status": status_name, "actual_hqc": actual, "result_returned": True, "gate": gate, "gate_result": gate_result, "analysis_path": str((DISCOVERY / "analysis.json").relative_to(ROOT))})
    AUTH_PATH.write_text(json.dumps(auth, indent=2) + "\n", encoding="utf-8")
    protocol_path = CAMPAIGN / "protocol_v2.json"
    protocol = load(protocol_path)
    protocol.update({"status": "DISCOVERY_50_COMPLETED", "submission_permitted": False, "next_proposed_stage": "REPLICATION_100_REVIEW" if gate.startswith("H3_") else "DISCOVERY_50_ANALYZED_STOP_OR_REVIEW", "job_reference": job_id})
    protocol_path.write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    readiness_path = CAMPAIGN / "v2_readiness.json"
    readiness = load(readiness_path)
    readiness.update({"status": "DISCOVERY_50_COMPLETED", "submission_permitted": False, "next_proposed_stage": protocol["next_proposed_stage"], "job_reference": job_id})
    readiness_path.write_text(json.dumps(readiness, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "DISCOVERY_50_ANALYZED", "job_reference": job_id, "returned_shots": len(samples), "particle_validity": analysis["particle_validity"], "unique_anchor_novel_r10": len(novel_r10), "unique_anchor_novel_r5": len(novel_r5), "gate": gate, "gate_result": gate_result, "actual_hqc": actual}))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: recover_h2_v2_discovery50.py JOB_ID")
    main(sys.argv[1])
