#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=/home/hclau/quantum_chemistry
D="$ROOT/results/2fe2s_dmrg_m4000_production"
M2="$ROOT/results/2fe2s_dmrg_m2000_production"
cd "$ROOT"
fail(){ echo "workflow_state=failed" > "$D/workflow_status.txt"; echo "failure=$*" >> "$D/workflow_status.txt"; exit 1; }
[[ $(git branch --show-current) == 2fe2s ]] || fail 'wrong branch'
git merge-base --is-ancestor 0b95381 HEAD || fail 'M=2000 source commit is not an ancestor of HEAD'
git diff --quiet && git diff --cached --quiet || fail 'tracked Git changes detected; inspect before launching'
[[ $(sha256sum results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump | cut -d' ' -f1) == bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7 ]] || fail 'FCIDUMP hash mismatch'
[[ $(sha256sum "$M2/replay_certification.json" | cut -d' ' -f1) == 38c576418b6a75beb3a2569614aaf87944aafbf18ec9d8b8ae76fc8f7f4149c3 ]] || fail 'M=2000 replay certificate changed'
[[ ! -e "$D/scratch" && ! -e "$D/production_result.json" ]] || fail 'refusing to overwrite an existing M=4000 result'
"$ROOT/.venv/bin/python" - "$M2" "$D/configuration.json" <<'PY'
import json,sys,hashlib,subprocess
from pathlib import Path
M2=Path(sys.argv[1]); c=json.load(open(sys.argv[2]))
r=json.load(open(M2/'production_result.json')); s=json.load(open(M2/'production_summary.json')); cert=json.load(open(M2/'replay_certification.json'))
assert r['status']=='cycle_converged' and r['best_direct_energy_eh'] < -116.6055409034
assert s['replay_certified'] and cert['passed'] and cert['checkpoints']['KET_BEST']['passed']
assert abs(cert['checkpoints']['KET_BEST']['replayed_energy_eh']-c['source_energy_eh'])<=1e-8
assert cert['checkpoints']['KET_BEST']['fcidump_sha256']==c['fcidump_sha256']
assert cert['checkpoints']['KET_BEST']['ordering_indices']==c['fiedler_order']
assert r['best_mps_location']==str(M2/'scratch')+'::KET_BEST'
src=M2/'scratch'
assert (src/'KET_BEST-mps_info.bin').is_file()
files=sorted(src.glob('F.MPS.KET_BEST.*'))+sorted(src.glob('F.MPS.INFO.KET_BEST.*'))+[src/'KET_BEST-mps_info.bin']
h=hashlib.sha256()
for f in files:h.update(f.name.encode());h.update(f.read_bytes())
c['source_mps_fingerprint']=h.hexdigest(); c['source_certification_sha256']=hashlib.sha256((M2/'replay_certification.json').read_bytes()).hexdigest(); c['git_commit']=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()[:7]
mem={}
for line in open('/proc/meminfo'):
 if line.startswith(('MemTotal:','MemAvailable:')): mem[line.split(':')[0]]=int(line.split()[1])*1024
c['prelaunch_mem_total_bytes']=mem['MemTotal']; c['prelaunch_mem_available_bytes']=mem['MemAvailable']
open(sys.argv[2],'w').write(json.dumps(c,indent=2)+'\n')
print('M=2000 KET_BEST certification, energy, Hamiltonian/order, and source checkpoint verified; fingerprint='+h.hexdigest())
PY
# Verify live physical CPU/NUMA layout rather than relying on a prior mapping.
"$ROOT/.venv/bin/python" - <<'PY'
from pathlib import Path
selected=set(range(36))
for c in selected:
    sib=set()
    for p in Path(f'/sys/devices/system/cpu/cpu{c}/topology/thread_siblings_list').read_text().strip().split(','):
        if '-' in p:a,b=map(int,p.split('-'));sib.update(range(a,b+1))
        else:sib.add(int(p))
    if len(sib)!=2 or len(sib&selected)!=1:raise SystemExit(f'CPU {c} is not a unique physical core')
for n,cpus in ((0,set(range(18))),(1,set(range(18,36)))):
    available=set()
    for p in Path(f'/sys/devices/system/node/node{n}/cpulist').read_text().strip().split(','):
        if '-' in p:a,b=map(int,p.split('-'));available.update(range(a,b+1))
        else:available.add(int(p))
    if not cpus<=available:raise SystemExit(f'CPU/NUMA mapping mismatch on node {n}')
print('36 distinct physical cores 0-35 map to NUMA nodes 0,1')
PY
"$ROOT/.venv/bin/python" - <<'PY'
import re,subprocess
s=subprocess.check_output(['numactl','--hardware'],text=True)
for n in (0,1):
 m=re.search(rf'node {n} free:\s*(\d+) MB',s)
 if not m or int(m.group(1))<60000:raise SystemExit(f'Less than 60 GB free on NUMA node {n}')
mem={}
for l in open('/proc/meminfo'):
 if l.startswith(('MemTotal:','MemAvailable:')):mem[l.split(':')[0]]=int(l.split()[1])*1024
if mem.get('MemAvailable',0)<200*1024**3:raise SystemExit('Less than 200 GiB MemAvailable before resource probe')
df=subprocess.check_output(['df','-Pm','.'],text=True).splitlines()[-1].split()
if int(df[3])<100*1024:raise SystemExit('Less than 100 GiB disk free')
print('Pre-probe RAM/disk checks pass', {k:round(v/1024**3,1) for k,v in mem.items()})
PY
"$ROOT/.venv/bin/python" - <<'PY'
import os,re,subprocess
selected=set(range(36)); own=os.getpid()
def parse(s):
 o=set()
 for x in s.strip().split(','):
  if '-' in x:a,b=map(int,x.split('-'));o.update(range(a,b+1))
  elif x:o.add(int(x))
 return o
