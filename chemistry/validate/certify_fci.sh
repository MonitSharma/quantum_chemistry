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
PYTHON_BIN="/home/monitsharma/.venv-block2/bin/python"

RESULTS_ROOT="${WORKSPACE_DIR}/results/certification_fresh"
mkdir -p "${RESULTS_ROOT}"

echo "=========================================================================="
echo " Starting [2Fe-2S] Exact FCI Certification Protocol"
echo " Timestamp: $(date)"
echo " Results Root: ${RESULTS_ROOT}"
echo "=========================================================================="

cd "${WORKSPACE_DIR}"
GIT_COMMIT=$(git rev-parse HEAD)
GIT_BRANCH=$(git rev-parse --abbrev-ref HEAD)

cat <<EOF > "${RESULTS_ROOT}/fci_certification_metadata.json"
{
  "git_commit": "${GIT_COMMIT}",
  "git_branch": "${GIT_BRANCH}",
  "git_tag": "classical-certification-v2",
  "started_timestamp": "$(date -u +"%Y-%m-%dT%H:%M:%SZ")"
}
EOF

# --------------------------------------------------------------------------
# Stage 1: [2Fe-2S] FCI Run A (direct_spin1 - Primary Robust Certification)
# --------------------------------------------------------------------------
echo ""
echo "[STAGE 1/2] Running [2Fe-2S] FCI direct_spin1 (Robust Solver)..."
echo "Start Time: $(date)"

INITIAL_CI_FLAG=""
PREV_VECTOR="${INITIAL_CI_VECTOR:-}"
if [ -z "${PREV_VECTOR}" ]; then
    # The most recently written candidate wins: a mid-Davidson checkpoint from
    # an interrupted run is newer, and therefore closer to converged, than the
    # final vector of any older completed run.
    NEWEST_MTIME=0
    for cand in \
        "${PYSCF_TMPDIR}/2fe2s_fci_spin1_ckpt/ci_vector.npy" \
        "${RESULTS_ROOT}/2fe2s_fci_spin1_analysis/ci_vector.npy" \
        "${WORKSPACE_DIR}/results/production_fresh/2fe2s_fci_results_fresh_analysis/ci_vector.npy" \
        "${WORKSPACE_DIR}/results/2fe2s_fci_spin1_analysis/ci_vector.npy" \
        "${WORKSPACE_DIR}/results/ci_vector.npy"; do
        if [ -f "${cand}" ]; then
            CAND_MTIME=$(stat -c %Y "${cand}")
            if [ "${CAND_MTIME}" -gt "${NEWEST_MTIME}" ]; then
                NEWEST_MTIME="${CAND_MTIME}"
                PREV_VECTOR="${cand}"
            fi
        fi
    done
fi

if [ -n "${PREV_VECTOR}" ] && [ -f "${PREV_VECTOR}" ]; then
    echo "Found pre-existing CI vector for warm-start: ${PREV_VECTOR}"
    INITIAL_CI_FLAG="--initial-ci-vector ${PREV_VECTOR}"
else
    echo "[NOTICE] No pre-existing CI vector found; starting FCI from Davidson pspace initial guess."
fi

# This box has ~15 GB total RAM and a 1.9 GB CI vector, several of which are
# resident at once. 12000 exceeded free RAM and invited the OOM killer instead
# of a clean spill to PYSCF_TMPDIR. Override with MAX_MEMORY_MB on a larger host.
MAX_MEM_MB="${MAX_MEMORY_MB:-7000}"

/usr/bin/time -v ${PYTHON_BIN} chemistry/validate/run_2fe2s_fci.py \
  --fcidump "${HAMILTONIAN_ROOT}/2fe_2s/2fe_2s_30e_20o.fcidump" \
  --output "${RESULTS_ROOT}/2fe2s_fci_spin1.json" \
  --solver spin1 \
  ${INITIAL_CI_FLAG} \
  --threads 8 \
  --max-memory-mb "${MAX_MEM_MB}" \
  --conv-tol 1e-10 \
  --conv-tol-residual 1e-8 \
  --max-cycle 500 \
  --max-space 14 \
  --pspace-size 1000 \
  --wavefunction-statistics \
  --save-ci-vector \
  --force \
  > "${RESULTS_ROOT}/stage1_2fe2s_spin1.log" 2>&1

