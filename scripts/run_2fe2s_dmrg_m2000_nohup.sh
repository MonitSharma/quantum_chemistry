#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=/home/hclau/quantum_chemistry
D="$ROOT/results/2fe2s_dmrg_m2000_production"
M1="$ROOT/results/2fe2s_dmrg_m1000_production"
cd "$ROOT"
[[ $(git branch --show-current) == 2fe2s ]] || { echo 'Wrong branch; expected 2fe2s' >&2; exit 2; }
[[ $(git rev-parse --short HEAD) == 6436796 ]] || { echo 'Unexpected repository commit; inspect before proceeding' >&2; exit 3; }
[[ $(sha256sum "$ROOT/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump" | cut -d' ' -f1) == bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7 ]] || { echo 'FCIDUMP hash mismatch' >&2; exit 4; }
[[ $(sha256sum "$M1/m1000_replay_certification.json" | cut -d' ' -f1) == fd0287b64f416180c1049a3bd1e190ba6865ade5cb2728bc303d0790c07a98e5 ]] || { echo 'M=1000 certification hash mismatch' >&2; exit 5; }
"$ROOT/.venv/bin/python" - "$M1/m1000_replay_certification.json" "$D/configuration.json" <<'PY'
import json,sys
cert=json.load(open(sys.argv[1])); cfg=json.load(open(sys.argv[2]))
assert cert.get('all_passed') and cert['checkpoints']['KET_BEST']['passed']
assert cert['checkpoints']['KET_BEST']['fcidump_sha256']==cfg['fcidump_sha256']
assert abs(cert["checkpoints"]["KET_BEST"]["recorded_energy_eh"]-cfg["source_energy_eh"]) < 1e-8
assert cert['checkpoints']['KET_BEST']['ordering_indices']==cfg['ordering_indices']
PY
SRC="$M1/scratch_refinement"
test -f "$SRC/KET_BEST-mps_info.bin"
for x in scratch scratch_best replay_final replay_best production_history.json production_result.json production_summary.json replay_certification.json; do test ! -e "$D/$x" || { echo "Refusing to overwrite $D/$x" >&2; exit 6; }; done
# Validate the requested physical CPU map and that no SMT sibling is selected.
"$ROOT/.venv/bin/python" - <<'PY'
from pathlib import Path
selected=set(range(36))
for c in selected:
 p=Path(f'/sys/devices/system/cpu/cpu{c}/topology/thread_siblings_list')
 sib=set()
 for part in p.read_text().strip().split(','):
  if '-' in part:
   a,b=map(int,part.split('-')); sib.update(range(a,b+1))
  else:sib.add(int(part))
 if len(sib)!=2 or len(sib & selected)!=1: raise SystemExit(f'SMT physical-core selection invalid for CPU {c}: siblings={sib}')
for n,cpus in ((0,set(range(18))),(1,set(range(18,36)) )):
 p=Path(f'/sys/devices/system/node/node{n}/cpulist')
 available=set()
 for part in p.read_text().strip().split(','):
  if '-' in part:
   a,b=map(int,part.split('-')); available.update(range(a,b+1))
  else: available.add(int(part))
 if not cpus.issubset(available): raise SystemExit(f'CPU/NUMA mapping mismatch at node {n}')
print('CPU IDs 0-35 are 36 distinct physical cores across NUMA nodes 0,1')
PY
# Require at least 60 GiB free on each bound NUMA node and 100 GiB on the filesystem.
"$ROOT/.venv/bin/python" - <<'PY'
import re,subprocess
s=subprocess.check_output(['numactl','--hardware'],text=True)
for n in (0,1):
 m=re.search(rf'node {n} free:\s*(\d+) MB',s)
 if not m or int(m.group(1))<60000: raise SystemExit(f'Insufficient free RAM on NUMA node {n}')
df=subprocess.check_output(['df','-Pm','.'],text=True).splitlines()[-1].split()
if int(df[3])<100*1024: raise SystemExit('Less than 100 GiB free on filesystem')
print('NUMA and filesystem memory thresholds pass')
PY
# Refuse if another high-CPU process is already allowed on any intended physical CPU.
"$ROOT/.venv/bin/python" - <<'PY'
import os,re,subprocess
selected=set(range(36)); own=os.getpid()
def parse(s):
 out=set()
 for p in s.strip().split(','):
  if '-' in p:
   a,b=map(int,p.split('-')); out.update(range(a,b+1))
  elif p: out.add(int(p))
 return out
for line in subprocess.check_output(['ps','-eo','pid=,pcpu=,args='],text=True).splitlines():
 try: pid_s,cpu_s,cmd=line.strip().split(None,2); pid=int(pid_s); cpu=float(cpu_s)
 except ValueError: continue
 if pid==own or cpu<100: continue
 try: status=open(f'/proc/{pid}/status').read(); allowed=parse(re.search(r'^Cpus_allowed_list:\s*(.+)$',status,re.M).group(1))
 except Exception: continue
 if allowed & selected: raise SystemExit(f'Heavy process PID {pid} ({cpu:.0f}% CPU) intersects intended CPUs: {cmd[:140]}')
