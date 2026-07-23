#!/usr/bin/env bash
set -e

export OMP_NUM_THREADS=8
export MKL_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1

export PYSCF_TMPDIR="${HOME}/scratch/pyscf"
mkdir -p "${PYSCF_TMPDIR}"

WORKSPACE_DIR="/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge"
HAMILTONIAN_ROOT="/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems/hamiltonians"
N2_DIR="${HAMILTONIAN_ROOT}/n2_ccpvdz"
PYTHON_BIN="/home/monitsharma/.venv-block2/bin/python"

RESULTS_ROOT="${WORKSPACE_DIR}/results/certification_fresh"
mkdir -p "${RESULTS_ROOT}"

echo "=========================================================================="
echo " Starting Classical DMRG Production Suite (2Fe-2S, Anderson, N2 Curve)"
echo " Timestamp: $(date)"
echo " Scratch Dir: ${PYSCF_TMPDIR}"
echo " Results Root: ${RESULTS_ROOT}"
echo "=========================================================================="

cd "${WORKSPACE_DIR}"

# --------------------------------------------------------------------------
# Stage 1: [2Fe-2S] Staged Production DMRG (M=[500,1000,2000,4000] + Reverse)
# --------------------------------------------------------------------------
echo ""
echo "[DMRG STAGE 1/3] Running [2Fe-2S] High-Accuracy DMRG (M=[500,1000,2000,4000])..."
echo "Start Time: $(date)"
/usr/bin/time -v ${PYTHON_BIN} chemistry/validate/run_dmrg_benchmarks.py \
  --hamiltonian-root "${HAMILTONIAN_ROOT}" \
  --results-dir "${RESULTS_ROOT}/2fe2s_dmrg" \
  --only 2fe2s \
  --profile laptop \
  --threads 8 \
  --compute-observables \
  --force \
  > "${RESULTS_ROOT}/stage_2fe2s_dmrg.log" 2>&1 \
  || echo "[WARNING] 2Fe-2S DMRG exited non-zero (failure or non-convergence); see stage_2fe2s_dmrg.log"
echo "[DMRG STAGE 1/3] Completed at $(date)"

# --------------------------------------------------------------------------
# Stage 2: Anderson Impurity Model Production DMRG (M=[250,500,1000,2000])
# --------------------------------------------------------------------------
echo ""
echo "[DMRG STAGE 2/3] Running Anderson Impurity Staged DMRG (M=[250,500,1000,2000])..."
echo "Start Time: $(date)"
/usr/bin/time -v ${PYTHON_BIN} chemistry/validate/run_dmrg_benchmarks.py \
  --hamiltonian-root "${HAMILTONIAN_ROOT}" \
  --results-dir "${RESULTS_ROOT}/anderson" \
  --only anderson \
  --profile laptop \
  --threads 8 \
  --compute-observables \
  --sample-csfs 100000 \
  --force \
  > "${RESULTS_ROOT}/stage_anderson.log" 2>&1 \
  || echo "[WARNING] Anderson DMRG exited non-zero (failure or non-convergence); see stage_anderson.log"
echo "[DMRG STAGE 2/3] Completed at $(date)"

# --------------------------------------------------------------------------
# Stage 3: Full 9-Point N2 Dissociation Curve Production DMRG Run
# --------------------------------------------------------------------------
echo ""
echo "[DMRG STAGE 3/3] Running N2 Potential Energy Surface (9 Geometries)..."
echo "Start Time: $(date)"
/usr/bin/time -v ${PYTHON_BIN} chemistry/validate/run_n2_curve.py \
  --fcidump-dir "${N2_DIR}" \
  --results-dir "${RESULTS_ROOT}/n2_curve" \
  --profile laptop \
  --threads 8 \
  --compute-observables \
  --force \
  > "${RESULTS_ROOT}/stage_n2_curve.log" 2>&1 \
  || echo "[WARNING] N2 curve DMRG exited non-zero (failure or non-convergence); see stage_n2_curve.log"
echo "[DMRG STAGE 3/3] Completed at $(date)"

# --------------------------------------------------------------------------
# Optional Stage: [4Fe-4S] Flagship Cluster DMRG (M=[250,500,750,1000])
# --------------------------------------------------------------------------
echo ""
echo "[OPTIONAL STAGE] Running [4Fe-4S] Flagship Staged DMRG (Non-gated)..."
echo "Start Time: $(date)"
/usr/bin/time -v ${PYTHON_BIN} chemistry/validate/run_dmrg_benchmarks.py \
  --hamiltonian-root "${HAMILTONIAN_ROOT}" \
  --results-dir "${RESULTS_ROOT}/4fe4s" \
  --only 4fe4s \
  --profile laptop \
  --orderings fiedler \
  --seeds 1234 \
  --threads 8 \
  --force \
  > "${RESULTS_ROOT}/stage_4fe4s.log" 2>&1 || echo "[OPTIONAL] 4Fe-4S run finished."
echo "[OPTIONAL STAGE] Completed at $(date)"

echo "=========================================================================="
echo " ALL CLASSICAL DMRG PRODUCTION BENCHMARKS COMPLETED!"
echo " End Time: $(date)"
echo " Results stored in: ${RESULTS_ROOT}"
echo "=========================================================================="
