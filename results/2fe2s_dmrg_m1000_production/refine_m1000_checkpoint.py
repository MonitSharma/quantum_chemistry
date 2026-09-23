#!/usr/bin/env python3
"""Continue M=1000 from the durable checkpoint and track saved-MPS expectations."""
import hashlib, json, os, socket, sys, time
from pathlib import Path
import numpy as np
from pyblock2.driver.core import DMRGDriver, SymmetryTypes
D=Path(__file__).resolve().parent
cfg=json.loads((D/'configuration.json').read_text())
base=json.loads((D/'result.json').read_text())
fc=Path(cfg['fcidump']); digest=hashlib.sha256(fc.read_bytes()).hexdigest()
if digest!=cfg['fcidump_sha256']: raise SystemExit('Hamiltonian SHA-256 mismatch')
if base.get('completed_bond_dimensions') != [500,1000]: raise SystemExit('Source run is not a completed 500->1000 schedule')
source_energy=float(base['persisted_checkpoint_energy'])
source_mps=D/'scratch_refinement'
if not source_mps.is_dir(): raise SystemExit('Missing isolated refinement scratch copy')
def write_json(path,payload):
 tmp=path.with_suffix(path.suffix+'.tmp'); tmp.write_text(json.dumps(payload,indent=2)+'\n'); os.replace(tmp,path)
driver=DMRGDriver(scratch=str(source_mps),symm_type=SymmetryTypes.SU2,n_threads=18,stack_mem=10_000_000_000)
try:
 driver.read_fcidump(filename=str(fc),pg='c1',iprint=0)
 h=np.asarray(driver.h1e); g=driver.unpack_g2e(driver.g2e,n_sites=int(driver.n_sites))
 ix=np.asarray(driver.orbital_reordering(h,g,method='fiedler'),dtype=int)
 if ix.tolist()!=cfg['ordering_indices']: raise RuntimeError(f'Fiedler order mismatch: {ix.tolist()}')
 h=h[np.ix_(ix,ix)]; g=g[np.ix_(ix,ix,ix,ix)]
 sym=[int(x) for x in driver.orb_sym] if driver.orb_sym is not None else None
 if sym is not None: sym=[sym[i] for i in ix]
 driver.initialize_system(n_sites=int(driver.n_sites),n_elec=int(driver.n_elec),spin=int(driver.spin),orb_sym=sym)
 mpo=driver.get_qc_mpo(h1e=h,g2e=g,ecore=float(driver.ecore),unpack_g2e=False,iprint=0)
 ket=driver.load_mps('KET',nroots=1); driver.fix_restarting_mps(ket)
 prev_checkpoint=float(np.real(driver.expectation(ket,mpo,ket,iprint=0)))
 prev_ritz=float(base['forward_stages'][-1]['sweep_history'][-1]['energy'])
 best_checkpoint=prev_checkpoint; consecutive=0; records=[]
 stable_tol=1e-8; stable_required=3; maximum_additional_sweeps=40; started=time.time()
 print(json.dumps({'event':'refinement_started','source_ritz_energy_eh':source_energy,'source_checkpoint_expectation_eh':prev_checkpoint,'source_difference_eh':prev_checkpoint-source_energy,'mps_source':str(D/'scratch')+'::KET','mps_destination':str(source_mps)+'::KET','max_additional_sweeps':maximum_additional_sweeps}),flush=True)
 for i in range(1,maximum_additional_sweeps+1):
  t=time.perf_counter()
  driver.dmrg(mpo,ket,n_sweeps=1,bond_dims=[1000],noises=[0.0],thrds=[1e-9],tol=1e-8,iprint=1)
  dmrg_seconds=time.perf_counter()-t
  bds,dws,energies=driver.get_dmrg_results(); es=np.asarray(energies,dtype=float)
  if es.ndim>1: es=es[:,0]
  ritz=float(es[-1]); dw=float(np.asarray(dws,dtype=float).ravel()[-1]) if len(dws) else None
  driver.copy_mps(ket,'KET')
  t=time.perf_counter(); checkpoint_energy=float(np.real(driver.expectation(ket,mpo,ket,iprint=0))); expect_seconds=time.perf_counter()-t
  dritz=ritz-prev_ritz; dcheckpoint=checkpoint_energy-prev_checkpoint
  direction='forward' if i%2 else 'backward'
  rec={'sweep_number':20+i,'refinement_sweep':i,'direction':direction,'bond_dimension':1000,'dmrg_ritz_energy_eh':ritz,'dmrg_ritz_delta_eh':dritz,'saved_mps_expectation_eh':checkpoint_energy,'saved_mps_delta_eh':dcheckpoint,'discarded_weight':dw,'noise':0.0,'davidson_threshold':1e-9,'dmrg_wall_time_s':dmrg_seconds,'expectation_wall_time_s':expect_seconds}
  records.append(rec)
  if checkpoint_energy < best_checkpoint:
   driver.copy_mps(ket,'KET_BEST'); best_checkpoint=checkpoint_energy
  consecutive=consecutive+1 if abs(dcheckpoint)<=stable_tol else 0
  hist={'status':'running','source_energy_eh':prev_checkpoint,'stable_tolerance_eh':stable_tol,'stable_sweeps_required':stable_required,'consecutive_stable_sweeps':consecutive,'started_unix':started,'sweeps':records,'latest_energy_eh':checkpoint_energy,'mps_location':str(source_mps)+'::KET'}
  write_json(D/'refinement_history.json',hist)
  print('REFINEMENT_SWEEP '+json.dumps(rec|{'consecutive_stable_sweeps':consecutive}),flush=True)
  prev_ritz=ritz; prev_checkpoint=checkpoint_energy
  if consecutive>=stable_required:
   break
