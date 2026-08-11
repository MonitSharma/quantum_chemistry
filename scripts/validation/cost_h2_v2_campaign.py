"""Fresh H2-1SC cost-only estimates for prospective protocol v2.

This script is intentionally limited to the H2-1 syntax checker. It does not
construct a physical H2-1 backend configuration and does not submit a hardware
execution job.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
PHASE4 = ROOT / "results" / "budget_sqd_2fe2s" / "physical_phase4"
OUT = CAMPAIGN / "v2" / "costing"
PRIMARY_CIRCUIT = "b45f0836-38c4-4a27-9292-91e31d84e588"
PRIMARY_UPLOADED_SHA = "82615040f5110c37b3802dee1d001c3fc04e144843815d77ec760f3f6ccf774f"
PRIMARY_HUGR = "82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b"
NEAR_ZERO_HUGR = "38e4045204fb88391ec610c5f2f7e5e0a904005b758ede7dfada8e078aa6cde5"


def canonical_hash(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "unavailable"


def build_h2_circuit(edges, parameters):
    from pytket import Circuit

    circuit = Circuit(40, 40)
    for qubit in [*range(15), *range(20, 35)]:
        circuit.X(qubit)
    for (alpha, beta), theta in zip(edges, parameters):
        t = float(theta) / math.pi
        circuit.Rz(-0.5, beta)
        circuit.Rx(0.5, beta)
        circuit.Rz(0.5, beta)
        circuit.S(alpha)
        circuit.CX(beta, alpha)
        circuit.Ry(-t, beta)
        circuit.Ry(-t, alpha)
        circuit.CX(beta, alpha)
        circuit.Sdg(alpha)
        circuit.Rz(-0.5, beta)
        circuit.Rx(-0.5, beta)
        circuit.Rz(0.5, beta)
    for qubit in range(40):
        circuit.Measure(qubit, qubit)
    return circuit


def candidate_source_records() -> tuple[dict, dict]:
    manifest = json.loads((PHASE4 / "program_manifest.json").read_text(encoding="utf-8"))
    records = {row["candidate_id"]: row for row in manifest["programs"]}
    return records["generation_2_hybrid_angle_3"], records["phase4_control_near_zero"]


def run_cost(qnx, project, program, shots: int, label: str) -> tuple[float, float, dict]:
    job = qnx.start_execute_job(
        programs=[program],
        n_shots=[shots],
        n_qubits=[40],
        backend_config=qnx.QuantinuumConfig(device_name="H2-1SC"),
        project=project,
        name=f"BUDGET-SQD v2 H2-1SC cost-only {label} {shots} shots",
        description="Syntax-checker cost estimate only; no H2-1 execution submitted.",
    )
    qnx.jobs.wait_for(job)
    response = qnx.jobs.cost_confidence(job)
    prediction, confidence = map(float, response[0])
    if prediction <= 0:
        raise RuntimeError(f"nonpositive H2-1SC cost estimate for {label}/{shots}: {response}")
    return prediction, confidence, {"cost_confidence_response": response, "job_reference": str(getattr(job, "id", job))}


def main() -> None:
    v2 = json.loads((CAMPAIGN / "protocol_v2.json").read_text(encoding="utf-8"))
    if v2.get("submission_permitted") is not False or v2.get("next_proposed_stage") != "DISCOVERY_25":
        raise RuntimeError("v2 is not in the non-authorizing DISCOVERY_25 planning state")
    if int(v2["discovery_stage_budget_hqc"]["maximum_incremental_physical_spend_before_replication_review"]) != 50:
        raise RuntimeError("v2 discovery envelope is not the required 50-HQC hard ceiling")
    primary_record, near_zero_record = candidate_source_records()
    ablation = json.loads((ROOT / "results" / "budget_sqd_2fe2s" / "circuit_ablation_manifest_v2.json").read_text(encoding="utf-8"))
    primary = next(row for row in ablation["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3")
    OUT.mkdir(parents=True, exist_ok=True)
    import qnexus as qnx

    project = qnx.projects.get_or_create(name="budget-sqd-2fe2s-physical-phase4-h2-v2-costing")
    qnx.context.set_active_project(project)
    primary_ref = qnx.circuits.get(id=PRIMARY_CIRCUIT)
    near_zero_circuit = build_h2_circuit(primary["graph_edges"], [1.0e-4] * len(primary["graph_edges"]))
    near_zero_dict = near_zero_circuit.to_dict()
    near_zero_hash = canonical_hash(near_zero_dict)
    near_zero_ref = qnx.circuits.upload(
        circuit=near_zero_circuit,
        name="budget-sqd-v2-near-zero-control",
        project=project,
        description="Frozen matched-depth near-zero control; H2-1SC cost-only planning, no execution.",
    )
    near_zero_ref_id = str(getattr(near_zero_ref, "id", near_zero_ref))
    records = []
    for shots in (25, 50, 100):
        prediction, confidence, raw = run_cost(qnx, project, primary_ref, shots, "primary")
        records.append({
            "schema_version": 1,
            "candidate": "generation_2_hybrid_angle_3",
            "variant": "generation_2_hybrid_angle_3",
            "purpose": "DISCOVERY_25" if shots == 25 else "prospective_replication_cost_only",
            "device": "H2-1SC",
            "physical_target_if_executed": "H2-1",
            "shot_count": shots,
            "circuit_ref": PRIMARY_CIRCUIT,
            "scientific_hugr_lineage": PRIMARY_HUGR,
            "uploaded_circuit_sha256": PRIMARY_UPLOADED_SHA,
            "source_sha256": primary_record["source_sha256"],
            "parameter_sha256": primary_record["parameter_sha256"],
            "predicted_hqc": prediction,
            "confidence_percent": confidence,
            "cost_checker": "H2-1SC",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "git_commit": __import__("subprocess").check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "cost_only": True,
            "physical_jobs_submitted": 0,
            "raw_provider_cost_record": raw,
            "package_versions": {name: version(name) for name in ("qnexus", "pytket", "pytket-quantinuum", "guppylang", "hugr", "quantinuum-schemas")},
        })
    prediction, confidence, raw = run_cost(qnx, project, near_zero_ref, 100, "near-zero")
    records.append({
        "schema_version": 1,
        "candidate": "phase4_control_near_zero",
        "variant": "phase4_control_near_zero",
        "purpose": "matched_depth_near_zero_control_cost_only",
        "device": "H2-1SC",
        "physical_target_if_executed": "H2-1",
        "shot_count": 100,
        "circuit_ref": near_zero_ref_id,
        "scientific_hugr_lineage": NEAR_ZERO_HUGR,
        "uploaded_circuit_sha256": near_zero_hash,
        "source_sha256": near_zero_record["source_sha256"],
        "parameter_sha256": near_zero_record["parameter_sha256"],
        "predicted_hqc": prediction,
        "confidence_percent": confidence,
        "cost_checker": "H2-1SC",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": __import__("subprocess").check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "cost_only": True,
        "physical_jobs_submitted": 0,
        "raw_provider_cost_record": raw,
        "package_versions": {name: version(name) for name in ("qnexus", "pytket", "pytket-quantinuum", "guppylang", "hugr", "quantinuum-schemas")},
    })
    for record in records:
        name = "near_zero_100.json" if record["candidate"] == "phase4_control_near_zero" else f"primary_{record['shot_count']}.json"
        (OUT / name).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    primary_costs = {str(r["shot_count"]): r["predicted_hqc"] for r in records if r["candidate"] == "generation_2_hybrid_angle_3"}
    summary = {
        "schema_version": 1,
        "protocol_version": "h2-physical-transfer-v2",
        "costing_status": "FRESH_H2_1SC_COSTS_CAPTURED",
        "cost_checker": "H2-1SC",
        "target_if_executed": "H2-1",
        "records": [
            {"file": ("near_zero_100.json" if r["candidate"] == "phase4_control_near_zero" else f"primary_{r['shot_count']}.json"), "shot_count": r["shot_count"], "candidate": r["candidate"], "predicted_hqc": r["predicted_hqc"], "circuit_ref": r["circuit_ref"]}
            for r in records
        ],
        "primary_25_cost_gate_maximum_hqc": 20,
        "primary_25_cost_gate_pass": float(primary_costs["25"]) <= 20,
        "discovery_stage_hard_ceiling_hqc": 50,
        "physical_jobs_submitted": 0,
        "real_hqc_spent_by_cost_only_planning": 0,
        "near_zero_cost_is_informational_only": True,
    }
    (OUT / "V2_COST_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (OUT / "V2_COST_SUMMARY.md").write_text(
        "# H2-1 protocol v2 fresh cost-only summary\n\n"
        "All estimates below used H2-1SC syntax-checker calls only. No H2-1 execution job was submitted and no real HQC was spent by this planning step.\n\n"
        + "\n".join(f"- `{r['candidate']}` / `{r['shot_count']}` shots: **{r['predicted_hqc']:.6g} HQC**, CircuitRef `{r['circuit_ref']}`" for r in records)
        + "\n\n"
        f"- 25-shot gate (≤20 HQC): **{'PASS' if summary['primary_25_cost_gate_pass'] else 'FAIL'}**\n"
        f"- Discovery hard ceiling before replication review: **50 HQC**\n- Physical jobs submitted: **0**\n- Real HQC spent: **0**\n\n"
        "The next action is authorization of exactly one 25-shot H2-1 discovery job only if the 25-shot gate is PASS.\n", encoding="utf-8")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
