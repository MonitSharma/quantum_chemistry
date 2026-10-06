"""Bounded N2 corrective campaign; launched with nohup, never exceeds M=2000."""
from pathlib import Path
import datetime, hashlib, json, math, os, signal, subprocess, time, traceback
import psutil

ROOT = Path('/home/hclau/quantum_chemistry_n2')
CAMPAIGN = Path(__file__).resolve().parent
PYTHON = '/home/hclau/quantum_chemistry/.venv/bin/python'
INPUTS = Path('/home/hclau/quantum_chem/weekend_budget_sqd/inputs/hamiltonians/n2_ccpvdz')
SCHEDULE = [250, 500, 1000, 1500, 2000]
CHECKS = ['checkpoint_load', 'hamiltonian_identity', 'sector_identity', 'ordering_identity', 'expectation_evaluation']
HCI = {'0.90': -109.0626004, '3.00': -108.9614962}
STATE = {'phase': 'waiting_for_smoke', 'jobs': {}, 'historical_checkpoints': 'Absent: no fresh nine-point certification possible'}
ENV = os.environ.copy()
ENV.update(OMP_NUM_THREADS='18', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
           VECLIB_MAXIMUM_THREADS='1', OMP_PROC_BIND='close', OMP_PLACES='cores')

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def write(path, value):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')
    temp.replace(path)

def save():
    STATE['updated_utc'] = now()
    write(CAMPAIGN/'CAMPAIGN_STATUS.json', STATE)

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8*1024*1024), b''):
            h.update(block)
    return h.hexdigest()

def source_guard():
    expected = json.loads((CAMPAIGN/'PRODUCTION_SOURCE.json').read_text())
    for name, sha in expected['source_sha256'].items():
        if digest(ROOT/name) != sha:
            raise RuntimeError('Source changed after validation: ' + name)

def replay_gate(directory, dimensions):
    matches = list(directory.glob('**/result.json'))
    if len(matches) != 1:
        raise RuntimeError(f'Expected one result under {directory}, got {len(matches)}')
    path = matches[0]
    result = json.loads(path.read_text())
    report = json.loads((path.parent/'retained_checkpoint_replay/REPLAY_REPORT.json').read_text())
    if result.get('error_message') or result.get('completed_bond_dimensions') != dimensions:
        raise RuntimeError('Incomplete or failed calculation: ' + str(path))
    if result.get('energy_match') is not True or report.get('energy_match') is not True:
        raise RuntimeError('Independent checkpoint replay failed: ' + str(path))
    if any(report.get(key) != 'PASS' for key in CHECKS):
        raise RuntimeError('Replay identity checks failed: ' + str(path))
    if report.get('source_run_id') != result['run_id'] or report.get('config_hash') != result['config_hash']:
        raise RuntimeError('Replay provenance mismatch')
    if report.get('fcidump_sha256') != result['fcidump_sha256']:
        raise RuntimeError('Replay input hash mismatch')
    if digest(Path(result['fcidump_path'])) != result['fcidump_sha256']:
        raise RuntimeError('Input changed')
    for key in ('recorded_energy', 'replayed_checkpoint_energy', 'absolute_difference_eh'):
        if not math.isfinite(float(report[key])):
            raise RuntimeError('Nonfinite replay value')
    if report['absolute_difference_eh'] >= 1e-8 or report['replay_tolerance_eh'] != 1e-8:
        raise RuntimeError('Replay tolerance gate failed')
    if abs(result['persisted_checkpoint_energy'] - report['replayed_checkpoint_energy']) >= 1e-8:
        raise RuntimeError('Result and replay disagree')
    if not result.get('ordering_sha256'):
        raise RuntimeError('Missing ordering hash')
    return path, result, report

def resource_guard(nodes, excluded=()):
    samples = psutil.cpu_percent(interval=2, percpu=True)
    details = {'utc': now(), 'available_gib': psutil.virtual_memory().available/2**30,
               'scheduler_sbatch': bool(__import__('shutil').which('sbatch')), 'nodes': {}}
    for node in nodes:
        cores = list(range(node*18, (node+1)*18))
        lines = Path(f'/sys/devices/system/node/node{node}/meminfo').read_text().splitlines()
        free = next(float(x.split()[-2])/1024**2 for x in lines if 'MemFree:' in x)
        busy = sum(samples[x] for x in cores)/18
        details['nodes'][str(node)] = {'physical_cores': cores, 'free_gib': free, 'cpu_percent': busy}
        if free < 100 or busy > 15:
            raise RuntimeError('NUMA resource guard failed: ' + json.dumps(details))
    details['processes'] = subprocess.check_output(['ps','-eo','pid,user,pcpu,rss,args','--sort=-pcpu'],text=True).splitlines()[:30]
    if details['available_gib'] < 100*len(nodes) + 20:
        raise RuntimeError('Insufficient available system memory')
    write(CAMPAIGN/('RESOURCE_CHECK_' + str(time.time_ns()) + '.json'),details)

def alive(pid):
    try:
        p = psutil.Process(pid)
        return p.is_running() and p.status() != psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        return False

