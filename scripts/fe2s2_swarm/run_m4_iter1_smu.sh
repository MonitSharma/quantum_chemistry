#!/usr/bin/env bash
set -euo pipefail
export QC_REPO_ROOT=/home/hclau/quantum_chemistry_main
export OMP_NUM_THREADS=2
export OPENBLAS_NUM_THREADS=2
export MKL_NUM_THREADS=2
export NUMBA_NUM_THREADS=2
PY=/home/hclau/quantum_chemistry/.venv/bin/python
FCIDUMP=/home/hclau/phase0_scratch/repo/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump
BASIS=/home/hclau/phase0_scratch/out/dmrg_no/dmrg_no_M500.npz
OUT=/home/hclau/swarm_runs/fe2s2/m4_qre_dmrg_no
mkdir -p "$OUT"
echo "=== [$(date -Iseconds)] START M4 Iter1 4-Arm Attribution (3k,10k,25k, 5 seeds + M2 Helios-2E) ==="
"$PY" /home/hclau/swarm_runs/fe2s2/scripts/run_m4_4arm_fast.py "$FCIDUMP" \
  --basis "$BASIS" \
  --suite-dir "$OUT/circuit_suite" \
  --m2-shots-npz /home/hclau/swarm_runs/fe2s2/m2_calib_40q_spinfree/m2_helios2e_chi_ladder_shots.npz \
  --core-dim 1000 \
  --budgets 3000,10000,25000 \
  --max-src 250 \
  --eps-screen 2e-5 \
  --n-seeds 5 \
  --shots-per-circuit 200 \
  --out "$OUT/m4_4arm_iter1.json"
echo "=== [$(date -Iseconds)] DONE M4 Iter1 4-Arm Attribution ==="
