"""Prepare the zero-HQC physical-transfer campaign without submitting jobs.

This script freezes inputs, copies the already-correct fixed-K analyses into a
phase-four namespace, and compiles/hash-signs the predefined primary/control
programs. It has no qnexus execution call and never creates a physical job.
"""
from __future__ import annotations

import csv, hashlib, json, shutil, subprocess, sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "budget_sqd_2fe2s" / "physical_phase4"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.build_circuit_pool import CircuitCandidate
from chemistry.budget_sqd.compile_helios_metrics import _compile_guppy, _package_bytes, _source_for_candidate


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def canonical_hash(value) -> str:
    return sha_bytes(json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode())


def load(name: str):
    return json.loads((ROOT / "results" / "budget_sqd_2fe2s" / name).read_text(encoding="utf-8"))


def candidate_from(row: dict) -> CircuitCandidate:
    return CircuitCandidate(**{k: row[k] for k in CircuitCandidate.__dataclass_fields__})


def make_control(primary: CircuitCandidate, *, candidate_id: str, kind: str) -> CircuitCandidate:
    if kind == "hf_measurement":
        edges, parameters = [], []
        rationale = "Hartree-Fock preparation and measurement control"
    elif kind == "near_zero":
        edges, parameters = primary.graph_edges, [1.0e-4] * len(primary.graph_edges)
        rationale = "matched-depth primary topology with prospectively fixed theta=1e-4"
    elif kind == "shuffled_angles":
        edges, parameters = primary.graph_edges, list(reversed(primary.parameters))
        rationale = "optional attribution control with frozen shuffled angle multiset"
    elif kind == "random_tree":
        row = next(r for r in load("circuit_ablation_manifest_v2.json")["candidates"] if r["candidate_id"] == "phase3_ablation_random_matched_spanning_tree")
        edges, parameters = row["graph_edges"], row["parameters"]
        rationale = "optional attribution control using frozen random matched spanning tree"
    else:
        raise ValueError(kind)
    spec = {"candidate_id": candidate_id, "edges": edges, "parameters": parameters, "mapping": "alpha[0:20] then beta[0:20]"}
    return CircuitCandidate(candidate_id, edges, primary.spatial_graph_edges, primary.graph_weights[:len(edges)], parameters,
        primary.seed, primary.preparation_convention, len(edges) + 1, len(edges), canonical_hash(spec), canonical_hash(parameters), rationale,
        backend_status="phase4_zero_hqc_prepared")


