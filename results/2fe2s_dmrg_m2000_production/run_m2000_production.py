#!/usr/bin/env python3
"""Run M=2000 from certified M=1000 KET_BEST with cycle-based convergence."""
import hashlib,json,os,resource,sys,time,socket
from pathlib import Path
import numpy as np
from pyblock2.driver.core import DMRGDriver,SymmetryTypes
D=Path(__file__).resolve().parent
cfg=json.loads((D/'configuration.json').read_text())
fc=Path(cfg['fcidump']); source=Path(cfg['source_scratch'])
HISTORY=D/'production_history.json'; RESULT=D/'production_result.json'; STATUS=D/'workflow_status.txt'
def atomic(path,obj):
    tmp=path.with_suffix(path.suffix+'.tmp'); tmp.write_text(json.dumps(obj,indent=2)+'\n'); os.replace(tmp,path)
def fingerprint(d,tag='KET_BEST'):
    d=Path(d); files=sorted(d.glob(f'F.MPS.{tag}.*'))+sorted(d.glob(f'F.MPS.INFO.{tag}.*'))
    info=d/f'{tag}-mps_info.bin'
    if info.exists(): files.append(info)
    if not files: raise RuntimeError(f'No MPS files found for {tag}')
    h=hashlib.sha256()
    for p in files: h.update(p.name.encode()); h.update(p.read_bytes())
    return h.hexdigest()
started=time.time(); monotonic=time.monotonic(); records=[]; cycles=[]; cycle_streak=0
best_energy=float(cfg['source_energy_eh']); best_sweep=0; best_dw=float(cfg['m1000_discarded_weight'])
source_hash=None; failure=None; status='initializing'; initial_direct=None; initial_norm=None
hist={'status':status,'started_unix':started,'source_checkpoint':'scratch_refinement::KET_BEST',
 'target_M':2000,'max_sweeps':cfg['max_sweeps'],'sweeps':[],'cycles':[],
 'consecutive_stable_cycles':0,'stable_cycles_required':2}
