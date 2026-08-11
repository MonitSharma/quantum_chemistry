"""Fresh H2-1SC costing for the 100-shot Hartree–Fock control; never submits hardware."""
from __future__ import annotations
import hashlib, importlib.metadata, json, math, subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
EXPECTED_HUGR = "ae3a7deb5d54e2ed01fa79f03e0d0001a3b038125fb864a1ee0202abcc01631b"


def sha_json(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "unavailable"


def main() -> None:
    protocol = json.loads((CAMPAIGN / "protocol.json").read_text(encoding="utf-8"))
    state = json.loads((CAMPAIGN / "campaign_state.json").read_text(encoding="utf-8"))
    if state.get("state") != "HF_CONTROL_REQUIRED":
        raise RuntimeError(f"HF control cost gate is closed in state {state.get('state')}")
    from pytket import Circuit
    circuit = Circuit(40, 40)
    for q in list(range(15)) + list(range(20, 35)):
        circuit.X(q)
    for q in range(40):
        circuit.Measure(q, q)
    circuit_hash = sha_json(circuit.to_dict())
    import qnexus as qnx
    project = qnx.projects.get_or_create(name="budget-sqd-2fe2s-physical-phase4-h2-hf")
    qnx.context.set_active_project(project)
    ref = qnx.circuits.upload(
        circuit=circuit,
        name="phase4-h2-hf-control",
        project=project,
        description="Frozen 15-alpha/15-beta Hartree-Fock preparation and 40-bit measurement control",
    )
    costing_job = qnx.start_execute_job(
        programs=[ref],
        n_shots=[100],
        n_qubits=[40],
        backend_config=qnx.QuantinuumConfig(device_name="H2-1SC"),
        project=project,
        name="H2-1 100-shot HF control cost estimation",
    )
    qnx.jobs.wait_for(costing_job)
    response = qnx.jobs.cost_confidence(costing_job)
    prediction, confidence = map(float, response[0])
    max_cost = math.ceil(1.10 * prediction)
    if prediction <= 0:
        raise RuntimeError(f"invalid non-positive H2 HF cost estimate: {prediction}")
    record = {
        "schema_version": 1,
        "experiment_id": "h2_hf_control_100",
        "stage": "HF_CONTROL_COST_ONLY",
        "hardware_stratum": "H2-1",
        "device": "H2-1",
        "syntax_checker": "H2-1SC",
        "shots": 100,
        "candidate_id": "phase4_control_hf_measurement",
        "purpose": "diagnose_device_measurement_path_against_frozen_15_15_HF_state",
        "primary_frozen_hugr_lineage_sha256": protocol["frozen_hugr_sha256"],
        "control_hugr_sha256": EXPECTED_HUGR,
        "uploaded_circuit_sha256": circuit_hash,
        "circuit_reference": str(getattr(ref, "id", ref)),
        "nexus_costing_job_reference": str(getattr(costing_job, "id", costing_job)),
        "predicted_hqc": prediction,
        "confidence_percent": confidence,
        "confidence_note": "H2 CircuitRef cost endpoint returns -1 when confidence is not exposed." if confidence < 0 else "provider confidence returned",
        "recommended_max_cost_hqc": max_cost,
        "status": "fresh_cost_only",
        "physical_execution_submitted": False,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "initial_occupation": "X on alpha q0..q14 and beta q20..q34; all other qubits zero",
        "measurement_layout": protocol["measurement_layout"],
        "package_versions": {name: version(name) for name in ("qnexus", "pytket", "pytket-quantinuum", "quantinuum-schemas")},
    }
    out = CAMPAIGN / "controls" / "hf"
    out.mkdir(parents=True, exist_ok=True)
    (out / "costing.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    (out / "authorization.json").write_text(json.dumps({
        "schema_version": 1,
        "experiment_id": "h2_hf_control_100",
        "state": "COSTED_NOT_AUTHORIZED",
        "physical_execution_allowed": False,
        "physical_execution_submitted": False,
        "fresh_cost_required_for_submission": True,
        "costing_record": "controls/hf/costing.json",
        "next_gate": "HF_CONTROL_SUBMISSION_REQUIRES_EXPLICIT_USER_AUTHORIZATION_AFTER_COST_REVIEW",
    }, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "HF_COST_READY", "predicted_hqc": prediction, "confidence_percent": confidence, "recommended_max_cost_hqc": max_cost, "physical_execution_submitted": False, "circuit_sha256": circuit_hash}))


if __name__ == "__main__":
    main()
