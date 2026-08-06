#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

mkdir -p logs results/autosqd_overnight
export PYTHONUNBUFFERED=1
export CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-0}"

# Reliable first campaign: exact single-GPU statevector on 16 qubits.
# Add 28q only after the smoke command below passes and VRAM remains stable.
nohup .venv-qtm/bin/python scripts/runners/run_autosqd_overnight.py \
  --analysis-dir analysis/retained_mps_analysis \
  --sizes 16q \
  --variants S D1 D2 Truncated-LUCJ Spanning-Ansatz \
  --seeds 11 17 23 \
  --max-shots-per-candidate 4096 \
  --shot-budgets 512 1024 2048 \
  --chunk 64 \
  --noise 0.0 0.03 \
  --target nvidia \
  --policies equal novelty experiment \
  --out-dir results/autosqd_overnight \
  > logs/autosqd_overnight.log 2>&1 &

echo $! > results/autosqd_overnight/pid.txt
echo "PID $(cat results/autosqd_overnight/pid.txt)"
echo "Log: logs/autosqd_overnight.log"
