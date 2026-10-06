"""Detached N2 follow-up: guarded continuations, sweep scaling, evidence search.

All source tensors remain immutable. Each job gets a hashed copy, persistent
per-sweep retained energies, a separate final replay, RSS and runtime guards.
No reported missing checkpoint is regenerated or certified by this workflow.
"""
from pathlib import Path
import argparse
import datetime as dt
import hashlib
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = Path(__file__).resolve()
C = ROOT / 'results/n2_phase2/production/followup_20261002'
OLD = ROOT / 'results/n2_phase2/production/refinement_20261001'
PY = sys.executable
sys.path.insert(0, str(ROOT / 'chemistry/validate'))
from dmrg import atomic_write_json, stable_hash


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024**2), b''):
            h.update(chunk)
    return h.hexdigest()


def read(p):
    return json.loads(Path(p).read_text())


def save(p, data):
    atomic_write_json(Path(p), data)


def env(threads):
    return dict(os.environ, OMP_NUM_THREADS=str(threads), MKL_NUM_THREADS='1',
                OPENBLAS_NUM_THREADS='1', OMP_DYNAMIC='FALSE',
                OMP_PROC_BIND='close', OMP_PLACES='cores')


def files(scratch, tag):
    out = sorted(p for p in Path(scratch).iterdir() if p.name == f'{tag}-mps_info.bin'
                 or p.name.startswith((f'F.MPS.{tag}.', f'F.MPS.INFO.{tag}.')))
    if not (Path(scratch) / f'{tag}-mps_info.bin').is_file():
        raise RuntimeError(f'Missing MPS info for {tag}')
    if len(out) < 4 or any(not p.is_file() or p.is_symlink() for p in out):
        raise RuntimeError('Invalid checkpoint file set')
    return out


def manifest(scratch, tag):
    return [{'name': p.name, 'bytes': p.stat().st_size, 'sha256': sha(p)}
            for p in files(scratch, tag)]


def verify(scratch, records):
    for item in records:
        if sha(Path(scratch) / item['name']) != item['sha256']:
            raise RuntimeError('Source/copy tensor changed: ' + item['name'])


def clone(meta, destination, records=None):
    destination.mkdir(parents=True, exist_ok=False)
    source = Path(meta['scratch'])
    records = records or manifest(source, meta['mps_tag'])
    verify(source, records)
    scratch = destination / 'scratch'
    scratch.mkdir()
    for item in records:
        shutil.copy2(source / item['name'], scratch / item['name'])
    verify(scratch, records)
    verify(source, records)
    save(destination / 'SOURCE_MANIFEST.json', {'source_metadata': meta,
         'source_scratch': str(source), 'files': records, 'copied_utc': now()})
    copied = dict(meta, scratch=str(scratch))
    save(destination / 'METADATA.json', copied)
    return copied


def open_state(meta):
    import numpy as np
    from run_n2_analysis import reopen_mps
    fcidump = Path(meta['fcidump_path'])
    if sha(fcidump) != meta['fcidump_sha256']:
        raise RuntimeError('Hamiltonian hash mismatch')
    ordering = list(map(int, meta['ordering_indices']))
    if stable_hash({'ordering_indices': ordering}) != meta['ordering_sha256']:
        raise RuntimeError('Orbital-ordering digest mismatch')
    driver, ket = reopen_mps(meta, fcidump, Path(meta['scratch']), stack_mem_gb=32)
    if abs(float(driver.ecore) - float(meta['ecore'])) > 1e-12:
        raise RuntimeError('Core-energy convention mismatch')
    h1 = np.asarray(driver.h1e)
    g2 = driver.unpack_g2e(driver.g2e, n_sites=int(driver.n_sites))
    if str(meta.get('ordering_method', 'none')).lower() != 'none':
        h1 = h1[np.ix_(ordering, ordering)]
        g2 = g2[np.ix_(ordering, ordering, ordering, ordering)]
    mpo = driver.get_qc_mpo(h1e=h1, g2e=g2, ecore=float(meta['ecore']),
                            unpack_g2e=False, iprint=0)
    return driver, ket, mpo


