#!/usr/bin/env bash
#
# Bundled overnight N2 campaign. One unattended job, ~12.8-13.6 h, self-limiting.
#
#   bash run_n2_overnight.sh --preflight     # checks + plan + estimate, then exit
#   bash run_n2_overnight.sh --detach        # run everything, detached
#   bash run_n2_overnight.sh --phase1        # ordering diagnostic alone (~3.3 h)
#   bash run_n2_overnight.sh --phase2        # depth alone (~7.2-8.1 h)
#   BUDGET_HOURS=10 bash run_n2_overnight.sh --detach     # tighter budget
#
# Stages run most-valuable-first, and each one is skipped if it would not finish
# inside BUDGET_HOURS. An overrun therefore costs the least important stage, not
# a truncated run with nothing to show.
#
#   1. ordering diagnostic  R=3.0, M<=500, none/fiedler/gaopt   ~3.3 h
#   2. depth                R=3.0, M<=1000, winning ordering    ~3.4-4.2 h
#   3. depth                R=1.1, M<=1000, winning ordering    ~3.9 h
#   4. seed robustness      R=3.0, M<=500, winner, 2 extra seeds ~2.2 h
#
# Stage 1 answers the open question in docs/N2_CAMPAIGN.md section 3: is the
# R=3.0 A energy limited by bond dimension, or is DMRG trapped in a local
# minimum / hurt by a bad orbital ordering? Stage 2 then uses whichever ordering
# stage 1 selected -- that adaptivity is why the phases can share one job.
# Stage 4 separates the two remaining explanations: if fixed-ordering seeds
# disagree as much as different orderings did, it is a local minimum rather than
# the ordering itself.
#
# Timings are measured at 8 threads, geometry-matched:
#   R=0.8 A:  53.9 s/sweep @ M=250, 207.0 @ M=500  (3.84x per doubling)
#   R=3.0 A:  86.6 s/sweep @ M=250, 242.0 @ M=500  (2.79x per doubling)
# R=3.0 is ~1.6x slower per sweep than R=0.8 at equal M.
#
# Do NOT raise THREADS. Measured (chemistry/validate/calibrate_threads.sh):
# 16 and 24 threads buy 1.06-1.07x at M=250 and are *slower* than 8 at M=500
# (0.94x, 0.96x); efficiency falls to 36% at 24. block2's OpenMP does not scale
# on this problem size.
#
set -u -o pipefail

SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"

WORKSPACE_DIR="${WORKSPACE_DIR:-/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge}"
HAMILTONIAN_ROOT="${HAMILTONIAN_ROOT:-/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems/hamiltonians}"
PYTHON_BIN="${PYTHON_BIN:-/home/monitsharma/.venv-block2/bin/python}"
THREADS="${THREADS:-8}"
MAX_SWEEPS="${MAX_SWEEPS:-12}"
BUDGET_HOURS="${BUDGET_HOURS:-15}"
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

# Per-stage estimates in minutes, from the measured costs above.
EST_S1=198; EST_S2=252; EST_S3=234; EST_S4=132

PREFLIGHT_ONLY=0; DETACH=0; DO_P1=1; DO_P2=1; CHILD_ARGS=""
for arg in "$@"; do
    case "${arg}" in
        --preflight) PREFLIGHT_ONLY=1 ;;
        --detach)    DETACH=1 ;;
        --phase1)    DO_P2=0; CHILD_ARGS="${CHILD_ARGS} --phase1" ;;
        --phase2)    DO_P1=0; CHILD_ARGS="${CHILD_ARGS} --phase2" ;;
        *) echo "Unknown option: ${arg}"; exit 64 ;;
    esac
done

say()    { echo "[$(date -u +%H:%M:%SZ)] $*"; }
banner() { echo ""; echo "=========================================================================="; echo " $*"; echo "=========================================================================="; }

SUITE_START=$(date +%s)
budget_left_min() { echo $(( (BUDGET_HOURS * 3600 - ($(date +%s) - SUITE_START)) / 60 )); }