def write_frozen_inputs(program_records: list[dict]) -> None:
    base = ROOT / "results" / "budget_sqd_2fe2s"
    system = load("system_manifest.json")
    npz = base.parent / "fe2s2_classical" / "fe2s2_40q_rhf_basis.npz"
    fcidump = base / "canonical_2fe2s.fcidump"
    proposal = load("proposal_supports.json")
    asci = next(r for r in proposal["records"] if r["method"] == "asci")["determinants"]
    mapping = {"alpha_qubits": list(range(20)), "beta_qubits": list(range(20, 40)), "orbital_bit_0": "least_significant", "sector": [15, 15]}
    files = {
        "canonical_npz": npz,
        "generated_fcidump": fcidump,
        "system_manifest": base / "system_manifest.json",
        "asci_proposal_artifact": base / "proposal_supports.json",
        "classical_proposal_implementation": ROOT / "chemistry" / "budget_sqd" / "fixed_budget.py",
        "selected_ci_solver": ROOT / "chemistry" / "budget_sqd" / "fixed_subspace_solver.py",
        "decoder": ROOT / "scripts" / "validation" / "run_helios_1e_campaign.py",
    }
    file_hashes = {key: {"path": str(path.relative_to(ROOT)), "sha256": sha_file(path)} for key, path in files.items()}
    inputs = {
        "schema_version": 1,
        "campaign": "budget_sqd_2fe2s_physical_phase4",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "physical_execution_submitted": False,
        "scientific_question": "At fixed K, does a frozen Helios-generated candidate set improve the exact joint selected-CI subspace more than matched classical continuation from the same ASCI anchor?",
        "primary_endpoint": {"K": 100, "r": 10},
        "secondary_endpoints": [{"K": 100, "r": 5}, {"K": 250, "r": 10}, {"K": 500, "r": 10}, {"K": 1000, "r": 10}],
        "exploratory_grid": {"K": [100, 250, 500, 1000], "r": [1, 2, 5, 10], "optional_r": [20, 50]},
        "system": {"system_id": system["system_id"], "n_qubits": 40, "n_alpha": 15, "n_beta": 15, "spatial_orbitals": 20},
        "geometry_basis_provenance": "No standalone geometry/basis file is present; the frozen canonical NPZ and system manifest are the authoritative packaged inputs.",
        "mapping": mapping,
        "mapping_sha256": canonical_hash(mapping),
        "hartree_fock_bitstring": {"alpha_integer": (1 << 15) - 1, "beta_integer": (1 << 15) - 1, "layout": "alpha[0:20] then beta[0:20]"},
        "asci_anchor_ordering_sha256": canonical_hash(asci),
        "asci_anchor_source": "proposal_supports.json record method=asci; ordering is frozen and common to classical/physical analysis",
        "fixed_budget_rule": "frequency descending, first-seen ascending, alpha integer ascending, beta integer ascending; no fallback; support_shortfall on insufficient novel support",
        "solver_settings": {"solver": "exact joint determinant subspace", "sector": [15, 15], "primary_energy_difference": "anchor energy minus final energy"},
        "frozen_files": file_hashes,
        "programs": program_records,
    }
    (OUT / "frozen_inputs.json").write_text(json.dumps(inputs, indent=2) + "\n", encoding="utf-8")
    hashes = {"schema_version": 1, "campaign": inputs["campaign"], "input_hashes": {k: v["sha256"] for k, v in file_hashes.items()}, "mapping_sha256": inputs["mapping_sha256"], "asci_anchor_ordering_sha256": inputs["asci_anchor_ordering_sha256"], "program_hashes": {r["candidate_id"]: {k: r[k] for k in ("source_sha256", "parameter_sha256", "mapping_sha256", "hugr_sha256")} for r in program_records}, "physical_jobs_submitted": 0}
    (OUT / "frozen_hashes.json").write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")


def prepare_programs() -> list[dict]:
    manifest = load("phase3_candidate_manifest.json")
    primary = candidate_from(next(r for r in manifest["candidates"] if r["candidate_id"] == "generation_2_hybrid_angle_3"))
    candidates = [primary, make_control(primary, candidate_id="phase4_control_hf_measurement", kind="hf_measurement"), make_control(primary, candidate_id="phase4_control_near_zero", kind="near_zero"), make_control(primary, candidate_id="phase4_control_shuffled_angles", kind="shuffled_angles"), make_control(primary, candidate_id="phase4_control_random_matched_tree", kind="random_tree")]
    records = []
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    for candidate in candidates:
        purpose = "primary_transfer" if candidate.candidate_id == primary.candidate_id else ("validity_control" if "control_" in candidate.candidate_id and candidate.candidate_id in {"phase4_control_hf_measurement", "phase4_control_near_zero"} else "optional_attribution_control")
        source = _source_for_candidate(candidate)
        source_path = OUT / "programs" / ("primary" if purpose == "primary_transfer" else ("hf_control" if candidate.candidate_id == "phase4_control_hf_measurement" else ("near_zero_control" if candidate.candidate_id == "phase4_control_near_zero" else "optional_controls"))) / f"{candidate.candidate_id}.py"
        package = _compile_guppy(source, source_path)
        raw, serialization = _package_bytes(package)
        hugr_path = source_path.with_suffix(".hugr")
        hugr_path.write_bytes(raw)
        mapping = {"alpha_qubits": list(range(20)), "beta_qubits": list(range(20, 40)), "orbital_bit_0": "least_significant"}
        record = {"candidate_id": candidate.candidate_id, "variant_id": candidate.candidate_id, "purpose": purpose, "source_commit": commit, "source_path": str(source_path.relative_to(ROOT)), "source_sha256": sha_bytes(source.encode()), "parameter_sha256": candidate.parameter_hash, "mapping_sha256": canonical_hash(mapping), "hugr_path": str(hugr_path.relative_to(ROOT)), "hugr_sha256": sha_bytes(raw), "hugr_serialization": serialization, "compiler_version": "guppylang package compiler", "qnexus_version": "not used in zero-HQC local preparation", "guppy_version": "not used in zero-HQC local preparation", "creation_timestamp_utc": datetime.now(timezone.utc).isoformat(), "shots_allowed": [10, 25, 50, 100] if purpose == "primary_transfer" else [25, 50, 100]}
        records.append(record)
    (OUT / "program_manifest.json").write_text(json.dumps({"schema_version": 1, "target": "Helios-1SC cost-only preflight / Helios-1E physical campaign", "physical_execution_submitted": 0, "programs": records}, indent=2) + "\n", encoding="utf-8")
    return records


