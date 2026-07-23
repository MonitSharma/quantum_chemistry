#!/usr/bin/env bash
#
# Overnight N2 campaign, sized for a ~10-12 h unattended run on a 15.5 GB box.
#
#   bash run_n2_overnight.sh --preflight     # checks + time estimate, then exit
#   bash run_n2_overnight.sh --detach        # run both phases, detached
#   bash run_n2_overnight.sh --phase1        # ordering diagnostic only  (~2.6 h)
#   bash run_n2_overnight.sh --phase2        # depth run only            (~7.0 h)
#
# Phase 1 answers the open question in docs/N2_CAMPAIGN.md section 3: is the
# R=3.0 A energy limited by bond dimension, or is DMRG trapped in a local
# minimum / hurt by a bad orbital ordering? Same geometry and same M, varying
# only the ordering. If the spread across orderings is comparable to the 2 mHa
# gap to HCI, the fix is the ordering, not a bigger M.
#
# Phase 2 pushes R=1.1 (easy, validates the machinery) and R=3.0 (the contested
# point) to M=1000, giving three (M, DW, E) points to extrapolate from instead
# of the two we have today.
#
# Timings are calibrated from measured 8-thread runs at the relevant geometry:
#   R=0.8 A:  53.9 s/sweep @ M=250, 207.0 @ M=500  (3.84x per doubling)
#   R=3.0 A:  86.6 s/sweep @ M=250, 242.0 @ M=500  (2.79x per doubling)
# R=3.0 is ~1.6x slower per sweep than R=0.8 at equal M, and phase 1 is entirely
# R=3.0, so estimates below use the geometry-matched figures.
#
# Do NOT raise THREADS. Measured (chemistry/validate/calibrate_threads.sh,
# 2026-07-23): 16 and 24 threads buy 1.06-1.07x at M=250 and are actually
# *slower* than 8 at M=500 (0.94x, 0.96x). Parallel efficiency falls to 36% at
# 24 threads. block2's OpenMP does not scale on this problem size.
#
set -u -o pipefail

SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"

WORKSPACE_DIR="${WORKSPACE_DIR:-/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge}"
HAMILTONIAN_ROOT="${HAMILTONIAN_ROOT:-/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems/hamiltonians}"
PYTHON_BIN="${PYTHON_BIN:-/home/monitsharma/.venv-block2/bin/python}"
THREADS="${THREADS:-8}"
MAX_SWEEPS="${MAX_SWEEPS:-12}"
MIN_FREE_GB="${MIN_FREE_GB:-60}"
MIN_FREE_RAM_GB="${MIN_FREE_RAM_GB:-11}"

N2_DIR="${HAMILTONIAN_ROOT}/n2_ccpvdz"
FCIDUMP_30="${N2_DIR}/n2_3-00_14e_28o.fcidump"

export PYSCF_TMPDIR="${PYSCF_TMPDIR:-${HOME}/scratch/pyscf}"
mkdir -p "${PYSCF_TMPDIR}"
export OMP_NUM_THREADS="${THREADS}"
export MKL_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1

RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)"
RESULTS_ROOT="${RESULTS_ROOT:-${WORKSPACE_DIR}/results/n2_overnight_${RUN_ID}}"

PREFLIGHT_ONLY=0; DETACH=0; DO_PHASE1=1; DO_PHASE2=1; CHILD_ARGS=""
for arg in "$@"; do
    case "${arg}" in
        --preflight) PREFLIGHT_ONLY=1 ;;
        --detach)    DETACH=1 ;;
        --phase1)    DO_PHASE2=0; CHILD_ARGS="${CHILD_ARGS} --phase1" ;;
        --phase2)    DO_PHASE1=0; CHILD_ARGS="${CHILD_ARGS} --phase2" ;;
        *) echo "Unknown option: ${arg}"; exit 64 ;;
    esac
done

say()    { echo "[$(date -u +%H:%M:%SZ)] $*"; }
banner() { echo ""; echo "=========================================================================="; echo " $*"; echo "=========================================================================="; }

STAGE_NUM=0
run_stage() {
    local label="$1" logname="$2"; shift 2
    STAGE_NUM=$((STAGE_NUM + 1))
    local log="${RESULTS_ROOT}/${logname}.log" started elapsed status
    started=$(date +%s)
    say "[STAGE ${STAGE_NUM}] ${label} -- starting"
    /usr/bin/time -v "$@" > "${log}" 2>&1
    status=$?
    elapsed=$(( $(date +%s) - started ))
    if [ ${status} -eq 0 ]; then
        say "[STAGE ${STAGE_NUM}] ${label} -- OK ($((elapsed/60)) min)"
    else
        say "[STAGE ${STAGE_NUM}] ${label} -- EXIT ${status} after $((elapsed/60)) min (continuing)"
    fi
    echo "${label}|${status}|${elapsed}|${log}" >> "${RESULTS_ROOT}/.stage_status"
    return 0
}

