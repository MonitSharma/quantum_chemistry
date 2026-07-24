#!/usr/bin/env bash
set -euo pipefail

WORKSPACE_DIR="/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge"
cd "${WORKSPACE_DIR}"

echo "=== [1/5] Updating repository on n2-campaign ==="
git switch n2-campaign
git fetch origin n2-campaign || true
git merge --ff-only origin/n2-campaign || true

echo "=== [2/5] Creating WSL native results directory ==="
WEEKEND_ROOT="${HOME}/n2-weekend/gaopt_m1000_s24_$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "${WEEKEND_ROOT}"
export RESULTS_ROOT="${WEEKEND_ROOT}"

echo "=== [3/5] Running preflight check ==="
MAX_SWEEPS=24 bash run_n2_gaopt_depth.sh --preflight

echo "=== [4/5] Launching detached calculation ==="
MAX_SWEEPS=24 bash run_n2_gaopt_depth.sh --detach

PID_FILE="${WORKSPACE_DIR}/.n2_gaopt.pid"
sleep 5

if [ -f "${PID_FILE}" ]; then
    PID=$(cat "${PID_FILE}")
    echo "=== Monitoring process PID ${PID} until completion ==="
    while kill -0 "${PID}" 2>/dev/null; do
        sleep 60
    done
    echo "=== Calculation completed at $(date -u) ==="
fi

echo "=== [5/5] Executing Saturday Decision Gate ==="
RESULT_JSON="${RESULTS_ROOT}/R3p0000/gaopt_seed1234/result.json"
REPORT_FILE="${RESULTS_ROOT}/DECISION_GATE_REPORT.md"

if [ -f "${RESULT_JSON}" ]; then
    cat <<EOF > "${REPORT_FILE}"
# Weekend Certification & Decision Gate Report
Generated UTC: $(date -u +%Y-%m-%dT%H:%M:%SZ)
Results Root: ${RESULTS_ROOT}

## Overall Status
$(jq '{status, converged, latest_variational_energy, final_variational_energy, peak_rss_bytes, wall_time_s, warnings}' "${RESULT_JSON}")

## Last M=1000 Sweeps Detail
$(jq '.forward_stages[-1] | {bond_dimension: .requested_bond_dimension, converged, energy, discarded_weight, last_sweeps: .sweep_history[-5:]}' "${RESULT_JSON}")
EOF
    echo "Decision gate report saved to: ${REPORT_FILE}"
else
    echo "WARNING: ${RESULT_JSON} not found. Check depth.log in ${RESULTS_ROOT}" > "${REPORT_FILE}"
fi