def copy_fixed_k_analysis() -> None:
    base = ROOT / "results" / "budget_sqd_2fe2s"
    q = load("fixed_budget_quantum_reanalysis.json")["rows"]
    c = load("matched_classical_continuations_v3.json")["rows"]
    rows = [r for r in q if r.get("anchor_family") == "common_asci_anchor" and int(r["K"]) in {100, 250, 500, 1000} and int(r["r"]) in {1, 2, 5, 10}]
    fields = sorted({k for r in rows for k in r})
    with (OUT / "fixed_k_emulator_job_results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader(); writer.writerows(rows)
    grouped = defaultdict(list)
    for r in rows: grouped[(r["candidate_id"], int(r["K"]), int(r["r"]))].append(r)
    summary = []
    for (candidate, K, r), group in sorted(grouped.items()):
        valid = [x for x in group if x.get("primary_valid") is True]
        summary.append({"candidate_id": candidate, "K": K, "r": r, "job_count": len(group), "primary_valid_jobs": len(valid), "support_shortfall_jobs": sum(x.get("status") == "support_shortfall" for x in group), "mean_gain_Eh": sum(float(x.get("fixed_budget_gain_Eh", 0.0) or 0.0) for x in valid) / len(valid) if valid else None, "mean_excess_Eh": sum(float(x.get("excess_gain_Eh", 0.0) or 0.0) for x in valid) / len(valid) if valid else None})
    with (OUT / "fixed_k_emulator_summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=sorted({k for x in summary for k in x})); writer.writeheader(); writer.writerows(summary)
    audit = [{k: r.get(k) for k in ("candidate_id", "independent_job_label", "K", "r", "anchor_size", "returned_r", "final_cardinality", "fallback_used", "support_source_is_explicit", "status", "primary_valid", "unique_valid_support", "number_novel_relative_to_anchor")} for r in rows]
    with (OUT / "fixed_k_emulator_support_audit.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=sorted({k for x in audit for k in x})); writer.writeheader(); writer.writerows(audit)
    classical = [r for r in c if r.get("family") == "common_asci_anchor" and int(r["K"]) in {100, 250, 500, 1000} and int(r["r"]) in {1, 2, 5, 10}]
    with (OUT / "fixed_k_classical_comparison.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=sorted({k for x in classical for k in x})); writer.writeheader(); writer.writerows(classical)
    primary = [r for r in rows if r.get("candidate_id") == "generation_2_hybrid_angle_3" and int(r["K"]) == 100 and int(r["r"]) == 10]
    payload = {"schema_version": 1, "endpoint": {"K": 100, "r": 10}, "candidate_id": "generation_2_hybrid_angle_3", "rows": primary, "primary_endpoint_missing_if_support_shortfall": True, "source_artifact": "fixed_budget_quantum_reanalysis.json", "superseded_metric_excluded": "expanded_space_gain_from_fixed_A99_Eh"}
    (OUT / "fixed_k_primary_endpoint.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    for path in (OUT / "programs", OUT / "authorization", OUT / "costing", OUT / "jobs", OUT / "decoded", OUT / "fixed_k", OUT / "statistics", OUT / "figures", OUT / "tables", OUT / "logs", OUT / "reports"):
        path.mkdir(parents=True, exist_ok=True)
    copy_fixed_k_analysis()
    records = prepare_programs()
    write_frozen_inputs(records)
    print(json.dumps({"status": "prepared_zero_hqc", "physical_jobs_submitted": 0, "programs": len(records), "output": str(OUT.relative_to(ROOT))}))


if __name__ == "__main__":
    main()
