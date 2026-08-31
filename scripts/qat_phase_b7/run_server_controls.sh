#!/usr/bin/env bash
set -euo pipefail

DRY_RUN="${DRY_RUN:-1}"
CONTROL="${CONTROL:-C1_G8_D32}"
SEED="${SEED:-0}"
TARGET="${TARGET:-10000}"
MODE="${MODE:-independent}"
PYTHON="${PYTHON:-python3}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="${QAT_B7_OUT:-$ROOT/results/qat_phase_b7_2fe2s/server}"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}"
export MKL_NUM_THREADS="${MKL_NUM_THREADS:-1}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"

if [[ "$TARGET" != "10000" ]]; then echo "REFUSED: initial B7 target must be 10000" >&2; exit 2; fi
if [[ "$MODE" != "independent" ]]; then echo "REFUSED: B7 requires independent mode" >&2; exit 2; fi
if [[ "$CONTROL" == "C0_G128" ]]; then echo "REFUSED: C0_G128 is frozen reference only" >&2; exit 2; fi
if [[ "$SEED" != "0" && "$SEED" != "1" && "$SEED" != "2" && "$SEED" != "3" && "$SEED" != "4" && "$SEED" != "5" && "$SEED" != "6" && "$SEED" != "7" && "$SEED" != "8" && "$SEED" != "9" ]]; then echo "REFUSED: seed must be one of 0..9" >&2; exit 2; fi

run() { if [[ "$DRY_RUN" == "1" ]]; then echo "DRY-RUN: $*"; else "$@"; fi; }
NUMA=(numactl --physcpubind=0-17 --membind=0)
case "$CONTROL" in
  C1_G8_D32)
    SAMPLES="$ROOT/results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g8_d32_10k.npz"
    CANDIDATE="canonical_g8_d32_s0.3"
    SOURCE="$ROOT/results/qat_phase_b7_2fe2s/pre_server/C1_G8_D32.json"
    [[ -f "$SAMPLES" && -f "$SOURCE" ]] || { echo "REFUSED: missing audited C1 artifact or manifest" >&2; exit 2; }
    CHECKSUM=$(sha256sum "$SAMPLES" | awk '{print $1}')
    [[ "$CHECKSUM" == "98535891b5c3ecb98acdb5cc59c7a90fd969122a4cbd694f998f79f1eefe5ec8" ]] || { echo "REFUSED: C1 archive hash mismatch" >&2; exit 2; }
    ;;
  C2_RANK_SPIN_MATCHED_RANDOM)
    SAMPLES="$ROOT/results/qat_phase_b7_2fe2s/controls/C2_RANK_SPIN_MATCHED_RANDOM_seed${SEED}.npz"
    CANDIDATE="C2_RANK_SPIN_MATCHED_RANDOM_seed${SEED}"
    SOURCE="$ROOT/results/qat_phase_b7_2fe2s/controls/C2_RANK_SPIN_MATCHED_RANDOM_seed${SEED}.json"
    ;;
  C3_HAMILTONIAN_PERTURBATIVE)
    SAMPLES="$ROOT/results/qat_phase_b7_2fe2s/controls/C3_HAMILTONIAN_PERTURBATIVE.npz"
    CANDIDATE="C3_HAMILTONIAN_PERTURBATIVE"
    SOURCE="$ROOT/results/qat_phase_b7_2fe2s/controls/C3_HAMILTONIAN_PERTURBATIVE.json"
    ;;
  C4_ASCI_CIPSI)
    SAMPLES="$ROOT/results/qat_phase_b7_2fe2s/controls/C4_ASCI_CIPSI.npz"
    CANDIDATE="C4_ASCI_CIPSI"
    SOURCE="$ROOT/results/qat_phase_b7_2fe2s/controls/C4_ASCI_CIPSI.json"
    ;;
  C5_DICE_TRAINING_ATTRIBUTION)
    SAMPLES="$ROOT/results/qat_phase_b7_2fe2s/c5/C5_DICE_TRAINING_ATTRIBUTION.npz"
    CANDIDATE="C5_DICE_TRAINING_ATTRIBUTION"
    SOURCE="$ROOT/results/qat_phase_b7_2fe2s/c5/C5_DICE_TRAINING_ATTRIBUTION.json"
    ;;
  *) echo "REFUSED: unknown B7 control $CONTROL" >&2; exit 2 ;;
esac
if [[ "$CONTROL" != "C2_RANK_SPIN_MATCHED_RANDOM" && "$SEED" != "0" ]]; then
  echo "REFUSED: SEED is only meaningful for C2_RANK_SPIN_MATCHED_RANDOM" >&2
  exit 2
fi
[[ -f "$SAMPLES" && -f "$SOURCE" ]] || { echo "REFUSED: missing control artifact $SAMPLES or $SOURCE" >&2; exit 2; }
OUTPUT="$OUT/${CONTROL}_seed${SEED}.json"
CHECKPOINT="$OUT/${CONTROL}_seed${SEED}.checkpoint.json"
run "${NUMA[@]}" "$PYTHON" "$ROOT/scripts/qat_phase_b7/run_control_recovery.py" --control-manifest "$SOURCE" --output "$OUTPUT" --workers 18 --samples "$SAMPLES" --candidate "$CANDIDATE" --anchor-size 500 --batch-size 1000 --coefficient-core 1000 --method EN_TOP_B --target-size 10000 --checkpoint "$CHECKPOINT"
if [[ "$DRY_RUN" != "1" ]]; then "$PYTHON" "$ROOT/scripts/qat_phase_b7/validate_b7_gate.py" "$OUTPUT"; fi
