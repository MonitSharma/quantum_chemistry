#!/usr/bin/env bash
set -e

export PYSCF_TMPDIR="${HOME}/scratch/pyscf"
mkdir -p "${PYSCF_TMPDIR}"

WORKSPACE_DIR="/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge"
cd "${WORKSPACE_DIR}"

echo "=========================================================================="
echo " Launching Classical Certification and Production Suite (DMRG + FCI Tracks)"
echo " Timestamp: $(date)"
echo " Scratch Dir: ${PYSCF_TMPDIR}"
echo "=========================================================================="

# 1. Execute Production DMRG Suite (2Fe-2S, Anderson, N2 Curve) - Unblocked Primary Science Track
bash chemistry/validate/certify_dmrg.sh || echo "[WARNING] DMRG Suite encountered an issue. Proceeding with FCI track..."

# 2. Execute [2Fe-2S] Exact FCI Certification Protocol - Exact Cross-Solver Confirmation Track
bash chemistry/validate/certify_fci.sh || echo "[WARNING] FCI Certification finished or stopped."

echo "=========================================================================="
echo " Master Certification Suite Execution Finished."
echo " Timestamp: $(date)"
echo "=========================================================================="
