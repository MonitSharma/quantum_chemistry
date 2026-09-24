#!/usr/bin/env bash
set -u
REPO=/home/hclau/quantum_chemistry
ROOT="$REPO/results/2fe2s_davidson_issue239_reproduction/phase_B"
cd "$REPO"
echo '== workflow state =='
if [[ -f "$ROOT/state.json" ]]; then python3 -m json.tool "$ROOT/state.json" | head -100; else echo 'state.json not created'; fi
echo '== best state =='; cat "$ROOT/best_state.json" 2>/dev/null || true
echo '== current block inputs =='; find "$ROOT/maxspace64" "$ROOT/maxspace96" -type f -name attempt_input.json -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -1 | while read -r t p; do cat "$p"; done
echo '== process tree =='
if [[ -f "$ROOT/job.pid" ]]; then p=$(cat "$ROOT/job.pid"); ps -p "$p" -o pid,ppid,nlwp,stat,etime,pcpu,pmem,rss,args || true; pstree -apT "$p" 2>/dev/null | head -20 || true; else echo 'job.pid missing'; fi
pgrep -af '[c]ontinue_fci_checkpointed.py|[v]erify_publication_state.py|[r]un_2fe2s_davidson_phase_b.py' || true
echo '== direct input diagnostics =='
find "$ROOT/maxspace64" "$ROOT/maxspace96" -type f -name initial_diagnostics.json -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -1 | while read -r t p; do cat "$p"; done
echo '== live calculation process RSS =='
for p in $(pgrep -f '[c]ontinue_fci_checkpointed.py' || true); do ps -p "$p" -o pid,ppid,nlwp,stat,etime,pcpu,pmem,rss,args || true; done
echo '== recent resource monitor samples =='
tail -3 "$ROOT/resource_monitor.csv" 2>/dev/null || true
echo '== latest resource and trajectory =='
free -h; df -h "$REPO"; awk '/MemAvailable/ {print}' /proc/meminfo; cat /proc/pressure/memory 2>/dev/null || true
find "$ROOT/maxspace64" "$ROOT/maxspace96" -type f \( -name continuation_trajectory.jsonl -o -name latest_checkpoint.json \) -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -3 | while read -r t p; do echo "-- $p"; case "$p" in *jsonl) tail -1 "$p";; *) cat "$p";; esac; done
echo '== log tail =='
tail -25 "$ROOT/nohup.log" 2>/dev/null || true
