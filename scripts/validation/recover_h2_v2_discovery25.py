"""Recover, decode, and gate the submitted H2 v2 discovery job; never submit."""
from __future__ import annotations

import csv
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
DISCOVERY = V2 / "discovery" / "primary_25"
AUTH_PATH = V2 / "authorization" / "discovery_25_authorization.json"
LEDGER_PATH = CAMPAIGN / "hqc_ledger.json"
CSV_PATH = CAMPAIGN / "hqc_ledger.csv"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import build_fixed_budget_augmentation, rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace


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
        row = []
        for index in range(40):
            keys = (f"c{index:02d}", f"q{index:02d}", f"c[{index}]", str(index))
            value = next((entries[key] for key in keys if key in entries), 0)
            row.append(int(value))
        rows.append(row)
    return np.asarray(rows, dtype=np.uint8)


def update_csv(rows: list[dict]) -> None:
    fields = ["stage", "experiment_id", "device", "shots", "status", "predicted_hqc", "actual_hqc", "cumulative_actual_hqc", "scientific_gate", "gate_result", "job_id", "notes"]
    with CSV_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows({field: row.get(field) for field in fields} for row in rows)


def update_ledger(job_id: str, provider_status: str, actual: float, gate_result: str) -> None:
    ledger = load(LEDGER_PATH)
    row = next(row for row in ledger["rows"] if row.get("job_id") == job_id)
    if row.get("actual_hqc") in (None, ""):
        row["actual_hqc"] = actual
        ledger["cumulative_actual_hqc"] = float(ledger["cumulative_actual_hqc"]) + actual
    row["status"] = provider_status.lower()
    row["cumulative_actual_hqc"] = float(ledger["cumulative_actual_hqc"])
    row["gate_result"] = gate_result
    ledger["rows"] = ledger["rows"]
    LEDGER_PATH.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    update_csv(ledger["rows"])


def energy_metrics(ordering: list[Determinant]) -> dict:
    proposal = load(ROOT / "results" / "budget_sqd_2fe2s" / "proposal_supports.json")
    asci = [Determinant(int(item["alpha"]), int(item["beta"])) for item in next(row for row in proposal["records"] if row["method"] == "asci")["determinants"]]
    system = np.load(ROOT / "results" / "fe2s2_classical" / "fe2s2_40q_rhf_basis.npz")
    common = load(ROOT / "results" / "budget_sqd_2fe2s" / "matched_classical_continuations_v3.json")
    metrics = {}
    for r in (5, 10):
        aug = build_fixed_budget_augmentation(K=100, r=r, anchor_ordering=asci, proposal_ordering=ordering)
        record = {
            "K": 100, "r": r, "status": aug.status, "anchor_size": aug.anchor_size,
            "returned_r": aug.returned_r, "final_cardinality": aug.final_cardinality,
            "fallback_used": aug.fallback_used, "support_source_is_explicit": aug.support_source_is_explicit,
            "anchor_hash": aug.anchor_hash, "additions_hash": aug.additions_hash, "final_hash": aug.final_hash,
        }
        classical = [row for row in common["rows"] if row.get("family") == "common_asci_anchor" and int(row.get("K")) == 100 and int(row.get("r")) == r and row.get("status") == "ok"]
        best_classical = max((float(row["gain_Eh"]) for row in classical), default=None)
        if aug.status == "ok":
            base = solve_exact_joint_subspace(aug.anchor, system["h1e"], system["eri"], float(system["ecore"]), (15, 15))
            final = solve_exact_joint_subspace(aug.final, system["h1e"], system["eri"], float(system["ecore"]), (15, 15))
            gain = float(base.variational_energy - final.variational_energy)
            record.update({
                "anchor_energy_Eh": float(base.variational_energy),
                "final_energy_Eh": float(final.variational_energy),
                "GQ_K100_r" + str(r): gain,
                "strongest_classical_gain_Eh": best_classical,
                "deltaGbest_Eh": gain - best_classical if best_classical is not None else None,
                "solver_residual": float(final.residual_norm),
            })
        else:
            record.update({"GQ_K100_r" + str(r): None, "strongest_classical_gain_Eh": best_classical, "deltaGbest_Eh": None})
        metrics["r" + str(r)] = record
    return metrics


