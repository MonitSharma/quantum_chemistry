#!/usr/bin/env bash
set -euo pipefail
export QC_REPO_ROOT=/home/hclau/quantum_chemistry_main
export OMP_NUM_THREADS=4
export OPENBLAS_NUM_THREADS=4
export MKL_NUM_THREADS=4
export NUMBA_NUM_THREADS=4
PY=/home/hclau/quantum_chemistry/.venv/bin/python
FCIDUMP=/home/hclau/phase0_scratch/repo/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump
DMRG_NO=/home/hclau/phase0_scratch/out/dmrg_no/dmrg_no_M500.npz
COO_BASIS=/home/hclau/swarm_runs/fe2s2/m3_coo_vs_dmrg_no/basis_coo_from_dmrg_no.npz
OUT=/home/hclau/swarm_runs/fe2s2/m4_qre_dmrg_no
mkdir -p "$OUT"
echo "=== [$(date -Iseconds)] START M4 Iter2 Residual-Screened QRE in COO-from-DMRG-NO ==="
"$PY" /home/hclau/swarm_runs/fe2s2/scripts/run_m4_iter2_qre_coo.py "$FCIDUMP" \
  --basis "$COO_BASIS" \
  --core-dim 1000 \
  --budgets 3000,10000,25000 \
  --n-seeds 5 \
  --shots-per-circuit 300 \
  --out "$OUT/m4_4arm_iter2_coo.json"
echo "=== [$(date -Iseconds)] START M4 Phase-Sensitive Mixed Estimator (2610.26689) in DMRG-NO ==="
"$PY" /home/hclau/swarm_runs/fe2s2/scripts/run_m4_mixed_estimator.py "$FCIDUMP" \
  --basis "$DMRG_NO" \
  --active-orbs 10,11,12,13,14,15,16,17,18,19 \
  --ref-dims 252,2000,10000 \
  --out "$OUT/m4_mixed_estimator_dmrg_no.json"
echo "=== [$(date -Iseconds)] START M4 Phase-Sensitive Mixed Estimator (2610.26689) in COO-from-DMRG-NO ==="
"$PY" /home/hclau/swarm_runs/fe2s2/scripts/run_m4_mixed_estimator.py "$FCIDUMP" \
  --basis "$COO_BASIS" \
  --active-orbs auto \
  --ref-dims 252,2000,10000 \
  --out "$OUT/m4_mixed_estimator_coo.json"
echo "=== [$(date -Iseconds)] ALL M4 ITER2 + MIXED ESTIMATOR COMPLETE ==="
