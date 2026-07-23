#!/usr/bin/env bash
#
# Measure DMRG sweep cost against thread count before committing to a long run.
#
#   bash chemistry/validate/calibrate_threads.sh              # 8, 16, 24 threads
#   THREAD_LIST="8,12,16" bash .../calibrate_threads.sh       # custom
#
# Runs a short fixed-M job per thread count on one geometry and reports mean
# steady-state seconds per sweep. block2's OpenMP scaling is sublinear, so the
# useful question is not "is more faster" but "where does it stop paying".
#
# Takes roughly 5-15 min total. Cheap next to a 10 h production run.
#
set -u -o pipefail

WORKSPACE_DIR="${WORKSPACE_DIR:-/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge}"
HAMILTONIAN_ROOT="${HAMILTONIAN_ROOT:-/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems/hamiltonians}"
PYTHON_BIN="${PYTHON_BIN:-/home/monitsharma/.venv-block2/bin/python}"
N2_DIR="${HAMILTONIAN_ROOT}/n2_ccpvdz"

BOND="${BOND:-3.0}"
# 5 sweeps with 2 zero-noise gives 3 noisy + 2 clean, mirroring the production
# mix. A shorter schedule would be all zero-noise (dmrg.py clamps
# zero_noise_sweeps to maximum_sweeps) and would not time like the real run.
SWEEPS="${SWEEPS:-5}"
ZERO_NOISE="${ZERO_NOISE:-2}"
THREAD_LIST="${THREAD_LIST:-8,16,24}"

export PYSCF_TMPDIR="${PYSCF_TMPDIR:-${HOME}/scratch/pyscf}"
mkdir -p "${PYSCF_TMPDIR}"

OUT="${WORKSPACE_DIR}/results/thread_calibration_$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "${OUT}"

NCORES=$(nproc)
echo "=========================================================================="
echo " DMRG thread calibration"
echo " geometry R=${BOND} A | M=250 | ${SWEEPS} sweeps | cores available: ${NCORES}"
echo " results -> ${OUT}"
echo "=========================================================================="

cd "${WORKSPACE_DIR}"

for T in $(echo "${THREAD_LIST}" | tr ',' ' '); do
    if [ "${T}" -gt "${NCORES}" ]; then
        echo "[skip] ${T} threads exceeds ${NCORES} cores"
        continue
    fi
    echo ""
    echo "--- ${T} threads ---"
    # OMP drives the solver; BLAS stays serial so the layers cannot oversubscribe.
    export OMP_NUM_THREADS="${T}"
    export MKL_NUM_THREADS=1
    export OPENBLAS_NUM_THREADS=1
    export VECLIB_MAXIMUM_THREADS=1

    started=$(date +%s)
    "${PYTHON_BIN}" chemistry/validate/run_n2_curve.py \
        --fcidump-dir "${N2_DIR}" \
        --results-dir "${OUT}/t${T}" \
        --bonds "${BOND}" --profile smoke --orderings fiedler --seeds 1234 \
        --threads "${T}" --max-sweeps "${SWEEPS}" --min-sweeps "${SWEEPS}" \
        --zero-noise-sweeps "${ZERO_NOISE}" \
        --force > "${OUT}/t${T}.log" 2>&1
    status=$?
    elapsed=$(( $(date +%s) - started ))
    echo "  exit=${status}  wall=${elapsed}s"
done

echo ""
echo "=========================================================================="
"${PYTHON_BIN}" - "${OUT}" <<'PYEOF'
import re, sys
from pathlib import Path

out = Path(sys.argv[1])
rows = []
for log in sorted(out.glob("t*.log"), key=lambda p: int(p.stem[1:])):
    threads = int(log.stem[1:])
    text = log.read_text(errors="replace")
    current_m, times = None, {}
    for line in text.splitlines():
        h = re.match(r"Sweep\s*=\s*(\d+).*Bond dimension\s*=\s*(\d+)", line)
        if h:
            current_m = int(h.group(2))
            continue
        t = re.search(r"Time elapsed\s*=\s*([\d.]+)", line)
        if t and current_m is not None:
            times.setdefault(current_m, []).append(float(t.group(1)))
    for m, cum in times.items():
        if len(cum) < 2:
            continue
        deltas = [cum[0]] + [cum[i] - cum[i-1] for i in range(1, len(cum))]
        steady = deltas[1:] or deltas          # drop the first, it carries setup
        rows.append((threads, m, sum(steady) / len(steady), len(cum)))

if not rows:
    print("  No sweep timings parsed -- check the logs in", out)
    raise SystemExit(1)

base = {}
for t, m, s, _ in rows:
    base.setdefault(m, {})[t] = s

print(f"  {'threads':>8} {'M':>6} {'s/sweep':>10} {'speedup':>9} {'efficiency':>11}")
for m, by_thread in sorted(base.items()):
    ref_t = min(by_thread)
    ref_s = by_thread[ref_t]
    for t in sorted(by_thread):
        s = by_thread[t]
        speedup = ref_s / s if s else float("nan")
        eff = speedup / (t / ref_t) if t else float("nan")
        print(f"  {t:>8} {m:>6} {s:>10.1f} {speedup:>8.2f}x {eff:>10.0%}")

best_m = sorted(base)[-1]
by_thread = base[best_m]
best_t = min(by_thread, key=lambda t: by_thread[t])
ref_t = min(by_thread)
gain = by_thread[ref_t] / by_thread[best_t]
print()
print(f"  Fastest: {best_t} threads ({gain:.2f}x vs {ref_t}) at M={best_m}")
print(f"  Use:  THREADS={best_t} bash run_n2_overnight.sh --detach")
if gain < 1.15:
    print("  NOTE: gain is marginal -- extra threads are not paying here.")
PYEOF
echo "=========================================================================="
