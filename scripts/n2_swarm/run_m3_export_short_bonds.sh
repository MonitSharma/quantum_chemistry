#!/usr/bin/env bash
set -euo pipefail
PY=/home/hclau/quantum_chemistry/.venv/bin/python
SCRIPT=/home/hclau/swarm_runs/n2/scripts/export_n2_teachers.py
QAT_DIR=/home/hclau/quantum_chemistry_main/benchmarks/hamiltonians/qat_n2_ccpvdz
U_DIR=/home/hclau/swarm_runs/n2/m1_u_proof/cert/u_matrices
STATE_DIR=/home/hclau/swarm_runs/n2/m3_teachers/states
MANIFEST_DIR=/home/hclau/swarm_runs/n2/m3_teachers/manifests
HIGH_M_DIR=/home/hclau/swarm_runs/n2/m2_high_m

mkdir -p "$STATE_DIR" "$MANIFEST_DIR"
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=4 PYTHONUNBUFFERED=1

for TAG in 0-80 0-90 1-00; do
  SRC="$HIGH_M_DIR/R${TAG}"
  UKEY="U_qat_to_d2h_no"
  echo "=== EXPORTING WP0.1 TEACHER: N2 R=${TAG}A (qat-direct M=5000 src=$SRC) ==="
  nice -n 10 numactl --cpunodebind=3 --membind=3 "$PY" "$SCRIPT" \
    --source-run "$SRC" \
    --qat-fcidump "$QAT_DIR/n2_${TAG}_14e_28o.fcidump" \
    --u-npz "$U_DIR/n2_${TAG}_u_transforms.npz" \
    --u-key "$UKEY" \
    --state-dir "$STATE_DIR" \
    --manifest-dir "$MANIFEST_DIR" \
    --target-dim 35000 \
    --cutoff 1e-4 \
    --threads 4 \
    --stack-gib 8 \
    --max-csr-gib 8

  MANIFEST=$(ls -t "$MANIFEST_DIR"/n2_${TAG}_*.json | grep -v validation | head -n 1)
  echo "=== FRESH-PROCESS WP0.1 VALIDATION: $MANIFEST ==="
  nice -n 10 numactl --cpunodebind=3 --membind=3 "$PY" "$SCRIPT" \
    --validate-only "$MANIFEST" \
    --val-out "${MANIFEST%.json}.validation.json" \
    --max-csr-gib 8
done
echo "=== ALL 3 SHORT-BOND (0.80, 0.90, 1.00A) N2 WP0.1 TEACHERS EXPORTED & VALIDATED (9/9 TOTAL) ==="