finally:
 driver.finalize()
converged=consecutive>=stable_required
# Capture both reported DMRG Ritz energies and direct energies of the saved MPS.
updated=json.loads((D/'result.json').read_text())
stage=updated['forward_stages'][-1]
for rec in records:
 stage['sweep_history'].append({'phase':'forward','stage_bond_dimension':1000,'sweep_index':rec['sweep_number'],'actual_bond_dimension':1000,'energy':rec['dmrg_ritz_energy_eh'],'delta_energy':rec['dmrg_ritz_delta_eh'],'discarded_weight':rec['discarded_weight'],'requested_noise':0.0,'requested_davidson_threshold':1e-9})
stage['n_sweeps_completed']=len(stage['sweep_history'])
stage['energy']=records[-1]['dmrg_ritz_energy_eh'] if records else stage['energy']
stage['discarded_weight']=records[-1]['discarded_weight'] if records else stage.get('discarded_weight')
stage['converged']=converged
updated['scratch']=str(source_mps); updated['mps_location']=str(source_mps)+'::KET'; updated['persisted_checkpoint_path']=str(D/'result.json')
updated['persisted_checkpoint_energy']=records[-1]['saved_mps_expectation_eh'] if records else prev_checkpoint
updated['latest_variational_energy']=records[-1]['dmrg_ritz_energy_eh'] if records else updated.get('latest_variational_energy')
updated['final_variational_energy']=updated['persisted_checkpoint_energy'] if converged else None
updated['final_in_memory_energy']=updated['persisted_checkpoint_energy']
updated['converged']=converged; updated['optimization_converged']=converged; updated['status']='complete' if converged else 'partial'
updated['warnings']=list(updated.get('warnings') or [])+["The original DMRG sweep energies are local pre-truncation Ritz values. Checkpoint convergence was assessed from direct post-truncation MPS expectation values recorded in refinement_history.json."]
write_json(D/'result.json',updated)
history={'status':'complete' if converged else 'not_converged','source_energy_eh':source_energy,'stable_tolerance_eh':stable_tol,'stable_sweeps_required':stable_required,'consecutive_stable_sweeps':consecutive,'started_unix':started,'finished_unix':time.time(),'sweeps':records,'latest_energy_eh':prev_checkpoint,'mps_location':str(source_mps)+'::KET'}
write_json(D/'refinement_history.json',history)
summary={'status':'complete' if converged else 'not_converged','converged':converged,'convergence_metric':'saved post-truncation MPS expectation energy; three consecutive sweep changes <= 1e-8 Eh','convergence_tolerance_eh':stable_tol,'stable_sweeps_required':stable_required,'started_unix':started,'finished_unix':time.time(),'hostname':socket.gethostname(),'git_sha':base.get('git_sha'),'block2':'0.5.3','fcidump_sha256':digest,'ordering_indices':ix.tolist(),'n_threads':18,'bond_dimension':1000,'completed_bond_dimensions':[500,1000],'sweep_schedule':'Existing M=500->1000 stage (20 directional sweeps each); zero-noise M=1000 continuation from persisted KET.','production_final_energy_eh':prev_checkpoint,'persisted_checkpoint_energy_eh':prev_checkpoint,'last_dmrg_ritz_energy_eh':records[-1]['dmrg_ritz_energy_eh'] if records else None,'difference_from_last_ritz_eh':prev_checkpoint-(records[-1]['dmrg_ritz_energy_eh'] if records else prev_checkpoint),'historical_m1000_reference_eh':cfg['historical_m1000_reference_eh'],'difference_from_historical_m1000_mEh':(prev_checkpoint-cfg['historical_m1000_reference_eh'])*1000,'mps_location':str(source_mps)+'::KET','persisted_checkpoint_path':str(D/'result.json'),'source_checkpoint_replay_audit':json.loads((D/'checkpoint_replay_audit.json').read_text()),'refinement_sweeps':records,'maximum_additional_sweeps':maximum_additional_sweeps}
write_json(D/'production_summary.json',summary)
print('REFINEMENT_COMPLETE '+json.dumps({'status':summary['status'],'converged':converged,'checkpoint_energy_eh':prev_checkpoint,'additional_sweeps':len(records),'difference_from_historical_mEh':summary['difference_from_historical_m1000_mEh']}),flush=True)
if not converged: raise SystemExit(2)
