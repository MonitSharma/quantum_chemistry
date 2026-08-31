#!/usr/bin/env bash
# HPC closeout launcher.  The historical certify_fci.sh remains unchanged;
# this variant is portable and treats an unconverged Ritz vector as a result
# that still requires scientific certification, not as a shell failure.
set -u -o pipefail

PYTHON_BIN="${PYTHON_BIN:-python}"
WORKSPACE_DIR="${WORKSPACE_DIR:-$(git rev-parse --show-toplevel)}"
HAMILTONIAN="${HAMILTONIAN:-${WORKSPACE_DIR}/results/classical_record_campaign/2fe2s/2fe_2s_30e_20o.fcidump}"
RESULTS_ROOT="${RESULTS_ROOT:-${WORKSPACE_DIR}/results/2fe2s_classical_closeout}"
SCRATCH_ROOT="${PYSCF_TMPDIR:-${RESULTS_ROOT}/scratch}"
EXPECTED_SHA="e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414"

mkdir -p "${RESULTS_ROOT}" "${SCRATCH_ROOT}"
export PYSCF_TMPDIR="${SCRATCH_ROOT}"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-18}"
export MKL_NUM_THREADS="${MKL_NUM_THREADS:-1}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"

FCI_RESULT="${RESULTS_ROOT}/fci_spin0.json"
FCI_LOG="${RESULTS_ROOT}/fci_spin0.log"

set +e
"${PYTHON_BIN}" "${WORKSPACE_DIR}/chemistry/validate/run_2fe2s_fci.py" \
  --fcidump "${HAMILTONIAN}" \
  --output "${FCI_RESULT}" \
  --solver spin0 \
  --threads "${OMP_NUM_THREADS}" \
  --max-memory-mb "${MAX_MEMORY_MB:-90000}" \
  --conv-tol 1e-10 \
  --conv-tol-residual 1e-8 \
  --max-cycle "${MAX_CYCLE:-500}" \
  --max-space "${MAX_SPACE:-14}" \
  --pspace-size 1000 \
  --checkpoint-dir "${SCRATCH_ROOT}/fci_spin0_ckpt" \
  --checkpoint-min-interval-s "${CHECKPOINT_MIN_INTERVAL_S:-1800}" \
  --wavefunction-statistics \
  --save-ci-vector \
  --force >"${FCI_LOG}" 2>&1
RUN_RC=$?
set -e
if [[ "${RUN_RC}" -ne 0 && "${RUN_RC}" -ne 2 ]]; then
  echo "FCI execution failed with exit code ${RUN_RC}; see ${FCI_LOG}" >&2
  exit "${RUN_RC}"
fi

VECTOR="${RESULTS_ROOT}/fci_spin0_analysis/ci_vector.npy"
CERTIFICATE="${RESULTS_ROOT}/RAYLEIGH_CERTIFICATE.json"
"${PYTHON_BIN}" "${WORKSPACE_DIR}/chemistry/validate/certify_2fe2s_vector.py" \
  --fcidump "${HAMILTONIAN}" \
  --vector "${VECTOR}" \
  --output "${CERTIFICATE}" \
  --solver spin0 \
  --expected-fcidump-sha256 "${EXPECTED_SHA}"

echo "Closeout certificate written to ${CERTIFICATE}"
