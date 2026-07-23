#!/bin/bash
set -u

# Ensure environment thread settings for optimal 8-core execution
export OMP_NUM_THREADS=8
export MKL_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1

WORKSPACE_DIR="/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge"
HAMILTONIAN_ROOT="/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems/hamiltonians"
N2_DIR="${HAMILTONIAN_ROOT}/n2_ccpvdz"
PYTHON_BIN="/home/monitsharma/.venv-block2/bin/python"

RESULTS_ROOT="${WORKSPACE_DIR}/results/production_fresh"
mkdir -p "${RESULTS_ROOT}"

echo "=========================================================================="
echo " Starting Full Sequential Classical Benchmark Production Suite"
echo " Timestamp: $(date)"
echo " Results Root: ${RESULTS_ROOT}"
echo "=========================================================================="

# --------------------------------------------------------------------------
# Stage 1: [2Fe-2S] Exact FCI with Wavefunction Diagnostics
# --------------------------------------------------------------------------
echo ""
echo "[STAGE 1/4] Running [2Fe-2S] Exact FCI Ground State Calculation..."
echo "Start Time: $(date)"
${PYTHON_BIN} chemistry/validate/run_2fe2s_fci.py \
  --fcidump "${HAMILTONIAN_ROOT}/2fe_2s/2fe_2s_30e_20o.fcidump" \
  --output "${RESULTS_ROOT}/2fe2s_fci_results_fresh.json" \
  --threads 8 \
  --max-memory-mb 28000 \
  --conv-tol 1e-10 \
  --wavefunction-statistics \
  --force \
  > "${RESULTS_ROOT}/stage1_2fe2s_fci.log" 2>&1
echo "[STAGE 1/4] Completed at $(date)"

# --------------------------------------------------------------------------
# Stage 2: Anderson Impurity Model Production DMRG Run
# --------------------------------------------------------------------------
echo ""
echo "[STAGE 2/4] Running Anderson Impurity Staged DMRG (M=[250,500,1000,2000])..."
echo "Start Time: $(date)"
${PYTHON_BIN} chemistry/validate/run_dmrg_benchmarks.py \
  --hamiltonian-root "${HAMILTONIAN_ROOT}" \
  --results-dir "${RESULTS_ROOT}/anderson" \
  --only anderson \
  --profile laptop \
  --threads 8 \
  --compute-observables \
  --sample-csfs 100000 \
  --force \
  > "${RESULTS_ROOT}/stage2_anderson.log" 2>&1
echo "[STAGE 2/4] Completed at $(date)"

# --------------------------------------------------------------------------
# Stage 3: [4Fe-4S] Flagship Cluster Production DMRG Run
# --------------------------------------------------------------------------
echo ""
echo "[STAGE 3/4] Running [4Fe-4S] Flagship Staged DMRG (Fiedler ordering)..."
echo "Start Time: $(date)"
${PYTHON_BIN} chemistry/validate/run_dmrg_benchmarks.py \
  --hamiltonian-root "${HAMILTONIAN_ROOT}" \
  --results-dir "${RESULTS_ROOT}/4fe4s" \
  --only 4fe4s \
  --profile laptop \
  --orderings fiedler \
  --seeds 1234 \
  --threads 8 \
  --force \
  > "${RESULTS_ROOT}/stage3_4fe4s.log" 2>&1
echo "[STAGE 3/4] Completed at $(date)"

# --------------------------------------------------------------------------
# Stage 4: Full 9-Point N2 Dissociation Curve Production DMRG Run
# --------------------------------------------------------------------------
echo ""
echo "[STAGE 4/4] Running N2 Potential Energy Surface (9 Geometries)..."
echo "Start Time: $(date)"
${PYTHON_BIN} chemistry/validate/run_n2_curve.py \
  --fcidump-dir "${N2_DIR}" \
  --results-dir "${RESULTS_ROOT}/n2_curve" \
  --profile laptop \
  --threads 8 \
  --compute-observables \
  --force \
  > "${RESULTS_ROOT}/stage4_n2_curve.log" 2>&1
echo "[STAGE 4/4] Completed at $(date)"

echo ""
echo "=========================================================================="
echo " ALL 4 PRODUCTION BENCHMARKS COMPLETED SUCCESSFULLY!"
echo " End Time: $(date)"
echo " Fresh Results stored in: ${RESULTS_ROOT}"
echo "=========================================================================="
