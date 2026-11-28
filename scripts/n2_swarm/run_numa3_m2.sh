#!/usr/bin/env bash
set -euo pipefail
PY=/home/hclau/quantum_chemistry/.venv/bin/python
SCRIPT=/home/hclau/swarm_runs/n2/m2_high_m/n2_m2_qat_direct.py
THREADS=10
STACK_GIB=48
MAX_RSS_GIB=90
export OMP_NUM_THREADS="$THREADS" MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1

run_geom() {
  local GEOM="$1"
  local LADDER="$2"
  local MODE="$3"
  local SRC="$4"
  local U_KEY="$5"
  local TAG="${GEOM/./-}"
  local RUN="/home/hclau/swarm_runs/n2/m2_high_m/R${TAG}"
  local UNPZ="/home/hclau/swarm_runs/n2/m1_u_proof/cert/u_matrices/n2_${TAG}_u_transforms.npz"
  local QAT="/home/hclau/quantum_chemistry_main/benchmarks/hamiltonians/qat_n2_ccpvdz/n2_${TAG}_14e_28o.fcidump"

  if [ -f "$RUN/replay.json" ] && grep -q '"passed": true' "$RUN/replay.json"; then
    echo "=== SKIP ALREADY-REPLAYED N2 R=${GEOM}A ==="
    return 0
  fi
  mkdir -p "$RUN"
  echo "=== START NUMA3 N2 R=${GEOM}A mode=${MODE} ladder=${LADDER} $(date -u +%FT%TZ) ==="
  nice -n 10 numactl --cpunodebind=3 --membind=3 "$PY" "$SCRIPT" \
    --mode "$MODE" --geometry "$GEOM" --source-run "$SRC" \
    --u-npz "$UNPZ" --u-key "$U_KEY" --qat-fcidump "$QAT" \
    --run-dir "$RUN" --ladder "$LADDER" \
    --threads "$THREADS" --stack-gib "$STACK_GIB" --max-rss-gib "$MAX_RSS_GIB"

  nice -n 10 numactl --cpunodebind=3 --membind=3 "$PY" "$SCRIPT" \
    --mode replay --qat-fcidump "$QAT" --run-dir "$RUN" \
    --threads "$THREADS" --stack-gib "$STACK_GIB"
  echo "=== DONE NUMA3 N2 R=${GEOM}A $(date -u +%FT%TZ) ==="
}

echo "=== START NUMA3 N2 M2 QUEUE $(date -u +%FT%TZ) host=$(hostname) ==="
run_geom "0.80" "5000:6" "qat-direct" "/home/hclau/quantum_chemistry_main/results/n2_d2h_no_campaign_20261006T034945Z/R0-80" "U_qat_to_d2h_no"
run_geom "0.90" "5000:6" "qat-direct" "/home/hclau/quantum_chemistry_main/results/n2_d2h_no_campaign_20261006T034945Z/R0-90" "U_qat_to_d2h_no"
run_geom "1.00" "5000:6" "qat-direct" "/home/hclau/quantum_chemistry_main/results/n2_d2h_no_campaign_20261006T034945Z/R1-00" "U_qat_to_d2h_no"
run_geom "1.50" "6000:6" "continue"   "/home/hclau/quantum_chemistry_main/results/n2_refined_no_20261006T104146Z/R1-50" "U_qat_to_refined_no"
run_geom "1.10" "5000:6,6000:6" "continue" "/home/hclau/quantum_chemistry_main/results/n2_d2h_no_campaign_20261006T034945Z/R1-10" "U_qat_to_d2h_no"
echo "=== ALL NUMA3 N2 M2 QUEUE COMPLETE $(date -u +%FT%TZ) ==="
