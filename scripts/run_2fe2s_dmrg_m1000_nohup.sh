#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=/home/hclau/quantum_chemistry
D="$ROOT/results/2fe2s_dmrg_m1000_production"
cd "$ROOT"
if [[ -e "$D/result.json" || -e "$D/scratch" || -e "$D/workflow_complete.json" ]]; then
  echo "Refusing to overwrite existing M=1000 production output in $D" >&2
  exit 2
fi
export OMP_NUM_THREADS=18 OMP_PROC_BIND=close OMP_PLACES=cores
export MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 BLIS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
printf 'workflow_started_utc=%s\n' "$(date -u +%FT%TZ)" > "$D/workflow_status.txt"
{
  echo "hostname=$(hostname -f)"
  echo "git_branch=$(git branch --show-current)"
  echo "git_sha=$(git rev-parse HEAD)"
  echo "python=$($ROOT/.venv/bin/python --version 2>&1)"
  echo "block2=$($ROOT/.venv/bin/python -c 'from importlib.metadata import version; print(version("block2"))')"
  echo "OMP_NUM_THREADS=$OMP_NUM_THREADS OMP_PROC_BIND=$OMP_PROC_BIND OMP_PLACES=$OMP_PLACES"
  echo "MKL_NUM_THREADS=$MKL_NUM_THREADS OPENBLAS_NUM_THREADS=$OPENBLAS_NUM_THREADS BLIS_NUM_THREADS=$BLIS_NUM_THREADS VECLIB_MAXIMUM_THREADS=$VECLIB_MAXIMUM_THREADS NUMEXPR_NUM_THREADS=$NUMEXPR_NUM_THREADS"
  echo "numactl_binding=--physcpubind=0-17 --membind=0"
  date -Is; lscpu; numactl --hardware; free -h; df -h "$ROOT"
} > "$D/environment.txt" 2>&1
if numactl --physcpubind=0-17 --membind=0 /usr/bin/time -v -o "$D/dmrg_time.txt" \
     "$ROOT/.venv/bin/python" -u "$D/run_production.py" > "$D/dmrg_stdout.log" 2>&1; then
  :
else
  rc=$?
  echo "production_failed_exit=$rc at $(date -u +%FT%TZ)" >> "$D/workflow_status.txt"
  exit "$rc"
fi
if [[ ! -f "$D/production_summary.json" ]]; then
  echo "Production process returned without production_summary.json" >> "$D/workflow_status.txt"
  exit 1
fi
cp -a "$D/scratch" "$D/replay_scratch"
if numactl --physcpubind=0-17 --membind=0 /usr/bin/time -v -o "$D/replay_time.txt" \
     "$ROOT/.venv/bin/python" -u "$D/replay_verify.py" > "$D/replay_stdout.log" 2>&1; then
  :
else
  rc=$?
  echo "replay_failed_exit=$rc at $(date -u +%FT%TZ)" >> "$D/workflow_status.txt"
  exit "$rc"
fi
python3 - "$D" <<'PY'
import json,sys,time
from pathlib import Path
d=Path(sys.argv[1]); p=json.loads((d/'production_summary.json').read_text()); r=json.loads((d/'replay_verification.json').read_text())
x={'status':'complete' if p['converged'] and r['passed'] else 'failed','production_final_energy':r['production_final_energy'],'replayed_energy':r['replayed_energy'],'absolute_difference':r['absolute_difference'],'checkpoint':p['mps_location'],'finished_unix':time.time()}
(d/'workflow_complete.json').write_text(json.dumps(x,indent=2)+'\n')
PY
echo "workflow_complete at $(date -u +%FT%TZ)" >> "$D/workflow_status.txt"
