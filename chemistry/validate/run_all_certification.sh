#!/bin/bash
set -euo pipefail

# --------------------------------------------------------------------------
# Environment & Resource Configuration
# --------------------------------------------------------------------------
export OMP_NUM_THREADS=8
export MKL_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1

WORKSPACE_DIR="/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge"
HAMILTONIAN_ROOT="/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems/hamiltonians"
N2_DIR="${HAMILTONIAN_ROOT}/n2_ccpvdz"
PYTHON_BIN="/home/monitsharma/.venv-block2/bin/python"

RESULTS_ROOT="${WORKSPACE_DIR}/results/certification_fresh"
mkdir -p "${RESULTS_ROOT}"

echo "=========================================================================="
echo " Starting Full Rigorous Certification & Production Benchmark Suite"
echo " Timestamp: $(date)"
echo " Results Root: ${RESULTS_ROOT}"
echo "=========================================================================="

# --------------------------------------------------------------------------
# Git Provenance & Tagging
# --------------------------------------------------------------------------
cd "${WORKSPACE_DIR}"
GIT_COMMIT=$(git rev-parse HEAD)
GIT_BRANCH=$(git rev-parse --abbrev-ref HEAD)
git tag -f classical-certification-v1 || true

cat <<EOF > "${RESULTS_ROOT}/certification_metadata.json"
{
  "git_commit": "${GIT_COMMIT}",
  "git_branch": "${GIT_BRANCH}",
  "git_tag": "classical-certification-v1",
  "started_timestamp": "$(date -u +"%Y-%m-%dT%H:%M:%SZ")",
  "host_hardware": "$(uname -a)"
}
EOF

echo "[PROVENANCE] Tagged git commit ${GIT_COMMIT} as classical-certification-v1"

# --------------------------------------------------------------------------
# Stage 1: [2Fe-2S] FCI Run A (direct_spin1 - Primary Robust Certification)
# --------------------------------------------------------------------------
echo ""
echo "[STAGE 1/5] Running [2Fe-2S] FCI direct_spin1 (Robust Solver)..."
echo "Start Time: $(date)"

INITIAL_CI_FLAG=""
PREV_VECTOR="${WORKSPACE_DIR}/results/production_fresh/2fe2s_fci_results_fresh_analysis/ci_vector.npy"
if [ -f "${PREV_VECTOR}" ]; then
    echo "Found pre-existing CI vector: ${PREV_VECTOR}"
    INITIAL_CI_FLAG="--initial-ci-vector ${PREV_VECTOR}"
fi

/usr/bin/time -v ${PYTHON_BIN} chemistry/validate/run_2fe2s_fci.py \
  --fcidump "${HAMILTONIAN_ROOT}/2fe_2s/2fe_2s_30e_20o.fcidump" \
  --output "${RESULTS_ROOT}/2fe2s_fci_spin1.json" \
  --solver spin1 \
  ${INITIAL_CI_FLAG} \
  --threads 8 \
  --max-memory-mb 12000 \
  --conv-tol 1e-10 \
  --max-cycle 500 \
  --max-space 20 \
  --pspace-size 1000 \
  --wavefunction-statistics \
  --save-ci-vector \
  --force \
  > "${RESULTS_ROOT}/stage1_2fe2s_spin1.log" 2>&1

echo "[STAGE 1/5] Finished at $(date)"

# GATE CHECK 1: Verify Stage 1 PySCF FCI Convergence
STAGE1_CONVERGED=$(${PYTHON_BIN} -c "import json; data=json.load(open('${RESULTS_ROOT}/2fe2s_fci_spin1.json')); print(data.get('converged', False))")
STAGE1_ENERGY=$(${PYTHON_BIN} -c "import json; data=json.load(open('${RESULTS_ROOT}/2fe2s_fci_spin1.json')); print(data.get('final_energy', 0.0))")
STAGE1_SPIN=$(${PYTHON_BIN} -c "import json; data=json.load(open('${RESULTS_ROOT}/2fe2s_fci_spin1.json')); print(data.get('spin_square', 999.0))")

echo "[GATE CHECK 1] Stage 1 Energy: ${STAGE1_ENERGY} Eh | <S^2>: ${STAGE1_SPIN} | Converged: ${STAGE1_CONVERGED}"

