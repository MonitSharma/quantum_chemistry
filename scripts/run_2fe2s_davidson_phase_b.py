#!/usr/bin/env python3
"""Resumable, checkpointed Phase-B Davidson continuation state machine."""
from __future__ import annotations
import argparse, csv, fcntl, hashlib, json, math, os, platform, re, shutil, signal, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path('/home/hclau/quantum_chemistry')
BASE = REPO / 'results/2fe2s_davidson_issue239_reproduction'
ROOT = BASE / 'phase_B'
FCI = REPO / 'results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump'
PHASEA = BASE / 'phase_A/C/attempt_001/fci_ritz_vector.npy'
PHASEA_VERIFY = BASE / 'verification/publication_state_verification.json'
REF = Path('/home/hclau/quantum_chem/reference/2fe2s-variational-benchmark')
UPSTREAM = REF / 'code/continue_fci_checkpointed.py'
VERIFY = REF / 'code/verify_publication_state.py'
PY = REPO / '.venv-2fe2s-davidson-repro/bin/python'
FCI_SHA = 'bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7'
PHASEA_SHA = '45e63bb63cd10e953260b6f5dabb8a1dda5518fbf5959002c23888dacb599945'
REF_SHA = '22c3ff682752f49159d8c1a9bc305507857ec20c'
PHASEA_E = -116.60560912042631
PHASEA_R = 6.901557706123275e-7
ENV_KEYS = ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS','PYSCF_MAX_MEMORY')
ENV_VALUES = {'OMP_NUM_THREADS':'64','MKL_NUM_THREADS':'64','OPENBLAS_NUM_THREADS':'64','NUMEXPR_NUM_THREADS':'64','PYSCF_MAX_MEMORY':'450000','EXPECTED_FCIDUMP_SHA256':FCI_SHA}
GiB = 1024**3


def now(): return datetime.now(timezone.utc).isoformat()
def atomic_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f'.tmp.{os.getpid()}')
    with tmp.open('w') as f:
        json.dump(obj, f, indent=2, sort_keys=True); f.write('\n'); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)
def load(path): return json.loads(Path(path).read_text())
def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(8<<20),b''): h.update(b)
    return h.hexdigest()
def update_state(**kw):
    s=load(ROOT/'state.json') if (ROOT/'state.json').exists() else {'schema_version':1}
    s.update(kw, updated_at=now()); atomic_json(ROOT/'state.json',s); return s
def mem_available_gib():
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'): return int(line.split()[1])*1024/GiB
    raise RuntimeError('MemAvailable missing')
def disk_free_bytes(): return shutil.disk_usage(REPO).free
def psi_memory():
    out={}
    try:
        for line in Path('/proc/pressure/memory').read_text().splitlines():
            parts=line.split(); out[parts[0]+'_avg10']=float(next(x.split('=')[1] for x in parts[1:] if x.startswith('avg10=')))
    except (OSError,StopIteration,ValueError): pass
    return out
def swap_activity():
    # Two short vmstat samples; first line is the since-boot average, second is current.
    try:
        p=subprocess.run(['vmstat','1','2'],text=True,capture_output=True,timeout=5,check=True)
        rows=[x.split() for x in p.stdout.splitlines() if x.split() and x.split()[0].isdigit()]
        if rows:
            r=rows[-1]; return {'si_kib_s':int(r[-3]),'so_kib_s':int(r[-2])}
    except Exception: pass
    return {'si_kib_s':None,'so_kib_s':None}
def topology():
    raw=subprocess.check_output(['lscpu','-p=CPU,NODE,SOCKET,CORE,ONLINE'],text=True)
    cores={}
    for row in raw.splitlines():
        if not row or row.startswith('#'): continue
        cpu,node,socket,core,online=row.split(',')
        if online.upper()!='Y' or node=='': continue
        key=(int(node),int(socket),int(core)); cores[key]=min(int(cpu),cores.get(key,int(cpu)))
    nodes=sorted({n for n,_,_ in cores})
    if len(nodes)!=4: raise RuntimeError(f'Expected four NUMA nodes, found {nodes}')
    chosen=[]; per_node={}
    for n in nodes:
        ids=sorted(cpu for (node,_,_),cpu in cores.items() if node==n)
        if len(ids)!=18: raise RuntimeError(f'NUMA node {n} has {len(ids)} physical cores, expected 18')
        per_node[str(n)]=ids
        chosen.extend(ids[:16])
    if len(chosen)!=64 or len(set(chosen))!=64: raise RuntimeError('64-core topology selection is invalid')
    return {'nodes':nodes,'physical_cores_per_node':18,'selected_physical_cores_by_node':per_node,'cpus':chosen,'cpu_list':','.join(map(str,chosen)),'smt_siblings_excluded':True}
