#!/usr/bin/env bash
#
# Single entry point for the full classical certification suite.
#
#   bash run_certification.sh               # fresh run, in the foreground
#   bash run_certification.sh --detach      # preflight, then detach and return
#   bash run_certification.sh --resume      # reuse MPS scratch + CI checkpoints
#   bash run_certification.sh --preflight   # run checks only, then exit
#   bash run_certification.sh --with-4fe4s  # add the [4Fe-4S] stage (off by default)
#
# Use --detach when launching through `wsl -e`: a plain trailing `&` dies as
# soon as the wsl client disconnects, because the whole compound command is
# backgrounded and the session is torn down before the job starts.
#
# Every stage is independent: a failure or non-convergence in one is recorded
# and the suite continues. Nothing here needs Nexus credentials or network
# access -- the quantum (SQD/Helios) track is deliberately excluded so this can
# run unattended without blocking on an auth prompt.
#
set -u -o pipefail

# Resolved up front: the --detach re-exec must not depend on the caller's cwd.
SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"

# --------------------------------------------------------------------------
# Configuration -- every value can be overridden from the environment
# --------------------------------------------------------------------------
WORKSPACE_DIR="${WORKSPACE_DIR:-/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge}"
HAMILTONIAN_ROOT="${HAMILTONIAN_ROOT:-/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems/hamiltonians}"
PYTHON_BIN="${PYTHON_BIN:-/home/monitsharma/.venv-block2/bin/python}"
THREADS="${THREADS:-8}"
MAX_MEMORY_MB="${MAX_MEMORY_MB:-7000}"
MIN_FREE_GB="${MIN_FREE_GB:-150}"

N2_DIR="${HAMILTONIAN_ROOT}/n2_ccpvdz"
FCIDUMP_2FE2S="${HAMILTONIAN_ROOT}/2fe_2s/2fe_2s_30e_20o.fcidump"

# PySCF and block2 spill many GB; keep that off the 9p /mnt/c mount.
export PYSCF_TMPDIR="${PYSCF_TMPDIR:-${HOME}/scratch/pyscf}"
mkdir -p "${PYSCF_TMPDIR}"

# OMP drives the solver's parallel region; BLAS stays serial so the two layers
# cannot oversubscribe each other.
export OMP_NUM_THREADS="${THREADS}"
export MKL_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1

RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)"
RESULTS_ROOT="${RESULTS_ROOT:-${WORKSPACE_DIR}/results/certification_${RUN_ID}}"

FORCE_FLAG="--force"
PREFLIGHT_ONLY=0
DETACH=0
WITH_4FE4S=0
CHILD_ARGS=""
for arg in "$@"; do
    case "${arg}" in
        --resume)      FORCE_FLAG=""; CHILD_ARGS="${CHILD_ARGS} --resume" ;;
        --with-4fe4s)  WITH_4FE4S=1;  CHILD_ARGS="${CHILD_ARGS} --with-4fe4s" ;;
        --preflight)   PREFLIGHT_ONLY=1 ;;
        --detach)      DETACH=1 ;;
        *) echo "Unknown option: ${arg}"; exit 64 ;;
    esac
done

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
say() { echo "[$(date -u +%H:%M:%SZ)] $*"; }

banner() {
    echo ""
    echo "=========================================================================="
    echo " $*"
    echo "=========================================================================="
}

# Runs one stage, always returning 0 so `set -e`-style aborts cannot cascade.
# Records the exit status and elapsed time for the final summary.
STAGE_NUM=0
run_stage() {
    local label="$1" logname="$2"; shift 2
    STAGE_NUM=$((STAGE_NUM + 1))
    local log="${RESULTS_ROOT}/${logname}.log"
    local started elapsed status
    started=$(date +%s)

    say "[STAGE ${STAGE_NUM}] ${label} -- starting"
    say "           log: ${log}"
    /usr/bin/time -v "$@" > "${log}" 2>&1
    status=$?
    elapsed=$(( $(date +%s) - started ))

    if [ ${status} -eq 0 ]; then
        say "[STAGE ${STAGE_NUM}] ${label} -- OK (${elapsed}s)"
    else
        say "[STAGE ${STAGE_NUM}] ${label} -- EXIT ${status} after ${elapsed}s (continuing; see log)"
    fi
    echo "${label}|${status}|${elapsed}|${log}" >> "${RESULTS_ROOT}/.stage_status"
    return 0
}