for l in subprocess.check_output(['ps','-eo','pid=,pcpu=,args='],text=True).splitlines():
 try:p,c,cmd=l.strip().split(None,2);p=int(p);c=float(c)
 except ValueError:continue
 if p==own or c<100:continue
 try:a=parse(re.search(r'^Cpus_allowed_list:\s*(.+)$',open(f'/proc/{p}/status').read(),re.M).group(1))
 except Exception:continue
 if a&selected:raise SystemExit(f'Heavy CPU task overlaps selection: PID {p} {cmd[:120]}')
print('No >=1-core CPU-heavy process overlaps CPUs 0-35')
PY
export OMP_NUM_THREADS=36 OMP_PROC_BIND=close OMP_PLACES=cores MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 BLIS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
{
 echo "run_started_utc=$(date -u +%FT%TZ)"; echo "git_branch=$(git branch --show-current) git_commit=$(git rev-parse HEAD)"
 echo "source=$(python3 -c 'import json;print(json.load(open("'"$D"'/configuration.json"))["source_scratch"])')::KET_BEST"
 echo "OMP_NUM_THREADS=$OMP_NUM_THREADS OMP_PROC_BIND=$OMP_PROC_BIND OMP_PLACES=$OMP_PLACES"
 echo "MKL_NUM_THREADS=$MKL_NUM_THREADS OPENBLAS_NUM_THREADS=$OPENBLAS_NUM_THREADS BLIS_NUM_THREADS=$BLIS_NUM_THREADS VECLIB_MAXIMUM_THREADS=$VECLIB_MAXIMUM_THREADS NUMEXPR_NUM_THREADS=$NUMEXPR_NUM_THREADS"
 echo 'command=numactl --physcpubind=0-35 --membind=0,1 .venv/bin/python -u run_m4000_production.py'
 lscpu; numactl --hardware; cat /proc/meminfo; free -h; df -h "$ROOT"
} > "$D/environment.txt" 2>&1
mkdir "$D/scratch"
cp -a "$M2/scratch/." "$D/scratch/"
"$ROOT/.venv/bin/python" - "$D/configuration.json" "$D/scratch" <<'PY'
import hashlib,json,sys
from pathlib import Path
p=Path(sys.argv[1]);c=json.load(open(p));d=Path(sys.argv[2]); fs=sorted(d.glob('F.MPS.KET_BEST.*'))+sorted(d.glob('F.MPS.INFO.KET_BEST.*'))+[d/'KET_BEST-mps_info.bin'];h=hashlib.sha256()
for f in fs:h.update(f.name.encode());h.update(f.read_bytes())
if h.hexdigest()!=c['source_mps_fingerprint']:raise SystemExit('M=2000 KET_BEST clone fingerprint mismatch')
print('Byte-identical M=2000 KET_BEST clone verified')
PY
printf 'workflow_state=probe\nstarted_utc=%s\n' "$(date -u +%FT%TZ)" > "$D/workflow_status.txt"
if numactl --physcpubind=0-35 --membind=0,1 /usr/bin/time -v -o "$D/production_time.txt" "$ROOT/.venv/bin/python" -u "$D/run_m4000_production.py" > "$D/dmrg_stdout.log" 2>&1; then :; else rc=$?; echo "workflow_state=failed" > "$D/workflow_status.txt"; echo "optimizer_exit=$rc" >> "$D/workflow_status.txt"; exit "$rc"; fi
state=$(python3 -c 'import json;print(json.load(open("'"$D"'/production_result.json"))["status"])')
if [[ "$state" == cycle_converged || "$state" == sweep_cap_reached ]]; then
 printf 'workflow_state=replay\n' > "$D/workflow_status.txt"
 cp -a "$D/scratch" "$D/scratch_best"
 mkdir "$D/replay_final" "$D/replay_best"
 cp -a "$D/scratch/." "$D/replay_final/"; cp -a "$D/scratch_best/." "$D/replay_best/"
 python3 - "$D" <<'PY'
import json,sys
from pathlib import Path
D=Path(sys.argv[1]);x=json.load(open(D/'production_result.json'))
(D/'replay_expected.json').write_text(json.dumps({'KET':x['final_direct_energy_eh'],'KET_BEST':x['best_direct_energy_eh']},indent=2)+'\n')
PY
"$ROOT/.venv/bin/python" - "$D" <<'PY'
import json,sys,subprocess
from pathlib import Path
D=Path(sys.argv[1]);e=json.load(open(D/'replay_expected.json'))
for tag,scratch,out in [('KET','replay_final','replay_final.json'),('KET_BEST','replay_best','replay_best.json')]:
 cmd=['numactl','--physcpubind=0-35','--membind=0,1',sys.executable,'-u',str(D/'replay_one.py'),str(D/scratch),tag,str(e[tag]),str(D/out)]
 with open(D/(out+'.log'),'w') as f:
  rc=subprocess.call(cmd,stdout=f,stderr=subprocess.STDOUT)
 if rc:raise SystemExit(f'{tag} replay failed')
PY
 "$ROOT/.venv/bin/python" "$D/finalize_report.py" "$D"
else
 "$ROOT/.venv/bin/python" - "$D" <<'PY'
import json,sys
from pathlib import Path
D=Path(sys.argv[1]);p=json.loads((D/'production_result.json').read_text());q=p.get('probe') or {}
(D/'REPORT.md').write_text('# 2Fe-2S M=4000 resource probe\n\nStatus: '+p['status']+'\nSweeps completed: '+str(p['sweeps_completed'])+'\nProbe: '+json.dumps(q,indent=2)+'\n\nNo further M=4000 sweeps were launched.\n')
PY
fi
