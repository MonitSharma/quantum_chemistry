#!/usr/bin/env bash
set -euo pipefail
# Preserve the historical command without allowing failed samples to be reused.
echo 'The 20261001 campaign is archived after validation failure.'
echo 'Use launch_2fe2s_corrected_pipeline.sh for the diagnostic-gated follow-up.'
exit 2
ROOT=/home/hclau/quantum_chemistry
OUT=$ROOT/results/2fe2s_zero_hqc_gate_20261001
mkdir -p "$OUT/recovery"
PIDFILE="$OUT/recovery/job.pid"
if [[ -f "$PIDFILE" ]] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
  echo "Recovery already active: $(cat "$PIDFILE")"
  exit 0
fi
cd "$ROOT"
nohup bash -c '
  set -euo pipefail
  root=/home/hclau/quantum_chemistry
  out=$root/results/2fe2s_zero_hqc_gate_20261001
  echo "Waiting for complete certified-MPS sample manifest: $(date -u +%FT%TZ)"
  for attempt in $(seq 1 120); do
    if [[ -f "$out/production/sample_manifest.json" ]]; then break; fi
    sleep 15
  done
  test -f "$out/production/sample_manifest.json"
  cd "$root"
  .venv/bin/python scripts/analysis/validate_2fe2s_gate_samples_20261001.py
  echo "Starting cost-matched recovery: $(date -u +%FT%TZ)"
  ulimit -v 67108864
  set +e
  timeout --signal=TERM --kill-after=60s 10h env OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 taskset -c 54-61 nice -n 5 .venv/bin/python -u scripts/analysis/run_2fe2s_bounded_recovery_20261001.py --samples "$out/production" --out "$out/recovery" --threads 8 --half-cap 1400
  result=$?
  echo "$result" > "$out/recovery/exit_code.txt"
  echo "Recovery finished with exit code $result at $(date -u +%FT%TZ)"
  exit "$result"
' > "$OUT/recovery/nohup.log" 2>&1 < /dev/null &
echo $! > "$PIDFILE"
echo "Recovery controller PID $(cat "$PIDFILE"); log $OUT/recovery/nohup.log"