def expectation(driver, ket, mpo):
    numerator = float(driver.expectation(ket, mpo, ket, iprint=0))
    norm = float(driver.expectation(ket, driver.get_identity_mpo(), ket, iprint=0))
    if not math.isfinite(numerator) or not math.isfinite(norm) or abs(norm - 1) > 1e-8:
        raise RuntimeError(f'Invalid retained expectation/norm: {numerator}, {norm}')
    return numerator / norm, norm, numerator


def evaluate(folder):
    meta = read(folder / 'METADATA.json')
    start = time.monotonic()
    driver, ket, mpo = open_state(meta)
    e, norm, numerator = expectation(driver, ket, mpo)
    save(folder / 'REPLAY.json', {'utc': now(), 'energy_eh': e,
         'norm_squared': norm, 'expectation_eh': numerator,
         'seconds': time.monotonic() - start, 'fcidump_sha256': meta['fcidump_sha256'],
         'ordering_sha256': meta['ordering_sha256'], 'mps_tag': meta['mps_tag'],
         'n_sites': meta['n_sites'], 'n_electrons': meta['n_electrons'],
         'two_s': meta['two_s'], 'stored_bond_dimension': int(ket.info.bond_dim)})


def independent_replay(meta, folder):
    source_records = manifest(meta['scratch'], meta['mps_tag'])
    clone(meta, folder, source_records)
    with (folder / 'replay.log').open('w') as log:
        command = ['numactl', '--all',
                   '--physcpubind='+','.join(map(str,meta['audit_cores'])),
                   '--interleave='+','.join(map(str,meta['audit_nodes'])),
                   PY, '-u', str(SCRIPT), '--evaluate', str(folder)]
        subprocess.run(command,
                       cwd=ROOT, env=env(meta['n_threads']), stdout=log,
                       stderr=subprocess.STDOUT, check=True, timeout=2400)
    verify(meta['scratch'], source_records)
    return read(folder / 'REPLAY.json')


