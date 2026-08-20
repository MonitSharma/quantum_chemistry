"""Common, provider-free seed comparison for the pre-server milestone."""
from __future__ import annotations
import argparse, csv, hashlib, json, platform, subprocess, sys, time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.matched_proposal_baselines import generate_asci_proposals, generate_denominator_proxy_proposals, generate_uniform_proposals

FCIDUMP=ROOT/"results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"; INTEGRALS=FCIDUMP.with_name("tracker_2fe2s_30e_20o_rhf.npz"); NELEC=(15,15); NORB=20; HF=get_hf_determinant(*NELEC)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def rows_to_dets(rows): return list(dict.fromkeys(Determinant.from_sqd_convention(np.asarray(r,dtype=bool)) for r in np.asarray(rows,dtype=bool)))
def csv_dets(path):
 from scripts.qat_phase_b5.run_dice_guided_training_path_screen import load_support
 return [Determinant(int(r['alpha']),int(r['beta'])) for r in load_support(path)]
def metrics(dets,heldout):
 s=set(dets); ranks=[d.excitation_rank(HF) for d in s]; mixed=[d for d in s if d.alpha!=HF.alpha and d.beta!=HF.beta]; h=set(heldout)
 return {'unique_support':len(s),'mixed_spin_count':len(mixed),'mixed_spin_fraction':len(mixed)/len(s) if s else 0.0,'rank_ge_3_count':sum(r>=3 for r in ranks),'rank_ge_3_fraction':sum(r>=3 for r in ranks)/len(ranks) if ranks else 0.0,'heldout_overlap':len(s&h),'ordered_support_hash':hashlib.sha256(json.dumps([(d.alpha,d.beta) for d in dets]).encode()).hexdigest()}
def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--anchor-count',type=int,default=100); ap.add_argument('--direct-k',type=int,default=500); ap.add_argument('--output',type=Path,default=ROOT/'results/qat_phase_b6_2fe2s/pre_server/matched_seed_harness.json'); args=ap.parse_args()
 if args.anchor_count<=0 or args.direct_k<args.anchor_count: ap.error('direct-k must be >= anchor-count')
 with np.load(INTEGRALS) as ints: h1e=np.asarray(ints['h1e'],dtype=float); eri=np.asarray(ints['eri'],dtype=float); ecore=float(ints['ecore'])
 dice_npz=ROOT/'results/qat_phase_b5_2fe2s/local_sampling/dice_guided_training_path_high_angle_screen_v2.npz'; can_npz=ROOT/'results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g8_d32_10k.npz'; dice_csv=ROOT/'results/qat_phase_b5_2fe2s/dice/dice_top_10000.csv'
 heldout=csv_dets(dice_csv)[1::2]
 arms={'corrected_dice_G128_L2_A0.2':rows_to_dets(np.load(dice_npz)['dice_path_G128_L2_A0.2']),'canonical_G8_D32':rows_to_dets(np.load(can_npz)['canonical_g8_d32_s0.3'])}
 diagnostic_k=max(args.direct_k,args.anchor_count)
 arms['MP2_denominator']=generate_denominator_proxy_proposals(NORB,NELEC,h1e,eri,ecore,diagnostic_k,seed=20260820).determinants
 arms['ASCI_classical']=generate_asci_proposals(NORB,NELEC,h1e,eri,ecore,diagnostic_k,n_iterations=1,search_size=max(500,diagnostic_k*2),seed=20260820).determinants
 arms['matched_random']=generate_uniform_proposals(NORB,NELEC,diagnostic_k,seed=20260820).determinants
 arms['Dice_training_oracle']=csv_dets(dice_csv)[:diagnostic_k]
 results=[]; started_all=time.perf_counter()
 for name,dets in arms.items():
  anchors=dets[:args.anchor_count]; started=time.perf_counter(); row={'arm':name,'anchor_count':len(anchors),'metrics':metrics(anchors,heldout),'energy_trajectory':[]}
  for basis_size in sorted(set([args.anchor_count,args.direct_k])):
   basis=dets[:basis_size]
   try:
    sol=solve_exact_joint_subspace(basis,h1e,eri,ecore,NELEC,tolerance=1e-8,dense_limit=500); row['energy_trajectory'].append({'basis_size':len(basis),'energy_Eh':float(sol.variational_energy),'residual_norm':float(sol.residual_norm or 0.0),'coupling_evaluations':len(basis)*(len(basis)+1)//2,'wall_time_s':sol.wall_time_seconds,'peak_rss_bytes':sol.peak_rss_bytes})
   except Exception as exc: row['energy_trajectory'].append({'basis_size':len(basis),'status':'FAILED','error':f'{type(exc).__name__}: {exc}'})
  row['wall_time_s']=time.perf_counter()-started; results.append(row)
 payload={'schema_version':1,'status':'LOCAL_ZERO_HQC_MATCHED_SEED_HARNESS','source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'system':'2fe_2s_30e_20o','canonical_fcidump_sha256':sha(FCIDUMP),'input_archives':{str(p.relative_to(ROOT)):sha(p) for p in [dice_npz,can_npz,dice_csv]},'common_settings':{'anchor_count':args.anchor_count,'recovery_method':'EN_TOP_B','coefficient_core':1000,'batch_size':1000,'target_K':5000,'local_direct_diagnostic_K':args.direct_k},'arms':results,'frozen_downstream_recovery_references':{'corrected_dice_G128_L2_A0.2':{'K':5000,'energy_Eh':-116.41886630099515,'artifact':'results/qat_phase_b5_2fe2s/recovery/dice_guided_training_path_high_angle_v2_recovery_5000.json'},'canonical_G8_D32':{'K':5000,'energy_Eh':-116.40511187360535,'artifact':'results/qat_phase_b5_2fe2s/recovery/canonical_g8_d32_recovery_asci_core1000_5000.json'}},'provider_calls':0,'emulator_hqc':0,'physical_hqc':0,'command':' '.join(sys.argv),'environment':{'python':sys.version,'platform':platform.platform(),'numpy':np.__version__},'wall_time_s':time.perf_counter()-started_all}
 args.output=args.output if args.output.is_absolute() else ROOT/args.output; args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(payload,indent=2,sort_keys=True)+'\n',encoding='utf-8'); print(json.dumps({'status':payload['status'],'arms':[(r['arm'],[(x['basis_size'],x.get('energy_Eh')) for x in r['energy_trajectory']]) for r in results]},indent=2))
if __name__=='__main__': main()
