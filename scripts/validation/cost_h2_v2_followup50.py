"""Obtain one fresh H2-1SC cost-only estimate for the justified 50-shot extension."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
OUT = CAMPAIGN / "v2" / "costing"
AUTH = CAMPAIGN / "v2" / "authorization" / "discovery_25_authorization.json"
ANALYSIS = CAMPAIGN / "v2" / "discovery" / "primary_25" / "analysis.json"
PRIMARY_CIRCUIT = "b45f0836-38c4-4a27-9292-91e31d84e588"
PRIMARY_HUGR = "82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b"
PRIMARY_UPLOADED_SHA = "82615040f5110c37b3802dee1d001c3fc04e144843815d77ec760f3f6ccf774f"


def version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "unavailable"


def main() -> None:
    output = OUT / "primary_50_followup_cost.json"
    if output.exists():
        raise RuntimeError("fresh 50-shot follow-up cost already exists; refusing a duplicate costing request")
    authorization = json.loads(AUTH.read_text(encoding="utf-8"))
    analysis = json.loads(ANALYSIS.read_text(encoding="utf-8"))
    if authorization.get("status") != "COMPLETED" or analysis.get("gate") != "G_B_SUPPORT_R5_ONLY_EVALUATE_UTILITY" or analysis.get("gate_result") != "r5_utility_positive":
        raise RuntimeError("the G-B positive r5 utility gate is not satisfied")
    if int(analysis.get("unique_anchor_novel_r10", 0)) >= 10:
        raise RuntimeError("G-A was already satisfied; a 50-shot extension is not permitted")
    import qnexus as qnx

    project = qnx.projects.get_or_create(name="budget-sqd-2fe2s-physical-phase4-h2-v2-followup-costing")
    qnx.context.set_active_project(project)
    ref = qnx.circuits.get(id=PRIMARY_CIRCUIT)
    costing_job = qnx.start_execute_job(
        programs=[ref],
        n_shots=[50],
        n_qubits=[40],
        backend_config=qnx.QuantinuumConfig(device_name="H2-1SC"),
        project=project,
        name="BUDGET-SQD v2 H2-1SC fresh 50-shot follow-up costing",
        description="Syntax-checker cost estimate only for the authorized-after-gate candidate; no H2-1 execution.",
    )
    qnx.jobs.wait_for(costing_job)
    response = qnx.jobs.cost_confidence(costing_job)
    prediction, confidence = map(float, response[0])
    if prediction <= 0:
        raise RuntimeError(f"nonpositive fresh estimate: {response}")
    payload = {
        "schema_version": 1,
        "candidate": "generation_2_hybrid_angle_3",
        "variant": "generation_2_hybrid_angle_3",
        "purpose": "DISCOVERY_50_FOLLOWUP_AFTER_G_B",
        "device": "H2-1SC",
        "physical_target_if_executed": "H2-1",
        "shot_count": 50,
        "circuit_ref": PRIMARY_CIRCUIT,
        "scientific_hugr_lineage": PRIMARY_HUGR,
        "uploaded_circuit_sha256": PRIMARY_UPLOADED_SHA,
        "predicted_hqc": prediction,
        "confidence_percent": confidence,
        "cost_checker": "H2-1SC",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "cost_only": True,
        "physical_jobs_submitted": 0,
        "real_hqc_spent_by_cost_only_planning": 0,
        "raw_provider_cost_record": {"cost_confidence_response": response, "job_reference": str(getattr(costing_job, "id", costing_job))},
        "package_versions": {name: version(name) for name in ("qnexus", "pytket", "pytket-quantinuum", "guppylang", "hugr", "quantinuum-schemas")},
        "gate_basis": {
            "discovery_25_job_reference": analysis["job_reference"],
            "unique_anchor_novel_r5": analysis["unique_anchor_novel_r5"],
            "unique_anchor_novel_r10": analysis["unique_anchor_novel_r10"],
            "GQ_K100_r5": analysis["fixed_budget_metrics"]["r5"]["GQ_K100_r5"],
            "deltaGbest_Eh": analysis["fixed_budget_metrics"]["r5"]["deltaGbest_Eh"],
        },
    }
    OUT.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload))


if __name__ == "__main__":
    main()
