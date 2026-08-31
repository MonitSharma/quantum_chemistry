"""Explicit phase-three Helios-1E emulator runner for ablations and controls."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.build_circuit_pool import CircuitCandidate
from chemistry.budget_sqd.compile_helios_metrics import _compile_guppy, _package_bytes, _source_for_candidate
from chemistry.budget_sqd.phase3_protocol import HARD_CAP_HQC, MIN_CONFIDENCE, PER_JOB_HARD_CAP_HQC, TARGET, identity, load_authorization, validate_cost, verify_ancestry
from scripts.validation.run_helios_1e_campaign import _helios_config, _rows_from_qsys

OUT = ROOT / "results" / "budget_sqd_2fe2s"
LEDGER_PATH = OUT / "emulator_budget_ledger_phase3.json"
RAW = OUT / "helios_1e_phase3_raw_samples"


def _candidate(candidate_id):
    paths = [OUT / "phase3_candidate_manifest.json", OUT / "circuit_ablation_manifest_v2.json", OUT / "circuit_generations.json"]
    for path in paths:
        if not path.is_file(): continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = payload.get("candidates", [])
        for row in rows:
            if row.get("candidate_id") == candidate_id:
                return CircuitCandidate(**{key: row[key] for key in CircuitCandidate.__dataclass_fields__})
    raise RuntimeError(f"phase-three candidate is not present: {candidate_id}")


def _load_ledger(auth):
    if LEDGER_PATH.is_file(): return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    return {"schema_version": 1, "target": TARGET, "authorization_file": str(Path("docs/operations/approvals/ALLOW_FE2S2_HELIOS_1E_PHASE3.json")),
            "phase2_completion_commit": auth["phase2_completion_commit"], "preferred_additional_spend_hqc": auth["preferred_additional_spend_hqc"],
            "hard_additional_spend_cap_hqc": HARD_CAP_HQC, "per_job_hard_cap_hqc": PER_JOB_HARD_CAP_HQC,
            "minimum_cost_confidence_percent": MIN_CONFIDENCE, "events": [], "jobs": [], "submitted_jobs": 0,
            "physical_jobs_submitted": 0, "cumulative_predicted_hqc": 0.0, "cumulative_actual_hqc": 0.0,
            "created_utc": datetime.now(timezone.utc).isoformat()}


def _save(ledger): LEDGER_PATH.write_text(json.dumps(ledger, indent=2, default=str) + "\n", encoding="utf-8")
def _event(ledger, event): event["timestamp_utc"] = datetime.now(timezone.utc).isoformat(); ledger["events"].append(event); _save(ledger)


def _tests():
    result = subprocess.run([sys.executable, "-m", "pytest", "-q"], capture_output=True, text=True, check=False)
    if result.returncode: raise RuntimeError("phase-three tests failed\n" + result.stdout[-2000:] + result.stderr[-2000:])
    for script in ("scripts/validation/validate_result_package.py", "scripts/validation/validate_phase2_result_package.py", "scripts/validation/validate_fixed_budget_preflight.py", "scripts/validation/validate_phase3_preflight.py"):
        if Path(script).is_file():
            check = subprocess.run([sys.executable, script], capture_output=True, text=True, check=False)
            if check.returncode: raise RuntimeError(f"phase-three preflight failed: {script}\n" + check.stdout[-2000:] + check.stderr[-2000:])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--candidate-id", required=True); ap.add_argument("--purpose", required=True); ap.add_argument("--shots", type=int, required=True); ap.add_argument("--independent-label", required=True); ap.add_argument("--variant-id", default=""); ap.add_argument("--project", default="budget-sqd-2fe2s-phase3-helios-1e"); ap.add_argument("--execute", action="store_true"); args = ap.parse_args()
    auth = load_authorization(); verify_ancestry()
    if not args.execute:
        print(json.dumps({"status": "preflight_only", "target": TARGET, "candidate_id": args.candidate_id})); return 0
    _tests(); candidate = _candidate(args.candidate_id); ledger = _load_ledger(auth)
    job_id = identity(candidate.candidate_id, args.purpose, args.shots, args.independent_label, args.variant_id)
    if any(job.get("job_identity") == job_id for job in ledger["jobs"]): raise RuntimeError("duplicate phase-three job identity")
    import qnexus as qnx
    project = qnx.projects.get_or_create(name=args.project); qnx.context.set_active_project(project)
    source = _source_for_candidate(candidate); source_hash = hashlib.sha256(source.encode()).hexdigest(); source_path = RAW / "generated_programs" / f"{candidate.candidate_id}.py"; source_path.parent.mkdir(parents=True, exist_ok=True); source_path.write_text(source, encoding="utf-8")
    package = _compile_guppy(source, source_path); package_bytes, serialization = _package_bytes(package); hugr_hash = hashlib.sha256(package_bytes).hexdigest(); ref = qnx.hugr.upload(hugr_package=package, name=f"phase3-{candidate.candidate_id}-{args.independent_label}", project=project)
    estimate = qnx.hugr.cost_confidence(programs=[ref], n_shots=[args.shots], project=project, system_name="Helios-1"); prediction, confidence = map(float, estimate[0]); validate_cost(prediction, confidence, ledger["cumulative_predicted_hqc"])
    common = {"event":"cost_query", "job_identity":job_id, "purpose":args.purpose, "candidate_id":candidate.candidate_id, "variant_id":args.variant_id, "independent_label":args.independent_label, "shots":args.shots, "predicted_hqc":prediction, "confidence_percent":confidence, "target":TARGET, "source_sha256":source_hash, "parameter_hash":candidate.parameter_hash, "hugr_sha256":hugr_hash, "hugr_serialization":serialization, "nexus_reference":str(getattr(ref,"id",ref))}; _event(ledger, common)
    max_cost = min(PER_JOB_HARD_CAP_HQC, math.ceil(prediction * 1.15)); job = qnx.start_execute_job(programs=[ref], backend_config=_helios_config(qnx), n_shots=[args.shots], n_qubits=[40], max_cost=[max_cost], project=project, name=f"phase3-{candidate.candidate_id}-{args.independent_label}", description=f"BUDGET-SQD phase-three {args.purpose}; Helios-1E only")
    job_ref = str(getattr(job, "id", job)); ledger["submitted_jobs"] += 1; ledger["cumulative_predicted_hqc"] += prediction; _event(ledger, {**common, "event":"submitted", "nexus_reference":job_ref, "max_cost_hqc":max_cost, "status":"submitted"})
    try:
        qnx.jobs.wait_for(job); result = qnx.jobs.results(job)[0].download_result(); rows = _rows_from_qsys(result); raw_payload = {"repr":repr(result), "results":[getattr(item,"entries",str(item)) for item in getattr(result,"results",[])]}; raw_bytes=json.dumps(raw_payload,sort_keys=True,default=str).encode(); RAW.mkdir(parents=True,exist_ok=True); raw_path=RAW/f"{job_id}_raw_response.json"; raw_path.write_bytes(raw_bytes); sample_path=RAW/f"{job_id}_samples.npz"; np.savez_compressed(sample_path,samples=rows); status=qnx.jobs.status(job); actual=float(getattr(status,"cost",0.0) or 0.0); ledger["cumulative_actual_hqc"] += actual
        job_record={"job_identity":job_id,"target":TARGET,"purpose":args.purpose,"candidate_id":candidate.candidate_id,"variant_id":args.variant_id,"independent_label":args.independent_label,"shots":args.shots,"predicted_hqc":prediction,"confidence_percent":confidence,"actual_hqc":actual,"nexus_reference":job_ref,"source_sha256":source_hash,"parameter_hash":candidate.parameter_hash,"hugr_sha256":hugr_hash,"raw_result_path":str(raw_path.relative_to(ROOT)),"raw_result_sha256":hashlib.sha256(raw_bytes).hexdigest(),"sample_path":str(sample_path.relative_to(ROOT)),"sample_sha256":hashlib.sha256(sample_path.read_bytes()).hexdigest(),"status":"completed","timestamp_utc":datetime.now(timezone.utc).isoformat()}; ledger["jobs"].append(job_record); _event(ledger,{"event":"completed","job_identity":job_id,"nexus_reference":job_ref,"actual_hqc":actual,"raw_result_sha256":job_record["raw_result_sha256"],"sample_sha256":job_record["sample_sha256"]}); print(json.dumps({"status":"completed","job_identity":job_id,"predicted_hqc":prediction,"actual_hqc":actual})); return 0
    except Exception as exc:
        actual=0.0
        try: actual=float(getattr(qnx.jobs.status(job),"cost",0.0) or 0.0)
        except Exception: pass
        ledger["cumulative_actual_hqc"] += actual; ledger["jobs"].append({"job_identity":job_id,"target":TARGET,"purpose":args.purpose,"candidate_id":candidate.candidate_id,"variant_id":args.variant_id,"independent_label":args.independent_label,"shots":args.shots,"predicted_hqc":prediction,"confidence_percent":confidence,"actual_hqc":actual,"nexus_reference":job_ref,"source_sha256":source_hash,"parameter_hash":candidate.parameter_hash,"hugr_sha256":hugr_hash,"status":"failed","provider_error":str(exc),"provider_confirmed_zero_charge":actual == 0.0,"timestamp_utc":datetime.now(timezone.utc).isoformat()}); _event(ledger,{"event":"failed","job_identity":job_id,"nexus_reference":job_ref,"actual_hqc":actual,"provider_error":str(exc),"provider_confirmed_zero_charge":actual == 0.0}); raise


if __name__ == "__main__": raise SystemExit(main())