def launch(bond, node, continuation=False):
    source_guard()
    label = bond.replace('.', 'p')
    directory = CAMPAIGN/('anchor_' + label)
    phase = 'continuation' if continuation else 'production'
    cmd = ['nohup','numactl',f'--physcpubind={node*18}-{node*18+17}',f'--membind={node}',
           PYTHON,'-u',str(ROOT/'chemistry/validate/run_n2_curve.py'),
           '--fcidump-dir',str(INPUTS),'--results-dir',str(directory),
           '--profile','n2_production_v1','--bonds',bond,'--threads','18',
           '--max-rss-before-next-bond-gib','100','--post-run-replay']
    if continuation:
        cmd += ['--continue-unconverged-top']
    elif directory.exists():
        raise RuntimeError('Refusing to reuse production output: ' + str(directory))
    logfile = CAMPAIGN/f'{label}_{phase}.log'
    with logfile.open('ab') as log:
        p = subprocess.Popen(cmd,cwd=ROOT,env=ENV,stdin=subprocess.DEVNULL,stdout=log,
                             stderr=subprocess.STDOUT,start_new_session=True)
    (CAMPAIGN/f'{label}_{phase}.pid').write_text(str(p.pid)+'\n')
    STATE['jobs'][bond] = dict(pid=p.pid,phase=phase,node=node,directory=str(directory),
                               command=cmd,log=str(logfile),started_utc=now())
    save()
    return p

def certificate(bond, path, result, report):
    scratch = Path(result['scratch'])
    tag = result['mps_tag']
    candidates = sorted(set(scratch.glob(f'F.MPS.{tag}.*')) |
                        set(scratch.glob(f'F.MPS.INFO.{tag}.*')) |
                        set(scratch.glob(f'{tag}-mps_info.bin')))
    files = [{'path':str(p),'bytes':p.stat().st_size,'sha256':digest(p)} for p in candidates if p.is_file()]
    if not files:
        raise RuntimeError('No retained tensor files for certificate')
    value = dict(status='retained_state_replay_verified',created_utc=now(),
        source_result=str(path),source_result_sha256=digest(path),
        replay_report=report,ordering_sha256=result['ordering_sha256'],
        retained_files=files,optimization_converged=result['converged'],
        representation_converged=False,hci_reference_eh=HCI[bond],
        replay_minus_hci_eh=report['replayed_checkpoint_energy']-HCI[bond],
        replay_minus_hci_mha=1000*(report['replayed_checkpoint_energy']-HCI[bond]),
        source_manifest=str(CAMPAIGN/'PRODUCTION_SOURCE.json'),
        note='Verifies this retained state and its energy; does not prove exact ground-state energy.')
    write(CAMPAIGN/f'CERTIFICATE_{bond.replace(".", "p")}.json',value)
    return value

def main():
    save()
    smoke_pid = int((CAMPAIGN/'smoke.pid').read_text())
    while alive(smoke_pid):
        time.sleep(15)
    path, result, report = replay_gate(CAMPAIGN/'smoke',[250,500])
    write(CAMPAIGN/'SMOKE_GATE.json',dict(status='PASS',checked_utc=now(),result=str(path),replay=report))
    source_guard()
    resource_guard([0,1])
    STATE['phase'] = 'production_running'
    processes = {bond:launch(bond,node) for bond,node in [('0.90',0),('3.00',1)]}
    certificates = {}
    while processes:
        for bond, process in list(processes.items()):
            job = STATE['jobs'][bond]
            rc = process.poll()
            if rc is None:
                try:
                    parent = psutil.Process(process.pid)
                    rss = sum(p.memory_info().rss for p in [parent]+parent.children(recursive=True))
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
                job['observed_peak_rss_gib'] = max(job.get('observed_peak_rss_gib',0),rss/2**30)
                if rss >= 100*2**30:
                    os.killpg(process.pid,signal.SIGTERM)
                    job['failure'] = '100 GiB process-tree RSS ceiling reached; terminated campaign-owned process group'
                continue
            job['exit_code'] = rc
            job['finished_utc'] = now()
            try:
                if job.get('failure') or rc not in (0,1):
                    raise RuntimeError(job.get('failure') or f'Runner exit {rc}')
                path, result, report = replay_gate(Path(job['directory']),SCHEDULE)
                if not result['converged'] and job['phase'] == 'production':
                    # Exactly one additional block, preserving source MPS and source JSON.
                    resource_guard([job['node']])
                    processes[bond] = launch(bond,job['node'],continuation=True)
                    continue
                certificates[bond] = certificate(bond,path,result,report)
                job['phase'] = 'verified' if result['converged'] else 'verified_unconverged_after_one_continuation'
                job['replayed_checkpoint_energy'] = report['replayed_checkpoint_energy']
                job['replay_minus_hci_mha'] = certificates[bond]['replay_minus_hci_mha']
            except Exception as exc:
                job['phase'] = 'needs_attention'
                job['failure'] = str(exc)
            del processes[bond]
            save()
        save()
        if processes:
            time.sleep(15)
    STATE['phase'] = 'finished' if len(certificates)==2 else 'needs_attention'
    write(CAMPAIGN/'ANCHOR_COMPARISON.json',certificates)
    save()

if __name__ == '__main__':
    try:
        main()
    except Exception:
        STATE['phase'] = 'blocked'
        STATE['error'] = traceback.format_exc()
        save()
        raise
