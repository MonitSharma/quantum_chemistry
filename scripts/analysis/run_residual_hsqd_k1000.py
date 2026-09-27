"""Execute frozen primary and replication K_C=1000 offline RC-HSQD panels."""
from __future__ import annotations
import hashlib,json,sys,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.determinants import Determinant,hash_determinant_set
from chemistry.budget_sqd.residual_features import ResidualFeatureArtifact
from chemistry.budget_sqd.half_space_decoder import SpinSampleStream,decode_half_space
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.k1000_protocol import ALL_SEEDS,PRIMARY_SEEDS,REPLICATION_SEEDS,BUDGETS,PROPOSERS,validate_complete_matrix,seed_contrasts,summarize_panel
OUT=ROOT/'results/residual_hsqd/k1000_v1'; TOL=1e-9; CAP=20000

def readjson(p): return json.loads(p.read_text())
def write(p,x):
 p.parent.mkdir(parents=True,exist_ok=True); tmp=p.with_suffix(p.suffix+'.tmp'); tmp.write_text(json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n'); tmp.replace(p)
def sha(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),default=str).encode()).hexdigest()
def artifact(d):
 return ResidualFeatureArtifact(d['schema_version'],d['hamiltonian_hash'],d['core_hash'],d['norb'],tuple(d['nelec']),d['external_residual_norm'],tuple(d['alpha_marginals']),tuple(d['beta_marginals']),tuple(tuple(r) for r in d['alpha_pair_moments']),tuple(tuple(r) for r in d['beta_pair_moments']),tuple(tuple(x) for x in d['excitation_class_weights']),tuple(tuple(x) for x in d['feature_definition']),d['feature_hash'])
def stream(d,spin):
 return SpinSampleStream(spin,tuple(int(x) for x in d[spin]),int(d[spin+'_seed']),d[spin+'_proposer'],tuple(tuple(x) for x in d[spin+'_metadata']))
