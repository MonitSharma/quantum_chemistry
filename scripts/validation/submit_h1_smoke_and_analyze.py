"""Submit and analyze exactly one authorized 10-shot Helios-1 H1 smoke job."""
from __future__ import annotations
import hashlib, json, sys, time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/'results/budget_sqd_2fe2s/physical_phase4'
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.compile_helios_metrics import _compile_guppy, _package_bytes
from chemistry.budget_sqd.determinants import Determinant
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    auth=json.loads((OUT/'authorization/physical_campaign_authorization.json').read_text())
    if auth.get('physical_execution_allowed') is not True or auth.get('authorization_stage')!='H1_SMOKE_ONLY' or auth.get('authorized_shots')!=[10] or auth.get('maximum_jobs')!=1 or auth.get('fresh_10_shot_cost') is None: raise RuntimeError('H1 authorization gate is not satisfied')
    if auth.get('physical_jobs_submitted',0)!=0: raise RuntimeError('a physical job is already recorded')
    manifest=json.loads((OUT/'program_manifest.json').read_text()); p=next(x for x in manifest['programs'] if x['candidate_id']=='generation_2_hybrid_angle_3'); source_path=ROOT/p['source_path']; package=_compile_guppy(source_path.read_text(encoding='utf-8'),source_path); raw,serialization=_package_bytes(package); hugr=hashlib.sha256(raw).hexdigest()
    expected='82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b'
    if hugr!=expected: raise RuntimeError(f'frozen HUGR mismatch: {hugr}')
    import qnexus as qnx
    project=qnx.projects.get_or_create(name='budget-sqd-2fe2s-physical-phase4'); qnx.context.set_active_project(project)
    ref=qnx.hugr.upload(hugr_package=package,name='phase4-generation-2-h1-smoke',project=project)
    backend=qnx.models.HeliosConfig(system_name='Helios-1')
    submitted=datetime.now(timezone.utc).isoformat(); job=qnx.start_execute_job(programs=[ref],n_shots=[10],n_qubits=[40],backend_config=backend,name='budget-sqd-phase4-H1-physical-smoke',description='BUDGET-SQD H1 physical smoke; exactly 10 shots; no batch',project=project,max_cost=[10])
    job_ref=str(getattr(job,'id',job)); job_dir=OUT/'jobs'/'H1'; job_dir.mkdir(parents=True,exist_ok=True); (job_dir/'submission.json').write_text(json.dumps({'stage':'H1_physical_smoke','candidate_id':'generation_2_hybrid_angle_3','shots':10,'target':'Helios-1','job_reference':job_ref,'hugr_reference':str(getattr(ref,'id',ref)),'hugr_sha256':hugr,'submitted_utc':submitted,'max_cost_hqc':10},indent=2)+'\n')
    qnx.jobs.wait_for(job); status=qnx.jobs.status(job); result=qnx.jobs.results(job)[0].download_result(); downloaded=datetime.now(timezone.utc).isoformat()
    raw_payload={'repr':repr(result),'results':[getattr(item,'entries',str(item)) for item in getattr(result,'results',[])]}; raw_bytes=json.dumps(raw_payload,sort_keys=True,default=str).encode(); (job_dir/'raw_result.json').write_bytes(raw_bytes)
    rows=[]
    for shot in getattr(result,'results',result):
        entries=dict(shot.entries); rows.append([int(entries.get(f'q{i:02d}',0)) for i in range(40)])
    samples=np.asarray(rows,dtype=np.uint8); np.savez_compressed(job_dir/'samples.npz',samples=samples)
    dets=[Determinant.from_bool_array(np.asarray(row,dtype=bool)) for row in samples]; valid=[d for d in dets if d.is_valid(15,15)]; hf=Determinant((1<<15)-1,(1<<15)-1); unique=set(valid); counts={f'{d.alpha}:{d.beta}':sum(x==d for x in valid) for d in unique}; actual=float(getattr(status,'cost',0.0) or 0.0); provider_status=str(getattr(status,'status',status)); analysis={'schema_version':1,'stage':'H1_physical_smoke','candidate_id':'generation_2_hybrid_angle_3','target':'Helios-1','job_reference':job_ref,'hugr_reference':str(getattr(ref,'id',ref)),'hugr_sha256':hugr,'requested_shots':10,'returned_shots':int(len(samples)),'bits_per_shot':int(samples.shape[1]) if samples.ndim==2 and len(samples) else 0,'alpha_beta_layout':'q00..q19 alpha, q20..q39 beta; decoder Determinant.from_bool_array','particle_valid_shots':len(valid),'particle_invalid_shots':len(dets)-len(valid),'particle_validity':len(valid)/len(dets) if dets else 0.0,'unique_valid_determinants':len(unique),'unique_invalid_determinants':len(set(dets)-unique),'hf_exact_recovery_count':sum(d==hf for d in dets),'hf_exact_recovery_rate':sum(d==hf for d in dets)/len(dets) if dets else 0.0,'valid_determinant_frequencies':counts,'actual_hqc':actual,'provider_status':provider_status,'raw_result_sha256':sha(job_dir/'raw_result.json'),'sample_sha256':sha(job_dir/'samples.npz'),'submitted_utc':submitted,'downloaded_utc':downloaded,'decoding_reproducible':samples.ndim==2 and samples.shape[1]==40,'physical_jobs_submitted':1}
    (OUT/'decoded'/'h1_decoding_audit.json').write_text(json.dumps(analysis,indent=2)+'\n'); (OUT/'statistics'/'h1_smoke_result.json').write_text(json.dumps(analysis,indent=2)+'\n')
    auth.update({'authorization_stage':'H1_SMOKE_COMPLETED','physical_execution_allowed':False,'physical_jobs_submitted':1,'h1_job_reference':job_ref,'h1_actual_hqc':actual}); (OUT/'authorization/physical_campaign_authorization.json').write_text(json.dumps(auth,indent=2)+'\n')
    print(json.dumps({'status':'H1_ANALYZED','job_reference':job_ref,'returned_shots':len(samples),'particle_validity':analysis['particle_validity'],'actual_hqc':actual,'provider_status':provider_status}))
if __name__=='__main__': main()
