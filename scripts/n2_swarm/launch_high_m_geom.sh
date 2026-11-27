#!/usr/bin/env bash
set -euo pipefail
GEOM="${1:?usage: launch_high_m_geom.sh <GEOM e.g. 2.00> <LADDER e.g. 5000:6,6000:8> <THREADS e.g. 10> <STACK_GIB e.g. 48> <MAX_RSS_GIB e.g. 95> [SRC_DIR] [U_KEY] [MODE]}"
LADDER="${2:-5000:6,6000:8}"
THREADS="${3:-10}"
STACK_GIB="${4:-48}"
MAX_RSS_GIB="${5:-95}"
TAG="${GEOM/./-}"
SRC="${6:-/home/hclau/quantum_chemistry_main/results/n2_d2h_no_campaign_20261006T034945Z/R${TAG}}"
U_KEY="${7:-U_qat_to_d2h_no}"
MODE="${8:-continue}"

PY=/home/hclau/quantum_chemistry/.venv/bin/python
SCRIPT=/home/hclau/swarm_runs/n2/scripts/n2_high_m_campaign.py
RUN="/home/hclau/swarm_runs/n2/m2_high_m/R${TAG}"
UNPZ="/home/hclau/swarm_runs/n2/m1_u_proof/cert/u_matrices/n2_${TAG}_u_transforms.npz"
QAT="/home/hclau/quantum_chemistry_main/benchmarks/hamiltonians/qat_n2_ccpvdz/n2_${TAG}_14e_28o.fcidump"

mkdir -p "$RUN"
export OMP_NUM_THREADS="$THREADS" MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1

echo "=== START N2 R=${GEOM}A mode=${MODE} $(date -u +%FT%TZ) host=$(hostname) threads=${THREADS} stack=${STACK_GIB}GiB ladder=${LADDER} ==="
nice -n 10 numactl --cpunodebind=2 --membind=2 "$PY" "$SCRIPT" \
  --mode "$MODE" --geometry "$GEOM" --source-run "$SRC" \
  --u-npz "$UNPZ" --u-key "$U_KEY" --qat-fcidump "$QAT" \
  --run-dir "$RUN" --ladder "$LADDER" \
  --threads "$THREADS" --stack-gib "$STACK_GIB" --max-rss-gib "$MAX_RSS_GIB"

nice -n 10 numactl --cpunodebind=2 --membind=2 "$PY" "$SCRIPT" \
  --mode replay --qat-fcidump "$QAT" --run-dir "$RUN" \
  --threads "$THREADS" --stack-gib "$STACK_GIB"

echo "=== DONE N2 R=${GEOM}A $(date -u +%FT%TZ) ==="
