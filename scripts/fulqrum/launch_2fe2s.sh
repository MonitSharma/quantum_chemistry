#!/usr/bin/env bash
set -euo pipefail
ROOT="/home/hclau/quantum_chemistry"
OUT="$ROOT/results/fulqrum_sqd_2fe2s"
ENV="/home/hclau/venvs/fulqrum_2fe2s"
PY="$ENV/bin/python"
PIDFILE="$OUT/fulqrum.pid"
LOG="$OUT/fulqrum.nohup.log"
mkdir -p "$OUT"
if [[ ! -x "$PY" ]]; then
  echo "Fulqrum environment is not ready: $PY" >&2
  exit 2
fi
if [[ -f "$PIDFILE" ]] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
  echo "Fulqrum run already active: PID $(cat "$PIDFILE")"
  exit 0
fi
nohup env OMP_NUM_THREADS="${OMP_NUM_THREADS:-12}" OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1   "$PY" "$ROOT/scripts/fulqrum/run_2fe2s_sqd.py"   >> "$LOG" 2>&1 < /dev/null &
PID=$!
echo "$PID" > "$PIDFILE"
printf "Started Fulqrum SQD run with PID %s\nLog: %s\n" "$PID" "$LOG"
