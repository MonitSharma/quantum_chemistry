#!/usr/bin/env python3
"""M=4000 production trajectory with a real first-sweep resource gate."""
import hashlib, json, os, resource, shutil, subprocess, sys, time, socket
from pathlib import Path
import numpy as np
from pyblock2.driver.core import DMRGDriver, SymmetryTypes
D = Path(__file__).resolve().parent
cfg = json.loads((D / 'configuration.json').read_text())
fc = Path(cfg['fcidump'])
HISTORY, RESULT, PROBE = (D / x for x in ('production_history.json','production_result.json','probe_result.json'))
def atomic(path, obj):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(obj, indent=2) + '\n')
    os.replace(tmp, path)
def fingerprint(path, tag='KET_BEST'):
    path=Path(path)
    files=sorted(path.glob(f'F.MPS.{tag}.*'))+sorted(path.glob(f'F.MPS.INFO.{tag}.*'))
    info=path/f'{tag}-mps_info.bin'
    if info.exists(): files.append(info)
    if not files: raise RuntimeError(f'No files found for MPS tag {tag} in {path}')
    h=hashlib.sha256()
    for f in files: h.update(f.name.encode()); h.update(f.read_bytes())
    return h.hexdigest()
def memory_info():
    vals={}
    for line in Path('/proc/meminfo').read_text().splitlines():
        k,_,v=line.partition(':')
        if k in ('MemTotal','MemAvailable'): vals[k]=int(v.split()[0])*1024
    return vals
def scratch_bytes(path):
    return int(subprocess.check_output(['du','-sb',str(path)],text=True).split()[0])
started=time.time(); mono=time.monotonic(); records=[]; cycles=[]; streak=0
source_energy=float(cfg['source_energy_eh']); best_energy=source_energy; best_sweep=0
best_dw=float(cfg['source_discarded_weight']); status='initializing'; failure=None
hist={'status':status,'started_unix':started,'source_checkpoint':cfg['source_scratch']+'::KET_BEST',
      'target_M':4000,'max_sweeps':40,'sweeps':[],'cycles':[],'stable_cycles_required':2,
      'cycle_tolerance_eh':1e-8}