STAGE_NUM=0
# run_stage <estimated_minutes> <label> <logname> <command...>
run_stage() {
    local est="$1" label="$2" logname="$3"; shift 3
    STAGE_NUM=$((STAGE_NUM + 1))
    local left; left=$(budget_left_min)
    if [ "${est}" -gt "${left}" ]; then
        say "[STAGE ${STAGE_NUM}] ${label} -- SKIPPED (needs ~${est} min, ${left} min of budget left)"
        echo "${label}|skipped|0|-" >> "${RESULTS_ROOT}/.stage_status"
        return 0
    fi
    local log="${RESULTS_ROOT}/${logname}.log" started elapsed status
    started=$(date +%s)
    say "[STAGE ${STAGE_NUM}] ${label} -- starting (est ~${est} min, ${left} min left)"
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
check "ordering selector present"             "[ -f '${WORKSPACE_DIR}/chemistry/validate/select_ordering.py' ]"
check "summariser present"                    "[ -f '${WORKSPACE_DIR}/chemistry/validate/summarize_n2.py' ]"

AVAIL_RAM=$(free -g | awk '/^Mem:/{print $7}')
check "free RAM >= ${MIN_FREE_RAM_GB} GB (have ${AVAIL_RAM})" "[ ${AVAIL_RAM} -ge ${MIN_FREE_RAM_GB} ]"

SCRATCH_FS=$(df --output=source "${PYSCF_TMPDIR}" | tail -1)
SCRATCH_TYPE=$(df --output=fstype "${PYSCF_TMPDIR}" | tail -1)
case "${SCRATCH_FS}:${SCRATCH_TYPE}" in
    *drvfs*|*9p*|*:\\*|/mnt/*) printf '  [WARN] scratch on %s (%s) -- slow Windows mount\n' "${SCRATCH_FS}" "${SCRATCH_TYPE}" ;;
    *)                         printf '  [ ok ] scratch filesystem: %s (%s)\n' "${SCRATCH_FS}" "${SCRATCH_TYPE}" ;;
esac

echo ""
echo "  R=3.0 A FCIDUMP SHA-256 (compare against the tracker submission):"
echo "    $(sha256sum "${FCIDUMP_30}" 2>/dev/null | cut -d' ' -f1)"

echo ""
echo "  threads=${THREADS}  max_sweeps=${MAX_SWEEPS}  budget=${BUDGET_HOURS} h"
echo "  profile=overnight (M=250,500,1000; no reverse; 12 GB stack)"
echo ""
echo "  planned stages:"
EST=0
if [ ${DO_P1} -eq 1 ]; then
    printf '    1. ordering diagnostic  R=3.0  M<=500   none/fiedler/gaopt  ~%s h %s min\n' $((EST_S1/60)) $((EST_S1%60))
    EST=$((EST + EST_S1))
fi
if [ ${DO_P2} -eq 1 ]; then
    printf '    2. depth                R=3.0  M<=1000  winning ordering    ~%s h %s min\n' $((EST_S2/60)) $((EST_S2%60))
    printf '    3. depth                R=1.1  M<=1000  winning ordering    ~%s h %s min\n' $((EST_S3/60)) $((EST_S3%60))
    EST=$((EST + EST_S2 + EST_S3))
fi
if [ ${DO_P1} -eq 1 ] && [ ${DO_P2} -eq 1 ]; then
    printf '    4. seed robustness      R=3.0  M<=500   winner, seeds 2/3   ~%s h %s min\n' $((EST_S4/60)) $((EST_S4%60))
    EST=$((EST + EST_S4))
fi
echo ""
echo "  estimated total: ~$((EST / 60)) h $((EST % 60)) min   (hard budget ${BUDGET_HOURS} h)"
echo "  stages that would exceed the budget are skipped, most-valuable-first ordering"
if [ "${THREADS}" -ne 8 ]; then
    echo "  [WARN] THREADS=${THREADS}: calibration found 8 optimal; 16/24 are slower at M=500."
fi
echo "  results -> ${RESULTS_ROOT}"

if [ ${FAIL} -ne 0 ]; then echo ""; echo "Preflight failed. Nothing started."; exit 1; fi
if [ ${PREFLIGHT_ONLY} -eq 1 ]; then echo ""; echo "Preflight only -- exiting."; exit 0; fi

if [ ${DETACH} -eq 1 ]; then
    SUITE_LOG="${WORKSPACE_DIR}/n2_overnight_${RUN_ID}.out"
    export RESULTS_ROOT PYSCF_TMPDIR WORKSPACE_DIR HAMILTONIAN_ROOT PYTHON_BIN \
           THREADS MAX_SWEEPS BUDGET_HOURS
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
  "budget_hours": ${BUDGET_HOURS},
  "phase1_ordering_diagnostic": $([ ${DO_P1} -eq 1 ] && echo true || echo false),
  "phase2_depth": $([ ${DO_P2} -eq 1 ] && echo true || echo false),
  "n2_3p0_fcidump_sha256": "$(sha256sum "${FCIDUMP_30}" 2>/dev/null | cut -d' ' -f1)",
  "started_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
EOF

banner "N2 OVERNIGHT CAMPAIGN -- run ${RUN_ID}  (budget ${BUDGET_HOURS} h)"

# --------------------------------------------------------------------------
# Stage 1 -- is R=3.0 limited by M, or by ordering / a local minimum?
# --------------------------------------------------------------------------
if [ ${DO_P1} -eq 1 ]; then
    banner "STAGE 1 -- orbital-ordering diagnostic at R=3.0 A (M<=500)"
    for ordering in none fiedler gaopt; do
        run_stage $((EST_S1 / 3)) "R=3.0 ordering=${ordering} M<=500" "s1_3p0_${ordering}" \
            "${PYTHON_BIN}" chemistry/validate/run_n2_curve.py \
            --fcidump-dir "${N2_DIR}" \
            --results-dir "${RESULTS_ROOT}/phase1_ordering/${ordering}" \
            --bonds 3.0 --profile smoke --orderings "${ordering}" --seeds 1234 \
            --threads "${THREADS}" --max-sweeps "${MAX_SWEEPS}" --force
    done
fi

# --------------------------------------------------------------------------
# Choose the ordering the depth stages will use.
# --------------------------------------------------------------------------
BEST_ORDERING="fiedler"
if [ ${DO_P1} -eq 1 ]; then
    banner "SELECTING ORDERING FROM STAGE 1"
    # The selector prints the winner on stdout and its reasoning on stderr, so
    # one call both captures the value and logs the comparison.
    BEST_ORDERING=$("${PYTHON_BIN}" chemistry/validate/select_ordering.py \
                    "${RESULTS_ROOT}/phase1_ordering")
    BEST_ORDERING="${BEST_ORDERING:-fiedler}"
    say "Depth stages will use ordering: ${BEST_ORDERING}"
    echo "${BEST_ORDERING}" > "${RESULTS_ROOT}/selected_ordering.txt"
else
    say "Stage 1 not run; depth stages use the default ordering: ${BEST_ORDERING}"
fi

# --------------------------------------------------------------------------
# Stages 2-3 -- depth. R=3.0 first: it is the contested number.
# --------------------------------------------------------------------------
if [ ${DO_P2} -eq 1 ]; then
    banner "STAGES 2-3 -- depth to M=1000, ordering=${BEST_ORDERING}"
    run_stage ${EST_S2} "R=3.0 depth M<=1000 (${BEST_ORDERING})" "s2_depth_3p0" \
        "${PYTHON_BIN}" chemistry/validate/run_n2_curve.py \
        --fcidump-dir "${N2_DIR}" \
        --results-dir "${RESULTS_ROOT}/phase2_depth/R3p0" \
        --bonds 3.0 --profile overnight --orderings "${BEST_ORDERING}" --seeds 1234 \
        --threads "${THREADS}" --max-sweeps "${MAX_SWEEPS}" \
        --compute-observables --force

    run_stage ${EST_S3} "R=1.1 depth M<=1000 (${BEST_ORDERING})" "s3_depth_1p1" \
        "${PYTHON_BIN}" chemistry/validate/run_n2_curve.py \
        --fcidump-dir "${N2_DIR}" \
        --results-dir "${RESULTS_ROOT}/phase2_depth/R1p1" \
        --bonds 1.1 --profile overnight --orderings "${BEST_ORDERING}" --seeds 1234 \
        --threads "${THREADS}" --max-sweeps "${MAX_SWEEPS}" \
        --compute-observables --force
fi

# --------------------------------------------------------------------------
# Stage 4 -- seed robustness. Fixed ordering, different seeds: separates a
# local-minimum trap from an ordering effect. First to be dropped on overrun.
# --------------------------------------------------------------------------
if [ ${DO_P1} -eq 1 ] && [ ${DO_P2} -eq 1 ]; then
    banner "STAGE 4 -- seed robustness at R=3.0 A (ordering=${BEST_ORDERING})"
    run_stage ${EST_S4} "R=3.0 seeds 2345,3456 (${BEST_ORDERING})" "s4_seeds_3p0" \
        "${PYTHON_BIN}" chemistry/validate/run_n2_curve.py \
        --fcidump-dir "${N2_DIR}" \
        --results-dir "${RESULTS_ROOT}/phase3_seeds" \
        --bonds 3.0 --profile smoke --orderings "${BEST_ORDERING}" --seeds 2345,3456 \
        --threads "${THREADS}" --max-sweeps "${MAX_SWEEPS}" --force
fi

# --------------------------------------------------------------------------
banner "SUMMARY"
"${PYTHON_BIN}" chemistry/validate/summarize_n2.py "${RESULTS_ROOT}"

banner "STAGE STATUS"
while IFS='|' read -r label status elapsed log; do
    printf '  %-42s %-8s %s min\n' "${label}" "exit=${status}" "$((elapsed/60))"
done < "${RESULTS_ROOT}/.stage_status"

TOTAL=$(( ($(date +%s) - SUITE_START) / 60 ))
echo ""
say "N2 campaign finished in $((TOTAL/60)) h $((TOTAL%60)) min (budget ${BUDGET_HOURS} h)."
say "Selected ordering: ${BEST_ORDERING}"
say "Results: ${RESULTS_ROOT}"
echo ""
