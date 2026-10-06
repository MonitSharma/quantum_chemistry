#!/usr/bin/env bash
set -euo pipefail
cd /home/hclau/quantum_chemistry
OUT=results/2fe2s_zero_hqc_gate_20261002
mkdir -p "$OUT"
if [[ -f "$OUT/pipeline.pid" ]] && kill -0 "$(cat "$OUT/pipeline.pid")" 2>/dev/null; then
  echo "Already running PID $(cat "$OUT/pipeline.pid")"
  exit 0
fi
diagnostic_pid=$(cat "$OUT/diagnostic/job.pid")
nohup bash -c 'ulimit -v 67108864; exec env OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 taskset -c 18-25 nice -n 5 .venv/bin/python -u scripts/validation/run_2fe2s_corrected_pipeline.py --diagnostic-pid "$1"' bash "$diagnostic_pid" > "$OUT/pipeline.nohup.log" 2>&1 < /dev/null &
echo $! > "$OUT/pipeline.pid"
echo "Corrected pipeline PID $(cat "$OUT/pipeline.pid")"
