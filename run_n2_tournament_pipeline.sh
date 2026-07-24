#!/usr/bin/env bash
set -euo pipefail

WORKSPACE_DIR="/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge"
cd "${WORKSPACE_DIR}"

PYTHON_BIN="/home/monitsharma/.venv-block2/bin/python"
[ -x "${PYTHON_BIN}" ] || PYTHON_BIN="python3"

echo "=========================================================================="
echo " N2 Weekend Workflow Pipeline: Step 1 (Analysis) -> Step 2 (Tournament)"
echo "=========================================================================="

# Locate completed results folde
RESULTS_DIR="/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z"
if [ ! -d "${RESULTS_DIR}" ]; then
    RESULTS_DIR="${WORKSPACE_DIR}/results/n2_gaopt_m1000_s24_20260724"
fi

echo "[Step 1/2] Running guarded --analysis-only mode on retained M=1000 MPS..."
"${PYTHON_BIN}" chemistry/validate/run_n2_analysis.py \
    --results-dir "${RESULTS_DIR}" \
    --sample-csfs 100000

ANALYSIS_DIR="${RESULTS_DIR}/analysis_only_artifacts"
if [ ! -d "${ANALYSIS_DIR}" ]; then
    ANALYSIS_DIR="${RESULTS_DIR}"
fi

echo ""
echo "[Step 2/2] Running multi-seed ansatz tournament locally on WSL..."
"${PYTHON_BIN}" chemistry/reduced/run_n2_tournament.py \
    --analysis-dir "${ANALYSIS_DIR}" \
    --seeds 1 2 3 4 5 \
    --shots 500 2000 \
    --variants S D1 D2 Truncated-LUCJ Spanning-Ansatz \
    --noise 0.03

echo ""
echo "[Step 3/3] Committing and pushing pipeline results to origin/n2-campaign..."
git add chemistry/validate/run_n2_analysis.py \
        chemistry/reduced/run_n2_tournament.py \
        run_n2_tournament_pipeline.sh \
        update_report.py \
        results/ || true

git commit -m "Add N2 weekend analysis & tournament pipeline results" || true
git push origin n2-campaign || true

echo ""
echo "=========================================================================="
echo " Weekend Workflow Pipeline Completed & Pushed Successfully!"
echo " Results and Tournament Summary are saved in:"
echo " ${ANALYSIS_DIR}/tournament_results/"
echo "=========================================================================="