def fcidump_header():
    text=[]
    for line in FCI.open(errors='replace'):
        text.append(line)
        if re.search(r'&END|\bEND\b',line,re.I): break
        if len(text)>40: break
    h=' '.join(text)
    def val(k):
        m=re.search(r'\b'+k+r'\s*=\s*(-?\d+)',h,re.I)
        if not m: raise RuntimeError(f'FCIDUMP header missing {k}')
        return int(m.group(1))
    return {'norb':val('NORB'),'nelec':val('NELEC'),'ms2':val('MS2')}
def competing_heavy_processes():
    out=subprocess.check_output(['ps','-eo','pid,user,pcpu,rss,comm,args','--no-headers'],text=True)
    me=os.getpid(); parent=os.getppid(); hits=[]
    for line in out.splitlines():
        parts=line.strip().split(None,5)
        if len(parts)<6: continue
        try: pid=int(parts[0]); cpu=float(parts[2]); rss=int(parts[3])
        except ValueError: continue
        if pid in (me,parent): continue
        comm=parts[4]; cmd=parts[5]
        if comm in ('ps','awk','head'): continue
        if 'run_2fe2s_davidson_phase_b.py' in cmd or 'launch_2fe2s_davidson_phase_b_nohup.sh' in cmd: continue
        if cpu>20.0 or rss>5*1024*1024: hits.append({'pid':pid,'user':parts[1],'cpu_percent':cpu,'rss_kib':rss,'cmd':cmd[:220]})
    return hits
def validate_static():
    if subprocess.check_output(['git','-C',str(REPO),'branch','--show-current'],text=True).strip()!='2fe2s': raise RuntimeError('Repository is not on branch 2fe2s')
    if sha(FCI)!=FCI_SHA: raise RuntimeError('FCIDUMP SHA-256 mismatch')
    if sha(PHASEA)!=PHASEA_SHA: raise RuntimeError('Frozen Phase-A vector SHA-256 mismatch')
    if not isinstance(load(PHASEA_VERIFY),dict): raise RuntimeError('Phase-A verification record unreadable')
    v=load(PHASEA_VERIFY)
    if v.get('fcidump_sha256')!=FCI_SHA or v.get('vector_sha256')!=PHASEA_SHA: raise RuntimeError('Phase-A verifier hash provenance mismatch')
    if abs(float(v['energy_rayleigh_eh'])-PHASEA_E)>1e-10 or abs(float(v['residual_norm_eh'])-PHASEA_R)>1e-10: raise RuntimeError('Phase-A baseline values mismatch')
    header=fcidump_header()
    if header!={'norb':20,'nelec':30,'ms2':0}: raise RuntimeError(f'FCIDUMP sector mismatch: {header}')
    if subprocess.check_output(['git','-C',str(REF),'rev-parse','HEAD'],text=True).strip()!=REF_SHA: raise RuntimeError('Upstream reference SHA mismatch')
    if not PY.is_file() or not os.access(PY,os.X_OK): raise RuntimeError('Pinned Phase-A environment missing')
    check=subprocess.check_output([str(PY),'-c','import sys,numpy,scipy,h5py,pyscf; print(" ".join([sys.version.split()[0],pyscf.__version__,numpy.__version__,scipy.__version__,h5py.__version__]))'],text=True).strip()
    if check!='3.12.3 2.14.0 2.5.1 1.18.0 3.14.0': raise RuntimeError('Pinned environment versions mismatch: '+check)
    for k,v in ENV_VALUES.items():
        if k in ENV_KEYS and os.environ.get(k)!=v: raise RuntimeError(f'{k} must remain {v}, got {os.environ.get(k)}')
    t=topology()
    actual=sorted(os.sched_getaffinity(0))
    if len(actual)!=64 or actual!=t['cpus']: raise RuntimeError(f'Process affinity is not the balanced 64 physical-core plan: {actual}')
    numa=subprocess.check_output(['numactl','--show'],text=True,stderr=subprocess.STDOUT)
    if 'policy: interleave' not in numa.lower() or not re.search(r'interleavemask:\s*0\s+1\s+2\s+3',numa): raise RuntimeError('NUMA memory policy is not interleave across verified nodes 0-3: '+numa)
    return {'repo_head':subprocess.check_output(['git','-C',str(REPO),'rev-parse','HEAD'],text=True).strip(),'upstream_sha':REF_SHA,'fcidump_sha256':FCI_SHA,'phase_a_vector_sha256':PHASEA_SHA,'phase_a_energy_eh':PHASEA_E,'phase_a_residual_eh':PHASEA_R,'fcidump_header':header,'environment_versions':check,'environment':{k:os.environ.get(k) for k in ENV_KEYS},'topology':t,'cpu_affinity':actual,'numa_policy':numa,'mem_available_gib':mem_available_gib(),'disk_free_bytes':disk_free_bytes(),'loadavg':Path('/proc/loadavg').read_text().split()[:3],'memory_psi':psi_memory(),'swap_activity':swap_activity(),'heavy_processes':competing_heavy_processes(),'checked_at':now()}
