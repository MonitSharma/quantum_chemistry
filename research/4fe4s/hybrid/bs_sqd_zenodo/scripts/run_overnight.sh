#!/usr/bin/env bash
# Overnight BS-SQD sample-reuse run on a macOS laptop (or any Linux box).
# usage (from anywhere):  bash research/4fe4s/hybrid/bs_sqd_zenodo/scripts/run_overnight.sh [HOURS] [KMAX]
# Creates .venv-overnight at the repo root, checks inputs and solvers, then starts a detached run that
# survives closing the terminal. Keep the lid open and the charger connected; caffeinate stops sleep.
set -euo pipefail
HOURS="${1:-10}"
KMAX="${2:-2048}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../../../../.." && pwd)"
cd "$ROOT"
STAMP="$(date +%Y%m%dT%H%M%S)"
OUT="research/4fe4s/hybrid/bs_sqd_zenodo/results/overnight_${STAMP}"

echo "repo: $ROOT"
if [ ! -x .venv-overnight/bin/python ]; then
  python3 -m venv .venv-overnight
fi
PY=.venv-overnight/bin/python
if ! "$PY" -c 'import numpy, scipy, pyscf; assert hasattr(numpy, "bitwise_count")' >/dev/null 2>&1; then
  "$PY" -m pip install --quiet --prefer-binary "numpy>=2.0" scipy pyscf
fi

echo "== checksums of the Zenodo deposit"
( cd benchmarks/external/zenodo_23064186 && grep -v ' README.md$' checksums.sha256 | shasum -a 256 -c - )

echo "== solver regression checks"
"$PY" "$HERE/test_solvers.py"

if [ "$(uname)" = "Darwin" ]; then
  CORES="$(sysctl -n hw.perflevel0.physicalcpu 2>/dev/null || sysctl -n hw.physicalcpu)"
  KEEP="caffeinate -dimsu"
else
  CORES="$(nproc)"
  KEEP=""
fi
export OMP_NUM_THREADS="$CORES" OPENBLAS_NUM_THREADS="$CORES" VECLIB_MAXIMUM_THREADS="$CORES"
mkdir -p "$OUT"
nohup $KEEP "$PY" "$HERE/overnight.py" "$OUT" --hours "$HOURS" --kmax "$KMAX" \
  > "$OUT/run.log" 2>&1 < /dev/null &
PID=$!
echo "$PID" > "$OUT/run.pid"
sleep 5
if kill -0 "$PID" 2>/dev/null; then
  echo "started PID $PID with $CORES threads, limit ${HOURS} h, K up to $KMAX"
  echo "follow:  tail -f $OUT/run.log"
  echo "status:  ps -p $PID ; wc -l $OUT/records.jsonl"
  echo "stop:    kill $PID"
else
  echo "the run exited immediately; see $OUT/run.log"; tail -20 "$OUT/run.log"; exit 1
fi
