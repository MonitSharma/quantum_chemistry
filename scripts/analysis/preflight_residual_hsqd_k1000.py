"""Prospective K_C=1000 RC-HSQD preflight; stops before science energy tables."""
from __future__ import annotations
import hashlib,json,os,platform,resource,sys,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.determinants import Determinant,hash_determinant_set
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
from chemistry.budget_sqd.matched_proposal_baselines import generate_asci_proposals
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace,get_process_rss_bytes
from chemistry.budget_sqd.external_residual import evaluate_external_residual
from chemistry.budget_sqd.residual_features import compress_external_residual_profiled
from chemistry.budget_sqd.residual_hsqd_sampler import make_reference_manifest,propose_rc_hsqd,propose_dephased,propose_feature_blind
from chemistry.budget_sqd.matched_feature_proposer import propose_matched_feature_classical,propose_sector_random
from chemistry.budget_sqd.half_space_decoder import decode_half_space,SpinSampleStream

SEEDS=(20261001,20261002,20261003,20261004,20261005,20261006,20261007,20261008,20261009,20261010)
PRIMARY=SEEDS[:3]; REPLICATION=SEEDS[3:]
BUDGETS=(100,250,500,1000); SHOTS=512; PAIR_CAP=20000; TOL=1e-9
OUT=ROOT/'results/residual_hsqd/k1000_v1'

def digest(obj): return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),default=str).encode()).hexdigest()
def write(path,obj):
 path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_suffix(path.suffix+'.tmp'); tmp.write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n'); tmp.replace(path)
def rss_peak():
 x=int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss); return x if sys.platform=='darwin' else x*1024
def dump_stream(p,proposal,seed,core_hash,feature_hash,ref_hash,extra=None):
 a,b=proposal
 ph=digest({'seed':seed,'alpha':a.stream_hash,'beta':b.stream_hash,'core_hash':core_hash,'feature_hash':feature_hash,'reference_manifest_hash':ref_hash,'proposer':a.proposer})
 payload={'seed':seed,'proposer':a.proposer,'proposer_hash':ph,'alpha_stream_hash':a.stream_hash,'beta_stream_hash':b.stream_hash,'core_hash':core_hash,'feature_hash':feature_hash,'reference_manifest_hash':ref_hash,'alpha':list(a.samples),'beta':list(b.samples),'metadata':{k:v for k,v in (extra or {}).items() if k!='specs'},'alpha_seed':a.seed,'beta_seed':b.seed,'alpha_proposer':a.proposer,'beta_proposer':b.proposer,'alpha_metadata':a.metadata,'beta_metadata':b.metadata}
 write(p,payload); return ph

def build_arms(features,core,refs,seed,norb,nelec):
 arms={}; metadata={}
 t=time.perf_counter(); c=time.process_time(); r=propose_sector_random(norb=norb,nelec=nelec,samples_per_spin=SHOTS,seed=seed); arms['sector_random']=(r.alpha,r.beta); metadata['sector_random']={'wall':time.perf_counter()-t,'cpu':time.process_time()-c,'proposer_hash':r.proposer_hash}
 t=time.perf_counter(); c=time.process_time(); r=propose_matched_feature_classical(features,core,samples_per_spin=SHOTS,seed=seed,reference_manifest=refs); arms['feature_spin_swap']=r.alpha,r.beta; metadata['feature_spin_swap']={'wall':time.perf_counter()-t,'cpu':time.process_time()-c,'proposer_hash':r.proposer_hash}
 t=time.perf_counter(); c=time.process_time(); a,b,m=propose_rc_hsqd(features,refs,seed=seed); arms['coherent_rc_hsqd']=a,b; metadata['coherent_rc_hsqd']={'wall':time.perf_counter()-t,'cpu':time.process_time()-c,**m}
 t=time.perf_counter(); c=time.process_time(); a,b=propose_dephased(features,refs,seed=seed); arms['dephased_givens']=a,b; metadata['dephased_givens']={'wall':time.perf_counter()-t,'cpu':time.process_time()-c}
 t=time.perf_counter(); c=time.process_time(); a,b=propose_feature_blind(features,refs,seed=seed); arms['feature_blind']=a,b; metadata['feature_blind']={'wall':time.perf_counter()-t,'cpu':time.process_time()-c}
 return arms,metadata

