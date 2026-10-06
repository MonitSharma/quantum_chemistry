#!/usr/bin/env bash
set -euo pipefail
ROOT=/home/hclau/quantum_chemistry
D="$ROOT/results/2fe2s_dmrg_m1000_production"
if [[ -f "$D/refinement_job.pid" ]]; then
 pid=$(cat "$D/refinement_job.pid"); echo "PID: $pid"
 if kill -0 "$pid" 2>/dev/null; then echo "Process: running"; ps -fp "$pid"; else echo "Process: not running"; fi
else echo "No refinement_job.pid"; fi
if [[ -f "$D/refinement_history.json" ]]; then
 "$ROOT/.venv/bin/python" - "$D/refinement_history.json" <<'PY'
import json,sys
x=json.load(open(sys.argv[1])); r=x.get('latest') or {}
print('Status:',x.get('status')); print('Refinement sweep:',r.get('refinement_sweep','none'))
print('Ritz energy Eh:',r.get('dmrg_ritz_energy_eh','not recorded'))
print('Direct checkpoint energy Eh:',r.get('saved_mps_expectation_eh',x.get('final_checkpoint_expectation_eh','not recorded')))
print('Checkpoint delta Eh:',r.get('saved_mps_delta_eh','not recorded')); print('Discarded weight:',r.get('discarded_weight','not recorded'))
print('Consecutive stable sweeps:',x.get('consecutive_stable_sweeps',0)); print('Best checkpoint Eh:',x.get('best_checkpoint_expectation_eh','not recorded'))
PY
else echo "Refinement has not written history yet."; fi
if [[ -f "$D/workflow_complete.json" ]]; then cat "$D/workflow_complete.json"; fi
echo "Log: tail -f $D/refinement_nohup.log"
