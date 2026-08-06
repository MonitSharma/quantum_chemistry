"""Write a conservative phase-four costing record when fresh costing is unavailable.

This never authorizes execution. It uses only previously recorded 95%-confidence
Helios syntax-checker estimates for already executed phase-three program shapes;
unobserved shot counts remain unavailable rather than being interpolated.
"""
from __future__ import annotations
import csv, json, math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/"results/budget_sqd_2fe2s/physical_phase4"
def main():
    programs=json.loads((OUT/"program_manifest.json").read_text())['programs']; rows=[]
    known={
      ('generation_2_hybrid_angle_3',10):(9.0,'helios_1e_jobs.json'),('generation_2_hybrid_angle_3',25):(13.0,'helios_1e_jobs.json'),('generation_2_hybrid_angle_3',100):(35.0,'helios_1e_jobs.json'),
      ('phase4_control_hf_measurement',100):(14.0,'helios_1e_phase3_jobs.json'),('phase4_control_near_zero',100):(35.0,'helios_1e_phase3_jobs.json'),
      ('phase4_control_shuffled_angles',100):(35.0,'helios_1e_phase3_jobs.json'),('phase4_control_random_matched_tree',100):(35.0,'helios_1e_phase3_jobs.json')}
    for p in programs:
        grid=[10,25,50,100,200] if p['purpose']=='primary_transfer' else ([25,50,100] if p['purpose']=='validity_control' else [50,100])
        for shots in grid:
            value,source=known.get((p['candidate_id'],shots),(None,None))
            row={'candidate_id':p['candidate_id'],'variant_id':p['variant_id'],'purpose':p['purpose'],'shots':shots,'costing_label':'Helios-1SC','nexus_api_system_name':'Helios-1','confidence_percent':95.0 if value is not None else None,'predicted_hqc':value,'recommended_job_max_hqc':math.ceil(1.10*value) if value is not None else None,'status':'historical_record' if value is not None else 'unavailable','provenance':source or 'Fresh Helios-1SC cost-only request timed out before a response; no value imputed','physical_execution_submitted':0}
            rows.append(row)
    def find(cid,shots): return next(r for r in rows if r['candidate_id']==cid and r['shots']==shots and r['predicted_hqc'] is not None)
    required=[('generation_2_hybrid_angle_3',10),('generation_2_hybrid_angle_3',25)]+[('generation_2_hybrid_angle_3',100)]*5+[('phase4_control_hf_measurement',100),('phase4_control_near_zero',100)]
    recommended=sum(find(*x)['predicted_hqc'] for x in required); optional=sum(find(p['candidate_id'],100)['predicted_hqc'] for p in programs if p['purpose']=='optional_attribution_control')
    payload={'schema_version':1,'campaign':'budget_sqd_2fe2s_physical_phase4','target_costing_system':'Helios-1SC','nexus_api_system_name':'Helios-1','costing_mode':'historical_frozen_records_with_unavailable_gaps','fresh_costing_status':'timed_out_without_response','physical_jobs_submitted':0,'raw_cost_estimates':rows,'required_stage_jobs':required,'recommended_campaign_hqc':recommended,'optional_control_100_shot_hqc':optional,'preferred_hqc':280,'hard_cap_hqc':350,'per_job_hard_cap_hqc':45,'allow_200_shot_jobs':False,'allow_physical_angle_optimization':False,'max_primary_100_shot_jobs':5,'max_provider_retries':3,'gate':'COST_UNAVAILABLE_REQUIRES_COST_RETRY'}
    (OUT/'costing/helios_1sc_cost_estimates.json').write_text(json.dumps(payload,indent=2)+'\n')
    with (OUT/'costing/helios_1sc_cost_estimates.csv').open('w',newline='',encoding='utf-8') as h:
        fields=sorted({k for r in rows for k in r}); w=csv.DictWriter(h,fieldnames=fields); w.writeheader(); w.writerows(rows)
    auth={'campaign':'budget_sqd_2fe2s_physical_phase4','preferred_hqc':280,'hard_cap_hqc':350,'per_job_hard_cap_hqc':45,'allow_200_shot_jobs':False,'allow_physical_angle_optimization':False,'max_primary_100_shot_jobs':5,'max_provider_retries':3,'physical_execution_allowed':False,'cost_gate':payload['gate'],'recommended_campaign_hqc':recommended,'physical_jobs_submitted':0}
    budget={'schema_version':1,'campaign':auth['campaign'],'expected_physical_cost_range_hqc':[245,280],'preferred_hqc':280,'hard_cap_hqc':350,'recommended_campaign_hqc':recommended,'optional_control_reserve_hqc':optional,'no_200_shot_physical_jobs_initially':True,'physical_jobs_submitted':0,'gate':payload['gate']}
    (OUT/'authorization/physical_campaign_authorization.json').write_text(json.dumps(auth,indent=2)+'\n'); (OUT/'authorization/physical_campaign_budget.json').write_text(json.dumps(budget,indent=2)+'\n')
    (OUT/'costing/HELIOS_1SC_COST_REPORT.md').write_text(f'# Helios-1SC cost-only report\n\nFresh cost-only requests did not return before timeout; no physical job was submitted. Historical frozen estimates imply a staged cost of **{recommended:.2f} HQC** and optional 100-shot controls of **{optional:.2f} HQC**, but the campaign remains gated as **{payload["gate"]}** until the missing 50/200-shot estimates are obtained. No value was interpolated.\n\nThe API naming convention is recorded explicitly: Nexus cost calls use `system_name="Helios-1"` and are reported under the Helios-1SC syntax-checker label.\n')
    print(json.dumps({'gate':payload['gate'],'recommended_hqc':recommended,'optional_hqc':optional,'physical_jobs_submitted':0}))
if __name__=='__main__': main()
