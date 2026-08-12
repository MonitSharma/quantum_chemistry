"""Fresh H2-1SC cost-only estimates for the prospective v3 campaign.

This script may upload/cost HUGRs through Nexus, but it never calls an execute
endpoint and therefore submits zero physical jobs.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2" / "v3"
PRIMARY_HUGR = "82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.compile_helios_metrics import _compile_guppy, _package_bytes  # noqa: E402


def version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "unavailable"


def cost(qnx, project, package, label):
    ref = qnx.hugr.upload(hugr_package=package, name=f"budget-sqd-v3-{label}", project=project)
    response = qnx.hugr.cost_confidence(programs=[ref], n_shots=[50], project=project, system_name="Helios-1")
    prediction, confidence = map(float, response[0])
    if prediction <= 0:
        raise RuntimeError(f"non-positive cost estimate for {label}: {response!r}")
    return {
        "label": label,
        "device_cost_checker": "Helios-1SC",
        "nexus_api_system_name": "Helios-1",
        "target_if_executed": "H2-1",
        "shots": 50,
        "predicted_hqc": prediction,
        "confidence_percent": confidence,
        "hugr_reference": str(getattr(ref, "id", ref)),
        "raw_cost_confidence_response": response,
        "fresh": True,
        "cost_only": True,
        "physical_jobs_submitted": 0,
        "real_hqc_spent": 0.0,
    }


def main():
    primary_path = ROOT / "results/budget_sqd_2fe2s/physical_phase4/programs/primary/generation_2_hybrid_angle_3.py"
    near_zero_path = ROOT / "results/budget_sqd_2fe2s/physical_phase4/programs/near_zero_control/phase4_control_near_zero.py"
    primary_package = _compile_guppy(primary_path.read_text(encoding="utf-8"), primary_path)
    primary_raw, primary_serialization = _package_bytes(primary_package)
    primary_hash = hashlib.sha256(primary_raw).hexdigest()
    if primary_hash != PRIMARY_HUGR:
        raise RuntimeError(f"primary HUGR mismatch: {primary_hash} != {PRIMARY_HUGR}")
    near_zero_package = _compile_guppy(near_zero_path.read_text(encoding="utf-8"), near_zero_path)
    near_zero_raw, near_zero_serialization = _package_bytes(near_zero_package)
    project_name = "budget-sqd-2fe2s-physical-h2-v3-costing"
    import qnexus as qnx
    project = qnx.projects.get_or_create(name=project_name)
    qnx.context.set_active_project(project)
    rows = [cost(qnx, project, primary_package, "primary_50"), cost(qnx, project, near_zero_package, "near_zero_50")]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    timestamp = datetime.now(timezone.utc).isoformat()
    for row in rows:
        row.update({
            "candidate": "generation_2_hybrid_angle_3" if row["label"] == "primary_50" else "matched_depth_near_zero",
            "scientific_hugr_sha256": primary_hash if row["label"] == "primary_50" else hashlib.sha256(near_zero_raw).hexdigest(),
            "hugr_serialization": primary_serialization if row["label"] == "primary_50" else near_zero_serialization,
            "timestamp_utc": timestamp,
            "git_commit": commit,
            "package_versions": {name: version(name) for name in ("qnexus", "guppylang", "hugr", "quantinuum-schemas", "pytket-quantinuum")},
        })
        filename = f"cost_{row['label']}_{timestamp.replace(':', '').replace('+00:00', 'Z')}.json"
        (OUT / "costing").mkdir(parents=True, exist_ok=True)
        (OUT / "costing" / filename).write_text(json.dumps(row, indent=2) + "\n", encoding="utf-8")
    summary = {
        "schema_version": 1,
        "protocol_id": "h2-physical-transfer-v3-r5-confirmation",
        "costing_status": "FRESH_50_SHOT_COSTS_CAPTURED",
        "cost_checker": "Helios-1SC",
        "nexus_api_system_name": "Helios-1",
        "physical_target": "H2-1",
        "primary_hugr_sha256": primary_hash,
        "primary_hugr_expected": PRIMARY_HUGR,
        "rows": rows,
        "physical_jobs_submitted": 0,
        "real_hqc_spent": 0.0,
        "timestamp_utc": timestamp,
        "git_commit": commit,
        "package_versions": {name: version(name) for name in ("qnexus", "guppylang", "hugr", "quantinuum-schemas", "pytket-quantinuum")},
    }
    (OUT / "costing" / "v3_cost_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (OUT / "costing" / "V3_COST_REPORT.md").write_text("# H2-1 v3 fresh cost-only report\n\nNo physical execution job was submitted. The exact 50-shot frozen primary and matched-depth near-zero control were costed through the Helios-1SC syntax checker.\n\n" + "\n".join(f"- `{row['label']}`: **{row['predicted_hqc']:.6g} HQC**, confidence {row['confidence_percent']:.3g}%" for row in rows) + "\n\nPhysical jobs submitted: **0**. Real HQC spent: **0**.\n", encoding="utf-8")
    ledger_path = OUT / "hqc_ledger.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    ledger["cost_estimates"] = [
        {"protocol": "h2-physical-transfer-v3-r5-confirmation", "label": row["label"], "device": "H2-1SC", "shots": 50, "fresh": True, "predicted_hqc": row["predicted_hqc"], "confidence_percent": row["confidence_percent"], "hugr_sha256": row["scientific_hugr_sha256"], "cost_record": f"v3_cost_summary.json#{row['label']}"}
        for row in rows
    ]
    ledger_path.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"primary_hqc": rows[0]["predicted_hqc"], "near_zero_hqc": rows[1]["predicted_hqc"], "physical_jobs_submitted": 0}))


if __name__ == "__main__":
    main()
