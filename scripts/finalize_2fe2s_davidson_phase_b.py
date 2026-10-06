#!/usr/bin/env python3
"""Fresh-process final verification and compact Phase-B closeout artifacts."""
import csv, hashlib, json, os, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(sys.argv[1]).resolve(); REPO=Path('/home/hclau/quantum_chemistry')
BASE=ROOT.parent; FCI=REPO/'results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump'
PHASEA=BASE/'phase_A/C/attempt_001/fci_ritz_vector.npy'; PHASEA_SHA='45e63bb63cd10e953260b6f5dabb8a1dda5518fbf5959002c23888dacb599945'
FCI_SHA='bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7'; REF_E=-116.60560912042631; REF_R=6.901557706123275e-7
PYTHON=REPO/'.venv-2fe2s-davidson-repro/bin/python'; VERIFY=Path('/home/hclau/quantum_chem/reference/2fe2s-variational-benchmark/code/verify_publication_state.py')
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(8<<20),b''):h.update(b)
 return h.hexdigest()
def atomic(p,o):
 t=p.with_name(p.name+'.tmp');t.write_text(json.dumps(o,indent=2,sort_keys=True)+'\n');os.replace(t,p)
def main():
 state=json.loads((ROOT/'state.json').read_text());best=json.loads((ROOT/'best_state.json').read_text())
 if sha(PHASEA)!=PHASEA_SHA:raise SystemExit('Frozen Phase-A vector hash changed')
 if sha(FCI)!=FCI_SHA:raise SystemExit('FCIDUMP hash changed')
 vector=Path(best['vector_path']);vsha=sha(vector)
 if vsha!=best['vector_sha256']:raise SystemExit('Best vector SHA mismatch')
 out=ROOT/'verification/best_state/publication_state_verification.json';out.parent.mkdir(parents=True,exist_ok=True)
 env=os.environ.copy();env.update(OMP_NUM_THREADS='64',MKL_NUM_THREADS='64',OPENBLAS_NUM_THREADS='64',NUMEXPR_NUM_THREADS='64',PYSCF_MAX_MEMORY='450000',EXPECTED_FCIDUMP_SHA256=FCI_SHA)
 log=(out.parent/'verification.log').open('ab')
 subprocess.run([str(PYTHON),str(VERIFY),str(FCI),str(vector),str(out)],env=env,stdout=log,stderr=subprocess.STDOUT,check=True);log.close()
 v=json.loads(out.read_text())
 checks={'fcidump_hash':v.get('fcidump_sha256')==FCI_SHA,'vector_hash':v.get('vector_sha256')==vsha,'norm':abs(float(v['norm2'])-1)<=1e-10,'rdm_direct_energy':float(v['rdm_vs_contraction_abs_eh'])<=1e-10,'replay_rayleigh':abs(float(v['energy_rayleigh_eh'])-float(best['rayleigh_energy_eh']))<=1e-10,'phase_a_unchanged':sha(PHASEA)==PHASEA_SHA}
 if not all(checks.values()):raise SystemExit('Final verification gate failed: '+json.dumps(checks))
 final={'schema_version':1,'source':best['source'],'vector_path':str(vector),'vector_sha256':vsha,'rayleigh_energy_eh':v['energy_rayleigh_eh'],'energy_delta_vs_phase_a_eh':v['energy_rayleigh_eh']-REF_E,'energy_delta_vs_phase_a_microeh':(v['energy_rayleigh_eh']-REF_E)*1e6,'energy_delta_vs_phase_a_nanoeh':(v['energy_rayleigh_eh']-REF_E)*1e9,'residual_norm_eh':v['residual_norm_eh'],'residual_reduction_factor_vs_phase_a':REF_R/v['residual_norm_eh'],'residual_reduction_percent_vs_phase_a':(1-v['residual_norm_eh']/REF_R)*100,'energy_variance_eh2':v['energy_variance_eh2'],'norm2':v['norm2'],'rdm_energy_eh':v['rdm_energy_eh'],'rdm_direct_abs_difference_eh':v['rdm_vs_contraction_abs_eh'],'spin_square':v['spin_square'],'fresh_verification_path':str(out),'verification_checks':checks,'verified_at':datetime.now(timezone.utc).isoformat()}
 atomic(ROOT/'final_state.json',final)
 blocks=[]
 for p in sorted((ROOT/'maxspace64').glob('block_*/block_result.json')):blocks.append(json.loads(p.read_text()))
 for p in sorted((ROOT/'maxspace96').glob('**/block_result.json')):blocks.append(json.loads(p.read_text()))
 atomic(ROOT/'summary.json',{'schema_version':1,'phase_a':{'energy_eh':REF_E,'residual_eh':REF_R,'vector_sha256':PHASEA_SHA},'best_final':final,'blocks':blocks,'b96_status':state.get('b96_status'),'b96_reason':state.get('b96_reason'),'fcidump_sha256':FCI_SHA,'phase_a_vector_unchanged':checks['phase_a_unchanged']})
 cols=['label','max_space','updates','input_energy_eh','output_energy_eh','delta_E_block_eh','input_residual_eh','output_residual_eh','residual_ratio','peak_rss_kib','wall_time_s','solver_converged','output_vector_sha256']
 with (ROOT/'summary.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
  for b in blocks:w.writerow({k:b.get(k) for k in cols})
 lines=['# 2Fe–2S Davidson Phase B continuation','','Phase A remains the frozen exact-hash reproduction of QAT issue #239. Phase B is a controlled continuation from its explicit vector.','',f'Hamiltonian SHA-256: `{FCI_SHA}`',f'Frozen Phase-A vector SHA-256: `{PHASEA_SHA}`','', '| State | max_space | updates | Rayleigh energy (Eh) | residual (Eh) | peak RSS (GiB) | wall (s) |','|---|---:|---:|---:|---:|---:|---:|',f"| Phase A | 64 | — | {REF_E:.14f} | {REF_R:.6e} | see Phase-A record | — |"]
 for b in blocks:lines.append(f"| {b['label']} | {b['max_space']} | {b['updates']} | {b['output_energy_eh']:.14f} | {b['output_residual_eh']:.6e} | {b['peak_rss_kib']/1024/1024:.1f} | {b['wall_time_s']:.1f} |")
 lines+=['',f"Best verified state: `{final['source']}`",f"Rayleigh energy: **{final['rayleigh_energy_eh']:.14f} Eh**",f"Change from Phase A: {final['energy_delta_vs_phase_a_eh']:+.6e} Eh ({final['energy_delta_vs_phase_a_microeh']:+.6f} μEh; {final['energy_delta_vs_phase_a_nanoeh']:+.3f} nEh).",f"Residual: {final['residual_norm_eh']:.6e} Eh; reduction factor {final['residual_reduction_factor_vs_phase_a']:.6g}; reduction {final['residual_reduction_percent_vs_phase_a']:.4f}%.",f"Variance: {final['energy_variance_eh2']:.6e} Eh²; norm² {final['norm2']:.15f}; RDM energy {final['rdm_energy_eh']:.14f} Eh; RDM/direct difference {final['rdm_direct_abs_difference_eh']:.3e} Eh; ⟨S²⟩ {final['spin_square']:.3e}.",f"Best vector: `{vector}`",f"Best vector SHA-256: `{vsha}`",f"Fresh verification: `{out}`",'','Reference energies: Block2 M=4000 −116.60560651330825 Eh; prior direct full-CAS −116.60560899122787 Eh; Phase A/QAT issue #239 −116.60560912042631 Eh.','',f"B96 launched: `{state.get('b96_launched',False)}`; status: `{state.get('b96_status')}`; reason: {state.get('b96_reason','not applicable')}",'','The Rayleigh value is a variational upper bound in the stated sector. Residual alone is not interpreted as a two-sided energy error bar.','']
 (ROOT/'report.md').write_text('\n'.join(lines))
 state.update(status='COMPLETE',stage='COMPLETE',completed_at=datetime.now(timezone.utc).isoformat(),final_state=str(ROOT/'final_state.json'),phase_a_unchanged=True,verification_checks=checks,worker_pid=None)
 atomic(ROOT/'state.json',state)
 manifest=json.loads((ROOT/'manifest.json').read_text());manifest.update(status='COMPLETE',completed_at=state['completed_at'],final_state=str(ROOT/'final_state.json'),phase_a_vector_sha256_at_close=sha(PHASEA),phase_a_immutable=True);atomic(ROOT/'manifest.json',manifest)
 print(json.dumps({'status':'COMPLETE','best_state':final,'checks':checks},indent=2))
if __name__=='__main__':main()