def main():
 gate=readjson(OUT/'preflight.json')
 if gate.get('execution_gate')!='PASS': raise RuntimeError('preflight gate is not PASS; refusing K1000 energy execution')
 if gate.get('full_energy_table_produced'): raise RuntimeError('preflight artifact is malformed')
 amendment=readjson(ROOT/'research/2fe2s/hybrid/RESIDUAL_HSQD_K1000_EXECUTION_PREREGISTRATION.json')
 for f,h in amendment['source_sha256'].items():
  if hashlib.sha256((ROOT/f).read_bytes()).hexdigest()!=h: raise RuntimeError(f'frozen source mismatch: {f}')
 coredata=readjson(OUT/'core_manifest.json'); core=tuple(Determinant(x['alpha'],x['beta']) for x in coredata['determinants']); ch=hash_determinant_set(core)
 if len(core)!=1000 or len(set(core))!=1000 or ch!=gate['core_hash']: raise RuntimeError('frozen core invariant/hash mismatch')
 features=artifact(readjson(OUT/'residual_features.json'))
 if features.feature_hash!=gate['feature_hash'] or features.core_hash!=ch: raise RuntimeError('frozen feature/core mismatch')
 system=CanonicalSystem.load(ROOT/'results/fe2s2_classical/fe2s2_40q_rhf_basis.npz')
 if system.sha256!=gate['hamiltonian_sha256']: raise RuntimeError('Hamiltonian mismatch')
 # The preflight support manifest is immutable: re-decode and verify all hashes before solving.
 pf={ (r['seed'],r['proposer'],r['requested_B']):r for r in gate['records'] }
 rows=[]; progress=OUT/'execution_progress.json'; write(progress,{'status':'RUNNING','completed':0,'expected':len(ALL_SEEDS)*len(PROPOSERS)*len(BUDGETS),'oracle_access':False})
 for seed in ALL_SEEDS:
  for proposer in PROPOSERS:
   pfile=OUT/'proposal_manifests'/str(seed)/(proposer+'.json'); pd=readjson(pfile)
   if pd['core_hash']!=ch or pd['feature_hash']!=features.feature_hash: raise RuntimeError(f'manifest provenance mismatch: {seed}/{proposer}')
   a=stream(pd,'alpha'); b=stream(pd,'beta')
   if a.stream_hash!=pd['alpha_stream_hash'] or b.stream_hash!=pd['beta_stream_hash']: raise RuntimeError(f'stream hash mismatch: {seed}/{proposer}')
   proposal_hash=sha({'seed':seed,'alpha':a.stream_hash,'beta':b.stream_hash,'core_hash':ch,'feature_hash':features.feature_hash,'reference_manifest_hash':pd['reference_manifest_hash'],'proposer':a.proposer})
   if proposal_hash!=pd['proposer_hash']: raise RuntimeError(f'proposal hash mismatch: {seed}/{proposer}')
   for B in BUDGETS:
    dec=decode_half_space(a,b,core,norb=system.norb,nelec=system.nelec,B=B,pair_candidate_cap=CAP)
    expected=pf[(seed,proposer,B)]
    if dec.additions_hash!=expected['additions_hash'] or dec.returned_B!=expected['returned_B'] or dec.decoder_hash!=expected['decoder_hash']:
     raise RuntimeError(f'deterministic preflight decode mismatch: {seed}/{proposer}/B{B}')
    if dec.returned_B!=B: raise RuntimeError(f'frozen support shortfall prohibits exact-B solve: {seed}/{proposer}/B{B}')
    augmented=list(core)+list(dec.additions)
    t=time.perf_counter(); cpu=time.process_time(); solved=solve_exact_joint_subspace(augmented,system.h1e,system.eri,system.ecore,system.nelec,tolerance=TOL); wall=time.perf_counter()-t
    if not solved.converged: raise RuntimeError(f'eigensolver failed convergence for {seed}/{proposer}/B{B}: {solved.residual_norm}')
    row={'seed':seed,'panel':'primary' if seed in PRIMARY_SEEDS else 'replication','proposer':proposer,'proposer_hash':proposal_hash,'core_hash':ch,'feature_hash':features.feature_hash,'reference_manifest_hash':pd['reference_manifest_hash'],'decoder_hash':dec.decoder_hash,'requested_B':B,'returned_B':dec.returned_B,'support_status':dec.status,'pairs_considered':dec.pairs_considered,'pair_candidate_cap':CAP,'additions_hash':dec.additions_hash,'augmented_hash':hash_determinant_set(augmented),'K_total':len(augmented),'E_core_Eh':coredata['energy_Eh'],'E_aug_Eh':solved.variational_energy,'G_Eh':coredata['energy_Eh']-solved.variational_energy,'solver_wall_seconds':wall,'solver_cpu_seconds':time.process_time()-cpu,'solver_peak_rss_bytes':solved.peak_rss_bytes,'solver_residual_norm':solved.residual_norm,'solver_tolerance':solved.effective_eigensolver_tolerance,'solver_converged':solved.converged,'post_residual_status':'not_computed_resource_bounded','oracle_access':False}
    rows.append(row); del solved
    write(progress,{'status':'RUNNING','completed':len(rows),'expected':len(ALL_SEEDS)*len(PROPOSERS)*len(BUDGETS),'last_completed':{'seed':seed,'proposer':proposer,'B':B},'oracle_access':False})
    # Panel checkpoints contain raw individual gains; aggregation is deferred until all rows exist.
    if seed in PRIMARY_SEEDS: write(OUT/'primary_results.json',{'status':'INCOMPLETE','records':[r for r in rows if r['panel']=='primary'],'oracle_access':False})
    else: write(OUT/'replication_results.json',{'status':'INCOMPLETE','records':[r for r in rows if r['panel']=='replication'],'oracle_access':False})
    print(f"{seed} {proposer} B={B} E={row['E_aug_Eh']:.10f} wall={wall:.1f}s",flush=True)
 validate_complete_matrix(rows)
 contrasts=seed_contrasts(rows)
 primary=summarize_panel(contrasts,PRIMARY_SEEDS); replication=summarize_panel(contrasts,REPLICATION_SEEDS); combined=summarize_panel(contrasts,ALL_SEEDS)
 write(OUT/'primary_results.json',{'status':'COMPLETE','records':[r for r in rows if r['panel']=='primary'],'contrasts':[r for r in contrasts if r['panel']=='primary'],'summary':primary,'oracle_access':False})
 write(OUT/'replication_results.json',{'status':'COMPLETE','records':[r for r in rows if r['panel']=='replication'],'contrasts':[r for r in contrasts if r['panel']=='replication'],'summary':replication,'oracle_access':False})
 write(OUT/'combined_summary.json',{'label':'descriptive_combined_10_seed_panel_not_substitute_for_primary_or_replication','records':rows,'contrasts':contrasts,'summary':combined,'oracle_access':False})
 write(OUT/'resource_summary.json',readjson(OUT/'resource_summary.json')|{'solver_execution':{'total_solver_calls':len(rows),'total_solver_wall_seconds':sum(r['solver_wall_seconds'] for r in rows),'max_solver_peak_rss_bytes':max(r['solver_peak_rss_bytes'] for r in rows),'mean_solver_wall_seconds_by_proposer':{p:float(np.mean([r['solver_wall_seconds'] for r in rows if r['proposer']==p])) for p in PROPOSERS}}})
 write(progress,{'status':'COMPLETE','completed':len(rows),'expected':len(rows),'oracle_access':False})
 print(json.dumps({'primary':primary,'replication':replication,'combined':combined},indent=2))
if __name__=='__main__':main()
