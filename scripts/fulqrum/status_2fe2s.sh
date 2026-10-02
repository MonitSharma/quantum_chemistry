#!/usr/bin/env bash
set -euo pipefail
ROOT="/home/hclau/quantum_chemistry"
OUT="$ROOT/results/fulqrum_sqd_2fe2s"
for task in install fulqrum; do
  PIDFILE="$OUT/$task.pid"
  if [[ -f "$PIDFILE" ]]; then
    PID="$(cat "$PIDFILE")"
    if kill -0 "$PID" 2>/dev/null; then
      printf "%s: running (PID %s)\n" "$task" "$PID"
    else
      printf "%s: not running (last PID %s)\n" "$task" "$PID"
    fi
  else
    printf "%s: no PID file\n" "$task"
  fi
done
for LOG in "$OUT/install.nohup.log" "$OUT/fulqrum.nohup.log"; do
  if [[ -f "$LOG" ]]; then
    printf "\n--- %s (last 30 lines) ---\n" "$LOG"
    tail -n 30 "$LOG"
  fi
done
RESULT="$OUT/fulqrum_support_curve.json"
if [[ -f "$RESULT" ]]; then
  printf "\n--- result state ---\n"
  python3 - "$RESULT" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print("status:", d.get("status"))
print("points:", len(d.get("points", [])))
for p in d.get("points", []):
    print("dimension={actual_subspace_dimension} E={energy_eh:.12f} Eh residual={eigenpair_residual_eh:.2e}".format(**p))
PY
fi
