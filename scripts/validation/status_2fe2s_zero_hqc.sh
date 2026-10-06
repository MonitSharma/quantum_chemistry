#!/usr/bin/env bash
set -euo pipefail
ROOT=/home/hclau/quantum_chemistry
OUT=$ROOT/results/2fe2s_zero_hqc_gate_20261001
for stage in production recovery; do
  echo "Stage: $stage"
  if [[ -f "$OUT/$stage/job.pid" ]]; then
    pid=$(cat "$OUT/$stage/job.pid")
    ps -p "$pid" -o pid,pcpu,rss,etime,args || true
  fi
  if [[ -f "$OUT/$stage/exit_code.txt" ]]; then cat "$OUT/$stage/exit_code.txt"; fi
  tail -4 "$OUT/$stage/nohup.log" 2>/dev/null || true
done
cd "$ROOT"
.venv/bin/python - <<'PY'
from pathlib import Path
import json
out=Path('results/2fe2s_zero_hqc_gate_20261001')
for name in ['production/sample_validation.json','production/gate_result.json','recovery/recovery_result.json']:
    path=out/name
    if not path.exists():continue
    d=json.loads(path.read_text());print(name,'status=',d.get('status',d.get('passed')),'decision=',d.get('decision'))
    rows=d.get('rows',[])
    rows+=[{'seed':p['seed'],'shots_per_spin':p['shots_per_spin'],**s} for p in d.get('points',[]) for s in p['stages']]
    solved=[r for r in rows if 'energy_eh' in r]
    print('completed energy points:',len(solved))
    if solved:print('best:',json.dumps(min(solved,key=lambda r:r['energy_eh'])))
PY
