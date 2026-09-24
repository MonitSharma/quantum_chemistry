#!/usr/bin/env bash
set -u
REPO=/home/hclau/quantum_chemistry; RUN="$REPO/results/2fe2s_davidson_issue239_reproduction"
echo "== PID / process tree =="
if [[ -r "$RUN/job.pid" ]]; then pid=$(cat "$RUN/job.pid"); ps -p "$pid" -o pid,ppid,stat,etime,%cpu,%mem,rss,cmd; pstree -ap "$pid" 2>/dev/null || true; else echo "No job.pid"; fi
pgrep -af 'run_2fe2s_davidson_issue239|davidson_phase_a_initialize|continue_fci_checkpointed|verify_publication_state' | grep -v 'pgrep -af' || true
echo "== current stage =="; cat "$RUN/current_stage.txt" 2>/dev/null || true
echo "== latest checkpoint/result =="; find "$RUN/phase_A" -type f \( -name latest_checkpoint.json -o -name fci_ritz_result.json -o -name continuation_result.json \) -printf '%TY-%Tm-%Td %TH:%TM:%TS %p\n' 2>/dev/null | sort | tail -10
echo "== latest trajectory =="; find "$RUN/phase_A" -name 'continuation_trajectory.jsonl' -type f -print 2>/dev/null | while read -r f; do echo "$f"; tail -1 "$f"; done
echo "== memory/disk =="; free -h; df -h "$REPO" | tail -1
echo "== current log =="; tail -25 "$RUN/logs/nohup.log" 2>/dev/null || true
