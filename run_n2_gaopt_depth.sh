#!/usr/bin/env bash
#
# Targeted follow-up to the 2026-07-23 overnight run: take the BEST ordering
# (gaopt, per the ordering diagnostic) to M=1000 at R=3.0 A. The overnight run
# used fiedler by mistake (a selector bug, fixed in cc938c9), so gaopt at depth
# was never run -- and gaopt led fiedler by 0.68 mHa at M=500.
#
#   bash run_n2_gaopt_depth.sh --preflight    # checks + estimate, then exit
#   bash run_n2_gaopt_depth.sh --detach       # run detached (~4 h)
#   ORDERING=fiedler BONDS=1.1 bash run_n2_gaopt_depth.sh --detach   # override
#
# Uses the proven setsid detach from run_n2_overnight.sh. Do not raise THREADS:
# 8 is optimal (see docs/INFRA_STATE.md section 7).
#
set -u -o pipefail
SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"

WORKSPACE_DIR="${WORKSPACE_DIR:-/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge}"
HAMILTONIAN_ROOT="${HAMILTONIAN_ROOT:-/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems/hamiltonians}"
PYTHON_BIN="${PYTHON_BIN:-/home/monitsharma/.venv-block2/bin/python}"
THREADS="${THREADS:-8}"
MAX_SWEEPS="${MAX_SWEEPS:-12}"
ORDERING="${ORDERING:-gaopt}"
BONDS="${BONDS:-3.0}"
MIN_FREE_RAM_GB="${MIN_FREE_RAM_GB:-24}"   # M=1000 at R=3.0 peaked at 23.1 GB

N2_DIR="${HAMILTONIAN_ROOT}/n2_ccpvdz"
FCIDUMP_30="${N2_DIR}/n2_3-00_14e_28o.fcidump"
export PYSCF_TMPDIR="${PYSCF_TMPDIR:-${HOME}/scratch/pyscf}"
mkdir -p "${PYSCF_TMPDIR}"
export OMP_NUM_THREADS="${THREADS}" MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1

RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)"
LABEL="$(echo "${BONDS}" | tr '.,' 'px')_${ORDERING}"
RESULTS_ROOT="${RESULTS_ROOT:-${WORKSPACE_DIR}/results/n2_${LABEL}_${RUN_ID}}"

PREFLIGHT_ONLY=0; DETACH=0
for arg in "$@"; do
    case "${arg}" in
        --preflight) PREFLIGHT_ONLY=1 ;;
        --detach)    DETACH=1 ;;
        *) echo "Unknown option: ${arg}"; exit 64 ;;
    esac
done

