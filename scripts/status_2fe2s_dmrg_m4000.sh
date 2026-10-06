#!/usr/bin/env bash
set -u
ROOT=/home/hclau/quantum_chemistry
D="$ROOT/results/2fe2s_dmrg_m4000_production"
[[ -d "$D" ]] || { echo "M=4000 directory absent: $D"; exit 1; }
cat "$D/workflow_status.txt" 2>/dev/null || true
pid=$(cat "$D/job.pid" 2>/dev/null || true)
printf 'Wrapper PID: %s\n' "${pid:-unknown}"
if [[ -n "${pid:-}" ]] && kill -0 "$pid" 2>/dev/null; then echo 'Wrapper: running'; else echo 'Wrapper: not running'; fi
if [[ -f "$D/production_history.json" ]]; then
python3 - "$D/production_history.json" <<'PY'
import json,sys,time
x=json.load(open(sys.argv[1])); s=x.get('sweeps',[]); r=s[-1] if s else {}; c=x.get('cycles',[])
print('Workflow:',x.get('status','unknown'))
print('Latest completed M=4000 sweep:',r.get('sweep','none'))
print('Latest Ritz energy Eh:',r.get('ritz_energy_eh','not recorded'))
print('Latest direct MPS energy Eh:',r.get('direct_persisted_mps_energy_eh','not recorded'))
print('Best direct MPS energy Eh:',x.get('best_direct_energy_eh','not recorded'))
print('Latest discarded weight:',r.get('discarded_weight','not recorded'))
print('Latest same-parity deltas:',c[-1] if c else 'not enough completed sweeps')
print('Stable cycles:',x.get('consecutive_stable_cycles',0))
print('Elapsed hours:',round(x.get('elapsed_s',0)/3600,3))
print('Peak RSS GiB:',max((z.get('peak_rss_gib',0) for z in s),default=0))
print('Scratch:',x.get('scratch_path','not created'))
PY
fi
ps -eo pid,ppid,stat,pcpu,pmem,etime,args | grep -E 'run_2fe2s_dmrg_m4000|run_m4000_production|replay_one.py' | grep -v grep || true
