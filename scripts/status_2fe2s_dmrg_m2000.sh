#!/usr/bin/env bash
set -euo pipefail
ROOT=/home/hclau/quantum_chemistry
D="$ROOT/results/2fe2s_dmrg_m2000_production"
if [[ -f "$D/job.pid" ]]; then
 pid=$(cat "$D/job.pid"); echo "PID: $pid"
 if kill -0 "$pid" 2>/dev/null; then echo 'Process: running'; ps -fp "$pid"; else echo 'Process: not running'; fi
else echo 'No job.pid'; fi
if [[ -f "$D/production_history.json" ]]; then
 "$ROOT/.venv/bin/python" - "$D/production_history.json" <<'PY'
import json,sys,time
x=json.load(open(sys.argv[1])); latest=x.get('latest') or {}; cycles=x.get('cycles',[])
print('Status:',x.get('status')); print('Latest completed sweep:',latest.get('sweep','none'))
print('Latest Ritz energy Eh:',latest.get('ritz_energy_eh','not recorded'))
print('Latest direct persisted-MPS energy Eh:',latest.get('direct_persisted_mps_energy_eh','not recorded'))
print('Best persisted-MPS energy Eh:',x.get('best_direct_energy_eh','not recorded'))
print('Latest discarded weight:',latest.get('discarded_weight','not recorded'))
print('Latest same-parity deltas Eh:',x.get('latest_cycle') or 'not enough completed sweeps')
print('Consecutive stable complete cycles:',x.get('consecutive_stable_cycles',0))
print('Elapsed runtime h:',round((time.time()-x['started_unix'])/3600,3) if x.get('started_unix') else 'not recorded')
print('Checkpoint:',x.get('scratch_path','/home/hclau/quantum_chemistry/results/2fe2s_dmrg_m2000_production/scratch'))
PY
else echo 'Production history not initialized yet.'; fi
echo "Log: tail -f $D/nohup.log"
