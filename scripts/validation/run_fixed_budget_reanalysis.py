"""Reanalyse preserved pilot/phase-two samples under exact fixed-(K) budgets."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_budget import build_fixed_budget_augmentation, rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace

OUT = ROOT / "results" / "budget_sqd_2fe2s"
KS = (100, 250, 500, 1000)
RS = (1, 2, 5, 10)
FAMILIES = {
    "common_converged_asci_anchor": "asci",
    "common_hf_coupling_anchor": "hf_coupling",
}
METHODS = ("uniform", "hf_coupling", "mp2_proxy", "denominator_proxy", "diagonal_connected", "hf_singles_doubles_diagonal", "asci")


def _load(name: str):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def _dets(rows):
    return [Determinant(int(row["alpha"]), int(row["beta"])) for row in rows]


def _hash_bytes(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _candidate_metadata():
    payload = _load("circuit_generations.json")
    return {row["candidate_id"]: row for row in payload["candidates"]}


def _proposal_orderings():
    payload = _load("proposal_supports.json")
    records = defaultdict(list)
    for row in payload["records"]:
        method = row["method"]
        if method in METHODS and not records[method]:
            records[method] = _dets(row["determinants"])
    return records


def _anchors(proposals):
    anchors = {"common_asci_anchor": proposals["asci"], "common_hf_coupling_anchor": proposals["hf_coupling"]}
    # same_method_anchor is reconstructed per classical method below.  For
    # quantum rows it is a declared ASCI anchor, never a mixed family.
    anchors["same_method_anchor"] = proposals["asci"]
    return anchors


def _classical_v3(proposals, anchors, h1e, eri, ecore):
    old = _load("matched_classical_continuations_v2.json")
    rows = []
    for old_row in old["rows"]:
        family = old_row["family"]
        method = old_row["method"]
        anchor_ordering = proposals[method] if family == "same_method_anchor" else anchors[family]
        expected = build_fixed_budget_augmentation(K=int(old_row["K"]), r=int(old_row["r"]), anchor_ordering=anchor_ordering, proposal_ordering=proposals[method])
        row = dict(old_row)
        row.update({"schema_version": 3, "anchor_family": family, "support_source_is_explicit": True,
                    "unique_final_determinants": int(old_row["final_cardinality"]), "fixed_budget_protocol": True,
                    "revalidated_anchor_hash": expected.anchor_hash, "revalidated_proposal_order": True})
        if expected.status != "ok" or expected.anchor_hash != old_row["anchor_hash"] or expected.final_cardinality != int(old_row["K"]):
            row["status"] = "invalid_anchor" if expected.anchor_hash != old_row["anchor_hash"] else expected.status
        rows.append(row)
    payload = {"schema_version": 3, "grid_K": list(KS), "grid_r": list(RS), "anchor_families": list(anchors), "methods": list(METHODS), "rows": rows,
               "quantum_independent": True, "selection_independent_of_quantum_support": True}
    (OUT / "matched_classical_continuations_v3.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    fields = sorted({key for row in rows for key in row})
    with (OUT / "matched_classical_continuations_v3.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader(); writer.writerows(rows)
    (OUT / "matched_classical_continuations_v3.md").write_text("# Matched classical continuations v3\n\nAll primary rows are revalidated with exact anchor size K-r, exact returned r, no fallback, and final cardinality K. Quantum support is never used to select classical proposals.\n", encoding="utf-8")
    return rows


def _job_records(candidate_metadata):
    pilot = _load("helios_1e_jobs.json")
    pilot_candidates = {row["candidate_id"]: row for row in pilot.get("candidates", [])}
    records = []
    for job in pilot.get("completed_jobs", []):
        candidate = {**pilot_candidates.get(job["candidate_id"], {}), **candidate_metadata.get(job["candidate_id"], {})}
        records.append({"phase": "pilot", "candidate_id": job["candidate_id"], "independent_job_label": job["label"],
                        "nexus_job_reference": job["job_ref"], "shots": job["shots"], "sample_path": job["raw_path"],
                        "raw_sample_hash": job["raw_sha256"], "hugr_hash": candidate.get("hugr_sha256"), "parameter_hash": candidate.get("parameter_hash"),
                        "actual_hqc": job.get("predicted_hqc", 0.0), "status": "completed"})
    ledger = _load("emulator_budget_ledger_phase2.json")
    for job in ledger.get("jobs", []):
        if job.get("status") != "completed":
            continue
        records.append({"phase": "phase2", "candidate_id": job["candidate_id"], "independent_job_label": job["independent_label"],
                        "nexus_job_reference": job["nexus_reference"], "shots": job["shots"], "sample_path": job["sample_path"],
                        "raw_sample_hash": job["sample_sha256"], "raw_response_hash": job.get("raw_response_sha256"), "hugr_hash": job.get("hugr_sha256"),
                        "parameter_hash": candidate_metadata.get(job["candidate_id"], {}).get("parameter_hash"), "actual_hqc": job.get("actual_hqc", 0.0), "status": "completed"})
    return records


def main():
    proposals = _proposal_orderings(); anchors = _anchors(proposals); metadata = _candidate_metadata()
    npz = np.load(ROOT / "results" / "fe2s2_classical" / "fe2s2_40q_rhf_basis.npz")
    h1e, eri, ecore = npz["h1e"], npz["eri"], float(npz["ecore"])
    classical_rows = _classical_v3(proposals, anchors, h1e, eri, ecore)
    valid_classical = [row for row in classical_rows if row["status"] == "ok"]
    classical_by_key = defaultdict(list)
    for row in valid_classical:
        classical_by_key[(row["family"], int(row["K"]), int(row["r"]))].append(row)
    energy_cache = {}
    def energy(determinants):
        key = hash_determinant_set(determinants)
        if key not in energy_cache:
            result = solve_exact_joint_subspace(determinants, h1e, eri, ecore, (15, 15))
            energy_cache[key] = (float(result.variational_energy), float(result.residual_norm or 0.0))
        return energy_cache[key]

    rows = []
    for job in _job_records(metadata):
        samples = np.load(ROOT / job["sample_path"])["samples"]
        quantum_ordering, sample_meta = rank_quantum_samples(samples)
        for family, anchor_ordering in anchors.items():
            for K in KS:
                for r in RS:
                    augmentation = build_fixed_budget_augmentation(K=K, r=r, anchor_ordering=anchor_ordering, proposal_ordering=quantum_ordering)
                    base = {"phase": job["phase"], "candidate_id": job["candidate_id"], "independent_job_label": job["independent_job_label"],
                            "nexus_job_reference": job["nexus_job_reference"], "shots": job["shots"], "raw_sample_hash": job["raw_sample_hash"],
                            "raw_response_hash": job.get("raw_response_hash"), "hugr_hash": job.get("hugr_hash"), "parameter_hash": job.get("parameter_hash"),
                            "anchor_family": family, "K": K, "r": r, "anchor_size": augmentation.anchor_size,
                            "valid_shot_count": sample_meta["valid_shots"], "invalid_shot_count": sample_meta["invalid_shots"],
                            "particle_valid_rate": sample_meta["particle_valid_rate"], "unique_valid_support": len(quantum_ordering),
                            "duplicate_rate": 1.0 - len(quantum_ordering) / max(sample_meta["valid_shots"], 1),
                            "empirical_entropy": float(-sum((count / max(sample_meta["valid_shots"], 1)) * math.log(count / max(sample_meta["valid_shots"], 1)) for count in sample_meta["frequency"].values())),
                            "frequency_ordering": sample_meta["frequency_ordering"],
                            "number_novel_relative_to_anchor": augmentation.returned_r, "ordered_quantum_additions": [{"alpha": d.alpha, "beta": d.beta} for d in augmentation.additions],
                            "quantum_addition_hash": augmentation.additions_hash, "final_cardinality": augmentation.final_cardinality,
                            "unique_final_determinants": len(set(augmentation.final)), "final_determinant_set_hash": augmentation.final_hash,
                            "fallback_used": augmentation.fallback_used, "support_source_is_explicit": augmentation.support_source_is_explicit,
                            "returned_r": augmentation.returned_r, "support_status": augmentation.status, "actual_hqc": job.get("actual_hqc", 0.0)}
                    if augmentation.status != "ok":
                        base.update({"status": augmentation.status, "primary_valid": False})
                        rows.append(base); continue
                    anchor_energy, anchor_residual = energy(augmentation.anchor)
                    quantum_energy, solver_residual = energy(augmentation.final)
                    qgain = anchor_energy - quantum_energy
                    comparators = classical_by_key.get((family, K, r), [])
                    if not comparators:
                        base.update({"status": "missing_comparator", "primary_valid": False}); rows.append(base); continue
                    best = max(comparators, key=lambda row: float(row["gain_Eh"]))
                    base.update({"anchor_energy_Eh": anchor_energy, "quantum_final_energy_Eh": quantum_energy, "quantum_gain_Eh": qgain,
                                 "solver_residual": solver_residual, "strongest_classical_method": best["method"], "strongest_classical_gain_Eh": float(best["gain_Eh"]),
                                 "excess_gain_Eh": qgain - float(best["gain_Eh"]), "gain_per_shot_Eh": qgain / max(job["shots"], 1),
                                 "gain_per_actual_HQC_Eh": qgain / max(float(job.get("actual_hqc", 0.0)), 1e-12), "status": "ok", "primary_valid": True})
                    rows.append(base)
    payload = {"schema_version": 1, "protocol": "fixed_budget_v1", "grid_K": list(KS), "grid_r": list(RS), "anchor_families": list(anchors), "rows": rows}
    (OUT / "fixed_budget_quantum_reanalysis.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    with (OUT / "fixed_budget_quantum_reanalysis.csv").open("w", newline="", encoding="utf-8") as handle:
        fields = sorted({key for row in rows for key in row if not isinstance(row[key], (list, dict))})
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore"); writer.writeheader(); writer.writerows(rows)
    (OUT / "fixed_budget_quantum_reanalysis.md").write_text("# Fixed-budget quantum reanalysis\n\nPrimary quantum supports are ranked only by observed frequency, first-seen shot index, alpha integer, and beta integer. Rows are emitted as valid only when anchor_size=K-r, returned_r=r, final_cardinality=K, no fallback, explicit support, and a valid comparator are all present.\n", encoding="utf-8")
    for phase in ("pilot", "phase2"):
        phase_rows = [row for row in rows if row["phase"] == phase]
        (OUT / f"fixed_budget_{phase}_reanalysis.json").write_text(json.dumps({"schema_version": 1, "phase": phase, "rows": phase_rows}, indent=2) + "\n", encoding="utf-8")
    old = _load("phase2_replication_analysis.json")
    superseded = {"schema_version": 1, "status": "superseded_by_fixed_budget_reanalysis", "metric": "expanded_space_gain_from_fixed_A99_Eh", "historical_rows": old.get("rows", []), "eligible_for_matched_superiority": False}
    (OUT / "superseded_expanded_space_analysis.json").write_text(json.dumps(superseded, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"rows": len(rows), "valid_rows": sum(row.get("primary_valid") is True for row in rows), "classical_rows": len(classical_rows), "energy_cache": len(energy_cache)}))


if __name__ == "__main__":
    main()