def worker(job_path):
    import numpy as np
    job = read(job_path)
    out = Path(job['directory'])
    meta = read(out / 'METADATA.json')
    meta['n_threads'] = job['threads']
    meta['audit_cores'] = job['core_binding']
    meta['audit_nodes'] = job['memory_nodes']
    save(out / 'METADATA.json', meta)
    source_record = read(out / 'SOURCE_MANIFEST.json')
    driver, initial, mpo = open_state(meta)
    initial_energy, initial_norm, _ = expectation(driver, initial, mpo)
    if abs(initial_energy - job['source_energy_eh']) > 1e-8:
        raise RuntimeError('Warm-start energy does not match verified source')
    ket = driver.copy_mps(initial, 'FOLLOWUP_WORK')
    driver.copy_mps(initial, 'FOLLOWUP_BEST')
    best_energy = initial_energy
    best_index = 0
    records = []
    start = time.monotonic()
    for index in range(1, job['sweeps'] + 1):
        noise = 0.0 if job['bond_dimension'] == 2500 else [1e-6, 1e-7, 1e-8, 0.0][min(index-1,3)]
        t = time.monotonic()
        direction_before = {'center': int(ket.center), 'dot': int(ket.dot),
                            'canonical_form': str(ket.canonical_form)}
        driver.dmrg(mpo, ket, n_sweeps=1, bond_dims=[job['bond_dimension']],
                    noises=[noise], thrds=[1e-9], tol=1e-8, iprint=1)
        dmrg_seconds = time.monotonic() - t
        bonds, discarded, energies = driver.get_dmrg_results()
        ritz = float(np.asarray(energies).reshape(-1)[-1])
        retained, norm, numerator = expectation(driver, ket, mpo)
        if retained < best_energy:
            driver.copy_mps(ket, 'FOLLOWUP_BEST')
            best_energy, best_index = retained, index
        record = {'sweep': index, 'bond_dimension': job['bond_dimension'],
                  'optimizer_ritz_energy_eh': ritz, 'retained_energy_eh': retained,
                  'retained_numerator_eh': numerator, 'norm_squared': norm,
                  'discarded_weight': float(np.asarray(discarded).reshape(-1)[-1]),
                  'noise': noise, 'davidson_threshold': 1e-9,
                  'dmrg_seconds': dmrg_seconds, 'total_sweep_seconds': time.monotonic()-t,
                  'direction_before': direction_before, 'utc': now(),
                  'best_retained_energy_eh': best_energy, 'best_sweep': best_index,
                  'working_checkpoint': manifest(meta['scratch'], 'FOLLOWUP_WORK'),
                  'best_checkpoint': manifest(meta['scratch'], 'FOLLOWUP_BEST')}
        records.append(record)
        save(out / f'SWEEP_{index:03d}.json', record)
        save(out / 'SWEEP_PROGRESS.json', {'phase': 'optimizing', 'sweeps_completed': index,
             'requested_sweeps': job['sweeps'], 'best_energy_eh': best_energy,
             'best_sweep': best_index, 'records': records})
        print(f'PERSISTED sweep={index} retained={retained:.14f} best={best_energy:.14f}', flush=True)
    final_meta = dict(meta, mps_tag='FOLLOWUP_BEST')
    save(out / 'BEST_METADATA.json', final_meta)
    replay = independent_replay(final_meta, out / 'final_replay')
    if abs(replay['energy_eh'] - best_energy) > 1e-8:
        raise RuntimeError('Final independently replayed state differs from saved expectation')
    verify(source_record['source_scratch'], source_record['files'])
    tail = [x['retained_energy_eh'] for x in records if x['noise'] == 0][-4:]
    spread = max(tail)-min(tail) if len(tail)>=4 else None
    ritz_tail = [x['optimizer_ritz_energy_eh'] for x in records if x['noise'] == 0][-4:]
    retained_stable = spread is not None and spread <= 1e-7
    result = {'phase': 'complete', 'completed_sweeps': len(records),
              'requested_sweeps': job['sweeps'], 'energy_eh': replay['energy_eh'],
              'source_energy_eh': initial_energy, 'initial_norm_squared': initial_norm,
              'gain_microha': (initial_energy-replay['energy_eh'])*1e6,
              'best_sweep': best_index, 'retained_tail_spread_eh': spread,
              'retained_stability_gate_eh': 1e-7, 'retained_stability_gate_pass': retained_stable,
              'ritz_solver_gate_pass': len(ritz_tail)==4 and max(abs(b-a) for a,b in zip(ritz_tail,ritz_tail[1:]))<=1e-8,
              'optimization_complete': job['kind'] != 'benchmark',
              'representation_converged': False, 'exact_ground_state_certified': False,
              'source_unchanged': True, 'final_replay_match': True,
              'metadata': final_meta, 'checkpoint_files': manifest(meta['scratch'],'FOLLOWUP_BEST'),
              'mean_dmrg_sweep_seconds': sum(x['dmrg_seconds'] for x in records)/len(records),
              'sweep_seconds': [x['dmrg_seconds'] for x in records],
              'optimization_wall_seconds': time.monotonic()-start,
              'source_git_sha': subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
              'note': 'Gate permits a bounded larger-M experiment; it is not an exactness certificate.'}
    save(out / 'FINAL_SUMMARY.json', result)
    save(out / 'SWEEP_PROGRESS.json', dict(phase='complete', records=records))


def resource_snapshot(cores, nodes, rss_cap):
    import psutil
    usage = psutil.cpu_percent(interval=2, percpu=True)
    busy = sum(max(usage[c],usage[c+72]) for c in cores)/len(cores)
    reclaimable = 0.0
    node_data = {}
    for node in nodes:
        lines = Path(f'/sys/devices/system/node/node{node}/meminfo').read_text().splitlines()
        values = {line.split()[2]: int(line.split()[3])*1024 for line in lines}
        budget = (values['MemFree:']+values['Inactive(file):']+values['SReclaimable:'])/2**30
        node_data[str(node)] = {'free_gib':values['MemFree:']/2**30,
                                'conservative_reclaimable_gib':budget}
        reclaimable += budget
    available = psutil.virtual_memory().available/2**30
    snapshot = {'utc':now(),'available_gib':available,'pair_reclaimable_gib':reclaimable,
                'nodes':node_data,'physical_core_busy_percent':busy,
                'disk_free_gib':shutil.disk_usage(ROOT).free/2**30,
                'scheduler_commands':{x:shutil.which(x) for x in ['squeue','sbatch','qstat']},
                'top_processes':subprocess.check_output(['ps','-eo','pid,pcpu,rss,args','--sort=-pcpu'],text=True).splitlines()[:12]}
    if busy > 15 or reclaimable < rss_cap+15 or available < rss_cap+35:
        raise RuntimeError('Resource gate failed: '+json.dumps(snapshot))
    if snapshot['disk_free_gib'] < 100:
        raise RuntimeError('Insufficient scratch space')
    return snapshot