def preflight(workload='B64'):
    d=validate_static()
    minimum=400 if workload=='B64' else 470
    if d['mem_available_gib']<minimum: raise RuntimeError(f'{workload} MemAvailable gate failed: {d["mem_available_gib"]:.1f} GiB < {minimum} GiB')
    if d['disk_free_bytes']<150*GiB: raise RuntimeError('Disk free below 150 GiB safety gate')
    if workload=='B96':
        if d['heavy_processes']: raise RuntimeError('B96 idle-server gate failed: heavy processes present')
        if float(d['loadavg'][0])>=8: raise RuntimeError('B96 load average gate failed')
        if d['memory_psi'].get('full_avg10',0)>0.5 or d['memory_psi'].get('some_avg10',0)>2: raise RuntimeError('B96 memory PSI gate failed')
        if d['swap_activity'].get('si_kib_s') not in (0,None) or d['swap_activity'].get('so_kib_s') not in (0,None): raise RuntimeError('B96 swap activity gate failed')
    elif d['heavy_processes']:
        raise RuntimeError('B64 competing heavy-process gate failed: '+json.dumps(d['heavy_processes']))
    return d

def append_monitor(path,row):
    path.parent.mkdir(parents=True,exist_ok=True); exists=path.exists()
    with path.open('a',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(row))
        if not exists: w.writeheader()
        w.writerow(row); f.flush(); os.fsync(f.fileno())
def get_rss(pid):
    try:
        for line in Path(f'/proc/{pid}/status').read_text().splitlines():
            if line.startswith('VmRSS:'): return int(line.split()[1])
    except OSError: pass
    return None
def latest_jsonl(path):
    try:
        with path.open() as f:
            lines=f.readlines()
        return json.loads(lines[-1]) if lines else None
    except (OSError,json.JSONDecodeError): return None
def parse_time(path):
    d={}
    try: text=path.read_text()
    except OSError:return d
    m=re.search(r'Maximum resident set size \(kbytes\):\s*(\d+)',text)
    if m:d['peak_rss_kib']=int(m.group(1))
    m=re.search(r'Elapsed \(wall clock\) time.*\):\s*(\S+)',text)
    if m:d['wall_time']=m.group(1)
    return d
def attempt_dirs(blockdir): return sorted(blockdir.glob('attempt_*'))
def attempt_progress(ad):
    result=ad/'continuation_result.json'
    if result.exists():
        r=load(result); traj=ad/'continuation_trajectory.jsonl'
        n=sum(1 for _ in traj.open()) if traj.exists() else 0
        return {'kind':'complete','updates':n,'input':Path(r['vector_path']),'result':r}
    cp=ad/'latest_checkpoint.json'
    if cp.exists():
        c=load(cp); return {'kind':'checkpoint','updates':int(c['cycle'])+1,'input':Path(c['vector_path']),'checkpoint':c}
    return {'kind':'empty','updates':0}
