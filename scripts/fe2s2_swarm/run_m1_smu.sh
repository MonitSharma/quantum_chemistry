#!/usr/bin/env bash
set -euo pipefail
export QC_REPO_ROOT=/home/hclau/quantum_chemistry_main
export OMP_NUM_THREADS=12
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
PY=/home/hclau/quantum_chemistry/.venv/bin/python
SCRIPT=/home/hclau/swarm_runs/fe2s2/scripts/audit_dmrg_transition.py
FCIDUMP=/home/hclau/phase0_scratch/repo/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump
BASIS=/home/hclau/phase0_scratch/out/dmrg_no/dmrg_no_M500.npz
BASE=/home/hclau/swarm_runs/fe2s2/m1_dmrg_transition

for spec in "500 7" "500 19" "1000 7" "1000 19"; do
  set -- $spec
  M=$1
  SEED=$2
  OUT="$BASE/M${M}_seed${SEED}"
  echo "=== [$(date -Is)] START M=${M} seed=${SEED} ==="
  "$PY" "$SCRIPT" "$FCIDUMP" --basis "$BASIS" --bond-dim "$M" --seed "$SEED" --threads 12 --final-2site-sweeps 14 --conv-1site-sweeps 24 --out "$OUT" > "${OUT}.opt.log" 2>&1
  echo "=== [$(date -Is)] REPLAY M=${M} seed=${SEED} ==="
  "$PY" "$SCRIPT" "$FCIDUMP" --threads 12 --out "$OUT" --replay > "${OUT}.replay.log" 2>&1
  echo "=== [$(date -Is)] DONE M=${M} seed=${SEED} ==="
done
echo "ALL_M1_COMPLETE $(date -Is)"