def run_guarded(name, cores, nodes, threads, rss_cap, hours, args):
    import psutil
    snapshot = resource_snapshot(cores,nodes,rss_cap)
    save(C / f'{name}_RESOURCE_CHECK.json',snapshot)
    log_path=C/f'{name}.log'
    command=['nohup','numactl','--all',f"--physcpubind={','.join(map(str,cores))}",
             f"--interleave={','.join(map(str,nodes))}",PY,'-u',str(SCRIPT),*args]
    with log_path.open('ab') as log:
        proc=subprocess.Popen(command,cwd=ROOT,env=env(threads),stdin=subprocess.DEVNULL,
                              stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        save(C/f'{name}_LAUNCH.json',{'pid':proc.pid,'command':command,'started_utc':now(),
             'rss_cap_gib':rss_cap,'runtime_hours':hours,'threads':threads})
        (C/f'{name}.pid').write_text(str(proc.pid)+'\n')
        start=time.monotonic();peak=0.0;stop_reason=None
        while proc.poll() is None:
            try:
                p=psutil.Process(proc.pid)
                rss=sum(x.memory_info().rss for x in [p]+p.children(recursive=True) if x.is_running())/2**30
                peak=max(peak,rss)
            except (psutil.NoSuchProcess,psutil.AccessDenied):rss=0
            if rss>=rss_cap:stop_reason='sampled_process_tree_memory_guard'
            elif time.monotonic()-start>hours*3600:stop_reason='runtime_guard'
            elif psutil.virtual_memory().available/2**30<15:stop_reason='system_memory_reserve_guard'
            if stop_reason:
                os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL);proc.wait()
            save(C/f'{name}_STATUS.json',{'utc':now(),'pid':proc.pid,'running':proc.poll() is None,
                 'peak_sampled_rss_gib':peak,'elapsed_seconds':time.monotonic()-start,
                 'exit_code':proc.poll(),'stop_reason':stop_reason,'log':str(log_path)})
            if proc.poll() is None:time.sleep(15)
    save(C/f'{name}_STATUS.json',{'utc':now(),'pid':proc.pid,'running':False,
         'peak_sampled_rss_gib':peak,'elapsed_seconds':time.monotonic()-start,
         'exit_code':proc.returncode,'stop_reason':stop_reason,'log':str(log_path)})
    if proc.returncode:
        raise RuntimeError(f'{name} exited {proc.returncode}; preserve checkpoint and inspect {log_path}')


def optimize(name,source_meta,source_energy,bond,sweeps,cores,nodes,threads,cap,hours,kind):
    out=C/name
    records=manifest(source_meta['scratch'],source_meta['mps_tag'])
    clone(source_meta,out,records)
    job={'directory':str(out),'source_energy_eh':source_energy,'threads':threads,
         'bond_dimension':bond,'sweeps':sweeps,'kind':kind,'prepared_utc':now(),
         'source_files':records,'energy_tolerance_eh':1e-8,'stack_memory_gb':32,
         'core_binding':cores,'memory_nodes':nodes}
    save(out/'JOB.json',job)
    run_guarded(name,cores,nodes,threads,cap,hours,['--worker',str(out/'JOB.json')])
    return read(out/'FINAL_SUMMARY.json')


