#!/usr/bin/env bash
set -u
REPO=/home/hclau/quantum_chemistry
RUN="$REPO/results/2fe2s_davidson_issue239_reproduction"
echo "== PID / wrapper tree =="
if [[ -r "$RUN/job.pid" ]]; then
  pid=$(cat "$RUN/job.pid")
  ps -p "$pid" -o pid,ppid,nlwp,stat,etime,%cpu,%mem,rss,cmd
  pstree -apT "$pid" 2>/dev/null || true
else
  echo "No job.pid"
fi
echo "== worker processes =="
worker_pids=$(pgrep -f '[d]avidson_phase_a_initialize.py|[c]ontinue_fci_checkpointed.py|[v]erify_publication_state.py' || true)
if [[ -n "$worker_pids" ]]; then
  ps -p "$(echo "$worker_pids" | paste -sd, -)" -o pid,ppid,nlwp,stat,etime,%cpu,%mem,rss,cmd
fi
echo "== current stage =="
cat "$RUN/current_stage.txt" 2>/dev/null || true
echo "== latest checkpoint/result =="
find "$RUN/phase_A" -type f -name "*.json" -print 2>/dev/null | while read -r f; do case "$(basename "$f")" in latest_checkpoint.json|fci_ritz_result.json|continuation_result.json) stat -c "%y %n" "$f";; esac; done | sort | tail -10
echo "== latest trajectory =="
find "$RUN/phase_A" -name trajectory.jsonl -o -name continuation_trajectory.jsonl 2>/dev/null | while read -r f; do echo "$f"; tail -1 "$f"; done
echo "== memory/disk =="
free -h
df -h "$REPO" | tail -1
echo "== current log =="
tail -25 "$RUN/logs/nohup.log" 2>/dev/null || true