def invoke_attempt(ad,input_path,cycles,maxspace,checkpoint,monitor_csv,block_label):
    ad.mkdir(parents=True,exist_ok=False)
    input_sha=sha(input_path)
    meta={'attempt':ad.name,'started_at':now(),'input_vector_path':str(input_path),'input_vector_sha256':input_sha,'max_cycle':cycles,'max_space':maxspace,'checkpoint_every':checkpoint,'fcidump_sha256':FCI_SHA,'cpu_affinity':sorted(os.sched_getaffinity(0)),'numa_policy':subprocess.check_output(['numactl','--show'],text=True),'environment':{k:os.environ.get(k) for k in ENV_KEYS}}
    atomic_json(ad/'attempt_input.json',meta)
    env=os.environ.copy(); env.update(ENV_VALUES,FCI_MAX_CYCLE=str(cycles),FCI_MAX_SPACE=str(maxspace),FCI_CHECKPOINT_EVERY=str(checkpoint),FCI_ENERGY_TOL='1e-13',FCI_RESIDUAL_TOL='1e-8')
    log=(ad/'stdout.log').open('ab',buffering=0)
    cmd=['/usr/bin/time','-v','-o',str(ad/'resource_usage.txt'),str(PY),str(UPSTREAM),str(FCI),str(input_path),str(ad)]
    proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=env,start_new_session=True)
    update_state(current_workload=block_label,worker_pid=proc.pid,worker_wrapper_pid=proc.pid,latest_update=None,latest_energy_eh=None,latest_residual_eh=None)
    while proc.poll() is None:
        time.sleep(90)
        traj=latest_jsonl(ad/'continuation_trajectory.jsonl')
        cp=load(ad/'latest_checkpoint.json') if (ad/'latest_checkpoint.json').exists() else None
        rss=get_rss(proc.pid); mem=mem_available_gib(); disk=disk_free_bytes(); stamp=now()
        children=subprocess.run(['ps','-o','pid=','--ppid',str(proc.pid)],text=True,capture_output=True).stdout.split()
        worker_pid=int(children[-1]) if children else proc.pid
        swap={x.split()[0]:int(x.split()[1]) for x in Path('/proc/meminfo').read_text().splitlines() if x.startswith(('SwapTotal:','SwapFree:'))}
        row={'timestamp':stamp,'workload':block_label,'worker_pid':worker_pid,'rss_kib':get_rss(worker_pid) or rss,'mem_available_gib':round(mem,3),'swap_used_kib':swap.get('SwapTotal',0)-swap.get('SwapFree',0),'disk_free_bytes':disk,'cycle':traj.get('cycle') if traj else None,'space':traj.get('space') if traj else None,'energy_eh':traj.get('energy_eh') if traj else None,'residual_norm_eh':traj.get('residual_norm_eh') if traj else None,'checkpoint_cycle':cp.get('cycle') if cp else None,'checkpoint_path':cp.get('vector_path') if cp else None}
        append_monitor(monitor_csv,row)
        update_state(latest_update=row['cycle'],latest_space=row['space'],latest_energy_eh=row['energy_eh'],latest_residual_eh=row['residual_norm_eh'],worker_rss_kib=rss,mem_available_gib=round(mem,3),latest_checkpoint=row['checkpoint_path'])
    log.close(); rc=proc.returncode
    meta.update(ended_at=now(),returncode=rc,resources=parse_time(ad/'resource_usage.txt'))
    atomic_json(ad/'attempt_exit.json',meta)
    if rc!=0: raise RuntimeError(f'{block_label} attempt exited {rc}; see {ad}/stdout.log')
    r=load(ad/'continuation_result.json')
    if r.get('fcidump_sha256')!=FCI_SHA: raise RuntimeError(f'{block_label} Hamiltonian hash mismatch')
    out=Path(r['vector_path'])
    if not out.is_file() or sha(out)!=r.get('vector_sha256'): raise RuntimeError(f'{block_label} output vector hash mismatch')
    vals=[r.get('energy_rayleigh_eh'),r.get('residual_norm_eh'),r.get('norm2')]
    if not all(v is not None and math.isfinite(float(v)) for v in vals): raise RuntimeError(f'{block_label} nonfinite diagnostics')
    return r,meta

