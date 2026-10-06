#!/usr/bin/env bash
set -euo pipefail
ROOT=/home/hclau/quantum_chemistry
OUT=$ROOT/results/fulqrum_sqd_2fe2s
PY=/home/hclau/venvs/fulqrum_2fe2s/bin/python
PIDFILE=$OUT/product.pid
LOG=$OUT/product.nohup.log
mkdir -p "$OUT"
if [[ -f "$PIDFILE" ]] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
  echo "Product run already active: $(cat "$PIDFILE")"
  exit 0
fi
nohup env OMP_NUM_THREADS=12 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 "$PY" "$ROOT/scripts/fulqrum/run_2fe2s_product_sqd.py" >>"$LOG" 2>&1 </dev/null &
echo $! > "$PIDFILE"
echo "Started product SQD PID $(cat "$PIDFILE"); log $LOG"