def lane(tag):
    plan=read(C/'PLAN.json')
    try:
        source=plan['anchors'][tag];meta=source['metadata'];e=source['energy_eh']
        if tag=='0p90':
            result=optimize('0p90_M3000',meta,e,3000,12,list(range(18)),[0,1],18,190,24,'refinement')
        else:
            b18=optimize('3p00_benchmark18',meta,e,2500,1,list(range(36,54)),[2,3],18,180,2,'benchmark')
            b36=optimize('3p00_benchmark36',meta,e,2500,1,list(range(36,72)),[2,3],36,180,2,'benchmark')
            speedup=b18['mean_dmrg_sweep_seconds']/b36['mean_dmrg_sweep_seconds']
            delta=abs(b18['energy_eh']-b36['energy_eh'])
            if delta>1e-7:raise RuntimeError('Thread benchmark produced inconsistent retained states')
            threads=36 if speedup>=1.2 else 18
            save(C/'SWEEP_THREAD_CALIBRATION.json',{'speedup_36_vs_18':speedup,
                 'retained_energy_difference_eh':delta,'selected_threads':threads,
                 'measurements':[b18['mean_dmrg_sweep_seconds'],b36['mean_dmrg_sweep_seconds']],
                 'limitation':'One identical first sweep per setting; no repeated timing or M3000 scaling claim.'})
            cores=list(range(36,36+threads))
            continuation=optimize('3p00_M2500_continuation',meta,e,2500,8,cores,[2,3],threads,180,10,'continuation')
            if not continuation['retained_stability_gate_pass']:
                raise RuntimeError('M2500 retained-energy stability gate failed; no automatic M3000 escalation')
            result=optimize('3p00_M3000',continuation['metadata'],continuation['energy_eh'],
                            3000,12,cores,[2,3],threads,220,24,'refinement')
        save(C/f'LANE_{tag}.json',{'phase':'complete','utc':now(),'result':result})
    except BaseException as exc:
        save(C/f'LANE_{tag}.json',{'phase':'stopped_for_review','utc':now(),
                                 'error':repr(exc),'traceback':traceback.format_exc()})
        raise


def evidence():
    roots=[Path('/home/hclau/quantum_chem'),ROOT,Path('/home/hclau/quantum_chemistry')]
    checkpoints=[];candidates=[];archives=[]
    for root in roots:
        for parent,dirs,names in os.walk(root):
            dirs[:]=[d for d in dirs if d not in ['.git','.venv','node_modules','__pycache__','.cache']]
            for name in names:
                p=Path(parent)/name
                if name.endswith('mps_info.bin'):checkpoints.append(str(p))
                if name.lower().endswith('.fcidump') and p.stat().st_size<100*1024**2:
                    candidates.append({'path':str(p),'sha256':sha(p)})
                if name.endswith(('.tar','.tar.gz','.tgz','.zip')) and any(k in str(p).lower() for k in ['n2','overnight','hpc','archive']):archives.append(str(p))
    old=read(ROOT/'results/n2_phase2/provenance/FCIDUMP_PROVENANCE_AUDIT.json')
    historical=[x for x in candidates if x['sha256']==old['historical_sha256']]
    live=[x for x in candidates if x['sha256']==old['live_sha256']]
    comparison=None
    if historical and live:
        import numpy as np
        from pyscf.tools import fcidump
        a=fcidump.read(historical[0]['path'],verbose=False)
        b=fcidump.read(live[0]['path'],verbose=False)
        comparison={'h1e_max_abs_difference':float(np.max(np.abs(a['H1']-b['H1']))),
                    'g2e_max_abs_difference':float(np.max(np.abs(a['H2']-b['H2']))),
                    'ecore_difference':float(a['ECORE']-b['ECORE']),
                    'historical_header':{k:a.get(k) for k in ['NORB','NELEC','MS2','ORBSYM']},
                    'live_header':{k:b.get(k) for k in ['NORB','NELEC','MS2','ORBSYM']}}
    save(C/'FCIDUMP_SEARCH_AUDIT.json',{'utc':now(),'roots':list(map(str,roots)),
         'fcidump_files':candidates,'archive_candidates':archives,'historical_matches':historical,
         'live_matches':live,'integral_comparison':comparison,
         'verdict':'INTEGRAL_COMPARISON_RECORDED' if comparison else 'HISTORICAL_BYTES_UNAVAILABLE',
         'note':'No equivalence inferred from hash-only evidence; missing source bytes remain a blocker.'})
    n=read(ROOT/'results/project_state/CANONICAL_STATUS.json')['systems']['n2']
    states={}
    for key,g in n['geometries'].items():
        if key in ['0.90A','3.00A']:continue
        p=ROOT/g['our_best_variational']['result_path'];meta=read(p)
        expected=Path(meta['scratch'])
        sibling=p.parent/'scratch'
        located=expected if expected.exists() else sibling if sibling.exists() else None
        state={'original_result':str(p),'original_result_sha256':sha(p),
               'recorded_scratch':str(expected),'located_scratch':str(located) if located else None,
               'historical_replayed_energy_eh':g['our_best_variational']['energy_eh'],
               'source_optimizer_energy_eh':meta.get('latest_variational_energy'),
               'status':'MISSING_RETAINED_TENSORS' if located is None else 'FOUND_PENDING_REPLAY'}
        if located:
            meta['scratch']=str(located)
            meta.update(n_threads=1,audit_cores=[26],audit_nodes=[1])
            if not Path(meta['fcidump_path']).exists():
                matches=[x for x in candidates if x['sha256']==meta['fcidump_sha256']]
                if not matches:raise RuntimeError('Cannot locate hash-matched Hamiltonian for '+key)
                meta['fcidump_path']=matches[0]['path']
            replay=independent_replay(meta,C/'geometry_audits'/key)
            state.update(status='RETAINED_STATE_REPLAYED_SOURCE_MISMATCH_PRESERVED',replay=replay)
        states[key]=state
    save(C/'SEVEN_GEOMETRY_EVIDENCE_AUDIT.json',{'utc':now(),'states':states,
         'all_checkpoint_locations':checkpoints,
         'note':'Historical mismatches and source metadata preserved; no fabricated replay or new random-start production.'})


