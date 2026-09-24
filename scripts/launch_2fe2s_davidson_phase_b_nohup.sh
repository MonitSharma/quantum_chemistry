#!/usr/bin/env bash
set -Eeuo pipefail
REPO=/home/hclau/quantum_chemistry
ROOT="$REPO/results/2fe2s_davidson_issue239_reproduction/phase_B"
cd "$REPO"
mkdir -p "$ROOT"
umask 077
env | sort > "$ROOT/launch_environment.txt"
[[ "$(git branch --show-current)" == 2fe2s ]] || { echo 'wrong branch' >&2; exit 20; }
export OMP_NUM_THREADS=64 MKL_NUM_THREADS=64 OPENBLAS_NUM_THREADS=64 NUMEXPR_NUM_THREADS=64 PYSCF_MAX_MEMORY=450000
export EXPECTED_FCIDUMP_SHA256=bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7
export PHASE_B_LAUNCH_COMMAND="${PHASE_B_LAUNCH_COMMAND:-nohup numactl --physcpubind=0-15,18-33,36-51,54-69 --interleave=all bash scripts/launch_2fe2s_davidson_phase_b_nohup.sh}"
"$REPO/.venv-2fe2s-davidson-repro/bin/python" "$REPO/scripts/run_2fe2s_davidson_phase_b.py" "$@"
