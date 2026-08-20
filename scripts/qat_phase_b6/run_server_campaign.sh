#!/usr/bin/env bash
set -euo pipefail
# Stage-B handoff only. Dry-run is the default; no SSH/provider execution.
DRY_RUN="${DRY_RUN:-1}"
PYTHON="${PYTHON:-python3}"
MODE="${MODE:-single-large-job}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}"
export MKL_NUM_THREADS="${MKL_NUM_THREADS:-1}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"
run() { if [[ "$DRY_RUN" == "1" ]]; then echo "DRY-RUN: $*"; else "$@"; fi; }
echo "2Fe-2S Stage-B campaign; physical cores preferred (18/core NUMA node)."
if [[ "$MODE" == "single-large-job" ]]; then
  run numactl --interleave=all "$PYTHON" "$ROOT/scripts/qat_phase_b5/run_incremental_higher_rank_recovery.py" --workers 72 --target-size 10000 --batch-size 1000 --coefficient-core 1000 --checkpoint results/qat_phase_b6_2fe2s/server/s0_checkpoint.json --output results/qat_phase_b6_2fe2s/server/s0_reproduction.json
  for k in 10000 25000 50000; do
    run numactl --interleave=all "$PYTHON" "$ROOT/scripts/qat_phase_b5/run_incremental_higher_rank_recovery.py" --workers 72 --target-size "$k" --batch-size 1000 --coefficient-core 1000 --checkpoint "results/qat_phase_b6_2fe2s/server/s1_G128_K${k}.checkpoint.json" --output "results/qat_phase_b6_2fe2s/server/s1_G128_K${k}.json"
  done
else
  for node in 0 1 2 3; do
    run numactl --cpunodebind="$node" --membind="$node" "$PYTHON" "$ROOT/scripts/qat_phase_b5/run_incremental_higher_rank_recovery.py" --workers 18 --target-size 10000 --batch-size 1000 --coefficient-core 1000 --checkpoint "results/qat_phase_b6_2fe2s/server/numa${node}_s0.checkpoint.json" --output "results/qat_phase_b6_2fe2s/server/numa${node}_s0.json"
  done
fi
echo "Compressed survivors: rerun generated proposal archives with the same frozen training/held-out split, then use --candidate dice_path_G48_L2_A0.2 and dice_path_G64_L2_A0.2 under the same recovery settings."
echo "Stop/validate after each K; do not continue on hash, residual, or memory-gate failure."