atomic(HISTORY,hist)
driver=DMRGDriver(scratch=str(D/'scratch'),symm_type=SymmetryTypes.SU2,n_threads=36,stack_mem=20_000_000_000)
try:
    digest=hashlib.sha256(fc.read_bytes()).hexdigest()
    if digest!=cfg['fcidump_sha256']: raise RuntimeError('FCIDUMP SHA-256 mismatch')
    cert_path=Path(cfg['source_certification'])
    cert=json.loads(cert_path.read_text())
    cert_hash=hashlib.sha256(cert_path.read_bytes()).hexdigest()
    cbest=cert['checkpoints']['KET_BEST']
    if cert_hash!=cfg['source_certification_sha256'] or not cert.get('passed') or not cbest.get('passed'):
        raise RuntimeError('M=2000 KET_BEST replay certification failed or changed')
    if abs(float(cbest['replayed_energy_eh'])-source_energy)>1e-8: raise RuntimeError('Certified M=2000 energy mismatch')
    source_hash=fingerprint(D/'scratch','KET_BEST')
    if source_hash!=cfg['source_mps_fingerprint']: raise RuntimeError('Copied M=2000 KET_BEST fingerprint mismatch')
    driver.read_fcidump(filename=str(fc),pg='c1',iprint=0)
    h=np.asarray(driver.h1e); g=driver.unpack_g2e(driver.g2e,n_sites=int(driver.n_sites))
    ix=np.asarray(driver.orbital_reordering(h,g,method='fiedler'),dtype=int)
    if ix.tolist()!=cfg['fiedler_order']: raise RuntimeError(f'Fiedler ordering mismatch: {ix.tolist()}')
    if int(driver.n_sites)!=20 or int(driver.n_elec)!=30 or int(driver.spin)!=0: raise RuntimeError('System mismatch')
    h=h[np.ix_(ix,ix)]; g=g[np.ix_(ix,ix,ix,ix)]
    sym=[int(x) for x in driver.orb_sym] if driver.orb_sym is not None else None
    if sym is not None: sym=[sym[i] for i in ix]
    driver.initialize_system(n_sites=20,n_elec=30,spin=0,orb_sym=sym)
    mpo=driver.get_qc_mpo(h1e=h,g2e=g,ecore=float(driver.ecore),unpack_g2e=False,iprint=0)
    ident=driver.get_identity_mpo()
    ket=driver.load_mps('KET_BEST',nroots=1); driver.fix_restarting_mps(ket)
    norm=float(np.real(driver.expectation(ket,ident,ket,iprint=0)))
    numerator=float(np.real(driver.expectation(ket,mpo,ket,iprint=0))); direct=numerator/norm
    if abs(direct-source_energy)>1e-8: raise RuntimeError(f'Copied M=2000 seed differs by {direct-source_energy:.3e} Eh')
    driver.copy_mps(ket,'KET')
    mem_before=memory_info()
    hist.update({'status':'probe','initial_direct_energy_eh':direct,'initial_norm':norm,
      'source_mps_fingerprint':source_hash,'source_certification_sha256':cert_hash,
      'fcidump_sha256':digest,'fiedler_order':ix.tolist(),'memory_before_probe':mem_before,
      'sweeps':records,'cycles':cycles})
    atomic(HISTORY,hist)
    print(json.dumps({'event':'m2000_warm_start_verified','source_energy_eh':direct,'norm':norm,
      'source_fingerprint':source_hash,'n_threads':36,'target_M':4000}),flush=True)
    print('M4000_RESOURCE_PROBE_STARTED',flush=True)
    prior_ritz=None; prior_direct=direct
    for sweep in range(1,41):
        t=time.perf_counter()
        driver.dmrg(mpo,ket,n_sweeps=1,bond_dims=[4000],noises=[0.0],thrds=[1e-9],tol=0.0,iprint=1)
        dmrg_s=time.perf_counter()-t
        bds,dws,energies=driver.get_dmrg_results(); es=np.asarray(energies,dtype=float)
        if es.ndim>1: es=es[:,0]
        ritz=float(es[-1]); dw=float(np.asarray(dws,dtype=float).ravel()[-1]) if len(dws) else None
        ritz_delta=None if prior_ritz is None else ritz-prior_ritz
        driver.copy_mps(ket,'KET')
        te=time.perf_counter(); norm=float(np.real(driver.expectation(ket,ident,ket,iprint=0)))
        numerator=float(np.real(driver.expectation(ket,mpo,ket,iprint=0))); direct=numerator/norm
        exp_s=time.perf_counter()-te
        rec={'sweep':sweep,'bond_dimension':int(np.max(np.asarray(bds))) if len(bds) else 4000,
          'ritz_energy_eh':ritz,'ritz_delta_eh':ritz_delta,'direct_persisted_mps_energy_eh':direct,
          'direct_energy_delta_eh':direct-prior_direct,'norm':norm,'discarded_weight':dw,
          'dmrg_wall_time_s':dmrg_s,'expectation_wall_time_s':exp_s,'sweep_end_to_end_s':dmrg_s+exp_s,
          'peak_rss_kib':int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
          'peak_rss_gib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024**2,
          'scratch_size_bytes':scratch_bytes(D/'scratch')}
        records.append(rec)
        if direct<best_energy:
            driver.copy_mps(ket,'KET_BEST'); best_energy=direct; best_sweep=sweep; best_dw=dw
        if direct<float(cfg['full_cas_reference_eh'])-1e-8:
            failure='Direct persisted-MPS expectation is below the certified full-CAS reference by more than 1e-8 Eh'
        cycle=None
        if sweep>=4 and sweep%2==0:
            da=abs(records[-1]['direct_persisted_mps_energy_eh']-records[-3]['direct_persisted_mps_energy_eh'])
            db=abs(records[-2]['direct_persisted_mps_energy_eh']-records[-4]['direct_persisted_mps_energy_eh'])
            cycle={'cycle_end_sweep':sweep,'cycle_sweeps':[sweep-1,sweep],
              'same_parity_delta_e_n_vs_n_minus_2_eh':da,
              'same_parity_delta_e_n_minus_1_vs_n_minus_3_eh':db,
              'stable':da<=1e-8 and db<=1e-8}
            cycles.append(cycle); streak=streak+1 if cycle['stable'] else 0
        probe_data=None
        if sweep==1:
            mi=memory_info(); peak=rec['peak_rss_gib']; total=mi['MemTotal']/1024**3
            required=max(128.0,1.5*peak)
            # Reload the durable KET file from Block2 scratch and re-evaluate it.
            reloaded=driver.load_mps('KET',nroots=1); driver.fix_restarting_mps(reloaded)
            rn=float(np.real(driver.expectation(reloaded,ident,reloaded,iprint=0)))
            re=float(np.real(driver.expectation(reloaded,mpo,reloaded,iprint=0)))/rn
            reload_diff=abs(re-direct)
            disk=shutil.disk_usage(D)
            probe_data={'sweep':1,'starting_m2000_direct_energy_eh':source_energy,
              'ritz_energy_eh':ritz,'post_sweep_direct_energy_eh':direct,'discarded_weight':dw,
              'dmrg_wall_time_s':dmrg_s,'expectation_wall_time_s':exp_s,
              'end_to_end_s':dmrg_s+exp_s,'peak_rss_gib':peak,
              'mem_total_gib':total,'mem_available_before_gib':cfg['prelaunch_mem_available_bytes']/1024**3,
              'mem_available_after_setup_before_sweep_gib':mem_before['MemAvailable']/1024**3,
              'mem_available_after_gib':mi['MemAvailable']/1024**3,
              'available_memory_required_gib':required,'scratch_size_bytes':rec['scratch_size_bytes'],
              'disk_free_gib':disk.free/1024**3,'checkpoint_reload_energy_eh':re,
              'checkpoint_reload_norm':rn,'checkpoint_reload_difference_eh':reload_diff,
              'gates':{'runtime_pass':dmrg_s<=1800,'peak_rss_pass':peak<0.5*total,
                'memory_headroom_pass':mi['MemAvailable']>=required*1024**3,
                'variational_pass':direct>=float(cfg['full_cas_reference_eh'])-1e-8,
                'no_large_worsening_pass':direct<=source_energy+1e-4,
                'checkpoint_integrity_pass':reload_diff<=1e-8 and abs(rn-norm)<=1e-8,
                'durable_checkpoint_pass':(D/'scratch'/'KET-mps_info.bin').is_file()}}
            probe_data['safe_to_continue']=all(probe_data['gates'].values())
            atomic(PROBE,probe_data)
            (D/'probe_time.txt').write_text('probe_sweep=1\nDMRG_seconds='+str(dmrg_s)+'\nexpectation_seconds='+str(exp_s)+'\nend_to_end_seconds='+str(dmrg_s+exp_s)+'\npeak_RSS_GiB='+str(peak)+'\nMemAvailable_before_GiB='+str(probe_data['mem_available_before_gib'])+'\nMemAvailable_after_GiB='+str(probe_data['mem_available_after_gib'])+'\nscratch_bytes='+str(rec['scratch_size_bytes'])+'\n')
            print('M4000_PROBE_RESULT '+json.dumps(probe_data),flush=True)
            if not probe_data['safe_to_continue']:
                status='probe_gate_failed'; failure='One or more post-probe resource or numerical safety gates failed'; break
            status='production'; print('M4000_PROBE_GATE_PASSED_CONTINUING_SAME_TRAJECTORY',flush=True)
        if sweep>=4 and streak>=2:
            status='cycle_converged'; break
        if failure: status='variational_violation'; break
        hist={'status':status,'started_unix':started,'elapsed_s':time.monotonic()-mono,
          'source_checkpoint':cfg['source_scratch']+'::KET_BEST','source_mps_fingerprint':source_hash,
          'source_certification_sha256':cert_hash,'fcidump_sha256':digest,'target_M':4000,
          'noise':0.0,'davidson_threshold':1e-9,'n_threads':36,'initial_direct_energy_eh':source_energy,
          'stable_cycles_required':2,'cycle_tolerance_eh':1e-8,'consecutive_stable_cycles':streak,
          'latest':rec,'latest_cycle':cycle,'probe_result':probe_data,'sweeps':records,'cycles':cycles,
          'best_direct_energy_eh':best_energy,'best_sweep':best_sweep,'best_discarded_weight':best_dw,
          'failure_reason':failure,'scratch_path':str(D/'scratch')}
        atomic(HISTORY,hist)
        print('PRODUCTION_SWEEP '+json.dumps(rec|{'consecutive_stable_cycles':streak,'cycle':cycle,
          'best_direct_energy_eh':best_energy,'best_sweep':best_sweep}),flush=True)
        if failure: status='variational_violation'; break
        prior_ritz=ritz; prior_direct=direct
    else: status='sweep_cap_reached'
