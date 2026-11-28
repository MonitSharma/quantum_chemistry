#!/usr/bin/env bash
set -euo pipefail
PY=/home/hclau/quantum_chemistry/.venv/bin/python
DRV=/home/hclau/swarm_runs/n2/m4_vgsqd_final/m4_vgsqd_driver.py
WD=/home/hclau/swarm_runs/n2/m4_vgsqd_final
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=4 PYTHONUNBUFFERED=1
echo "=== START M4 VGSQD+COO $(date -u +%FT%TZ) ==="
nice -n 10 numactl --cpunodebind=2 --membind=2 "$PY" "$DRV" --mode run --work-dir "$WD" --pools-json "$WD/HELIOS2E_POOLS_COMPACT.json" --geometries 1-10,1-50,2-00,3-00 --k-ladder 500,1500,2500 --dmrg-m 250 --coo-cycles 4 --threads 4
nice -n 10 numactl --cpunodebind=2 --membind=2 "$PY" "$WD/n2_mixed_estimator_eval.py" --work-dir "$WD" --geometries 1-10,1-50,2-00,3-00 --dmrg-m 250 --out-json "$WD/m4_mixed_estimator.json"
nice -n 10 numactl --cpunodebind=2 --membind=2 "$PY" "$DRV" --mode replay --work-dir "$WD"
nice -n 10 numactl --cpunodebind=2 --membind=2 "$PY" "$DRV" --mode run --work-dir "$WD" --pools-json "$WD/HELIOS2E_POOLS_COMPACT.json" --geometries 0-80,0-90,1-00,1-20,2-50 --k-ladder 500,1500 --dmrg-m 250 --coo-cycles 4 --threads 4
nice -n 10 numactl --cpunodebind=2 --membind=2 "$PY" "$DRV" --mode replay --work-dir "$WD"
echo "=== DONE M4 VGSQD+COO $(date -u +%FT%TZ) ==="