# --------------------------------------------------------------------------
# Preflight -- fail here, not three hours in
# --------------------------------------------------------------------------
banner "PREFLIGHT"
PREFLIGHT_FAIL=0
check() {
    if eval "$2"; then
        printf '  [ ok ] %s\n' "$1"
    else
        printf '  [FAIL] %s\n' "$1"
        PREFLIGHT_FAIL=1
    fi
}

check "python interpreter: ${PYTHON_BIN}"     "[ -x '${PYTHON_BIN}' ]"
check "workspace: ${WORKSPACE_DIR}"           "[ -d '${WORKSPACE_DIR}' ]"
check "hamiltonian root"                      "[ -d '${HAMILTONIAN_ROOT}' ]"
check "2Fe-2S FCIDUMP"                        "[ -f '${FCIDUMP_2FE2S}' ]"
check "4Fe-4S FCIDUMP"                        "[ -f '${HAMILTONIAN_ROOT}/4fe_4s/4fe_4s_54e_36o.fcidump' ]"
check "Anderson FCIDUMP"                      "[ -f '${HAMILTONIAN_ROOT}/anderson_impurity_model/anderson_impurity_model_4i_28b_32e.fcidump' ]"
check "N2 curve: 9 geometries"                "[ \$(ls '${N2_DIR}'/n2_*_14e_28o.fcidump 2>/dev/null | wc -l) -eq 9 ]"
check "scratch is writable: ${PYSCF_TMPDIR}"  "touch '${PYSCF_TMPDIR}/.probe' && rm -f '${PYSCF_TMPDIR}/.probe'"
check "scratch has >= ${MIN_FREE_GB} GB free" "[ \$(df -BG --output=avail '${PYSCF_TMPDIR}' | tail -1 | tr -dc 0-9) -ge ${MIN_FREE_GB} ]"
check "pyscf + block2 import"                 "'${PYTHON_BIN}' -c 'import pyscf, pyblock2, numpy, scipy' 2>/dev/null"