def main():
 amendment=ROOT/'research/2fe2s/hybrid/RESIDUAL_HSQD_K1000_EXECUTION_PREREGISTRATION_v1_1.json'
 if not amendment.exists(): raise RuntimeError('K1000 execution amendment must be frozen before preflight')
 freeze=json.loads(amendment.read_text())
 if freeze['primary_seeds']!=list(PRIMARY) or freeze['replication_seeds']!=list(REPLICATION): raise RuntimeError('seed panel differs from frozen amendment')
 for f,h in freeze['source_sha256'].items():
  if hashlib.sha256((ROOT/f).read_bytes()).hexdigest()!=h: raise RuntimeError(f'frozen source hash mismatch: {f}')
 OUT.mkdir(parents=True,exist_ok=True); started=time.perf_counter(); stage={}; sys=CanonicalSystem.load(ROOT/'results/fe2s2_classical/fe2s2_40q_rhf_basis.npz')
 if sys.sha256!=freeze['hamiltonian_sha256']: raise RuntimeError('Hamiltonian hash mismatch')
 common=dict(norb=sys.norb,nelec=sys.nelec,h1e=sys.h1e,eri=sys.eri,ecore=sys.ecore)
 t=time.perf_counter(); cpu=time.process_time(); proposal=generate_asci_proposals(**common,k_max=1000,core_size=1000,search_size=500,n_iterations=1,seed=0); asci_wall=time.perf_counter()-t; asci_cpu=time.process_time()-cpu
 if len(proposal.items)<1000: raise RuntimeError(f'ASCI returned only {len(proposal.items)} items')
 t=time.perf_counter(); core=tuple(x.determinant for x in proposal.items[:1000]); core_assembly=time.perf_counter()-t
 if len(core)!=1000 or len(set(core))!=1000: raise RuntimeError('K=1000 core uniqueness/cardinality failure')
 for d in core: d.validate(sys.norb,sys.nelec)
 ch=hash_determinant_set(core); och=ordered_determinant_hash(core)
 t=time.perf_counter(); core_solve=solve_exact_joint_subspace(core,sys.h1e,sys.eri,sys.ecore,sys.nelec,tolerance=TOL); core_s=time.perf_counter()-t
 write(OUT/'core_manifest.json',{'schema_version':1,'method':'fixed_iteration_asci','K_C':1000,'core_size':len(core),'seed':0,'search_size':500,'iterations':1,'asci_runtime_seconds':asci_wall,'asci_cpu_seconds':asci_cpu,'core_assembly_seconds':core_assembly,'core_hash':ch,'ordered_core_hash':och,'determinants':[{'alpha':d.alpha,'beta':d.beta} for d in core],'energy_Eh':core_solve.variational_energy,'solver_runtime_seconds':core_s,'solver_cpu_seconds':core_solve.cpu_time_seconds,'solver_residual_norm':core_solve.residual_norm,'solver_converged':core_solve.converged,'note':'one-iteration ASCI proposal expanded/padded to 1000 and rediagonalized; not claimed converged ASCI'})
 t=time.perf_counter(); ext=evaluate_external_residual(core,core_solve.coefficients,core_solve.variational_energy,sys.h1e,sys.eri,sys.ecore,sys.nelec,projected_residual_norm=core_solve.residual_norm or 0.); ext_s=time.perf_counter()-t; ext_count=ext.external_candidate_count; ext_norm=ext.external_residual_norm
 features,ft=compress_external_residual_profiled(ext,core,norb=sys.norb,nelec=sys.nelec,hamiltonian_hash=sys.sha256); del ext
 write(OUT/'residual_features.json',features.to_dict())
 write(OUT/'feature_timing.json',{'external_residual_construction_seconds':ext_s,'external_candidate_count':ext_count,'external_residual_norm_Eh':ext_norm,**ft,'peak_rss_bytes':rss_peak(),'oracle_access':False})
 write(OUT/'core_manifest.json',json.loads((OUT/'core_manifest.json').read_text())|{'feature_hash':features.feature_hash,'hamiltonian_hash':sys.sha256})
 records=[]; resources=[]; support_stats={}; probe_inputs={}
 for seed in SEEDS:
  refs=make_reference_manifest(core,samples=SHOTS,seed=seed,norb=sys.norb)
  write(OUT/'reference_manifests'/f'{seed}.json',refs.__dict__)
  arms,meta=build_arms(features,core,refs,seed,sys.norb,sys.nelec)
  for name,(a,b) in arms.items():
   outpath=OUT/'proposal_manifests'/str(seed)/f'{name}.json'
   ph=dump_stream(outpath,(a,b),seed,ch,features.feature_hash,refs.manifest_hash,meta[name])
   if name=='coherent_rc_hsqd': write(OUT/'circuit_manifests'/f'{seed}.json',meta[name]['specs'])
   for B in BUDGETS:
    dec=decode_half_space(a,b,core,norb=sys.norb,nelec=sys.nelec,B=B,pair_candidate_cap=PAIR_CAP)
    row={'seed':seed,'panel':'primary' if seed in PRIMARY else 'replication','proposer':name,'proposer_hash':ph,'reference_manifest_hash':refs.manifest_hash,'core_hash':ch,'feature_hash':features.feature_hash,'decoder_hash':dec.decoder_hash,'alpha_samples':dec.alpha_sample_count,'beta_samples':dec.beta_sample_count,'unique_alpha':dec.unique_alpha,'unique_beta':dec.unique_beta,'reference_circuit_count':meta[name].get('reference_circuit_count'),'gates_max':meta[name].get('gates_max'),'gates_mean':meta[name].get('gates_mean'),'sparse_support_max':meta[name].get('support_max'),'sparse_support_mean':meta[name].get('support_mean'),'proposal_runtime_seconds':meta[name]['wall'],'proposal_cpu_seconds':meta[name]['cpu'],'requested_B':B,'returned_B':dec.returned_B,'support_status':dec.status,'pairs_considered':dec.pairs_considered,'pair_candidate_cap':PAIR_CAP,'pairing_runtime_seconds':dec.pairing_runtime_seconds,'screening_runtime_seconds':dec.screening_runtime_seconds,'additions_hash':dec.additions_hash,'peak_rss_bytes':rss_peak()}
    records.append(row)
    if dec.returned_B==B and seed==PRIMARY[0] and name=='coherent_rc_hsqd' and B in (100,500,1000): probe_inputs[B]=list(core)+list(dec.additions)
  resources.append({'seed':seed,'reference_manifest_hash':refs.manifest_hash,'arms':{k:{x:y for x,y in v.items() if x!='specs'} for k,v in meta.items()}})
  write(OUT/'preflight_proposal_summary'/f'{seed}.json',{'seed':seed,'panel':'primary' if seed in PRIMARY else 'replication','records':[x for x in records if x['seed']==seed],'resources':resources[-1]})
 write(OUT/'resource_summary.json',{'machine_memory_bytes':os.sysconf('SC_PHYS_PAGES')*os.sysconf('SC_PAGE_SIZE'),'core_construction':{'asci_wall_seconds':asci_wall,'asci_cpu_seconds':asci_cpu,'core_assembly_seconds':core_assembly,'core_red diagonalization_seconds':core_s},'proposal_resources':resources,'preflight_runtime_seconds':time.perf_counter()-started})
 write(OUT/'preflight_proposals.json',{'records':records,'seed_panels':{'primary':list(PRIMARY),'replication':list(REPLICATION)}})
 # Fixed prospective support probe: first primary seed's coherent decoded sets at B=100/500/1000 -> K=1100/1500/2000.
 solver_probes=[]
 for B,K in ((100,1100),(500,1500),(1000,2000)):
  if B not in probe_inputs: solver_probes.append({'B':B,'basis_size':K,'status':'missing_support'}); continue
  t=time.perf_counter(); cpu=time.process_time(); s=solve_exact_joint_subspace(probe_inputs[B],sys.h1e,sys.eri,sys.ecore,sys.nelec,tolerance=TOL); wall=time.perf_counter()-t
  row={'B':B,'basis_size':s.basis_size,'wall_seconds':wall,'cpu_seconds':time.process_time()-cpu,'peak_rss_bytes':s.peak_rss_bytes,'converged':s.converged,'projected_residual_norm':s.residual_norm,'effective_tolerance':s.effective_eigensolver_tolerance,'dense_limit':500,'matrix_free':s.basis_size>500,'ncv':min(s.basis_size-1,max(40,min(200,s.basis_size//2)))}
  solver_probes.append(row); del s
  if row['peak_rss_bytes']>8*1024**3: break
 write(OUT/'solver_resource_probes.json',solver_probes)
 # Strict, preregistered safety gates.
 groups={}
 for r in records: groups.setdefault((r['proposer'],r['requested_B']),[]).append(r)
 primary_shortfalls=[r for r in records if r['panel']=='primary' and r['returned_B']!=r['requested_B']]
 repeated_rep_shortfalls=[k for k,v in groups.items() if sum(r['panel']=='replication' and r['returned_B']!=r['requested_B'] for r in v)>1]
 enough=[x for x in solver_probes if x.get('converged') and x.get('matrix_free')]
 estimate_total=0.
 if len(enough)==3:
  times={x['basis_size']:x['wall_seconds'] for x in enough}
  # Piecewise linear per budget, multiplied by 10 seeds x 5 methods.
  points=[1000+B for B in BUDGETS]
  vals=np.interp(points,[1100,1500,2000],[times[1100],times[1500],times[2000]])
  estimate_total=float(50*sum(vals))
 total_mem=os.sysconf('SC_PHYS_PAGES')*os.sysconf('SC_PAGE_SIZE')
 mem_ok=max([r['peak_rss_bytes'] for r in records]+[x.get('peak_rss_bytes',0) for x in solver_probes]+[rss_peak()])<8*1024**3
 pass_gate=(not primary_shortfalls and not repeated_rep_shortfalls and len(enough)==3 and mem_ok and estimate_total<12*3600 and core_solve.converged and features.feature_hash and sys.sha256==freeze['hamiltonian_sha256'])
 result={'schema_version':1,'status':'PREFLIGHT_COMPLETE','execution_gate':'PASS' if pass_gate else 'HOLD','gate_reasons':{'primary_support_shortfalls':primary_shortfalls,'repeated_replication_shortfalls':repeated_rep_shortfalls,'all_matrix_free_probes_converged':len(enough)==3,'memory_below_8GiB':mem_ok,'estimated_full_solver_wall_seconds':estimate_total,'estimated_full_solver_wall_under_12h':estimate_total<12*3600,'core_converged':core_solve.converged,'hashes_consistent':True},'K_C':1000,'B':list(BUDGETS),'primary_seeds':list(PRIMARY),'replication_seeds':list(REPLICATION),'core_hash':ch,'feature_hash':features.feature_hash,'hamiltonian_sha256':sys.sha256,'external_candidate_count':ext_count,'external_residual_norm_Eh':ext_norm,'feature_timing':ft,'external_residual_construction_seconds':ext_s,'core_energy_Eh':core_solve.variational_energy,'records':records,'solver_probes':solver_probes,'oracle_access':False,'provider_calls':0,'hardware_calls':0,'full_energy_table_produced':False}
 write(OUT/'preflight.json',result)
 print(json.dumps({'execution_gate':result['execution_gate'],'gate_reasons':result['gate_reasons'],'output':str(OUT/'preflight.json')},indent=2))
 if pass_gate: print('PREFLIGHT_PASS: run_residual_hsqd_k1000.py is cleared by frozen resource gate')
if __name__=='__main__': main()
