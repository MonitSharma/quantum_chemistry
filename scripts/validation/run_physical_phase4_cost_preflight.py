"""Helios-1SC cost-only preflight for the gated physical phase-four campaign."""
from __future__ import annotations
import csv, importlib.metadata, json, math, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "budget_sqd_2fe2s" / "physical_phase4"
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.compile_helios_metrics import _compile_guppy, _package_bytes

def version(name):
    try: return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError: return "unavailable"

def main():
    manifest=json.loads((OUT/"program_manifest.json").read_text(encoding="utf-8"))
    import qnexus as qnx
    project=qnx.projects.get_or_create(name="budget-sqd-2fe2s-physical-phase4-costing")
    qnx.context.set_active_project(project)
    raw=[]; estimates=[]
    for program in manifest["programs"]:
        source_path=ROOT/program["source_path"]
        source=source_path.read_text(encoding="utf-8")
        package=_compile_guppy(source, source_path)
        raw_bytes, serialization=_package_bytes(package)
        if __import__("hashlib").sha256(raw_bytes).hexdigest()!=program["hugr_sha256"]:
            raise RuntimeError(f"HUGR hash mismatch for {program['candidate_id']}")
        ref=qnx.hugr.upload(hugr_package=package,name=f"phase4-{program['candidate_id']}",project=project)
        for shots in program["shots_allowed"]:
            started=datetime.now(timezone.utc).isoformat()
            try:
                # Nexus exposes this syntax-checker costing endpoint as Helios-1;
                # the returned campaign artifact labels it Helios-1SC.
                response=qnx.hugr.cost_confidence(programs=[ref],n_shots=[shots],project=project,system_name="Helios-1")
                prediction,confidence=map(float,response[0])
                row={"candidate_id":program["candidate_id"],"variant_id":program["variant_id"],"purpose":program["purpose"],"shots":shots,"status":"ok","predicted_hqc":prediction,"confidence_percent":confidence,"recommended_job_max_hqc":math.ceil(1.10*prediction),"costing_label":"Helios-1SC","nexus_api_system_name":"Helios-1","nexus_reference":str(getattr(ref,"id",ref)),"raw_response_repr":repr(response),"timestamp_utc":started}
                estimates.append(row)
            except Exception as exc:
                row={"candidate_id":program["candidate_id"],"variant_id":program["variant_id"],"purpose":program["purpose"],"shots":shots,"status":"unavailable","error":f"{type(exc).__name__}: {exc}","costing_label":"Helios-1SC","nexus_api_system_name":"Helios-1","nexus_reference":str(getattr(ref,"id",ref)),"timestamp_utc":started}
            raw.append(row)
    required=[("phase4_control_hf_measurement",100),("phase4_control_near_zero",100)]+[("generation_2_hybrid_angle_3",100)]*5
    def find(cid, shots):
        return next((r for r in estimates if r["candidate_id"]==cid and r["shots"]==shots), None)
    recommended=[find(cid,shots) for cid,shots in [("generation_2_hybrid_angle_3",10),("generation_2_hybrid_angle_3",25)]+required]
    recommended=[r for r in recommended if r is not None]
    recommended_total=sum(r["predicted_hqc"] for r in recommended)
    optional=[r for r in estimates if r["purpose"]=="optional_attribution_control" and r["shots"]==100]
    payload={"schema_version":1,"campaign":"budget_sqd_2fe2s_physical_phase4","target_costing_system":"Helios-1SC","project":{"name":"budget-sqd-2fe2s-physical-phase4-costing","id":str(getattr(project,"id",""))},"physical_jobs_submitted":0,"program_hashes":{p["candidate_id"]:{k:p[k] for k in ("source_sha256","parameter_sha256","mapping_sha256","hugr_sha256")} for p in manifest["programs"]},"package_versions":{n:version(n) for n in ("qnexus","guppylang","hugr","quantinuum-schemas")},"raw_cost_estimates":raw,"required_stage_jobs":required,"recommended_campaign_hqc":recommended_total,"optional_control_100_shot_hqc":sum(r["predicted_hqc"] for r in optional),"preferred_hqc":280,"hard_cap_hqc":350,"per_job_hard_cap_hqc":45,"allow_200_shot_jobs":False,"allow_physical_angle_optimization":False,"max_primary_100_shot_jobs":5,"max_provider_retries":3,"gate":"PASS" if len(estimates)==len(raw) and recommended_total<=280 and recommended_total+sum(r["predicted_hqc"] for r in optional)<=350 and all(r["recommended_job_max_hqc"]<=45 for r in estimates if r["shots"]<=100) else "REVISE_CAMPAIGN_DUE_TO_COST"}
    (OUT/"costing"/"helios_1sc_cost_estimates.json").write_text(json.dumps(payload,indent=2)+"\n",encoding="utf-8")
    with (OUT/"costing"/"helios_1sc_cost_estimates.csv").open("w",newline="",encoding="utf-8") as handle:
        fields=sorted({k for row in raw for k in row}); writer=csv.DictWriter(handle,fieldnames=fields); writer.writeheader(); writer.writerows(raw)
    authorization={"campaign":"budget_sqd_2fe2s_physical_phase4","preferred_hqc":280,"hard_cap_hqc":350,"per_job_hard_cap_hqc":45,"allow_200_shot_jobs":False,"allow_physical_angle_optimization":False,"max_primary_100_shot_jobs":5,"max_provider_retries":3,"physical_execution_allowed":False,"cost_gate":payload["gate"],"physical_jobs_submitted":0,"source_manifest":"physical_phase4/program_manifest.json","frozen_hashes":"physical_phase4/frozen_hashes.json"}
    (OUT/"authorization"/"physical_campaign_authorization.json").write_text(json.dumps(authorization,indent=2)+"\n",encoding="utf-8")
    budget={"schema_version":1,"campaign":authorization["campaign"],"expected_physical_cost_range_hqc":[245,280],"preferred_hqc":280,"hard_cap_hqc":350,"recommended_campaign_hqc":recommended_total,"optional_control_reserve_hqc":sum(r["predicted_hqc"] for r in optional),"no_200_shot_physical_jobs_initially":True,"physical_jobs_submitted":0,"gate":payload["gate"]}
    (OUT/"authorization"/"physical_campaign_budget.json").write_text(json.dumps(budget,indent=2)+"\n",encoding="utf-8")
    report="# Helios-1SC cost-only report\n\nNo physical job was submitted. No execution API was called.\n\n"+f"Recommended staged campaign cost: **{recommended_total:.2f} HQC**. Hard cap: **350 HQC**. Optional 100-shot controls: **{sum(r['predicted_hqc'] for r in optional):.2f} HQC**. Gate: **{payload['gate']}**.\n\nCost estimates and raw response representations are preserved in `helios_1sc_cost_estimates.json`.\n"
    (OUT/"costing"/"HELIOS_1SC_COST_REPORT.md").write_text(report,encoding="utf-8")
    print(json.dumps({"gate":payload["gate"],"recommended_hqc":recommended_total,"optional_hqc":sum(r["predicted_hqc"] for r in optional),"physical_jobs_submitted":0}))

if __name__=="__main__": main()
