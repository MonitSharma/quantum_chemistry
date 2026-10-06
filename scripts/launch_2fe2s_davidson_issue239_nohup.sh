#!/usr/bin/env bash
set -Eeuo pipefail
REPO=/home/hclau/quantum_chemistry
RUN="$REPO/results/2fe2s_davidson_issue239_reproduction"
RUNNER="$REPO/scripts/run_2fe2s_davidson_issue239_reproduction.sh"
FCIDUMP="$REPO/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
EXPECTED=bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7
cd "$REPO"
[[ "$(git branch --show-current)" == 2fe2s ]] || { echo "wrong branch" >&2; exit 30; }
[[ "$(sha256sum "$FCIDUMP" | awk '{print $1}')" == "$EXPECTED" ]] || { echo "FCIDUMP hash mismatch" >&2; exit 31; }
[[ "$(git -C /home/hclau/quantum_chem/reference/2fe2s-variational-benchmark rev-parse HEAD)" == 22c3ff682752f49159d8c1a9bc305507857ec20c ]] || { echo "reference commit mismatch" >&2; exit 32; }
[[ -x "$REPO/.venv-2fe2s-davidson-repro/bin/python" ]] || { echo "pinned venv unavailable" >&2; exit 33; }
[[ -x "$RUNNER" ]] || { echo "Phase A runner missing" >&2; exit 34; }
[[ ! -e "$RUN/job.pid" ]] || { p=$(cat "$RUN/job.pid"); kill -0 "$p" 2>/dev/null && { echo "existing recorded job is alive: $p" >&2; exit 35; }; }
pgrep -af '[d]avidson_phase_a_initialize.py|[c]ontinue_fci_checkpointed.py|[v]erify_publication_state.py' && { echo "another Davidson reproduction process exists" >&2; exit 36; } || true
MEM_KB=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
MIN_MEM_KB=$((465*1024*1024))
(( MEM_KB >= MIN_MEM_KB )) || { echo "MemAvailable below 465 GiB: $((MEM_KB/1024/1024)) GiB" >&2; exit 37; }
DISK_B=$(df -PB1 "$REPO" | awk 'NR==2 {print $4}')
(( DISK_B >= 150*1024*1024*1024 )) || { echo "less than 150 GiB free disk" >&2; exit 38; }
LOAD1=$(awk '{print $1}' /proc/loadavg)
awk -v l="$LOAD1" 'BEGIN {exit !(l < 8.0)}' || { echo "system load too high: $LOAD1" >&2; exit 39; }
HEAVY_PROCS=$(ps -eo user,pid,pcpu,rss,comm,args --no-headers | awk '$5 != "ps" && $5 != "awk" && ($3 > 20 || $4 > 10485760) {print}')
[[ -z "$HEAVY_PROCS" ]] || { echo "heavy process detected; refusing launch:" >&2; echo "$HEAVY_PROCS" >&2; exit 39; }
CPU_JSON=$(python3 - <<'PY'
import csv, subprocess, json
raw=subprocess.check_output(["lscpu","-p=CPU,NODE,CORE,ONLINE"],text=True)
cores={}
for row in csv.reader(line for line in raw.splitlines() if line and not line.startswith("#")):
    cpu,node,core,online=row
    if online.upper() != "Y": continue
    key=(int(node),int(core))
    cores[key]=min(int(cpu),cores.get(key,int(cpu)))
nodes=sorted({n for n,_ in cores})
if len(nodes)!=4: raise SystemExit(f"expected 4 NUMA nodes, found {nodes}")
selected=[]
for node in nodes:
    ids=sorted(cpu for (n,_),cpu in cores.items() if n==node)
    if len(ids)<16: raise SystemExit(f"NUMA node {node} has only {len(ids)} online physical cores")
    selected.extend(ids[:16])
if len(selected)!=64 or len(set(selected))!=64: raise SystemExit("physical-core selection failed")
print(json.dumps({"nodes":nodes,"cpus":selected,"cpu_list":",".join(map(str,selected))}))
PY
)
CPU_LIST=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["cpu_list"])' "$CPU_JSON")
if [[ "$(printenv DRY_RUN || true)" == 1 ]]; then
  echo "PREFLIGHT_OK cpu_list=$CPU_LIST mem_available_kib=$MEM_KB disk_available_bytes=$DISK_B load1=$LOAD1"
  exit 0
