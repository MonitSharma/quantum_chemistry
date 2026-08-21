"""Deterministic B8 source-parent connectivity and utility analysis.

This analyzes frozen determinant identities; it does not run recovery.  Source
coefficients are reconstructed by dense diagonalization of each frozen K500
source space.  Exact children are generated with the project's
Slater--Condon connectivity implementation.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, platform, subprocess, sys, time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.dynamic_sci import _diagonal, iter_connected_excitations, joint_matrix_element
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix
from scripts.qat_phase_b2.run_phase_b2 import load_integrals
NORB=20; NELEC=(15,15); HF=get_hf_determinant(*NELEC); TOL=1e-12
FCIDUMP_SHA='bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7'
SOURCES={
 'G128': 'results/qat_phase_b7_2fe2s/b6_reference/k10/s1_g128_k10000_determinants.json',
 'C5': 'results/qat_phase_b7_2fe2s/c5/C5_DICE_TRAINING_ATTRIBUTION.json',
 'C4': 'results/qat_phase_b7_2fe2s/controls/C4_ASCI_CIPSI.json',
}
FINALS={
 'G128_K10': 'results/qat_phase_b7_2fe2s/b6_reference/k10/s1_g128_k10000_determinants.json',
 'G128_K25': 'results/qat_phase_b7_2fe2s/b6_reference/k25/s1_g128_k25000_determinants.json',
 'C5_K10': 'results/qat_phase_b7_2fe2s/server_results/C5_DICE_TRAINING_ATTRIBUTION_seed0_determinants.json',
 'C4_K10': 'results/qat_phase_b7_2fe2s/server_results/C4_ASCI_CIPSI_seed0_determinants.json',
}
def load_manifest(rel):
 p=ROOT/rel; data=json.loads(p.read_text(encoding='utf-8')); items=data.get('determinants',[])
 return [Determinant(int(x['alpha']),int(x['beta'])) for x in items]
def dense_coefficients(dets,h1e,eri,ecore):
 m=np.asarray(build_hamiltonian_matrix(dets,NORB,h1e,eri,ecore),dtype=float); vals,vecs=np.linalg.eigh(m); c=np.asarray(vecs[:,0],dtype=float); e=float(vals[0]); r=float(np.linalg.norm(m@c-e*c)); return e,r,c
def rank(det): return int(det.excitation_rank(HF))
def mixed(det): return bool(det.alpha!=HF.alpha and det.beta!=HF.beta)
def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--output-dir',type=Path,default=ROOT/'results/qat_phase_b8_2fe2s'); args=ap.parse_args(); out=(args.output_dir if args.output_dir.is_absolute() else ROOT/args.output_dir); out.mkdir(parents=True,exist_ok=True)
 h1e,eri,ecore=load_integrals(); final_sets={k:set(load_manifest(v)) for k,v in FINALS.items()}; source_sets={k:load_manifest(v)[:500] for k,v in SOURCES.items()}
 source_coeff={}; source_meta={}
 for name,dets in source_sets.items():
  e,r,c=dense_coefficients(dets,h1e,eri,ecore); source_coeff[name]=c; source_meta[name]={'energy_Eh':e,'residual_norm':r,'basis_hash':ordered_determinant_hash(dets)}
 rows=[]; lineage=[]; started=time.perf_counter()
 for name,dets in source_sets.items():
  e=source_meta[name]['energy_Eh']; c=source_coeff[name]; source_set=set(dets)
  for idx,parent in enumerate(dets):
   direct=nonzero=0; sum_h=sum_g=sum_pt=0.0; max_h=0.0; final_counts={k:0 for k in final_sets}; final_g={k:0.0 for k in final_sets}; final_abs_c_placeholder={k:0 for k in final_sets}
   for ex in iter_connected_excitations(parent,NORB):
    target=ex.target
    if target in source_set: continue
    direct+=1; h=abs(float(joint_matrix_element(parent,target,NORB,h1e,eri,ecore)))
    if h<=TOL: continue
    nonzero+=1; g=h*abs(float(c[idx])); denom=abs(e-_diagonal(target,NORB,h1e,eri,ecore)); pt=(g*g/max(denom,1e-12)); sum_h+=h; sum_g+=g; sum_pt+=pt; max_h=max(max_h,h)
    for final_name,final_set in final_sets.items():
     if target in final_set: final_counts[final_name]+=1; final_g[final_name]+=g
   row={'source':name,'source_index':idx,'alpha':int(parent.alpha),'beta':int(parent.beta),'rank':rank(parent),'mixed_spin':mixed(parent),'source_abs_coefficient':abs(float(c[idx])),'source_coefficient_mass':float(c[idx]**2),'direct_external_count':direct,'nonzero_external_count':nonzero,'sum_abs_H_external':sum_h,'sum_abs_Hc_external':sum_g,'sum_PT2_like_external':sum_pt,'max_abs_H_external':max_h}
   row.update({f'{k}_direct_children':v for k,v in final_counts.items()}); row.update({f'{k}_sum_abs_Hc':v for k,v in final_g.items()}); rows.append(row)
   lineage.append({'source':name,'source_index':idx,'alpha':int(parent.alpha),'beta':int(parent.beta),'rank':rank(parent),'mixed_spin':mixed(parent),'productive_children':{k:v for k,v in final_counts.items()}})
  print(json.dumps({'source':name,'count':len(dets),'energy_Eh':source_meta[name]['energy_Eh'],'elapsed_s':time.perf_counter()-started}),flush=True)
 with (out/'B8_PRODUCTIVE_PARENTS.csv').open('w',newline='',encoding='utf-8') as f:
  writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
 with (out/'B8_SOURCE_LINEAGE.csv').open('w',newline='',encoding='utf-8') as f:
  writer=csv.DictWriter(f,fieldnames=list(lineage[0])); writer.writeheader(); writer.writerows(lineage)
 by={}
 for name in source_sets:
  rs=[x for x in rows if x['source']==name]; by[name]={'source':source_meta[name],'count':len(rs),'rank_counts':{str(k):sum(x['rank']==k for x in rs) for k in range(5)},'mixed_spin_count':sum(x['mixed_spin'] for x in rs),'top10_by_pt2':[{'source_index':x['source_index'],'rank':x['rank'],'mixed_spin':x['mixed_spin'],'sum_PT2_like_external':x['sum_PT2_like_external']} for x in sorted(rs,key=lambda x:(-x['sum_PT2_like_external'],x['source_index']))[:10]]}
 compare={'schema_version':1,'status':'B8_C5_G128_COMPARISON_READY','source_overlap':{'intersection':len(set(source_sets['C5'])&set(source_sets['G128'])),'jaccard':len(set(source_sets['C5'])&set(source_sets['G128']))/len(set(source_sets['C5'])|set(source_sets['G128']))},'final_space_overlap':{k:len(final_sets['C5_K10']&v) for k,v in final_sets.items()},'source_metrics':by,'conventions':{'edge':'iter_connected_excitations singles/doubles with abs(H)>1e-12','PT_like':'|H_ai*c_i|^2/max(|E_source-H_aa|,1e-12)','coefficients':'dense variational K500 reconstruction'}}
 (out/'B8_C5_G128_COMPARISON.json').write_text(json.dumps(compare,indent=2,sort_keys=True)+'\n',encoding='utf-8')
 failure={'schema_version':1,'status':'B8_C4_FAILURE_ANALYSIS_READY','observation':'C4 source energy is lower than G128/C5 source energies, but C4 K10 is worse than both.','source_metrics':by['C4'],'comparison':{'C4_K10_energy_Eh':-116.41294421006539,'C5_K10_energy_Eh':-116.442601571925,'G128_K10_energy_Eh':-116.44030825255558},'testable_mechanism':'B8 measures whether C4 parents have weaker final-space descendant access or lower PT-like external utility despite strong source-space coefficients.'}
 (out/'B8_C4_FAILURE_ANALYSIS.json').write_text(json.dumps(failure,indent=2,sort_keys=True)+'\n',encoding='utf-8')
 summary={'schema_version':1,'status':'B8_LINEAGE_ANALYSIS_READY','source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'source_meta':source_meta,'outputs':['B8_PRODUCTIVE_PARENTS.csv','B8_SOURCE_LINEAGE.csv','B8_C5_G128_COMPARISON.json','B8_C4_FAILURE_ANALYSIS.json'],'provider_calls':0,'emulator_hqc':0,'physical_hqc':0,'wall_time_s':time.perf_counter()-started}
 (out/'B8_MECHANISM_SUMMARY.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n',encoding='utf-8')
if __name__=='__main__': main()