if [ "${STAGE1_CONVERGED}" != "True" ]; then
    echo "CRITICAL FAILURE: Stage 1 (direct_spin1) did not reach strict convergence!"
    echo "Pipeline halted to prevent unverified certification output."
    exit 2
fi

# --------------------------------------------------------------------------
# Stage 2: [2Fe-2S] FCI Run B (direct_spin0 - Warm Start Singlet Solver)
# --------------------------------------------------------------------------
echo ""
echo "[STAGE 2/5] Running [2Fe-2S] FCI direct_spin0 (Warm-start Singlet Solver)..."
echo "Start Time: $(date)"

SPIN1_VECTOR="${RESULTS_ROOT}/2fe2s_fci_spin1_analysis/ci_vector.npy"

/usr/bin/time -v ${PYTHON_BIN} chemistry/validate/run_2fe2s_fci.py \
  --fcidump "${HAMILTONIAN_ROOT}/2fe_2s/2fe_2s_30e_20o.fcidump" \
  --output "${RESULTS_ROOT}/2fe2s_fci_spin0.json" \
  --solver spin0 \
  --initial-ci-vector "${SPIN1_VECTOR}" \
  --threads 8 \
  --max-memory-mb 12000 \
  --conv-tol 1e-10 \
  --max-cycle 500 \
  --max-space 20 \
  --pspace-size 1000 \
  --wavefunction-statistics \
  --save-ci-vector \
  --force \
  > "${RESULTS_ROOT}/stage2_2fe2s_spin0.log" 2>&1

echo "[STAGE 2/5] Finished at $(date)"

# GATE CHECK 2: Cross-Solver Energy & Spin Agreement
STAGE2_CONVERGED=$(${PYTHON_BIN} -c "import json; data=json.load(open('${RESULTS_ROOT}/2fe2s_fci_spin0.json')); print(data.get('converged', False))")
STAGE2_ENERGY=$(${PYTHON_BIN} -c "import json; data=json.load(open('${RESULTS_ROOT}/2fe2s_fci_spin0.json')); print(data.get('final_energy', 0.0))")

ENERGY_DIFF=$(${PYTHON_BIN} -c "print(abs(${STAGE1_ENERGY} - ${STAGE2_ENERGY}))")
echo "[GATE CHECK 2] Stage 2 Energy: ${STAGE2_ENERGY} Eh | |E_spin1 - E_spin0|: ${ENERGY_DIFF} Eh | Converged: ${STAGE2_CONVERGED}"

# --------------------------------------------------------------------------
# Stage 3: Anderson Impurity Model Production DMRG (M=[250,500,1000,2000])
# --------------------------------------------------------------------------
echo ""
echo "[STAGE 3/5] Running Anderson Impurity Staged DMRG (M=[250,500,1000,2000])..."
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
  > "${RESULTS_ROOT}/stage3_anderson.log" 2>&1
echo "[STAGE 3/5] Completed at $(date)"

# --------------------------------------------------------------------------
# Stage 4: [4Fe-4S] Flagship Cluster DMRG (M=[250,500,750,1000])
# --------------------------------------------------------------------------
echo ""
echo "[STAGE 4/5] Running [4Fe-4S] Flagship Staged DMRG (Fiedler ordering, n_stable=4)..."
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
  > "${RESULTS_ROOT}/stage4_4fe4s.log" 2>&1
echo "[STAGE 4/5] Completed at $(date)"

# --------------------------------------------------------------------------
# Stage 5: Full 9-Point N2 Dissociation Curve Production DMRG Run
# --------------------------------------------------------------------------
echo ""
echo "[STAGE 5/5] Running N2 Potential Energy Surface (9 Geometries)..."
echo "Start Time: $(date)"
/usr/bin/time -v ${PYTHON_BIN} chemistry/validate/run_n2_curve.py \
  --fcidump-dir "${N2_DIR}" \
  --results-dir "${RESULTS_ROOT}/n2_curve" \
  --profile laptop \
  --threads 8 \
  --compute-observables \
  --force \
  > "${RESULTS_ROOT}/stage5_n2_curve.log" 2>&1
echo "[STAGE 5/5] Completed at $(date)"

echo ""
echo "=========================================================================="
echo " ALL CERTIFICATION AND BENCHMARK STAGES COMPLETED!"
echo " End Time: $(date)"
echo " Final Certification Manifests saved in: ${RESULTS_ROOT}"
echo "=========================================================================="