echo "=========================================================================="
echo " N2 depth follow-up: ordering=${ORDERING}  bonds=${BONDS}  M<=1000"
echo "=========================================================================="
FAIL=0
chk() { if eval "$2"; then printf '  [ ok ] %s\n' "$1"; else printf '  [FAIL] %s\n' "$1"; FAIL=1; fi; }
chk "python"                         "[ -x '${PYTHON_BIN}' ]"
chk "N2 FCIDUMP dir"                 "[ -d '${N2_DIR}' ]"
chk "R=3.0 FCIDUMP"                  "[ -f '${FCIDUMP_30}' ]"
chk "ordering is none/fiedler/gaopt" "echo none fiedler gaopt | grep -qw '${ORDERING}'"
chk "pyscf + block2 import"          "'${PYTHON_BIN}' -c 'import pyscf, pyblock2' 2>/dev/null"
AVAIL_RAM=$(free -g | awk '/^Mem:/{print $7}')
chk "free RAM >= ${MIN_FREE_RAM_GB} GB (have ${AVAIL_RAM})" "[ ${AVAIL_RAM} -ge ${MIN_FREE_RAM_GB} ]"
[ "${THREADS}" -ne 8 ] && echo "  [WARN] THREADS=${THREADS}: 8 is optimal (INFRA_STATE.md s7)."
case "${RESULTS_ROOT}" in
    /mnt/*) echo "  [WARN] RESULTS_ROOT is on /mnt (9p/Windows); block2 scratch will be slower." ;;
    *)      echo "  [ ok ] results/scratch path is WSL-native: ${RESULTS_ROOT}" ;;
esac
echo "  R=3.0 FCIDUMP SHA-256: $(sha256sum "${FCIDUMP_30}" 2>/dev/null | cut -d' ' -f1)"
echo "  estimate: ~4 h (R=3.0, M=1000, 8 threads). results -> ${RESULTS_ROOT}"

if [ ${FAIL} -ne 0 ]; then echo ""; echo "Preflight failed. Nothing started."; exit 1; fi
if [ ${PREFLIGHT_ONLY} -eq 1 ]; then echo ""; echo "Preflight only -- exiting."; exit 0; fi

if [ ${DETACH} -eq 1 ]; then
    SUITE_LOG="${WORKSPACE_DIR}/n2_${LABEL}_${RUN_ID}.out"
    export RESULTS_ROOT PYSCF_TMPDIR WORKSPACE_DIR HAMILTONIAN_ROOT PYTHON_BIN THREADS MAX_SWEEPS ORDERING BONDS MIN_FREE_RAM_GB
    setsid nohup bash "${SELF}" > "${SUITE_LOG}" 2>&1 < /dev/null &
    CHILD_PID=$!
    sleep 2
    if kill -0 "${CHILD_PID}" 2>/dev/null; then
        echo "${CHILD_PID}" > "${WORKSPACE_DIR}/.n2_gaopt.pid"
        echo ""; echo "  Detached. pid=${CHILD_PID}"
        echo "  log:   ${SUITE_LOG}"
        echo "  Follow: wsl -e bash -lc 'tail -f ${SUITE_LOG}'"
        echo "  Stop:   wsl -e bash -lc 'kill -TERM -${CHILD_PID}'"
        exit 0
    fi
    echo "Detached process died immediately; see ${SUITE_LOG}" >&2
    exit 1
fi

mkdir -p "${RESULTS_ROOT}"
cd "${WORKSPACE_DIR}"
cat > "${RESULTS_ROOT}/run_metadata.json" <<EOF
{
  "run_id": "${RUN_ID}",
  "campaign": "n2_gaopt_depth",
  "git_commit": "$(git rev-parse HEAD 2>/dev/null || echo unknown)",
  "git_branch": "$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo unknown)",
  "git_dirty": $(test -n "$(git status --porcelain 2>/dev/null)" && echo true || echo false),
  "ordering": "${ORDERING}",
  "bonds": "${BONDS}",
  "threads": ${THREADS},
  "max_sweeps": ${MAX_SWEEPS},
  "n2_3p0_fcidump_sha256": "$(sha256sum "${FCIDUMP_30}" 2>/dev/null | cut -d' ' -f1)",
  "started_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
EOF
echo "[$(date -u +%H:%M:%SZ)] starting ${ORDERING} depth at R=${BONDS}"
/usr/bin/time -v "${PYTHON_BIN}" chemistry/validate/run_n2_curve.py \
    --fcidump-dir "${N2_DIR}" \
    --results-dir "${RESULTS_ROOT}" \
    --bonds "${BONDS}" --profile overnight --orderings "${ORDERING}" --seeds 1234 \
    --threads "${THREADS}" --max-sweeps "${MAX_SWEEPS}" \
    --compute-observables --force \
    > "${RESULTS_ROOT}/depth.log" 2>&1
STATUS=$?
echo "[$(date -u +%H:%M:%SZ)] finished, exit=${STATUS}"
"${PYTHON_BIN}" chemistry/validate/summarize_n2.py "${RESULTS_ROOT}" || true
if [ ${STATUS} -ne 0 ]; then
    echo "NOTE: exit=${STATUS} commonly means the top-M stage completed but did not"
    echo "pass the strict stable-sweep convergence gate. Inspect the table and"
    echo "result.json; latest_variational_energy remains a variational bound."
fi
echo "Analysis artifacts:"
find "${RESULTS_ROOT}" -type f \( \
    -name 'one_pdm.npy' -o \
    -name 'natural_occupations.json' -o \
    -name 'natural_orbital_coefficients.npy' \
\) -print 2>/dev/null || true
echo "Results: ${RESULTS_ROOT}"
exit "${STATUS}"