# --------------------------------------------------------------------------
banner "PREFLIGHT"
FAIL=0
check() {
    if eval "$2"; then printf '  [ ok ] %s\n' "$1"
    else printf '  [FAIL] %s\n' "$1"; FAIL=1; fi
}
check "python: ${PYTHON_BIN}"                 "[ -x '${PYTHON_BIN}' ]"
check "workspace"                             "[ -d '${WORKSPACE_DIR}' ]"
check "N2 FCIDUMP dir"                        "[ -d '${N2_DIR}' ]"
check "N2: 9 geometries present"              "[ \$(ls '${N2_DIR}'/n2_*_14e_28o.fcidump 2>/dev/null | wc -l) -eq 9 ]"
check "R=1.1 FCIDUMP"                         "[ -f '${N2_DIR}/n2_1-10_14e_28o.fcidump' ]"
check "R=3.0 FCIDUMP"                         "[ -f '${FCIDUMP_30}' ]"
check "scratch writable"                      "touch '${PYSCF_TMPDIR}/.probe' && rm -f '${PYSCF_TMPDIR}/.probe'"
check "scratch >= ${MIN_FREE_GB} GB free"     "[ \$(df -BG --output=avail '${PYSCF_TMPDIR}' | tail -1 | tr -dc 0-9) -ge ${MIN_FREE_GB} ]"
check "pyscf + block2 import"                 "'${PYTHON_BIN}' -c 'import pyscf, pyblock2' 2>/dev/null"

# M=1000 on 28 orbitals is the untested memory point; refuse to start a 10 h run
# with the RAM already occupied.
AVAIL_RAM=$(free -g | awk '/^Mem:/{print $7}')
check "free RAM >= ${MIN_FREE_RAM_GB} GB (have ${AVAIL_RAM})" "[ ${AVAIL_RAM} -ge ${MIN_FREE_RAM_GB} ]"