atomic(HISTORY,hist)
driver=DMRGDriver(scratch=str(D/'scratch'),symm_type=SymmetryTypes.SU2,n_threads=36,stack_mem=20_000_000_000)
try:
    digest=hashlib.sha256(fc.read_bytes()).hexdigest()
    if digest!=cfg['fcidump_sha256']: raise RuntimeError(f'FCIDUMP hash mismatch: {digest}')
    cert=json.loads(Path(cfg['source_replay_certification']).read_text())
    cert_sha=hashlib.sha256(Path(cfg['source_replay_certification']).read_bytes()).hexdigest()
    if cert_sha!=cfg['source_replay_certification_sha256'] or not cert.get('all_passed') or not cert['checkpoints']['KET_BEST']['passed']:
        raise RuntimeError('M=1000 KET_BEST replay certification check failed')
    source_hash=fingerprint(D/'scratch','KET_BEST')
    if source_hash!=cfg['source_mps_fingerprint']: raise RuntimeError('Cloned KET_BEST fingerprint differs from certified source')
    driver.read_fcidump(filename=str(fc),pg='c1',iprint=0)
    h=np.asarray(driver.h1e); g=driver.unpack_g2e(driver.g2e,n_sites=int(driver.n_sites))
    ix=np.asarray(driver.orbital_reordering(h,g,method='fiedler'),dtype=int)
    if ix.tolist()!=cfg['ordering_indices']: raise RuntimeError(f'Fiedler order mismatch: {ix.tolist()}')
    if int(driver.n_sites)!=20 or int(driver.n_elec)!=30 or int(driver.spin)!=0: raise RuntimeError('system electron/orbital/spin mismatch')
    h=h[np.ix_(ix,ix)]; g=g[np.ix_(ix,ix,ix,ix)]
    sym=[int(x) for x in driver.orb_sym] if driver.orb_sym is not None else None
    if sym is not None: sym=[sym[i] for i in ix]
    driver.initialize_system(n_sites=20,n_elec=30,spin=0,orb_sym=sym)
    mpo=driver.get_qc_mpo(h1e=h,g2e=g,ecore=float(driver.ecore),unpack_g2e=False,iprint=0)
    identity=driver.get_identity_mpo()
    ket=driver.load_mps('KET_BEST',nroots=1); driver.fix_restarting_mps(ket)
    norm=float(np.real(driver.expectation(ket,identity,ket,iprint=0)))
    numerator=float(np.real(driver.expectation(ket,mpo,ket,iprint=0)))
    initial_direct=numerator/norm; initial_norm=norm
    seed_diff=abs(initial_direct-float(cfg['source_energy_eh']))
    print(json.dumps({'event':'m1000_warm_start_verified','source_checkpoint':'KET_BEST',
      'source_mps_fingerprint':source_hash,'direct_energy_eh':initial_direct,'recorded_energy_eh':cfg['source_energy_eh'],
      'absolute_difference_eh':seed_diff,'norm':norm,'n_threads':36,'target_M':2000}),flush=True)
    if seed_diff>1e-8: raise RuntimeError(f'Cloned warm-start direct energy differs from M=1000 certification by {seed_diff:.3e} Eh')
    # KET starts from the selected M=1000 KET_BEST. Keep KET_BEST as a separate best tag.
    driver.copy_mps(ket,'KET')
    status='running'
    hist.update({'status':status,'fcidump_sha256':digest,'source_certification_sha256':cert_sha,
      'source_mps_fingerprint':source_hash,'initial_direct_energy_eh':initial_direct,'initial_norm':norm,
      'seed_energy_difference_eh':seed_diff,'fiedler_order':ix.tolist(),'n_threads':36,
      'cycle_tolerance_eh':cfg['cycle_tolerance_eh'],'sweeps':records,'cycles':cycles})
    atomic(HISTORY,hist)
    print('M2000_PRODUCTION_STARTED',flush=True)
    prior_ritz=None; prior_direct=initial_direct
    for sweep in range(1,int(cfg['max_sweeps'])+1):
        t=time.perf_counter()
        driver.dmrg(mpo,ket,n_sweeps=1,bond_dims=[2000],noises=[0.0],thrds=[1e-9],tol=0.0,iprint=1)
        dmrg_seconds=time.perf_counter()-t
        bds,dws,energies=driver.get_dmrg_results(); es=np.asarray(energies,dtype=float)
        if es.ndim>1: es=es[:,0]
        ritz=float(es[-1]); dw=float(np.asarray(dws,dtype=float).ravel()[-1]) if len(dws) else None
        ritz_delta=None if prior_ritz is None else ritz-prior_ritz
        driver.copy_mps(ket,'KET')
        te=time.perf_counter(); norm=float(np.real(driver.expectation(ket,identity,ket,iprint=0)))
        numerator=float(np.real(driver.expectation(ket,mpo,ket,iprint=0))); direct=numerator/norm
        expectation_seconds=time.perf_counter()-te
        direct_delta=direct-prior_direct
        peak_kib=int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        rec={'sweep':sweep,'bond_dimension':int(np.max(np.asarray(bds))) if len(bds) else None,
          'ritz_energy_eh':ritz,'ritz_delta_eh':ritz_delta,'direct_persisted_mps_energy_eh':direct,
          'direct_energy_delta_eh':direct_delta,'norm':norm,'discarded_weight':dw,
          'dmrg_wall_time_s':dmrg_seconds,'expectation_wall_time_s':expectation_seconds,
          'sweep_end_to_end_s':dmrg_seconds+expectation_seconds,'peak_rss_kib':peak_kib,
          'peak_rss_gib':peak_kib/1024**2}
        records.append(rec)
        if direct<best_energy:
            driver.copy_mps(ket,'KET_BEST'); best_energy=direct; best_sweep=sweep; best_dw=dw
        # FCI variational sanity check applies only to direct, normalized MPS expectation.
        if direct < float(cfg['certified_full_cas_reference_eh'])-1e-8:
            failure=f'Direct persisted-MPS energy {direct:.12f} Eh is below certified full-CAS reference beyond 1e-8 Eh'
        if sweep>=4 and sweep%2==0:
            delta_a=abs(float(records[-1]['direct_persisted_mps_energy_eh'])-float(records[-3]['direct_persisted_mps_energy_eh']))
            delta_b=abs(float(records[-2]['direct_persisted_mps_energy_eh'])-float(records[-4]['direct_persisted_mps_energy_eh']))
            stable=delta_a<=float(cfg['cycle_tolerance_eh']) and delta_b<=float(cfg['cycle_tolerance_eh'])
            cycle={'cycle_end_sweep':sweep,'cycle_sweeps':[sweep-1,sweep],
              'same_parity_delta_e_n_vs_n_minus_2_eh':delta_a,
              'same_parity_delta_e_n_minus_1_vs_n_minus_3_eh':delta_b,
              'stable':stable}
            cycles.append(cycle); cycle_streak=cycle_streak+1 if stable else 0
        else: cycle=None
        hist={'status':'running' if not failure else 'variational_violation','started_unix':started,
          'elapsed_s':time.monotonic()-monotonic,'source_checkpoint':'scratch_refinement::KET_BEST',
          'source_mps_fingerprint':source_hash,'fcidump_sha256':digest,'source_certification_sha256':cert_sha,
          'target_M':2000,'noise':0.0,'davidson_threshold':1e-9,'n_threads':36,
          'initial_direct_energy_eh':initial_direct,'initial_norm':initial_norm,
          'stable_cycles_required':2,'cycle_tolerance_eh':float(cfg['cycle_tolerance_eh']),
          'consecutive_stable_cycles':cycle_streak,'latest':rec,'latest_cycle':cycle,
          'sweeps':records,'cycles':cycles,'best_direct_energy_eh':best_energy,
          'best_sweep':best_sweep,'best_discarded_weight':best_dw,'failure_reason':failure,
          'scratch_path':str(D/'scratch')}
        atomic(HISTORY,hist)
        print('PRODUCTION_SWEEP '+json.dumps(rec|{'consecutive_stable_cycles':cycle_streak,'cycle':cycle,
          'best_direct_energy_eh':best_energy,'best_sweep':best_sweep}),flush=True)
        if failure: status='variational_violation'; break
        prior_ritz=ritz; prior_direct=direct
        if cycle_streak>=2: status='cycle_converged'; break
    else:
        status='sweep_cap_reached'
