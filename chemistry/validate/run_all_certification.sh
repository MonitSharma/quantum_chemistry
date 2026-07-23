#!/bin/bash
set -euo pipefail

WORKSPACE_DIR="/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge"
cd "${WORKSPACE_DIR}"

echo "=========================================================================="
echo " Launching Complete Classical Certification and Production Benchmark Suite"
echo " Timestamp: $(date)"
echo "=========================================================================="

# 1. Execute [2Fe-2S] Exact FCI Certification Protocol
bash chemistry/validate/certify_fci.sh || echo "[WARNING] FCI Certification stopped. Launching DMRG suite separately..."

# 2. Execute DMRG Production Benchmarks (Anderson, 4Fe-4S, N2 Curve)
bash chemistry/validate/certify_dmrg.sh

echo "=========================================================================="
echo " Master Certification Suite Execution Finished."
echo " Timestamp: $(date)"
echo "=========================================================================="