def write_trajectory_summaries():
    rows=[]
    for p in sorted((ROOT/'maxspace64').glob('block_*/block_result.json')):
        rows.append(load(p))
    q=ROOT/'maxspace96/probe_or_continuation_001/block_result.json'
    if q.exists(): rows.append(load(q))
    atomic_json(ROOT/'trajectory_summary.json',{'blocks':rows,'generated_at':now()})
    cols=['label','max_space','updates','input_energy_eh','output_energy_eh','delta_E_block_eh','input_residual_eh','output_residual_eh','residual_ratio','peak_rss_kib','wall_time_s','solver_converged','output_vector_sha256']
    with (ROOT/'trajectory_summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=cols); w.writeheader()
        for r in rows:w.writerow({k:r.get(k) for k in cols})

def run_block(label,blockdir,input_path,input_diag,maxspace,updates,checkpoint,monitor_csv):
    blockdir.mkdir(parents=True,exist_ok=True)
    result_path=blockdir/'block_result.json'
    in_sha=sha(input_path)
    if result_path.exists():
        old=load(result_path)
        if old.get('input_vector_sha256')!=in_sha: raise RuntimeError(f'{label} existing block has a different input hash')
        if sha(old['output_vector_path'])!=old['output_vector_sha256']: raise RuntimeError(f'{label} existing output vector corrupted')
        if old.get('fcidump_sha256')!=FCI_SHA: raise RuntimeError(f'{label} existing FCIDUMP hash mismatch')
        return old
    attempts=attempt_dirs(blockdir); total=0; last_result=None; working_input=input_path; attempt_meta=[]
    for ad in attempts:
        p=attempt_progress(ad)
        attempt_meta_record=load(ad/'attempt_input.json') if (ad/'attempt_input.json').exists() else {}
        if attempt_meta_record.get('input_vector_sha256') and attempt_meta_record['input_vector_sha256']!=sha(working_input): raise RuntimeError(f'{label} resume attempt input chain hash mismatch in {ad}')
        if p['kind']=='complete':
            r=p['result']; total+=p['updates']; working_input=p['input']; last_result=r
            attempt_meta.append({'attempt':ad.name,'updates':p['updates'],'result_path':str(ad/'continuation_result.json'),'input_vector_sha256':r['initial_vector_sha256'],'output_vector_sha256':r['vector_sha256'],'resources':parse_time(ad/'resource_usage.txt')})
        elif p['kind']=='checkpoint':
            total+=p['updates']; working_input=p['input']; last_result=None
            attempt_meta.append({'attempt':ad.name,'updates_committed':p['updates'],'resumed_from_checkpoint':str(working_input),'checkpoint_sha256':p['checkpoint']['vector_sha256']})
            break
        else:
            # No durable update in this attempt; retry the last committed input.
            break
    if total>updates: raise RuntimeError(f'{label} has {total} durable updates, over configured {updates}')
    if total==updates and last_result is None:
        # All requested updates are durable in the final callback checkpoint. Freshly replay it.
        target=working_input; verify_out=blockdir/'recovered_checkpoint_verification.json'
        env=os.environ.copy();env.update(ENV_VALUES)
        subprocess.run([str(PY),str(VERIFY),str(FCI),str(target),str(verify_out)],env=env,check=True,stdout=(blockdir/'recovery_verify.log').open('ab'),stderr=subprocess.STDOUT)
        v=load(verify_out)
        last_result={'fcidump_sha256':FCI_SHA,'vector_path':str(target),'vector_sha256':v['vector_sha256'],'energy_rayleigh_eh':v['energy_rayleigh_eh'],'residual_norm_eh':v['residual_norm_eh'],'norm2':v['norm2'],'solver_converged':False,'max_cycle':updates,'max_space':maxspace,'threads':64}
    while total<updates and not (last_result and float(last_result['residual_norm_eh'])<=1e-8):
        pf=preflight('B64' if maxspace==64 else 'B96')
        atomic_json(ROOT/'preflight_latest.json',pf)
        nextidx=len(attempt_dirs(blockdir))+1
        ad=blockdir/f'attempt_{nextidx:03d}'
        left=updates-total
        r,meta=invoke_attempt(ad,working_input,left,maxspace,checkpoint,monitor_csv,label)
        trajp=ad/'continuation_trajectory.jsonl'
        n=sum(1 for _ in trajp.open()) if trajp.exists() else 0
        if n<=0: raise RuntimeError(f'{label} attempt produced zero Davidson updates')
        total+=n; working_input=Path(r['vector_path']); last_result=r
        attempt_meta.append({'attempt':ad.name,'updates':n,'result_path':str(ad/'continuation_result.json'),'input_vector_sha256':r['initial_vector_sha256'],'output_vector_sha256':r['vector_sha256'],'resources':parse_time(ad/'resource_usage.txt')})
        if n>left: raise RuntimeError(f'{label} solver updates exceeded the requested block length')
        if n<left and float(r['residual_norm_eh'])>1e-8:
            # The solver returned early without meeting the target; preserve and restart from explicit endpoint for remaining updates.
            continue
    if last_result is None: raise RuntimeError(f'{label} has no final explicit vector result')
    output=Path(last_result['vector_path']); output_sha=sha(output)
    if output_sha!=last_result['vector_sha256']: raise RuntimeError(f'{label} output hash mismatch')
    if last_result['fcidump_sha256']!=FCI_SHA: raise RuntimeError(f'{label} output Hamiltonian mismatch')
    ev=float(input_diag['energy_rayleigh_eh']); er=float(input_diag['residual_norm_eh']); en=float(last_result['energy_rayleigh_eh']); rr=float(last_result['residual_norm_eh']); norm=float(last_result['norm2'])
    if not all(math.isfinite(x) for x in (ev,er,en,rr,norm)) or norm<=0: raise RuntimeError(f'{label} invalid numerical diagnostics')
    if abs(norm-1)>1e-8: raise RuntimeError(f'{label} norm failure: {norm}')
    if en>ev+1e-10: raise RuntimeError(f'{label} energy worsened by >1e-10 Eh; STOP_PRESERVE')
    if er>0 and rr/er>=100: raise RuntimeError(f'{label} residual exploded by at least 100x; STOP_PRESERVE')
    resources=[a.get('resources',{}) for a in attempt_meta]
    peak=max([int(x['peak_rss_kib']) for x in resources if x.get('peak_rss_kib') is not None]+[0])
    wall=sum(0.0 for _ in [])
    # Resource wall strings are preserved verbatim per attempt; total wall is also measured by monotonic time below in attempt metadata.
    result={'schema_version':1,'label':label,'fcidump_sha256':FCI_SHA,'input_vector_path':str(input_path),'input_vector_sha256':in_sha,'input_energy_eh':ev,'input_residual_eh':er,'max_cycle':updates,'updates':total,'max_space':maxspace,'checkpoint_every':checkpoint,'energy_tolerance':1e-13,'residual_tolerance':1e-8,'solver_converged':bool(last_result.get('solver_converged',False)),'output_vector_path':str(output),'output_vector_sha256':output_sha,'output_energy_eh':en,'output_residual_eh':rr,'norm2':norm,'delta_E_block_eh':ev-en,'residual_ratio':rr/er if er else None,'residual_reduction_factor':er/rr if rr else None,'residual_reduction_percent':(1-rr/er)*100 if er else None,'peak_rss_kib':peak,'wall_time_s':sum(float(a.get('elapsed_s',0)) for a in []),'resource_attempts':attempt_meta,'cpu_affinity':sorted(os.sched_getaffinity(0)),'numa_policy':subprocess.check_output(['numactl','--show'],text=True),'started_at':attempt_meta[0].get('started_at') if attempt_meta else None,'ended_at':now(),'decision':None}
    # derive block wall time from GNU time elapsed strings into seconds
    def elapsed_seconds(s):
        if not s:return 0.0
        parts=s.split(':')
        try:
            if len(parts)==3:return int(parts[0])*3600+int(parts[1])*60+float(parts[2])
            if len(parts)==2:return int(parts[0])*60+float(parts[1])
            return float(parts[0])
        except ValueError:return 0.0
    result['wall_time_s']=sum(elapsed_seconds(a.get('resources',{}).get('wall_time')) for a in attempt_meta)
    atomic_json(result_path,result)
    write_trajectory_summaries()
    return result

def set_best(path,diag,source):
    rec={'source':source,'vector_path':str(path),'vector_sha256':sha(path),'rayleigh_energy_eh':float(diag['energy_rayleigh_eh']),'residual_norm_eh':float(diag['residual_norm_eh']),'norm2':float(diag['norm2']),'timestamp':now()}
    old=load(ROOT/'best_state.json') if (ROOT/'best_state.json').exists() else None
    if old is not None and sha(old['vector_path'])!=old['vector_sha256']: raise RuntimeError('Existing best-state vector hash mismatch')
    if old is None or rec['rayleigh_energy_eh']<float(old['rayleigh_energy_eh']): atomic_json(ROOT/'best_state.json',rec); return rec
    return old

def diag_from_block(r):return {'energy_rayleigh_eh':r['output_energy_eh'],'residual_norm_eh':r['output_residual_eh'],'norm2':r['norm2']}
def load_input_diag(path,sha_expected):
    if sha(path)!=sha_expected: raise RuntimeError('Input vector SHA mismatch')
    if path==PHASEA:
        d=load(PHASEA_VERIFY)
        return {'energy_rayleigh_eh':d['energy_rayleigh_eh'],'residual_norm_eh':d['residual_norm_eh'],'norm2':d['norm2']}
    # The immediately preceding block result contains direct diagnostics computed on its persisted explicit vector.
    for p in list((ROOT/'maxspace64').glob('block_*/block_result.json'))+list((ROOT/'maxspace96').glob('**/block_result.json')):
        d=load(p)
        if d.get('output_vector_sha256')==sha_expected:return diag_from_block(d)
    # B96's input may be the Phase-B global best from an earlier B64 block.
    b=load(ROOT/'best_state.json') if (ROOT/'best_state.json').exists() else {}
    if b.get('vector_sha256')==sha_expected:return {'energy_rayleigh_eh':b['rayleigh_energy_eh'],'residual_norm_eh':b['residual_norm_eh'],'norm2':b['norm2']}
    raise RuntimeError('No persisted direct diagnostics found for block input vector')

def finalizer():
    update_state(stage='FINAL_VERIFY',status='FINAL_VERIFY',worker_pid=None)
    subprocess.run([str(PY),str(REPO/'scripts/finalize_2fe2s_davidson_phase_b.py'),str(ROOT)],check=True)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--preflight-only',action='store_true');a=ap.parse_args()
    if a.preflight_only:
        d=preflight('B64'); print(json.dumps(d,indent=2)); return 0
    ROOT.mkdir(parents=True,exist_ok=True)
    lock=(ROOT/'.phase_b.lock').open('a')
    try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: print('Phase B runner already active',file=sys.stderr); return 20
    if (ROOT/'state.json').exists() and load(ROOT/'state.json').get('status')=='COMPLETE':
        print('Phase B already COMPLETE; nothing to rerun'); return 0
    try:
        static=preflight('B64')
        manifest={'schema_version':1,'started_at':now(),'repo_head_at_start':static['repo_head'],'upstream_sha':REF_SHA,'hamiltonian_path':str(FCI),'fcidump_sha256':FCI_SHA,'fcidump_header':static['fcidump_header'],'phase_a_vector_path':str(PHASEA),'phase_a_vector_sha256':PHASEA_SHA,'phase_a_energy_eh':PHASEA_E,'phase_a_residual_eh':PHASEA_R,'phase_a_immutable':True,'environment_versions':static['environment_versions'],'environment':static['environment'],'topology':static['topology'],'cpu_affinity':static['cpu_affinity'],'numa_policy':static['numa_policy'],'initial_resources':static,'launch_command':os.environ.get('PHASE_B_LAUNCH_COMMAND','numactl --physcpubind='+static['topology']['cpu_list']+' --interleave=all bash scripts/launch_2fe2s_davidson_phase_b_nohup.sh'),'launch_entrypoint':str(REPO/'scripts/launch_2fe2s_davidson_phase_b_nohup.sh'),'b64':{'max_space':64,'updates_per_block':32,'max_blocks':4,'checkpoint_every':8,'energy_tolerance':1e-13,'residual_tolerance':1e-8},'b96':{'conditional':True,'max_cycle':96,'max_space':96,'checkpoint_every':4,'memory_min_gib':470}}
        if not (ROOT/'manifest.json').exists(): atomic_json(ROOT/'manifest.json',manifest)
        elif load(ROOT/'manifest.json').get('fcidump_sha256')!=FCI_SHA or load(ROOT/'manifest.json').get('phase_a_vector_sha256')!=PHASEA_SHA: raise RuntimeError('Existing manifest provenance mismatch')
        state=load(ROOT/'state.json') if (ROOT/'state.json').exists() else {'schema_version':1,'status':'PRECHECK','stage':'PRECHECK','b64_blocks_complete':0,'b96_launched':False,'b96_status':'NOT_CONSIDERED','started_at':now()}
        if not (ROOT/'state.json').exists(): atomic_json(ROOT/'state.json',state)
        phasea={'energy_rayleigh_eh':PHASEA_E,'residual_norm_eh':PHASEA_R,'norm2':load(PHASEA_VERIFY)['norm2']}
        current_vec=PHASEA; current_diag=phasea; best=set_best(PHASEA,phasea,'Phase A frozen reproduction')
        stalls=[]; stop_b64=False
        for i in range(1,5):
            label=f'B64 block {i:03d}'; bdir=ROOT/'maxspace64'/f'block_{i:03d}'
            rp=bdir/'block_result.json'
            update_state(status='B64_RUNNING',stage=f'B64_BLOCK_{i:03d}',current_block=str(bdir),b64_blocks_complete=i-1,best_state=load(ROOT/'best_state.json'))
            if rp.exists():
                r=load(rp)
                if r.get('input_vector_sha256')!=sha(current_vec): raise RuntimeError(f'{label} is not chained to previous endpoint')
                if sha(r['output_vector_path'])!=r['output_vector_sha256']: raise RuntimeError(f'{label} output hash invalid')
            else:
                atomic_json(bdir/'block_spec.json',{'label':label,'input_vector_path':str(current_vec),'input_vector_sha256':sha(current_vec),'input_diagnostics':current_diag,'max_space':64,'updates':32,'checkpoint_every':8,'fcidump_sha256':FCI_SHA,'created_at':now()})
                r=run_block(label,bdir,current_vec,current_diag,64,32,8,ROOT/'resource_monitor.csv')
            outdiag=diag_from_block(r)
            if float(outdiag['energy_rayleigh_eh'])<float(best['rayleigh_energy_eh']): best=set_best(Path(r['output_vector_path']),outdiag,label)
            r['decision']='TARGET_RESIDUAL_REACHED' if float(r['output_residual_eh'])<=1e-8 else ('MATERIAL_RESIDUAL_PROGRESS' if float(r['residual_ratio'])<0.95 else 'LOW_RESIDUAL_PROGRESS')
            atomic_json(rp,r); write_trajectory_summaries()
            current_vec=Path(r['output_vector_path']); current_diag=outdiag
            state=update_state(status='B64_EVALUATE',stage='EVALUATE',b64_blocks_complete=i,current_block=None,last_block=r,best_state=load(ROOT/'best_state.json'))
            if float(r['output_residual_eh'])<=1e-8: stop_b64=True; state['b64_stop_reason']='target residual reached';atomic_json(ROOT/'state.json',state);break
            stalled=(float(r['delta_E_block_eh'])<1e-12 and float(r['residual_ratio'])>=0.95)
            stalls.append(stalled)
            if len(stalls)>=2 and stalls[-2] and stalls[-1]: stop_b64=True;state['b64_stop_reason']='two consecutive stall-candidate blocks';atomic_json(ROOT/'state.json',state);break
        cap=(not stop_b64 and len(list((ROOT/'maxspace64').glob('block_*/block_result.json')))>=4)
        should_consider_b96=(not stop_b64 or (load(ROOT/'state.json').get('b64_stop_reason')=='two consecutive stall-candidate blocks')) and (cap or load(ROOT/'state.json').get('b64_stop_reason')=='two consecutive stall-candidate blocks')
        b96r=ROOT/'maxspace96/probe_or_continuation_001/block_result.json'
        if should_consider_b96 and PHASEA_R>1e-8 and float(load(ROOT/'best_state.json')['residual_norm_eh'])>1e-8:
            update_state(status='B96_PRECHECK',stage='B96_PRECHECK',b96_launched=False)
            try: safe=preflight('B96')
            except Exception as e:
                update_state(status='B64_FINALIZE_RESOURCE_LIMITED',stage='FINAL_VERIFY',b96_launched=False,b96_status='NOT_LAUNCHED_RESOURCE_GATE',b96_reason=str(e))
            else:
                best=load(ROOT/'best_state.json'); vec=Path(best['vector_path']); diag={'energy_rayleigh_eh':best['rayleigh_energy_eh'],'residual_norm_eh':best['residual_norm_eh'],'norm2':best['norm2']}
                label='B96 probe/continuation 001';bdir=ROOT/'maxspace96/probe_or_continuation_001';update_state(status='B96_RUNNING',stage='B96_RUN',b96_launched=True,current_block=str(bdir),b96_preflight=safe)
                if b96r.exists(): r=load(b96r)
                else:
                    bdir.mkdir(parents=True,exist_ok=True);atomic_json(bdir/'block_spec.json',{'label':label,'input_vector_path':str(vec),'input_vector_sha256':sha(vec),'input_diagnostics':diag,'max_space':96,'updates':96,'checkpoint_every':4,'fcidump_sha256':FCI_SHA,'created_at':now()})
                    r=run_block(label,bdir,vec,diag,96,96,4,ROOT/'maxspace96/resource_monitor.csv')
                outdiag=diag_from_block(r)
                if float(outdiag['energy_rayleigh_eh'])<float(best['rayleigh_energy_eh']):best=set_best(Path(r['output_vector_path']),outdiag,label)
                r['decision']='TARGET_RESIDUAL_REACHED' if float(r['output_residual_eh'])<=1e-8 else 'B96_SINGLE_EXPERIMENT_COMPLETE';atomic_json(b96r,r);write_trajectory_summaries()
                update_state(status='B96_COMPLETE',stage='FINAL_VERIFY',b96_status='COMPLETED',current_block=None,best_state=load(ROOT/'best_state.json'))
        elif not should_consider_b96:
            reason=load(ROOT/'state.json').get('b64_stop_reason','B64 four-block schedule not yet exhausted')
            update_state(status='B64_FINALIZE',stage='FINAL_VERIFY',b96_launched=False,b96_status='NOT_NEEDED',b96_reason=reason,current_block=None)
        finalizer()
        print(json.dumps(load(ROOT/'state.json'),indent=2));return 0
    except Exception as e:
        update_state(status='STOP_PRESERVE',stage='STOP_PRESERVE',error=f'{type(e).__name__}: {e}',stopped_at=now(),worker_pid=None)
        print(f'Phase B stopped safely; outputs preserved: {type(e).__name__}: {e}',file=sys.stderr);return 1
if __name__=='__main__': raise SystemExit(main())
