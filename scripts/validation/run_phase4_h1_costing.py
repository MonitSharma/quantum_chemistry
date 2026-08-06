"""Fresh 10-shot cost-only estimate for the frozen H1 smoke HUGR."""
from __future__ import annotations
import hashlib, importlib.metadata, json, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/'results/budget_sqd_2fe2s/physical_phase4'
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.compile_helios_metrics import _compile_guppy, _package_bytes
def ver(n):
    try:return importlib.metadata.version(n)
    except importlib.metadata.PackageNotFoundError:return 'unavailable'
def main():
    manifest=json.loads((OUT/'program_manifest.json').read_text()); p=next(x for x in manifest['programs'] if x['candidate_id']=='generation_2_hybrid_angle_3')
    source_path=ROOT/p['source_path']; source=source_path.read_text(encoding='utf-8'); package=_compile_guppy(source,source_path); raw,serialization=_package_bytes(package); hugr=hashlib.sha256(raw).hexdigest()
    expected='82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b'
    if hugr!=expected or p['hugr_sha256']!=expected: raise RuntimeError(f'frozen HUGR mismatch: {hugr}')
    import qnexus as qnx
    project=qnx.projects.get_or_create(name='budget-sqd-2fe2s-physical-phase4-costing'); qnx.context.set_active_project(project)
    ref=qnx.hugr.upload(hugr_package=package,name='phase4-generation-2-h1-smoke',project=project)
    timestamp=datetime.now(timezone.utc).isoformat(); response=qnx.hugr.cost_confidence(programs=[ref],n_shots=[10],project=project,system_name='Helios-1'); prediction,confidence=map(float,response[0])
    ref_id=str(getattr(ref,'id',ref)); response_dict={'repr':repr(response),'type':type(response).__name__}
    record={'candidate_id':'generation_2_hybrid_angle_3','variant_id':'generation_2_hybrid_angle_3','purpose':'physical_smoke','physical_target':'Helios-1','costing_system_label':'Helios-1SC','nexus_api_system_name':'Helios-1','shots':10,'status':'fresh','predicted_hqc':prediction,'confidence_percent':confidence,'timestamp_utc':timestamp,'hugr_reference':ref_id,'nexus_costing_job_reference':getattr(response,'id',None),'costing_response':response_dict,'hugr_sha256':hugr,'source_sha256':p['source_sha256'],'parameter_sha256':p['parameter_sha256'],'serialization':serialization,'package_versions':{n:ver(n) for n in ('qnexus','guppylang','hugr','quantinuum-schemas')}}
    payload={'schema_version':2,'campaign':'budget_sqd_2fe2s_physical_phase4','physical_target':'Helios-1','physical_jobs_submitted':0,'costing_job_reference_note':'cost_confidence returned a direct response without a separate job id when nexus_costing_job_reference is null','raw_cost_estimates':[record]}
    (OUT/'costing/helios_1sc_cost_estimates.json').write_text(json.dumps(payload,indent=2,default=str)+'\n'); (OUT/'costing/HELIOS_1SC_COST_REPORT.md').write_text(f'# Helios-1SC 10-shot cost-only report\n\nFresh cost-only estimate for frozen HUGR `{hugr}`:\n\n- Physical target: `Helios-1`\n- Requested shots: `10`\n- Predicted HQC: **{prediction}**\n- Confidence: **{confidence}%**\n- HUGR reference: `{ref_id}`\n- Nexus costing-job reference: `{getattr(response,"id",None)}`\n- Physical jobs submitted: **0**\n- Timestamp: `{timestamp}`\n\nThe Nexus API exposes this direct cost response through `system_name="Helios-1"`; the syntax-checker label is Helios-1SC. No execution API was called.\n')
    auth=json.loads((OUT/'authorization/physical_campaign_authorization.json').read_text()); auth.update({'physical_target':'Helios-1','authorization_stage':'H1_SMOKE_ONLY','authorized_shots':[10],'maximum_jobs':1,'physical_execution_allowed':True,'cost_gate':'PASS_FRESH_10_SHOT_COST','fresh_10_shot_cost':prediction,'fresh_10_shot_confidence_percent':confidence,'fresh_10_shot_costing_record':'costing/helios_1sc_cost_estimates.json','physical_jobs_submitted':0}); (OUT/'authorization/physical_campaign_authorization.json').write_text(json.dumps(auth,indent=2)+'\n')
    budget=json.loads((OUT/'authorization/physical_campaign_budget.json').read_text()); budget.update({'physical_target':'Helios-1','authorization_stage':'H1_SMOKE_ONLY','authorized_shots':[10],'maximum_jobs':1,'fresh_cost_required_for_next_job':False,'fresh_10_shot_cost':prediction,'gate':'PASS_FRESH_10_SHOT_COST'}); (OUT/'authorization/physical_campaign_budget.json').write_text(json.dumps(budget,indent=2)+'\n')
    print(json.dumps({'status':'fresh_cost_recorded','predicted_hqc':prediction,'confidence_percent':confidence,'physical_jobs_submitted':0,'hugr_sha256':hugr}))
if __name__=='__main__':main()
