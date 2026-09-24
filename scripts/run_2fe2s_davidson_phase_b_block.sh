#!/usr/bin/env bash
# Deliberately separate manual Phase B one-block driver. Never called by Phase A.
set -Eeuo pipefail
[[ "${PHASE_B_ACK:-}" == "I_EXPLICITLY_AUTHORIZE_PHASE_B" ]] || { echo "Phase B is disabled; set PHASE_B_ACK=I_EXPLICITLY_AUTHORIZE_PHASE_B only after reviewing Phase A." >&2; exit 20; }
[[ $# == 1 && "$1" =~ ^[0-9]+$ ]] || { echo "usage: PHASE_B_ACK=I_EXPLICITLY_AUTHORIZE_PHASE_B $0 <updates>" >&2; exit 2; }
REPO=/home/hclau/quantum_chemistry; RUN="$REPO/results/2fe2s_davidson_issue239_reproduction"; REF=/home/hclau/quantum_chem/reference/2fe2s-variational-benchmark
PY="$REPO/.venv-2fe2s-davidson-repro/bin/python"; FCIDUMP="$REPO/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
EXPECTED=bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7
[[ -f "$RUN/verification/publication_state_verification.json" ]] || { echo "Phase A verification is incomplete" >&2; exit 21; }
[[ "$(sha256sum "$FCIDUMP" | awk '{print $1}')" == "$EXPECTED" ]] || { echo "FCIDUMP mismatch" >&2; exit 22; }
[[ ! -e "$RUN/phase_B/block_001" ]] || { echo "block_001 already exists; refusing overwrite" >&2; exit 23; }
input="$RUN/phase_A/C/attempt_001/fci_ritz_vector.npy"
[[ -f "$input" ]] || input=$(find "$RUN/phase_A/C" -name fci_ritz_vector.npy -type f -print | sort | tail -1)
mkdir -p "$RUN/phase_B/block_001"
export OMP_NUM_THREADS=64 MKL_NUM_THREADS=64 OPENBLAS_NUM_THREADS=64 NUMEXPR_NUM_THREADS=64 PYSCF_MAX_MEMORY=450000 EXPECTED_FCIDUMP_SHA256="$EXPECTED"
FCI_MAX_CYCLE="$1" FCI_MAX_SPACE=64 FCI_ENERGY_TOL=1e-13 FCI_RESIDUAL_TOL=1e-8 FCI_CHECKPOINT_EVERY=8 \
  numactl --interleave=all "$PY" "$REF/code/continue_fci_checkpointed.py" "$FCIDUMP" "$input" "$RUN/phase_B/block_001"
