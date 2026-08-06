"""Recover and analyze the already-submitted H1 smoke job; never submits."""
from __future__ import annotations
import hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/'results/budget_sqd_2fe2s/physical_phase4'; sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.determinants import Determinant
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main(job_id):
    auth=json.loads((OUT/'authorization/physical_campaign_authorization.json').read_text());
    if auth.get('h1_job_reference') not in (None,job_id): raise RuntimeError('job id does not match authorization')
    import qnexus as qnx
    job=qnx.jobs.get(id=job_id); status=qnx.jobs.status(job)
    terminal={"COMPLETED","ERROR","CANCELLED","FAILED","JobStatusEnum.COMPLETED","JobStatusEnum.ERROR","JobStatusEnum.CANCELLED","JobStatusEnum.FAILED"}
    status_name=str(getattr(status,'status',status))
    if status_name not in terminal:
        print(json.dumps({'status':'H1_NOT_TERMINAL','job_reference':job_id,'provider_status':status_name,'actual_hqc':float(getattr(status,'cost',0.0) or 0.0)})); return
    result=qnx.jobs.results(job)[0].download_result(); downloaded=datetime.now(timezone.utc).isoformat()
    job_dir=OUT/'jobs'/'H1'; raw_payload={'repr':repr(result),'results':[getattr(item,'entries',str(item)) for item in getattr(result,'results',[])]}; (job_dir/'raw_result.json').write_bytes(json.dumps(raw_payload,sort_keys=True,default=str).encode())
    rows=[]
    for shot in getattr(result,'results',result):
        entries=dict(shot.entries); rows.append([int(entries.get(f'q{i:02d}',0)) for i in range(40)])
    samples=np.asarray(rows,dtype=np.uint8); np.savez_compressed(job_dir/'samples.npz',samples=samples); dets=[Determinant.from_bool_array(np.asarray(row,dtype=bool)) for row in samples]; valid=[d for d in dets if d.is_valid(15,15)]; unique=set(valid); hf=Determinant((1<<15)-1,(1<<15)-1); counts={f'{d.alpha}:{d.beta}':sum(x==d for x in valid) for d in unique}; actual=float(getattr(status,'cost',0.0) or 0.0)
    analysis={'schema_version':1,'stage':'H1_physical_smoke','candidate_id':'generation_2_hybrid_angle_3','target':'Helios-1','job_reference':job_id,'hugr_sha256':'82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b','requested_shots':10,'returned_shots':int(len(samples)),'bits_per_shot':int(samples.shape[1]) if samples.ndim==2 and len(samples) else 0,'alpha_beta_layout':'q00..q19 alpha, q20..q39 beta; decoder Determinant.from_bool_array','particle_valid_shots':len(valid),'particle_invalid_shots':len(dets)-len(valid),'particle_validity':len(valid)/len(dets) if dets else 0.0,'unique_valid_determinants':len(unique),'unique_invalid_determinants':len(set(dets)-unique),'hf_exact_recovery_count':sum(d==hf for d in dets),'hf_exact_recovery_rate':sum(d==hf for d in dets)/len(dets) if dets else 0.0,'valid_determinant_frequencies':counts,'actual_hqc':actual,'provider_status':str(getattr(status,'status',status)),'raw_result_sha256':sha(job_dir/'raw_result.json'),'sample_sha256':sha(job_dir/'samples.npz'),'downloaded_utc':downloaded,'decoding_reproducible':samples.ndim==2 and samples.shape[1]==40,'physical_jobs_submitted':1}
    (OUT/'decoded'/'h1_decoding_audit.json').write_text(json.dumps(analysis,indent=2)+'\n'); (OUT/'statistics'/'h1_smoke_result.json').write_text(json.dumps(analysis,indent=2)+'\n'); (job_dir/'analysis.json').write_text(json.dumps(analysis,indent=2)+'\n')
    auth.update({'authorization_stage':'H1_SMOKE_COMPLETED','physical_execution_allowed':False,'physical_jobs_submitted':1,'h1_job_reference':job_id,'h1_actual_hqc':actual}); (OUT/'authorization/physical_campaign_authorization.json').write_text(json.dumps(auth,indent=2)+'\n')
    print(json.dumps({'status':'H1_ANALYZED','job_reference':job_id,'returned_shots':len(samples),'particle_validity':analysis['particle_validity'],'actual_hqc':actual,'provider_status':analysis['provider_status']}))
if __name__=='__main__':
    if len(sys.argv)!=2: raise SystemExit('usage: recover_h1_smoke.py JOB_ID')
    main(sys.argv[1])