def main(job_id: str) -> None:
    auth = load(AUTH_PATH)
    if auth.get("job_reference") != job_id:
        raise RuntimeError("job id does not match the submitted v2 discovery authorization")
    import qnexus as qnx

    job = qnx.jobs.get(id=job_id)
    status = qnx.jobs.status(job)
    status_name = str(getattr(status, "status", status))
    terminal = {"COMPLETED", "ERROR", "CANCELLED", "FAILED", "JobStatusEnum.COMPLETED", "JobStatusEnum.ERROR", "JobStatusEnum.CANCELLED", "JobStatusEnum.FAILED"}
    actual = float(getattr(status, "cost", 0.0) or 0.0)
    if status_name not in terminal:
        print(json.dumps({"status": "DISCOVERY_25_NOT_TERMINAL", "job_reference": job_id, "provider_status": status_name, "actual_hqc": actual}))
        return

    DISCOVERY.mkdir(parents=True, exist_ok=True)
    metadata = {
        "job_reference": job_id, "provider_status": status_name, "status_repr": repr(status),
        "actual_hqc": actual, "captured_utc": datetime.now(timezone.utc).isoformat(),
    }
    (DISCOVERY / "provider_status.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    if status_name not in {"COMPLETED", "JobStatusEnum.COMPLETED"}:
        update_ledger(job_id, "failed", actual, "provider_terminal_failure")
        auth.update({"status": "FAILED", "physical_execution_allowed": False, "submission_permitted": False, "provider_status": status_name, "actual_hqc": actual, "result_returned": False})
        AUTH_PATH.write_text(json.dumps(auth, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": "DISCOVERY_25_PROVIDER_FAILURE", "job_reference": job_id, "provider_status": status_name, "actual_hqc": actual}))
        return

    result_ref = qnx.jobs.results(job)[0]
    data = result_ref.download_result()
    (DISCOVERY / "raw_result.json").write_text(json.dumps({"result_type": type(data).__name__, "repr": repr(data), "result_ref": repr(result_ref), "provider_status": metadata}, indent=2, default=str) + "\n", encoding="utf-8")
    samples = samples_from(data)
    np.savez_compressed(DISCOVERY / "samples.npz", samples=samples)
    if samples.ndim != 2 or samples.shape[1] != 40:
        raise RuntimeError(f"decoded result is not 40-bit: {samples.shape}")

    hf = get_hf_determinant(15, 15)
    dets = [Determinant.from_bool_array(np.asarray(row, dtype=bool)) for row in samples]
    valid = [det for det in dets if det.is_valid(15, 15)]
    hf_bits = hf.to_bool_array(20)
    hamming_histogram = Counter(int(np.count_nonzero(np.asarray(row, dtype=bool) != hf_bits)) for row in samples)
    invalid_sector_rows = []
    for index, (row, det) in enumerate(zip(samples, dets)):
        if det.is_valid(15, 15):
            continue
        bits = np.asarray(row, dtype=bool)
        invalid_sector_rows.append({
            "shot_index": index,
            "alpha_count": int(bits[:20].sum()),
            "beta_count": int(bits[20:].sum()),
            "delta_n_alpha": int(bits[:20].sum()) - 15,
            "delta_n_beta": int(bits[20:].sum()) - 15,
            "hamming_distance_from_hf": int(np.count_nonzero(bits != hf_bits)),
        })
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
    support_count = len(novel_r10)
    if support_count >= 10:
        gate = "G_A_SUPPORT_R10_PASS"
    elif support_count >= 5:
        gate = "G_B_SUPPORT_R5_ONLY_EVALUATE_UTILITY"
    else:
        gate = "G_C_SUPPORT_INSUFFICIENT_AT_MOST_ONE_50_AFTER_COST_RECHECK"
    metrics = energy_metrics(ordering)
    if gate == "G_B_SUPPORT_R5_ONLY_EVALUATE_UTILITY":
        gate_result = "r5_utility_positive" if (metrics["r5"].get("deltaGbest_Eh") or 0.0) > 0 else "r5_utility_not_positive"
    else:
        gate_result = gate
    analysis = {
        "schema_version": 1, "protocol_version": "h2-physical-transfer-v2", "stage": "DISCOVERY_25",
        "candidate_id": auth["candidate_id"], "device": "H2-1", "job_reference": job_id,
        "circuit_reference": auth["circuit_reference"], "uploaded_circuit_sha256": auth["uploaded_circuit_sha256"],
        "scientific_hugr_lineage": auth["scientific_hugr_lineage"], "requested_shots": 25,
        "returned_shots": int(len(samples)), "bits_per_shot": int(samples.shape[1]),
        "alpha_beta_layout": "c00..c19 alpha and c20..c39 beta, canonical pytket get_shots ordering",
        "particle_valid_shots": len(valid), "particle_invalid_shots": len(dets) - len(valid),
        "particle_validity": len(valid) / len(dets) if dets else 0.0, "unique_valid_determinants": len(unique_valid),
        "unique_anchor_novel_r10": len(novel_r10), "unique_anchor_novel_r5": len(novel_r5),
        "anchor_sizes": {"r10": 90, "r5": 95}, "hf_exact_recovery_count": sum(det == hf for det in dets),
        "hf_exact_recovery_rate": sum(det == hf for det in dets) / len(dets) if dets else 0.0,
        "hamming_distance_from_hf_histogram": {str(distance): count for distance, count in sorted(hamming_histogram.items())},
        "invalid_sector_rows": invalid_sector_rows,
        "valid_determinant_frequencies": {f"{det.alpha}:{det.beta}": int(frequencies[det]) for det in ordering},
        "support_rows": support_rows, "rank_metadata": rank_meta, "fixed_budget_metrics": metrics,
        "gate": gate, "gate_result": gate_result, "actual_hqc": actual, "provider_status": status_name,
        "raw_result_sha256": sha(DISCOVERY / "raw_result.json"), "sample_sha256": sha(DISCOVERY / "samples.npz"),
        "decoded_utc": datetime.now(timezone.utc).isoformat(), "decoding_reproducible": samples.shape == (25, 40),
        "physical_jobs_submitted": 1, "follow_up_jobs_submitted": 0,
    }
    (DISCOVERY / "analysis.json").write_text(json.dumps(analysis, indent=2) + "\n", encoding="utf-8")
    update_ledger(job_id, "completed", actual, gate_result)
    auth.update({"status": "COMPLETED", "physical_execution_allowed": False, "submission_permitted": False, "provider_status": status_name, "actual_hqc": actual, "result_returned": True, "gate": gate, "gate_result": gate_result, "analysis_path": str((DISCOVERY / "analysis.json").relative_to(ROOT)), "follow_up_jobs_submitted": 0})
    AUTH_PATH.write_text(json.dumps(auth, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "DISCOVERY_25_ANALYZED", "job_reference": job_id, "returned_shots": len(samples), "particle_validity": analysis["particle_validity"], "unique_anchor_novel_r10": len(novel_r10), "unique_anchor_novel_r5": len(novel_r5), "gate": gate, "gate_result": gate_result, "actual_hqc": actual}))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: recover_h2_v2_discovery25.py JOB_ID")
    main(sys.argv[1])
