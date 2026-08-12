"""Recover and independently analyze one submitted H2-1 v3 job; never submit."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
V3 = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2" / "v3"
HUGR = "82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant  # noqa: E402
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples  # noqa: E402
from scripts.validation.analyze_h2_v3_zero_hqc import fixed_gain, load_supports, NELEC, NORB  # noqa: E402


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def version(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "unavailable"


def samples_from(data):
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


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def update_ledger(experiment_id, update):
    path = V3 / "hqc_ledger.json"
    ledger = load(path)
    found = False
    for row in ledger["rows"]:
        if row.get("experiment_id") == experiment_id:
            row.update(update)
            found = True
            break
    if not found:
        raise RuntimeError(f"ledger row not found for {experiment_id}")
    completed_actual = sum(float(row.get("actual_hqc") or 0.0) for row in ledger["rows"] if row.get("status") == "completed")
    ledger["v3_incremental_actual_hqc"] = completed_actual
    ledger["v3_total_actual_hqc_including_failures"] = sum(float(row.get("actual_hqc") or 0.0) for row in ledger["rows"])
    ledger["primary_jobs_submitted"] = sum(row.get("role") == "confirmatory" for row in ledger["rows"])
    path.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    return ledger


def main(experiment_id):
    job_dir = V3 / "jobs" / experiment_id
    submission = load(job_dir / "submission.json")
    if submission.get("experiment_id") != experiment_id or submission.get("protocol") != "h2-physical-transfer-v3-r5-confirmation":
        raise RuntimeError("submission metadata does not match v3")
    job_id = submission["job_reference"]
    import qnexus as qnx
    job = qnx.jobs.get(id=job_id)
    status = qnx.jobs.status(job)
    status_name = str(getattr(status, "status", status))
    observed_cost = float(getattr(status, "cost", 0.0) or 0.0)
    terminal = {"COMPLETED", "ERROR", "CANCELLED", "FAILED", "JobStatusEnum.COMPLETED", "JobStatusEnum.ERROR", "JobStatusEnum.CANCELLED", "JobStatusEnum.FAILED"}
    is_terminal = status_name in terminal
    actual = observed_cost if is_terminal else None
    provider_status = {
        "job_reference": job_id,
        "provider_status": status_name,
        "status_repr": repr(status),
        "actual_hqc": actual,
        "observed_provider_cost_hqc": observed_cost,
        "cost_is_final": is_terminal,
        "captured_utc": datetime.now(timezone.utc).isoformat(),
    }
    history_path = job_dir / "provider_status_history.jsonl"
    with history_path.open("a", encoding="utf-8") as history:
        history.write(json.dumps(provider_status, sort_keys=True) + "\n")
    (job_dir / "provider_status.json").write_text(json.dumps(provider_status, indent=2) + "\n", encoding="utf-8")
    if not is_terminal:
        print(json.dumps({"status": "NOT_TERMINAL", "experiment_id": experiment_id, "job_reference": job_id, "provider_status": status_name, "observed_provider_cost_hqc": observed_cost, "actual_hqc": None}))
        return
    if status_name not in {"COMPLETED", "JobStatusEnum.COMPLETED"}:
        update_ledger(experiment_id, {"status": "technical_failure", "actual_hqc": actual, "support_gate": "technical_failure", "scientific_result": "TECHNICAL_FAILURE", "provider_status": status_name})
        (job_dir / "analysis.json").write_text(json.dumps({"schema_version": 1, "experiment_id": experiment_id, "classification": "TECHNICAL_FAILURE", "provider_status": status_name, "actual_hqc": actual, "retry_policy": "at most one technical retry after duplicate check"}, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": "TECHNICAL_FAILURE", "experiment_id": experiment_id, "provider_status": status_name, "actual_hqc": actual}))
        return

    result_ref = qnx.jobs.results(job)[0]
    data = result_ref.download_result()
    (job_dir / "raw_result.json").write_text(json.dumps({"result_type": type(data).__name__, "result_repr": repr(data), "result_ref": repr(result_ref), "provider_status": provider_status}, indent=2, default=str) + "\n", encoding="utf-8")
    samples = samples_from(data)
    np.savez_compressed(job_dir / "samples.npz", samples=samples)
    if samples.ndim != 2 or samples.shape[1] != 40:
        raise RuntimeError(f"decoded result shape is not (shots,40): {samples.shape}")
    hf = get_hf_determinant(*NELEC)
    dets = [Determinant.from_bool_array(np.asarray(row, dtype=bool)) for row in samples]
    valid = [d for d in dets if d.is_valid(*NELEC)]
    ordering, rank_meta = rank_quantum_samples(samples, nelec=NELEC)
    asci = load_supports()
    anchor_r5 = set(asci[:95]); anchor_r10 = set(asci[:90]); unique_valid = set(valid)
    novel_r5 = [d for d in ordering if d not in anchor_r5]
    novel_r10 = [d for d in ordering if d not in anchor_r10]
    frequencies = Counter(valid); first_seen = {}
    for index, determinant in enumerate(dets, start=1):
        if determinant.is_valid(*NELEC):
            first_seen.setdefault(determinant, index)
    invalid = []
    for index, (row, determinant) in enumerate(zip(samples, dets), start=1):
        if determinant.is_valid(*NELEC):
            continue
        bits = np.asarray(row, dtype=bool)
        invalid.append({"shot_index": index, "n_alpha": int(bits[:20].sum()), "n_beta": int(bits[20:].sum()), "delta_n_alpha": int(bits[:20].sum()) - 15, "delta_n_beta": int(bits[20:].sum()) - 15})
    system = np.load(ROOT / "results/fe2s2_classical/fe2s2_40q_rhf_basis.npz")
    gain = fixed_gain(ordering, asci, system["h1e"], system["eri"], float(system["ecore"]), K=100, r=5)
    registered_rows = load(ROOT / "results/budget_sqd_2fe2s/matched_classical_continuations_v3.json")["rows"]
    registered = max((row for row in registered_rows if row.get("family") == "common_asci_anchor" and int(row["K"]) == 100 and int(row["r"]) == 5 and row.get("status") == "ok"), key=lambda row: float(row["gain_Eh"]))
    robustness = load(V3 / "classical_robustness" / "classical_robustness.json")["rows"]
    robust_best = max(float(row["gain_Eh"]) for row in robustness)
    GQ = gain.get("GQ_Eh") if gain.get("status") == "ok" else None
    delta_registered = GQ - float(registered["gain_Eh"]) if GQ is not None else None
    delta_robust = GQ - robust_best if GQ is not None else None
    if len(novel_r5) < 5:
        classification = "R5_SUPPORT_SHORTFALL"
    elif GQ is None or GQ <= 0:
        classification = "UTILITY_NONPOSITIVE"
    elif delta_registered is None or delta_registered <= 0:
        classification = "REGISTERED_CLASSICAL_STRONGER"
    else:
        classification = "CONFIRMATORY_SUCCESS"
    analysis = {
        "schema_version": 1, "protocol": "h2-physical-transfer-v3-r5-confirmation", "experiment_id": experiment_id, "job_reference": job_id, "candidate_id": "generation_2_hybrid_angle_3", "device": "H2-1", "scientific_hugr_sha256": HUGR,
        "shots_requested": 50, "shots_returned": int(len(samples)), "bits_per_shot": 40, "particle_valid": len(valid), "particle_valid_fraction": len(valid) / len(samples) if len(samples) else 0.0, "HF_count": sum(d == hf for d in dets), "unique_valid": len(unique_valid), "unique_nonHF": len(unique_valid - {hf}), "anchor_novel_r5": len(set(novel_r5)), "anchor_novel_r10": len(set(novel_r10)), "supports_r5": len(novel_r5) >= 5, "supports_r10": len(novel_r10) >= 10, "GQ_r5": GQ, "registered_classical_gain_r5": float(registered["gain_Eh"]), "deltaG_registered_r5": delta_registered, "postfrozen_robustness_best_gain_r5": robust_best, "deltaG_robustness_r5": delta_robust, "actual_HQC": actual, "novel_per_HQC": len(set(novel_r5)) / actual if actual else None, "gain_per_HQC": GQ / actual if GQ is not None and actual else None, "excess_per_HQC": delta_registered / actual if delta_registered is not None and actual else None, "classification": classification, "fallback_used": False, "hamiltonian_reranking": False, "shots_pooled": False, "invalid_sector_rows": invalid, "valid_determinant_frequencies": {f"{d.alpha}:{d.beta}": int(frequencies[d]) for d in ordering}, "first_seen_shot": {f"{d.alpha}:{d.beta}": first_seen[d] for d in ordering}, "ordered_additions": gain.get("ordered_additions", []), "rank_metadata": rank_meta, "raw_result_sha256": sha(job_dir / "raw_result.json"), "sample_sha256": sha(job_dir / "samples.npz"), "provider_status": status_name, "decoded_utc": datetime.now(timezone.utc).isoformat(), "package_versions": {name: version(name) for name in ("qnexus", "numpy", "scipy", "pytket-quantinuum")},
    }
    (job_dir / "analysis.json").write_text(json.dumps(analysis, indent=2) + "\n", encoding="utf-8")
    update_ledger(experiment_id, {"status": "completed", "actual_hqc": actual, "support_gate": "r5_supported" if analysis["supports_r5"] else "r5_support_shortfall", "scientific_result": classification, "provider_status": status_name, "analysis_path": str((job_dir / "analysis.json").relative_to(ROOT))})
    print(json.dumps({"status": "COMPLETED", "experiment_id": experiment_id, "classification": classification, "supports_r5": analysis["supports_r5"], "GQ_r5": GQ, "deltaG_registered_r5": delta_registered, "actual_HQC": actual}, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: recover_h2_v3.py h2_v3_r5_confirm_01")
    main(sys.argv[1])