def prepare():
    C.mkdir(parents=True,exist_ok=False)
    inputs={}
    for tag in ['0p90','3p00']:
        meta=read(OLD/tag/'result.json')
        if tag=='0p90':
            cert=read(OLD/tag/'REPLAY_RECOVERY_CERTIFICATE.json')
            if sha(OLD/tag/'result.json')!=cert['source_result_sha256']:raise RuntimeError('0.90 metadata changed')
            for item in cert['retained_files']:
                if sha(item['path'])!=item['sha256']:raise RuntimeError('0.90 source changed')
            e=read(OLD/tag/'FINAL_SUMMARY.json')['energy_eh'];meta['mps_tag']='KET'
        else:
            cert=read(OLD/tag/'interrupted_checkpoint_audit/MANIFEST.json')
            verify(meta['scratch'],cert['checkpoint_files'])
            audit=read(OLD/tag/'interrupted_checkpoint_audit/AUDIT_REPORT.json')
            if not audit['verified_retained_state'] or not audit['source_unchanged']:raise RuntimeError('3.00 audit gate failed')
            e=audit['energy_eh'];meta['mps_tag']='KET_BEST'
        copied=clone(meta,C/f'{tag}_verified_source')
        inputs[tag]={'metadata':copied,'energy_eh':e,
                     'original_result':str(OLD/tag/'result.json'),
                     'original_result_sha256':sha(OLD/tag/'result.json'),
                     'checkpoint_files':manifest(copied['scratch'],copied['mps_tag'])}
    save(C/'PREPARE_RESOURCE_CHECK_0p90.json',resource_snapshot(list(range(18)),[0,1],190))
    save(C/'PREPARE_RESOURCE_CHECK_3p00.json',resource_snapshot(list(range(36,72)),[2,3],220))
    save(C/'PLAN.json',{'created_utc':now(),'anchors':inputs,'stage_plan':{
         '0p90':'M3000, maximum12 sweeps, 18 threads, RSS190GiB, runtime24h',
         '3p00':'one-sweep 18/36 thread comparison; 8 zero-noise M2500 sweeps; retained-stability gate; maximum12 M3000 sweeps',
         '3p00_caps':'benchmark2h each/RSS180GiB, continuation10h/RSS180GiB, M3000 24h/RSS220GiB',
         'noise_M3000':[1e-6,1e-7,1e-8,0.0],'final_davidson_threshold':1e-9,
         'retained_stability_gate_eh':1e-7,'notes':'No extrapolated/certified energy; job phases stop on replay or resource failure.'},
         'source_files_sha256':{str(p.relative_to(ROOT)):sha(p) for p in
             [SCRIPT,ROOT/'chemistry/validate/run_n2_analysis.py',ROOT/'chemistry/validate/dmrg.py']},
         'source_git_sha':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
         'M3000_forecast_gib':{'0p90':111.3024*(3000/2500)**2*1.15,
                               '3p00':127.3524*(3000/2500)**2*1.15},
         'forecasts_are_not_measurements':True})
    print('Prepared frozen follow-up sources and resource plan',flush=True)


