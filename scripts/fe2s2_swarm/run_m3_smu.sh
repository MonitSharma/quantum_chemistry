#!/usr/bin/env bash
set -euo pipefail
export QC_REPO_ROOT=/home/hclau/quantum_chemistry_main
export OMP_NUM_THREADS=4
export OPENBLAS_NUM_THREADS=4
export MKL_NUM_THREADS=4
export NUMBA_NUM_THREADS=4
PY=/home/hclau/quantum_chemistry/.venv/bin/python
SCRIPT=/home/hclau/swarm_runs/fe2s2/scripts/coo_orbital_optimizer.py
FCIDUMP=/home/hclau/phase0_scratch/repo/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump
DMRG_NO=/home/hclau/phase0_scratch/out/dmrg_no/dmrg_no_M500.npz
OUT=/home/hclau/swarm_runs/fe2s2/m3_coo_vs_dmrg_no

mkdir -p "$OUT"
echo "=== [$(date -Is)] START M3 COO vs DMRG-NO ==="
"$PY" "$SCRIPT" "$FCIDUMP" --dmrg-no "$DMRG_NO" --coo-core-dim 3000 --coo-cycles 5 --targets 2000,10000,50000,150000 --out "$OUT"
echo "=== [$(date -Is)] DONE M3 COO vs DMRG-NO ==="
