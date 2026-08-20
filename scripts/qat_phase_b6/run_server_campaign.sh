#!/usr/bin/env bash
set -euo pipefail
# Stage-B handoff only. Dry-run is the default; no SSH/provider execution.
DRY_RUN="${DRY_RUN:-1}"
PYTHON="${PYTHON:-python3}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}"
export MKL_NUM_THREADS="${MKL_NUM_THREADS:-1}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"
run() { if [[ "$DRY_RUN" == "1" ]]; then echo "DRY-RUN: $*"; else "$@"; fi; }
echo "2Fe-2S Stage-B campaign; physical cores preferred (18/core NUMA node)."
run "$PYTHON" "$ROOT/scripts/qat_phase_b5/run_incremental_higher_rank_recovery.py" --workers 18 --target-size 10000 --batch-size 1000 --coefficient-core 1000 --checkpoint results/qat_phase_b6_2fe2s/server/s0_checkpoint.json --output results/qat_phase_b6_2fe2s/server/s0_reproduction.json
for k in 10000 25000 50000; do
  run numactl --cpunodebind=0 --membind=0 "$PYTHON" "$ROOT/scripts/qat_phase_b5/run_incremental_higher_rank_recovery.py" --workers 18 --target-size "$k" --batch-size 1000 --coefficient-core 1000 --checkpoint "results/qat_phase_b6_2fe2s/server/s1_G128_K${k}.checkpoint.json" --output "results/qat_phase_b6_2fe2s/server/s1_G128_K${k}.json"
done
echo "Stop/validate after each K; do not continue on hash, residual, or memory-gate failure."