def controller():
    import fcntl
    lock=(C/'.controller.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    plan=read(C/'PLAN.json')
    for p,digest in plan['source_files_sha256'].items():
        if sha(ROOT/p)!=digest:raise RuntimeError('Prepared implementation changed')
    for item in plan['anchors'].values():verify(item['metadata']['scratch'],item['checkpoint_files'])
    children={};handles=[]
    start=time.monotonic()
    # Evidence audit uses a free physical core outside production and 2Fe2S.
    for name,args in [('evidence',['--evidence']),('0p90',['--lane','0p90']),('3p00',['--lane','3p00'])]:
        handle=(C/f'controller_{name}.log').open('ab');handles.append(handle)
        command=['nohup',PY,'-u',str(SCRIPT),*args]
        if name=='evidence':command=['nohup','numactl','--all','--physcpubind=26','--interleave=1',PY,'-u',str(SCRIPT),*args]
        proc=subprocess.Popen(command,cwd=ROOT,env=env(1),stdin=subprocess.DEVNULL,
                              stdout=handle,stderr=subprocess.STDOUT,start_new_session=True)
        children[name]=proc;(C/f'controller_{name}.pid').write_text(str(proc.pid)+'\n')
    while any(p.poll() is None for p in children.values()):
        save(C/'CAMPAIGN_STATUS.json',{'phase':'running','utc':now(),
             'elapsed_hours':(time.monotonic()-start)/3600,
             'controllers':{k:{'pid':p.pid,'exit_code':p.poll()} for k,p in children.items()}})
        time.sleep(15)
    save(C/'CAMPAIGN_STATUS.json',{'phase':'finished','utc':now(),
         'controllers':{k:{'pid':p.pid,'exit_code':p.returncode} for k,p in children.items()}})
    for h in handles:h.close()


def smoke():
    meta=read(OLD/'smoke_extension/derived/result.json')
    source_meta=dict(meta,mps_tag='KET')
    out=C/'H4_followup_smoke'
    copied=clone(source_meta,out)
    job={'directory':str(out),'source_energy_eh':meta['persisted_checkpoint_energy'],
         'threads':1,'bond_dimension':8,'sweeps':4,'kind':'smoke',
         'core_binding':[54],'memory_nodes':[3]}
    save(out/'JOB.json',job)
    with (out/'worker.log').open('w') as log:
        subprocess.run(['numactl','--all','--physcpubind=54','--interleave=3',PY,'-u',str(SCRIPT),'--worker',str(out/'JOB.json')],
                       cwd=ROOT,env=env(1),stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
    result=read(out/'FINAL_SUMMARY.json')
    assert result['final_replay_match'] and result['source_unchanged']
    assert len(list(out.glob('SWEEP_0*.json')))==4
    save(C/'SMOKE_VALIDATION.json',{'status':'PASS','four_sweeps_persisted':True,
         'final_independent_replay_match':True,'source_unchanged':True,
         'energy_eh':result['energy_eh'],'retained_stability':result['retained_stability_gate_pass']})
    print('H4 real per-sweep persistence and independent replay PASS',flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--prepare',action='store_true');g.add_argument('--controller',action='store_true')
    g.add_argument('--lane',choices=['0p90','3p00']);g.add_argument('--worker',type=Path)
    g.add_argument('--evaluate',type=Path);g.add_argument('--evidence',action='store_true')
    g.add_argument('--smoke',action='store_true')
    a=p.parse_args()
    if a.prepare:prepare()
    elif a.controller:controller()
    elif a.lane:lane(a.lane)
    elif a.worker:worker(a.worker)
    elif a.evaluate:evaluate(a.evaluate)
    elif a.evidence:evidence()
    elif a.smoke:smoke()


if __name__=='__main__':
    main()