# The scratch filesystem must not be the 9p mount, or the run crawls.
# A Windows drive shows up as "C:\" (drvfs), not as "drvfs" or "/mnt/...".
SCRATCH_FS=$(df --output=source "${PYSCF_TMPDIR}" | tail -1)
SCRATCH_TYPE=$(df --output=fstype "${PYSCF_TMPDIR}" | tail -1)
case "${SCRATCH_FS}:${SCRATCH_TYPE}" in
    *drvfs*|*9p*|*:\\*|/mnt/*)
        printf '  [WARN] scratch is on %s (%s) -- this is the slow Windows mount;\n' "${SCRATCH_FS}" "${SCRATCH_TYPE}"
        printf '         expect a severe slowdown. Point PYSCF_TMPDIR at native ext4.\n' ;;
    *)  printf '  [ ok ] scratch filesystem: %s (%s)\n' "${SCRATCH_FS}" "${SCRATCH_TYPE}" ;;
esac

echo ""
echo "  threads=${THREADS}  fci_max_memory=${MAX_MEMORY_MB}MB  mode=$([ -n "${FORCE_FLAG}" ] && echo fresh || echo resume)"
echo "  stages: 2Fe-2S DMRG, Anderson, N2 curve, FCI spin1+spin0$([ ${WITH_4FE4S} -eq 1 ] && echo ', 4Fe-4S' || echo '   (4Fe-4S skipped)')"
echo "  results -> ${RESULTS_ROOT}"

if [ ${PREFLIGHT_FAIL} -ne 0 ]; then
    echo ""
    echo "Preflight failed. Nothing was started."
    exit 1
fi
if [ ${PREFLIGHT_ONLY} -eq 1 ]; then
    echo ""
    echo "Preflight only -- exiting without running the suite."
    exit 0
fi

# Detach into its own session so the job outlives the launching wsl client.
# RESULTS_ROOT is exported so the child reuses the run id printed here.
if [ ${DETACH} -eq 1 ]; then
    SUITE_LOG="${WORKSPACE_DIR}/suite_${RUN_ID}.out"
    export RESULTS_ROOT PYSCF_TMPDIR WORKSPACE_DIR HAMILTONIAN_ROOT \
           PYTHON_BIN THREADS MAX_MEMORY_MB
    setsid nohup bash "${SELF}" ${CHILD_ARGS} > "${SUITE_LOG}" 2>&1 < /dev/null &
    CHILD_PID=$!
    sleep 2
    if kill -0 "${CHILD_PID}" 2>/dev/null; then
        echo "${CHILD_PID}" > "${WORKSPACE_DIR}/.suite.pid"
        echo ""
        echo "  Detached. pid=${CHILD_PID}"
        echo "  log:     ${SUITE_LOG}"
        echo "  results: ${RESULTS_ROOT}"
        echo ""
        echo "  Follow it with:"
        echo "    wsl -e bash -lc 'tail -f ${SUITE_LOG}'"
        # setsid makes the child a process-group leader, so negating the pid
        # signals the solvers too. Killing the parent alone orphans them.
        echo "  Stop it with:"
        echo "    wsl -e bash -lc 'kill -TERM -${CHILD_PID}'"
        exit 0
    fi
    echo "Detached process died immediately; see ${SUITE_LOG}" >&2
    exit 1
fi

mkdir -p "${RESULTS_ROOT}"
: > "${RESULTS_ROOT}/.stage_status"
cd "${WORKSPACE_DIR}"

# --------------------------------------------------------------------------
# Provenance
# --------------------------------------------------------------------------
cat > "${RESULTS_ROOT}/run_metadata.json" <<EOF
{
  "run_id": "${RUN_ID}",
  "git_commit": "$(git rev-parse HEAD 2>/dev/null || echo unknown)",
  "git_branch": "$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo unknown)",
  "git_dirty": $(test -n "$(git status --porcelain 2>/dev/null)" && echo true || echo false),
  "git_tag": "classical-certification-v2",
  "hostname": "$(hostname)",
  "threads": ${THREADS},
  "fci_max_memory_mb": ${MAX_MEMORY_MB},
  "mode": "$([ -n "${FORCE_FLAG}" ] && echo fresh || echo resume)",
  "with_4fe4s": $([ ${WITH_4FE4S} -eq 1 ] && echo true || echo false),
  "pyscf_tmpdir": "${PYSCF_TMPDIR}",
  "started_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
EOF

banner "CLASSICAL CERTIFICATION SUITE -- run ${RUN_ID}"

# --------------------------------------------------------------------------
# Part A: DMRG production. Independent of FCI, so it runs first and delivers
# usable reference energies even if the FCI track never converges.
# --------------------------------------------------------------------------
run_stage "[2Fe-2S] DMRG M=500..4000 + reverse" "stage_a1_2fe2s_dmrg" \
    "${PYTHON_BIN}" chemistry/validate/run_dmrg_benchmarks.py \
    --hamiltonian-root "${HAMILTONIAN_ROOT}" \
    --results-dir "${RESULTS_ROOT}/2fe2s_dmrg" \
    --only 2fe2s --profile laptop --threads "${THREADS}" \
    --compute-observables ${FORCE_FLAG}

run_stage "[Anderson] DMRG M=250..2000 + CSF sampling" "stage_a2_anderson" \
    "${PYTHON_BIN}" chemistry/validate/run_dmrg_benchmarks.py \
    --hamiltonian-root "${HAMILTONIAN_ROOT}" \
    --results-dir "${RESULTS_ROOT}/anderson" \
    --only anderson --profile laptop --threads "${THREADS}" \
    --compute-observables --sample-csfs 100000 ${FORCE_FLAG}

run_stage "[N2] 9-point dissociation curve" "stage_a3_n2_curve" \
    "${PYTHON_BIN}" chemistry/validate/run_n2_curve.py \
    --fcidump-dir "${N2_DIR}" \
    --results-dir "${RESULTS_ROOT}/n2_curve" \
    --profile laptop --threads "${THREADS}" \
    --compute-observables ${FORCE_FLAG}

if [ ${WITH_4FE4S} -eq 1 ]; then
    run_stage "[4Fe-4S] DMRG M=250..1000 (flagship)" "stage_a4_4fe4s" \
        "${PYTHON_BIN}" chemistry/validate/run_dmrg_benchmarks.py \
        --hamiltonian-root "${HAMILTONIAN_ROOT}" \
        --results-dir "${RESULTS_ROOT}/4fe4s" \
        --only 4fe4s --profile laptop --orderings fiedler --seeds 1234 \
        --threads "${THREADS}" ${FORCE_FLAG}
else
    say "[SKIP] [4Fe-4S] DMRG -- not requested (pass --with-4fe4s to include it)"
fi

# --------------------------------------------------------------------------
# Part B: exact FCI certification of [2Fe-2S]. The long pole -- 240,374,016
# determinants. Checkpoints land in PYSCF_TMPDIR every 5 min, so an interrupted
# run can be continued with --resume.
# --------------------------------------------------------------------------
FCI_CKPT="${PYSCF_TMPDIR}/2fe2s_fci_spin1_ckpt/ci_vector.npy"
WARM_FLAG=""
if [ -f "${FCI_CKPT}" ]; then
    say "Warm-starting FCI from checkpoint: ${FCI_CKPT}"
    WARM_FLAG="--initial-ci-vector ${FCI_CKPT}"
else
    say "No FCI checkpoint found; starting from the Davidson pspace guess."
fi

run_stage "[2Fe-2S] FCI direct_spin1 (robust)" "stage_b1_fci_spin1" \
    "${PYTHON_BIN}" chemistry/validate/run_2fe2s_fci.py \
    --fcidump "${FCIDUMP_2FE2S}" \
    --output "${RESULTS_ROOT}/2fe2s_fci_spin1.json" \
    --solver spin1 ${WARM_FLAG} \
    --threads "${THREADS}" --max-memory-mb "${MAX_MEMORY_MB}" \
    --conv-tol 1e-10 --conv-tol-residual 1e-8 \
    --max-cycle 500 --max-space 14 --pspace-size 1000 \
    --checkpoint-min-interval-s 300 \
    --wavefunction-statistics --save-ci-vector --force

# Stage 2 only makes sense once spin1 has produced a vector to warm-start from.
SPIN1_VECTOR="${RESULTS_ROOT}/2fe2s_fci_spin1_analysis/ci_vector.npy"
if [ -f "${SPIN1_VECTOR}" ]; then
    run_stage "[2Fe-2S] FCI direct_spin0 (warm-started)" "stage_b2_fci_spin0" \
        "${PYTHON_BIN}" chemistry/validate/run_2fe2s_fci.py \
        --fcidump "${FCIDUMP_2FE2S}" \
        --output "${RESULTS_ROOT}/2fe2s_fci_spin0.json" \
        --solver spin0 --initial-ci-vector "${SPIN1_VECTOR}" \
        --threads "${THREADS}" --max-memory-mb "${MAX_MEMORY_MB}" \
        --conv-tol 1e-10 --conv-tol-residual 1e-8 \
        --max-cycle 500 --max-space 14 --pspace-size 1000 \
        --checkpoint-min-interval-s 300 \
        --wavefunction-statistics --save-ci-vector --force
else
    say "[SKIP] direct_spin0: no spin1 CI vector at ${SPIN1_VECTOR}"
    echo "[2Fe-2S] FCI direct_spin0 (warm-started)|skipped|0|-" >> "${RESULTS_ROOT}/.stage_status"
fi

# --------------------------------------------------------------------------
# Part C: certification gates and summary
# --------------------------------------------------------------------------
banner "CERTIFICATION GATES"
"${PYTHON_BIN}" - "${RESULTS_ROOT}" <<'PYEOF'
"""Check the physical invariants that make an energy citable, then summarise."""
import json, sys
from pathlib import Path

root = Path(sys.argv[1])
gates, summary = [], []


def gate(name, ok, detail=""):
    gates.append((name, bool(ok), detail))


def load(path):
    try:
        return json.loads(path.read_text())
    except Exception:
        return None


spin1 = load(root / "2fe2s_fci_spin1.json")
spin0 = load(root / "2fe2s_fci_spin0.json")

for tag, data in (("spin1", spin1), ("spin0", spin0)):
    if data is None:
        gate(f"FCI {tag}: result present", False, "no JSON written")
        continue
    gate(f"FCI {tag}: converged", data.get("converged") is True, str(data.get("status")))
    trace = data.get("one_rdm_trace")
    gate(f"FCI {tag}: 1-RDM trace = 30", trace is not None and abs(trace - 30.0) < 1e-8, f"{trace}")
    s2 = data.get("spin_square")
    gate(f"FCI {tag}: singlet <S^2> ~ 0", s2 is not None and s2 < 1e-4, f"{s2}")
    stats = data.get("wavefunction_statistics") or {}
    n2 = stats.get("norm_squared")
    gate(f"FCI {tag}: CI norm = 1", n2 is not None and abs(n2 - 1.0) < 1e-10, f"{n2}")
    if data.get("final_energy") is not None:
        summary.append((f"2Fe-2S FCI ({tag})", data["final_energy"], data.get("status")))

if spin1 and spin0 and spin1.get("final_energy") and spin0.get("final_energy"):
    gate("FCI: identical FCIDUMP",
         spin1.get("fcidump_sha256") == spin0.get("fcidump_sha256"))
    diff = abs(spin1["final_energy"] - spin0["final_energy"])
    gate("FCI: cross-solver agreement < 1e-8 Eh", diff < 1e-8, f"{diff:.3e} Eh")

for label, sub in (("2Fe-2S DMRG", "2fe2s_dmrg"), ("Anderson DMRG", "anderson"),
                   ("4Fe-4S DMRG", "4fe4s")):
    data = load(root / sub / "dmrg_benchmark_summary.json")
    if not data:
        continue
    for run in data.get("runs", []):
        energy = run.get("final_variational_energy")
        if energy is not None:
            summary.append((f"{label} [{run.get('ordering')}]", energy, run.get("status")))
        extrap = run.get("extrapolated_energy")
        if extrap is not None:
            summary.append((f"{label} extrapolated", extrap, "non-variational"))

n2curve = load(root / "n2_curve" / "n2_dissociation_curve_v2.json")
if n2curve:
    curve = n2curve.get("best_curve") or []
    gate("N2: all 9 geometries present", len(curve) == 9, f"{len(curve)} points")
    gate("N2: no unconverged geometries",
         n2curve.get("contains_unconverged_points") is False,
         str(n2curve.get("contains_unconverged_points")))
    minimum = n2curve.get("grid_minimum") or {}
    if minimum.get("energy_hartree") is not None:
        summary.append((f"N2 grid minimum "
                        f"(R={minimum.get('bond_length_angstrom', '?')} A)",
                        minimum["energy_hartree"], "variational"))
    dissociation = n2curve.get("finite_grid_dissociation_difference_hartree")
    if dissociation is not None:
        summary.append(("N2 dissociation difference", dissociation, "E(3.0 A) - E(min)"))

print()
width = max((len(g[0]) for g in gates), default=10)
passed = 0
for name, ok, detail in gates:
    print(f"  {'PASS' if ok else 'FAIL'}  {name:<{width}}  {detail}")
    passed += ok
print(f"\n  {passed}/{len(gates)} gates passed")

if summary:
    print("\n  Energies (Hartree)")
    width = max(len(s[0]) for s in summary)
    for label, energy, status in summary:
        value = "        --      " if energy != energy else f"{energy:>18.10f}"
        print(f"    {label:<{width}}  {value}   {status}")

(root / "certification_gates.json").write_text(json.dumps(
    {"gates": [{"name": n, "passed": o, "detail": d} for n, o, d in gates],
     "n_passed": passed, "n_total": len(gates)}, indent=2))
print(f"\n  Gate report: {root / 'certification_gates.json'}")
PYEOF

banner "STAGE STATUS"
while IFS='|' read -r label status elapsed log; do
    printf '  %-46s exit=%-8s %ss\n' "${label}" "${status}" "${elapsed}"
done < "${RESULTS_ROOT}/.stage_status"

echo ""
say "Suite finished. Results: ${RESULTS_ROOT}"
echo ""
