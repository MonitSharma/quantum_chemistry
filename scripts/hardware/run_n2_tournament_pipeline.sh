#!/usr/bin/env bash
set -euo pipefail

WORKSPACE_DIR="/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge"
RESULTS_DIR="/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z"
RETAINED_DIR="${RESULTS_DIR}/R3p0000/gaopt_seed1234/retained_mps_analysis"
PYTHON_BIN="/home/monitsharma/.venv-block2/bin/python"
CONFIG_HASH="de9834ee2df174a7b0c34a9a17ebafccefbc9dcb098591643462cdd1071607f6"

cd "${WORKSPACE_DIR}"
[ -x "${PYTHON_BIN}" ] || {
    echo "Missing Python environment: ${PYTHON_BIN}" >&2
    exit 1
}

export OMP_NUM_THREADS=8
export MKL_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1

if [ "$#" -eq 0 ]; then
    SIZES=(12q)
else
    SIZES=("$@")
fi
for size in "${SIZES[@]}"; do
    case "${size}" in
        12q|16q|24q|28q) ;;
        *)
            echo "Unsupported size '${size}'; choose 12q, 16q, 24q, or 28q" >&2
            exit 2
            ;;
    esac
done

echo "=========================================================================="
echo " N2 local pipeline: ${SIZES[*]}"
echo "=========================================================================="

MISSING=()
for size in "${SIZES[@]}"; do
    [ -f "${RETAINED_DIR}/n2_${size}.npz" ] || MISSING+=("${size}")
done
if [ "${#MISSING[@]}" -gt 0 ]; then
    echo "[1/2] Building missing exact reduced systems: ${MISSING[*]}"
    "${PYTHON_BIN}" chemistry/validate/run_n2_analysis.py \
        --results-dir "${RESULTS_DIR}" \
        --expected-config-hash "${CONFIG_HASH}" \
        --downfold-only \
        --downfold-sizes "${MISSING[@]}" \
        --out-dir "${RETAINED_DIR}"
else
    echo "[1/2] All requested reduced systems already exist."
fi

RESULT_TAG="$(IFS=_; echo "${SIZES[*]}")"
TOURNAMENT_DIR="${RETAINED_DIR}/tournament_results_${RESULT_TAG}_v2"
echo "[2/2] Running corrected multi-seed tournament."
"${PYTHON_BIN}" chemistry/reduced/run_n2_tournament.py \
    --analysis-dir "${RETAINED_DIR}" \
    --sizes "${SIZES[@]}" \
    --seeds 1 2 3 4 5 \
    --shots 500 2000 \
    --variants S D1 D2 Truncated-LUCJ Spanning-Ansatz \
    --noise 0.03 \
    --out-dir "${TOURNAMENT_DIR}"

echo "=========================================================================="
echo "Completed. Results: ${TOURNAMENT_DIR}"
echo "No files were committed, pushed, or submitted to Quantinuum."
echo "=========================================================================="
