#!/usr/bin/env bash
set -u
cd /home/hclau/quantum_chemistry
ROOT=results/2fe2s_core_oracle
PID=""
[[ -f "$ROOT/job.pid" ]] && PID=$(cat "$ROOT/job.pid")
echo "PID: ${PID:-unavailable}"
if [[ -n "$PID" ]] && kill -0 "$PID" 2>/dev/null; then echo "Process: running"; else echo "Process: not running"; fi
.venv/bin/python - "$ROOT/state.json" <<'PY'
import json,re,sys
from pathlib import Path
p=Path(sys.argv[1])
if p.exists():
 d=json.loads(p.read_text())
 level=d.get("current_level","")
 match=re.search(r"_n(\d+)(?:_|$)",level)
 if match:
  d["current_n_core"]=int(match.group(1))
 if "CT2" not in level:
  d.pop("current_candidate_pool",None)
 for k in ("state","current_candidate","current_n_core","current_level","current_K_total","current_candidate_pool","latest_energy_eh","CORE_ORACLE_GATE","failure","updated_unix"):
  if k in d: print(f"{k}: {d[k]}")
 best=None
 q=Path("results/2fe2s_core_oracle/oracle_curve.json")
 if q.exists():
  rows=json.loads(q.read_text()).get("rows",[])
  good=[r for r in rows if r.get("energy_eh") is not None]
  if good: best=min(good,key=lambda x:x["energy_eh"])
 if best:
  print(f"best_energy_eh: {best['energy_eh']}")
  print(f"best_error_microEh: {(best['energy_eh']+116.60560912042881)*1e6}")
  print(f"beats_HI_VQE: {best['energy_eh']<=-116.6046821}")
PY
if [[ -n "$PID" ]] && kill -0 "$PID" 2>/dev/null; then
  WORKERS=$(pgrep -P "$PID" | paste -sd, - || true)
  echo "Worker PIDs: ${WORKERS:-none}"
  if [[ -n "$WORKERS" ]]; then ps -p "$PID,$WORKERS" -o pid,ppid,etime,%cpu,%mem,rss,cmd; else ps -p "$PID" -o pid,etime,%cpu,%mem,rss,cmd; fi
fi
grep -E 'MemAvailable|MemFree' /proc/meminfo
df -h "$ROOT"
if [[ -f "$ROOT/nohup.log" ]]; then
  LOG_MTIME=$(stat -c %Y "$ROOT/nohup.log")
  NOW=$(date +%s)
  LOG_AGE=$((NOW-LOG_MTIME))
  if (( LOG_AGE <= 900 )); then
    echo "Recent log tail (age ${LOG_AGE}s):"
    tail -20 "$ROOT/nohup.log"
  else
    echo "Log tail omitted: nohup.log is stale (${LOG_AGE}s old); see PID/state above."
  fi
fi
