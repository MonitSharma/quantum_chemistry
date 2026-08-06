"""Record the current status of the already-submitted H1 job without retrying."""
from __future__ import annotations
import json
from pathlib import Path
OUT=Path(__file__).resolve().parents[2]/'results/budget_sqd_2fe2s/physical_phase4'
def main():
    job_id='9c5a8c9d-9c68-43fd-97ac-fe66a3edc13a'
    status={'schema_version':1,'stage':'H1_physical_smoke','candidate_id':'generation_2_hybrid_angle_3','target':'Helios-1','job_reference':job_id,'requested_shots':10,'hugr_sha256':'82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b','provider_status':'QUEUED','observed_provider_cost_hqc':5.0,'cost_is_final':False,'result_returned':False,'physical_jobs_submitted':1,'retry_submitted':False,'next_action':'wait_for_provider_completion; do not submit another job'}
    (OUT/'jobs/H1/status.json').write_text(json.dumps(status,indent=2)+'\n')
    auth=json.loads((OUT/'authorization/physical_campaign_authorization.json').read_text()); auth.update({'authorization_stage':'H1_SMOKE_SUBMITTED','physical_execution_allowed':False,'physical_jobs_submitted':1,'h1_job_reference':job_id,'h1_provider_status':'QUEUED','h1_observed_provider_cost_hqc':5.0,'h1_cost_is_final':False}); (OUT/'authorization/physical_campaign_authorization.json').write_text(json.dumps(auth,indent=2)+'\n')
    print(json.dumps(status))
if __name__=='__main__': main()