print('No other >=1-core CPU-heavy process intersects CPUs 0-35')
PY
# Record environment and exact launch provenance before copying/optimization.
export OMP_NUM_THREADS=36 OMP_PROC_BIND=close OMP_PLACES=cores
export MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 BLIS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
{
 echo "run_started_utc=$(date -u +%FT%TZ)"; echo "git_branch=$(git branch --show-current) git_commit=$(git rev-parse HEAD)"
 echo "source_path=$SRC source_checkpoint=KET_BEST source_energy_eh=-116.6050357755166"
 echo "source_certification_sha256=$(sha256sum "$M1/m1000_replay_certification.json" | cut -d' ' -f1)"
 echo "fcidump_sha256=$(sha256sum "$ROOT/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump" | cut -d' ' -f1)"
 echo "OMP_NUM_THREADS=$OMP_NUM_THREADS OMP_PROC_BIND=$OMP_PROC_BIND OMP_PLACES=$OMP_PLACES"
 echo "MKL_NUM_THREADS=$MKL_NUM_THREADS OPENBLAS_NUM_THREADS=$OPENBLAS_NUM_THREADS BLIS_NUM_THREADS=$BLIS_NUM_THREADS VECLIB_MAXIMUM_THREADS=$VECLIB_MAXIMUM_THREADS NUMEXPR_NUM_THREADS=$NUMEXPR_NUM_THREADS"
 echo 'command=numactl --physcpubind=0-35 --membind=0,1 /usr/bin/time -v'
 lscpu; numactl --hardware; free -h; df -h "$ROOT"
} > "$D/environment.txt" 2>&1
# Save fingerprint in run configuration, then clone only the certified KET_BEST source.
"$ROOT/.venv/bin/python" - "$D/configuration.json" "$SRC" <<'PY'
import hashlib,json,sys
from pathlib import Path
p=Path(sys.argv[1]); c=json.loads(p.read_text()); d=Path(sys.argv[2]); tag='KET_BEST'
files=sorted(d.glob(f'F.MPS.{tag}.*'))+sorted(d.glob(f'F.MPS.INFO.{tag}.*'))+[d/f'{tag}-mps_info.bin']; h=hashlib.sha256()
for f in files:
 if not f.is_file(): raise SystemExit(f'Missing source MPS file {f}')
 h.update(f.name.encode()); h.update(f.read_bytes())
c['source_mps_fingerprint']=h.hexdigest(); p.write_text(json.dumps(c,indent=2)+'\n'); print('source KET_BEST fingerprint',h.hexdigest())
PY
mkdir "$D/scratch"
cp -a "$SRC/." "$D/scratch/"
# Verify cloned checkpoint payload is byte-identical before the Python optimizer begins.
"$ROOT/.venv/bin/python" - "$D/configuration.json" "$D/scratch" <<'PY'
import hashlib,json,sys
from pathlib import Path
c=json.load(open(sys.argv[1])); d=Path(sys.argv[2]); fs=sorted(d.glob('F.MPS.KET_BEST.*'))+sorted(d.glob('F.MPS.INFO.KET_BEST.*'))+[d/'KET_BEST-mps_info.bin']; h=hashlib.sha256()
for f in fs:h.update(f.name.encode());h.update(f.read_bytes())
if h.hexdigest()!=c['source_mps_fingerprint']: raise SystemExit('Cloned KET_BEST differs from source')
print('cloned KET_BEST is byte-identical')
PY
# Run production under explicit CPU/memory binding. History is flushed every completed sweep.
if numactl --physcpubind=0-35 --membind=0,1 /usr/bin/time -v -o "$D/timing.txt" "$ROOT/.venv/bin/python" -u "$D/run_m2000_production.py" > "$D/dmrg_stdout.log" 2>&1; then :; else rc=$?; echo "optimization_exit=$rc at $(date -u +%FT%TZ)" >> "$D/workflow_status.txt"; exit "$rc"; fi
# Keep a separate best-state scratch snapshot after finalizing the optimization driver.
cp -a "$D/scratch" "$D/scratch_best"
python3 - "$D" <<'PY'
import json,sys
from pathlib import Path
D=Path(sys.argv[1]); x=json.load(open(D/'production_result.json'))
if x['status'] not in ('cycle_converged','sweep_cap_reached'): raise SystemExit('Optimization status does not permit replay')
(D/'replay_final').mkdir(); (D/'replay_best').mkdir()
PY
cp -a "$D/scratch/." "$D/replay_final/"
cp -a "$D/scratch_best/." "$D/replay_best/"
"$ROOT/.venv/bin/python" - "$D" <<'PY'
import json,sys
from pathlib import Path
D=Path(sys.argv[1]); x=json.load(open(D/'production_result.json'))
(D/'replay_expected.json').write_text(json.dumps({'KET':x['final_direct_energy_eh'],'KET_BEST':x['best_direct_energy_eh']},indent=2)+'\n')
PY
export OMP_NUM_THREADS=36 OMP_PROC_BIND=close OMP_PLACES=cores MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 BLIS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
"$ROOT/.venv/bin/python" - "$D" <<'PY'
import json,sys
from pathlib import Path
D=Path(sys.argv[1]); e=json.load(open(D/'replay_expected.json'))
for tag,scratch,out in [('KET','replay_final','replay_final.json'),('KET_BEST','replay_best','replay_best.json')]:
 import subprocess
 cmd=['numactl','--physcpubind=0-35','--membind=0,1',sys.executable,'-u',str(D/'replay_one.py'),str(D/scratch),tag,str(e[tag]),str(D/out)]
 with open(D/(out+'.log'),'w') as f:
  rc=subprocess.call(cmd,stdout=f,stderr=subprocess.STDOUT)
 if rc: raise SystemExit(f'{tag} independent replay failed (exit {rc})')
PY
"$ROOT/.venv/bin/python" "$D/finalize_report.py" "$D"
