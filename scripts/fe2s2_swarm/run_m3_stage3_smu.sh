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
M3_DIR=/home/hclau/swarm_runs/fe2s2/m3_coo_vs_dmrg_no
echo "=== [$(date -Iseconds)] START M3 Stage 3 Fast Compactness Benchmark (2k..60k) ==="
"$PY" /home/hclau/swarm_runs/fe2s2/scripts/eval_m3_stage3_compactness.py "$FCIDUMP" \
  --dmrg-no "$DMRG_NO" \
  --m3-dir "$M3_DIR" \
  --targets 2000,10000,30000,60000
echo "=== [$(date -Iseconds)] DONE M3 Stage 3 ==="
