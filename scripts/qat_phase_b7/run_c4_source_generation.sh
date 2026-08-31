#!/usr/bin/env bash
set -euo pipefail

DRY_RUN="${DRY_RUN:-1}"
PYTHON="${PYTHON:-python3}"
WORKERS="${C4_WORKERS:-18}"
RESUME="${C4_RESUME:-0}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="${C4_SOURCE_OUT:-$ROOT/results/qat_phase_b7_2fe2s/controls}"
CHECKPOINT="${C4_CHECKPOINT:-$ROOT/results/qat_phase_b7_2fe2s/server/C4_ASCI_CIPSI.source.checkpoint.json}"
ARCHIVE="$OUT/C4_ASCI_CIPSI.npz"
MANIFEST="$OUT/C4_ASCI_CIPSI.json"
FCIDUMP="$ROOT/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
INTEGRALS="$ROOT/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_rhf.npz"
EXPECTED_FCIDUMP="bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
EXPECTED_INTEGRALS="60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}" MKL_NUM_THREADS="${MKL_NUM_THREADS:-1}" OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"

case "$OUT" in "$ROOT"/*) ;; *) echo "REFUSED: source output must be inside repository" >&2; exit 2 ;; esac
case "$CHECKPOINT" in "$ROOT"/*) ;; *) echo "REFUSED: checkpoint must be inside repository" >&2; exit 2 ;; esac

if [[ -n "${C4_EXPECTED_EXECUTION_SHA:-}" ]]; then
  [[ "$(git -C "$ROOT" rev-parse HEAD)" == "$C4_EXPECTED_EXECUTION_SHA" ]] || { echo "REFUSED: execution SHA mismatch" >&2; exit 2; }
fi
[[ "$(sha256sum "$FCIDUMP" | awk '{print $1}')" == "$EXPECTED_FCIDUMP" ]] || { echo "REFUSED: FCIDUMP SHA mismatch" >&2; exit 2; }
[[ "$(sha256sum "$INTEGRALS" | awk '{print $1}')" == "$EXPECTED_INTEGRALS" ]] || { echo "REFUSED: integral NPZ SHA mismatch" >&2; exit 2; }
if [[ -e "$ARCHIVE" || -e "$MANIFEST" ]] && [[ "$RESUME" != "1" ]]; then
  echo "REFUSED: completed C4 source artifact exists; refusing overwrite" >&2; exit 2
fi
if [[ "$RESUME" == "1" && ! -f "$CHECKPOINT" ]]; then
  echo "REFUSED: explicit resume requested but checkpoint is missing" >&2; exit 2
fi
CMD=(numactl --physcpubind=0-17 --membind=0 "$PYTHON" "$ROOT/scripts/qat_phase_b7/c4_asci_cipsi.py" --workers "$WORKERS" --archive-output "$ARCHIVE" --manifest-output "$MANIFEST" --checkpoint "$CHECKPOINT")
if [[ "$RESUME" == "1" ]]; then CMD+=(--resume); fi
if [[ -n "${C4_EXPECTED_EXECUTION_SHA:-}" ]]; then CMD+=(--execution-commit "$C4_EXPECTED_EXECUTION_SHA"); fi
if [[ "$DRY_RUN" == "1" ]]; then
  echo "DRY-RUN: ${CMD[*]}"
else
  "${CMD[@]}"
  "$PYTHON" "$ROOT/scripts/qat_phase_b7/validate_c4_source.py" "$MANIFEST"
fi