SCRATCH_FS=$(df --output=source "${PYSCF_TMPDIR}" | tail -1)
SCRATCH_TYPE=$(df --output=fstype "${PYSCF_TMPDIR}" | tail -1)
case "${SCRATCH_FS}:${SCRATCH_TYPE}" in
    *drvfs*|*9p*|*:\\*|/mnt/*) printf '  [WARN] scratch on %s (%s) -- slow Windows mount\n' "${SCRATCH_FS}" "${SCRATCH_TYPE}" ;;
    *)                         printf '  [ ok ] scratch filesystem: %s (%s)\n' "${SCRATCH_FS}" "${SCRATCH_TYPE}" ;;
esac

# Action A from docs/N2_CAMPAIGN.md: the comparison against the tracker's HCI and
# HI-VQE entries is only meaningful if they used this same Hamiltonian.
echo ""
echo "  R=3.0 A FCIDUMP SHA-256 (compare against the tracker submission):"
echo "    $(sha256sum "${FCIDUMP_30}" 2>/dev/null | cut -d' ' -f1)"

echo ""
echo "  threads=${THREADS}  max_sweeps=${MAX_SWEEPS}  profile=overnight (M=250,500,1000; no reverse; 12 GB stack)"
printf '  phases: %s%s\n' "$([ ${DO_PHASE1} -eq 1 ] && echo 'phase1 ordering-diagnostic ' || echo '')" \
                          "$([ ${DO_PHASE2} -eq 1 ] && echo 'phase2 depth' || echo '')"
# Minutes, from measured per-sweep costs at 8 threads:
#   phase 1 = 3 orderings x 12 sweeps x (86.6 + 242.0) s        = 3.3 h
#   phase 2 = 2 geometries x 12 sweeps x (M250 + M500 + M1000)  = 6.9-8.4 h
# The phase-2 range is the M=1000 stage, which is still unmeasured; the upper
# bound assumes the steeper 3.84x per-doubling ratio seen at R=0.8.
EST=0
[ ${DO_PHASE1} -eq 1 ] && EST=$((EST + 198))
[ ${DO_PHASE2} -eq 1 ] && EST=$((EST + 504))
echo "  estimated wall time: ~$((EST / 60)) h $((EST % 60)) min  (measured at 8 threads)"
if [ "${THREADS}" -ne 8 ]; then
    echo "  [WARN] THREADS=${THREADS}: calibration found 8 optimal; 16/24 are slower at M=500."
fi
[ ${DO_PHASE2} -eq 1 ] && echo "  note: the M=1000 stage is unmeasured; phase 2 may reach ~8.4 h."
echo "  results -> ${RESULTS_ROOT}"

if [ ${FAIL} -ne 0 ]; then echo ""; echo "Preflight failed. Nothing started."; exit 1; fi
if [ ${PREFLIGHT_ONLY} -eq 1 ]; then echo ""; echo "Preflight only -- exiting."; exit 0; fi

if [ ${DETACH} -eq 1 ]; then
    SUITE_LOG="${WORKSPACE_DIR}/n2_overnight_${RUN_ID}.out"
    export RESULTS_ROOT PYSCF_TMPDIR WORKSPACE_DIR HAMILTONIAN_ROOT PYTHON_BIN THREADS MAX_SWEEPS
    setsid nohup bash "${SELF}" ${CHILD_ARGS} > "${SUITE_LOG}" 2>&1 < /dev/null &
    CHILD_PID=$!
    sleep 2
    if kill -0 "${CHILD_PID}" 2>/dev/null; then
        echo "${CHILD_PID}" > "${WORKSPACE_DIR}/.n2_overnight.pid"
        echo ""
        echo "  Detached. pid=${CHILD_PID}"
        echo "  log:     ${SUITE_LOG}"
        echo ""
        echo "  Follow:  wsl -e bash -lc 'tail -f ${SUITE_LOG}'"
        echo "  Stop:    wsl -e bash -lc 'kill -TERM -${CHILD_PID}'"
        exit 0
    fi
    echo "Detached process died immediately; see ${SUITE_LOG}" >&2
    exit 1
fi

mkdir -p "${RESULTS_ROOT}"
: > "${RESULTS_ROOT}/.stage_status"
cd "${WORKSPACE_DIR}"

cat > "${RESULTS_ROOT}/run_metadata.json" <<EOF
{
  "run_id": "${RUN_ID}",
  "campaign": "n2",
  "git_commit": "$(git rev-parse HEAD 2>/dev/null || echo unknown)",
  "git_branch": "$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo unknown)",
  "git_dirty": $(test -n "$(git status --porcelain 2>/dev/null)" && echo true || echo false),
  "hostname": "$(hostname)",
  "threads": ${THREADS},
  "max_sweeps": ${MAX_SWEEPS},
  "phase1_ordering_diagnostic": $([ ${DO_PHASE1} -eq 1 ] && echo true || echo false),
  "phase2_depth": $([ ${DO_PHASE2} -eq 1 ] && echo true || echo false),
  "n2_3p0_fcidump_sha256": "$(sha256sum "${FCIDUMP_30}" 2>/dev/null | cut -d' ' -f1)",
  "started_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
EOF

banner "N2 OVERNIGHT CAMPAIGN -- run ${RUN_ID}"

# --------------------------------------------------------------------------
# Phase 1: is R=3.0 A limited by M, or by orbital ordering / a local minimum?
# --------------------------------------------------------------------------
if [ ${DO_PHASE1} -eq 1 ]; then
    banner "PHASE 1 -- orbital-ordering diagnostic at R=3.0 A (M<=500)"
    for ordering in none fiedler gaopt; do
        run_stage "R=3.0 ordering=${ordering} M<=500" "phase1_3p0_${ordering}" \
            "${PYTHON_BIN}" chemistry/validate/run_n2_curve.py \
            --fcidump-dir "${N2_DIR}" \
            --results-dir "${RESULTS_ROOT}/phase1_ordering/${ordering}" \
            --bonds 3.0 --profile smoke --orderings "${ordering}" --seeds 1234 \
            --threads "${THREADS}" --max-sweeps "${MAX_SWEEPS}" --force
    done
fi

# --------------------------------------------------------------------------
# Phase 2: depth at the validating geometry and the contested one.
# --------------------------------------------------------------------------
if [ ${DO_PHASE2} -eq 1 ]; then
    banner "PHASE 2 -- depth to M=1000 at R=1.1 and R=3.0"
    for bond in 1.1 3.0; do
        label=$(echo "${bond}" | tr '.' 'p')
        run_stage "R=${bond} depth M<=1000" "phase2_depth_${label}" \
            "${PYTHON_BIN}" chemistry/validate/run_n2_curve.py \
            --fcidump-dir "${N2_DIR}" \
            --results-dir "${RESULTS_ROOT}/phase2_depth/R${label}" \
            --bonds "${bond}" --profile overnight --orderings fiedler --seeds 1234 \
            --threads "${THREADS}" --max-sweeps "${MAX_SWEEPS}" \
            --compute-observables --force
    done
fi

# --------------------------------------------------------------------------
banner "SUMMARY"
"${PYTHON_BIN}" "${WORKSPACE_DIR}/chemistry/validate/summarize_n2.py" "${RESULTS_ROOT}"

banner "STAGE STATUS"
while IFS='|' read -r label status elapsed log; do
    printf '  %-40s exit=%-4s %s min\n' "${label}" "${status}" "$((elapsed/60))"
done < "${RESULTS_ROOT}/.stage_status"

echo ""
say "N2 campaign finished. Results: ${RESULTS_ROOT}"
echo ""