except Exception as e:
    failure=f'{type(e).__name__}: {e}'; status='failed'
    print('PRODUCTION_FAILURE '+failure,flush=True)
finally:
    try: driver.finalize()
    except Exception as e:
        failure=failure or f'driver.finalize failed: {type(e).__name__}: {e}'
        status='failed'
finished=time.time()
result={'status':status,'failure_reason':failure,'cycle_converged':status=='cycle_converged',
 'started_unix':started,'finished_unix':finished,'elapsed_s':time.monotonic()-monotonic,
 'hostname':socket.gethostname(),'git_commit':cfg['git_commit'],'block2':'0.5.3',
 'fcidump_sha256':hashlib.sha256(fc.read_bytes()).hexdigest(),'fiedler_order':cfg['ordering_indices'],
 'source_mps_fingerprint':source_hash,'source_certification_sha256':cfg['source_replay_certification_sha256'],
 'source_energy_eh':cfg['source_energy_eh'],'target_M':2000,'n_threads':36,'sweeps_completed':len(records),
 'sweeps':records,'cycles':cycles,'cycle_tolerance_eh':cfg['cycle_tolerance_eh'],
 'stable_cycles_required':2,'consecutive_stable_cycles':cycle_streak,
 'final_ritz_energy_eh':records[-1]['ritz_energy_eh'] if records else None,
 'final_direct_energy_eh':records[-1]['direct_persisted_mps_energy_eh'] if records else initial_direct,
 'best_direct_energy_eh':best_energy,'best_sweep':best_sweep,'best_discarded_weight':best_dw,
 'final_discarded_weight':records[-1]['discarded_weight'] if records else None,
 'peak_rss_gib':max((x['peak_rss_gib'] for x in records),default=None),
 'mean_late_sweep_time_s':float(np.mean([x['dmrg_wall_time_s'] for x in records[-4:]])) if records else None,
 'full_cas_reference_eh':cfg['certified_full_cas_reference_eh'],
 'best_minus_full_cas_eh':best_energy-float(cfg['certified_full_cas_reference_eh']),
 'best_minus_full_cas_mEh':(best_energy-float(cfg['certified_full_cas_reference_eh']))*1000,
 'mps_location':str(D/'scratch')+'::KET','best_mps_location':str(D/'scratch')+'::KET_BEST'}
atomic(RESULT,result)
atomic(HISTORY,{'status':status,'started_unix':started,'finished_unix':finished,
 'elapsed_s':result['elapsed_s'],'source_checkpoint':'scratch_refinement::KET_BEST',
 'source_mps_fingerprint':source_hash,'fcidump_sha256':result['fcidump_sha256'],
 'target_M':2000,'stable_cycles_required':2,'cycle_tolerance_eh':cfg['cycle_tolerance_eh'],
 'consecutive_stable_cycles':cycle_streak,'sweeps':records,'cycles':cycles,
 'latest':records[-1] if records else None,'best_direct_energy_eh':best_energy,
 'best_sweep':best_sweep,'best_discarded_weight':best_dw,'failure_reason':failure})
atomic(D/'production_summary.json',result)
STATUS.write_text(f'optimization_status={status}\nfinished_unix={finished}\nsweeps_completed={len(records)}\n')
print('PRODUCTION_OPTIMIZATION_FINISHED '+json.dumps({'status':status,'sweeps':len(records),
 'cycle_converged':status=='cycle_converged','final_direct_energy_eh':result['final_direct_energy_eh'],
 'best_direct_energy_eh':best_energy,'best_sweep':best_sweep}),flush=True)
if status in ('failed','variational_violation'): raise SystemExit(2)