except Exception as e:
    failure=f'{type(e).__name__}: {e}'; status='failed'; print('PRODUCTION_FAILURE '+failure,flush=True)
finally:
    try: driver.finalize()
    except Exception as e: failure=failure or f'finalize: {e}'; status='failed'
finished=time.time(); total_elapsed=time.monotonic()-mono
result={'status':status,'failure_reason':failure,'cycle_converged':status=='cycle_converged',
 'started_unix':started,'finished_unix':finished,'elapsed_s':total_elapsed,'hostname':socket.gethostname(),
 'git_commit':cfg['git_commit'],'block2':cfg['block2'],'fcidump_sha256':cfg['fcidump_sha256'],
 'fiedler_order':cfg['fiedler_order'],'source_checkpoint':cfg['source_scratch']+'::KET_BEST',
 'source_mps_fingerprint':cfg['source_mps_fingerprint'],'source_certification_sha256':cfg['source_certification_sha256'],
 'source_energy_eh':source_energy,'target_M':4000,'n_threads':36,'sweeps_completed':len(records),
 'sweeps':records,'cycles':cycles,'cycle_tolerance_eh':1e-8,'stable_cycles_required':2,
 'consecutive_stable_cycles':streak,'probe':json.loads(PROBE.read_text()) if PROBE.exists() else None,
 'final_ritz_energy_eh':records[-1]['ritz_energy_eh'] if records else None,
 'final_direct_energy_eh':records[-1]['direct_persisted_mps_energy_eh'] if records else None,
 'best_direct_energy_eh':best_energy,'best_sweep':best_sweep,'best_discarded_weight':best_dw,
 'final_discarded_weight':records[-1]['discarded_weight'] if records else None,
 'peak_rss_gib':max((r['peak_rss_gib'] for r in records),default=None),
 'mean_late_sweep_time_s':float(np.mean([r['sweep_end_to_end_s'] for r in records[-4:]])) if records else None,
 'full_cas_reference_eh':cfg['full_cas_reference_eh'],
 'best_minus_full_cas_eh':best_energy-float(cfg['full_cas_reference_eh']),
 'best_minus_full_cas_mEh':(best_energy-float(cfg['full_cas_reference_eh']))*1000,
 'mps_location':str(D/'scratch')+'::KET','best_mps_location':str(D/'scratch')+'::KET_BEST'}
atomic(RESULT,result)
atomic(HISTORY,{'status':status,'started_unix':started,'finished_unix':finished,'elapsed_s':total_elapsed,
 'source_checkpoint':result['source_checkpoint'],'source_mps_fingerprint':source_hash,
 'fcidump_sha256':cfg['fcidump_sha256'],'target_M':4000,'stable_cycles_required':2,
 'cycle_tolerance_eh':1e-8,'consecutive_stable_cycles':streak,'sweeps':records,'cycles':cycles,
 'latest':records[-1] if records else None,'probe_result':result['probe'],'best_direct_energy_eh':best_energy,
 'best_sweep':best_sweep,'best_discarded_weight':best_dw,'failure_reason':failure,'scratch_path':str(D/'scratch')})
(D/'workflow_status.txt').write_text(f'workflow_state={status}\nfinished_unix={finished}\nsweeps_completed={len(records)}\n')
print('M4000_OPTIMIZATION_FINISHED '+json.dumps({'status':status,'sweeps':len(records),
 'cycle_converged':result['cycle_converged'],'best_direct_energy_eh':best_energy}),flush=True)
if status in ('failed','variational_violation'): raise SystemExit(2)