echo "[STAGE 1/2] Finished at $(date)"

# GATE CHECK 1: Assert direct_spin1 Convergence, Spin, and 1-RDM Trace
${PYTHON_BIN} -c "
import json
data = json.load(open('${RESULTS_ROOT}/2fe2s_fci_spin1.json'))
assert data.get('converged') is True, 'Stage 1 direct_spin1 failed to converge'
assert abs(data.get('one_rdm_trace', 0) - 30.0) < 1e-8, '1-RDM trace != 30'
assert abs(data['wavefunction_statistics']['norm_squared'] - 1.0) < 1e-10, 'CI norm != 1'
assert data['spin_square'] < 1e-4, f'Spin square contamination too large: {data[\"spin_square\"]}'
print('[GATE 1 PASSED] direct_spin1 certified clean singlet state:', data['final_energy'], 'Eh')
"

# --------------------------------------------------------------------------
# Stage 2: [2Fe-2S] FCI Run B (direct_spin0 - Warm Start Singlet Solver)
# --------------------------------------------------------------------------
echo ""
echo "[STAGE 2/2] Running [2Fe-2S] FCI direct_spin0 (Warm-start Singlet Solver)..."
echo "Start Time: $(date)"

SPIN1_VECTOR="${RESULTS_ROOT}/2fe2s_fci_spin1_analysis/ci_vector.npy"

/usr/bin/time -v ${PYTHON_BIN} chemistry/validate/run_2fe2s_fci.py \
  --fcidump "${HAMILTONIAN_ROOT}/2fe_2s/2fe_2s_30e_20o.fcidump" \
  --output "${RESULTS_ROOT}/2fe2s_fci_spin0.json" \
  --solver spin0 \
  --initial-ci-vector "${SPIN1_VECTOR}" \
  --threads 8 \
  --max-memory-mb "${MAX_MEM_MB}" \
  --conv-tol 1e-10 \
  --conv-tol-residual 1e-8 \
  --max-cycle 500 \
  --max-space 14 \
  --pspace-size 1000 \
  --wavefunction-statistics \
  --save-ci-vector \
  --force \
  > "${RESULTS_ROOT}/stage2_2fe2s_spin0.log" 2>&1

echo "[STAGE 2/2] Finished at $(date)"

# GATE CHECK 2: Assert direct_spin0 Convergence & Cross-Solver Energy Agreement
${PYTHON_BIN} -c "
import json
spin1 = json.load(open('${RESULTS_ROOT}/2fe2s_fci_spin1.json'))
spin0 = json.load(open('${RESULTS_ROOT}/2fe2s_fci_spin0.json'))

assert spin0.get('converged') is True, 'Stage 2 direct_spin0 failed to converge'
assert spin1['fcidump_sha256'] == spin0['fcidump_sha256'], 'FCIDUMP SHA256 mismatch'
assert spin1['config_hash'] != spin0['config_hash'], 'Config hash collision'
assert abs(spin0.get('one_rdm_trace', 0) - 30.0) < 1e-8, 'Spin0 1-RDM trace != 30'
assert abs(spin0['wavefunction_statistics']['norm_squared'] - 1.0) < 1e-10, 'Spin0 CI norm != 1'
assert spin0['spin_square'] < 1e-4, f'Spin0 spin contamination: {spin0[\"spin_square\"]}'

diff = abs(spin1['final_energy'] - spin0['final_energy'])
print(f'[GATE 2 PASSED] Cross-solver agreement: |E_spin1 - E_spin0| = {diff:.12f} Eh')
assert diff < 1e-8, f'Cross-solver energy disagreement exceeds 1e-8 Eh: {diff}'
"

echo "=========================================================================="
echo " [2Fe-2S] EXACT FCI GROUND STATE CERTIFIED SUCCESSFULLY!"
echo " End Time: $(date)"
echo "=========================================================================="
