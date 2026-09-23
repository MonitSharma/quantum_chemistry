#!/usr/bin/env bash
set -euo pipefail
ROOT=/home/hclau/quantum_chemistry
D="$ROOT/results/2fe2s_dmrg_m1000_production"
cd "$ROOT"
if [[ ! -f "$D/job.pid" ]]; then echo "No saved job.pid"; exit 1; fi
pid=$(cat "$D/job.pid")
echo "PID: $pid"
if kill -0 "$pid" 2>/dev/null; then echo "Process: running"; ps -fp "$pid"; else echo "Process: not running"; fi
if [[ -f "$D/result.json" ]]; then
  "$ROOT/.venv/bin/python" - "$D/result.json" <<'PY'
import json,sys
x=json.load(open(sys.argv[1])); stages=x.get('forward_stages',[])
rows=[(s.get('requested_bond_dimension'),z.get('sweep_index'),z.get('energy'),z.get('delta_energy')) for s in stages for z in s.get('sweep_history',[])]
print('Latest recorded sweep:', rows[-1] if rows else 'none in result JSON yet')
print('Completed M:', x.get('completed_bond_dimensions'))
print('Checkpoint:', x.get('mps_location') or x.get('scratch','')+'::'+x.get('mps_tag','KET'))
PY
else
  echo "Latest log sweep/energy:"
  grep -E 'Sweep =|Time elapsed =|PRODUCTION_COMPLETE' "$D/dmrg_stdout.log" 2>/dev/null | tail -4 || true
fi
if [[ -f "$D/dmrg_stdout.log" ]]; then echo "Latest DMRG log sweep/energy:"; grep -E 'Sweep =|Time elapsed =|PRODUCTION_COMPLETE' "$D/dmrg_stdout.log" | tail -4 || true; fi
if [[ -f "$D/workflow_complete.json" ]]; then cat "$D/workflow_complete.json"; fi
echo "Checkpoint: $D/scratch::KET"