fi
exec 9>"$RUN/.launch.lock"
flock -n 9 || { echo "launch lock held" >&2; exit 40; }
if [[ -e "$RUN/logs/nohup.log" && -e "$RUN/job.pid" ]]; then
  OLD_PID=$(cat "$RUN/job.pid")
  if ps -p "$OLD_PID" -o args= 2>/dev/null | grep -Fq "$RUNNER"; then
    echo "recorded Phase A process is still running: $OLD_PID" >&2; exit 41
  fi
  echo "resuming from saved stage checkpoints; appending to existing nohup log"
fi
export OMP_NUM_THREADS=64 MKL_NUM_THREADS=64 OPENBLAS_NUM_THREADS=64 NUMEXPR_NUM_THREADS=64 PYSCF_MAX_MEMORY=450000
"$REPO/.venv-2fe2s-davidson-repro/bin/python" - <<'PY' > "$RUN/environment.txt"
import os,sys,numpy,scipy,h5py,pyscf
from pyscf import lib
print("python",sys.version)
print("numpy",numpy.__version__); print("scipy",scipy.__version__); print("h5py",h5py.__version__); print("pyscf",pyscf.__version__)
for key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","PYSCF_MAX_MEMORY"): print(key+"="+os.environ[key])
lib.num_threads(int(os.environ["OMP_NUM_THREADS"]))
print("pyscf_threads",lib.num_threads())
PY
env | sort > "$RUN/logs/launch_environment.txt"
printf '%s
' "$CPU_JSON" > "$RUN/logs/cpu_binding.json"
nohup numactl --physcpubind="$CPU_LIST" --interleave=all bash "$RUNNER" </dev/null >> "$RUN/logs/nohup.log" 2>&1 &
PID=$!
printf '%s
' "$PID" > "$RUN/job.pid.tmp"
mv "$RUN/job.pid.tmp" "$RUN/job.pid"
date -Is > "$RUN/logs/launch_timestamp.txt"
python3 - "$RUN/execution_manifest.json" "$PID" "$CPU_JSON" "$MEM_KB" "$DISK_B" <<'PY'
import json,sys,subprocess
from pathlib import Path
p=Path(sys.argv[1])
d=json.loads(p.read_text())
cpu=json.loads(sys.argv[3])
d.update(status="PHASE_A_RUNNING",phase_A_launched=True,phase_B_launched=False,repo_commit_at_launch=subprocess.check_output(["git","-C","/home/hclau/quantum_chemistry","rev-parse","HEAD"],text=True).strip(),
 launch_pid=int(sys.argv[2]),launch_timestamp=Path("/home/hclau/quantum_chemistry/results/2fe2s_davidson_issue239_reproduction/logs/launch_timestamp.txt").read_text().strip(),
 cpu_binding=cpu,memory_policy="interleave=all",mem_available_kb_at_launch=int(sys.argv[4]),disk_available_bytes_at_launch=int(sys.argv[5]),
 launch_command=f"nohup numactl --physcpubind={cpu['cpu_list']} --interleave=all bash /home/hclau/quantum_chemistry/scripts/run_2fe2s_davidson_issue239_reproduction.sh",
 thread_environment={"OMP_NUM_THREADS":"64","MKL_NUM_THREADS":"64","OPENBLAS_NUM_THREADS":"64","NUMEXPR_NUM_THREADS":"64","PYSCF_MAX_MEMORY":"450000"})
p.write_text(json.dumps(d,indent=2,sort_keys=True)+chr(10))
PY
sleep 3
if ! kill -0 "$PID" 2>/dev/null; then echo "launch process exited; inspect nohup log" >&2; tail -80 "$RUN/logs/nohup.log" >&2; exit 42; fi
ps -p "$PID" -o pid,ppid,stat,etime,cmd
pgrep -af '[d]avidson_phase_a_initialize.py|[c]ontinue_fci_checkpointed.py|[v]erify_publication_state.py' || true
taskset -pc "$PID" 2>&1
