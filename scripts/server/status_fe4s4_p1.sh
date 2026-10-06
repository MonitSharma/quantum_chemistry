#!/usr/bin/env bash
# Status of a 4Fe-4S P1 campaign: liveness, ladder lines and replay per lane.
set -uo pipefail
C="${1:?usage: status_fe4s4_p1.sh CAMPAIGN_DIR}"
echo "campaign: $C   $(date -u +%FT%TZ)"
for pid in "$C"/lane_*.pid; do
  lane=$(basename "$pid" .pid)
  if kill -0 "$(cat "$pid")" 2>/dev/null; then state="RUNNING (PID $(cat "$pid"))"; else state="not running"; fi
  echo "== $lane: $state"
  grep -E "warmup|M=[0-9]+ E=|polish|memory gate|1-RDM|replay_energy|Error|Traceback|lane finished" "$C/$lane.log" | tail -12
  [ -f "$C/$lane/progress.json" ] && python3 -c "import json;d=json.load(open('$C/$lane/progress.json'));print('   status:', d.get('status'), '| peak RSS GiB:', round(d.get('peak_rss_gib', 0), 1))"
done
numactl -H | grep free
