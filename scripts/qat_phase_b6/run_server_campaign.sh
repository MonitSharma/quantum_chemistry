#!/usr/bin/env bash
set -euo pipefail

# Frozen Stage-B dispatcher. Single-stage and dry-run by default.
DRY_RUN="${DRY_RUN:-1}"
STAGE="${STAGE:-S0}"
MODE="${MODE:-single-large-job}"
PYTHON="${PYTHON:-python3}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="${QAT_B6_OUT:-$ROOT/results/qat_phase_b6_2fe2s/server}"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}"
export MKL_NUM_THREADS="${MKL_NUM_THREADS:-1}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"
run() { if [[ "$DRY_RUN" == "1" ]]; then echo "DRY-RUN: $*"; else "$@"; fi; }
require_gate() { local gate="$OUT/gates/$1"; [[ -f "$gate" ]] || { echo "REFUSED: missing prerequisite gate $gate" >&2; exit 2; }; "$PYTHON" "$ROOT/scripts/qat_phase_b6/validate_server_gate.py" gate "$gate"; }
if [[ "$MODE" == "single-large-job" ]]; then workers=(--workers 72); NUMA=(numactl --interleave=all)
elif [[ "$MODE" == "independent" ]]; then workers=(--workers 18); NUMA=(numactl --physcpubind=0-17 --membind=0)
else echo "REFUSED: MODE must be independent or single-large-job" >&2; exit 2; fi
echo "Stage=$STAGE DRY_RUN=$DRY_RUN MODE=$MODE"
case "$STAGE" in
  S0)
    run "${NUMA[@]}" "$PYTHON" "$ROOT/scripts/qat_phase_b5/run_incremental_higher_rank_recovery.py" "${workers[@]}" --samples "$ROOT/results/qat_phase_b5_2fe2s/local_sampling/dice_guided_training_path_high_angle_screen_v2.npz" --candidate dice_path_G128_L2_A0.2 --anchor-size 500 --batch-size 1000 --coefficient-core 1000 --method EN_TOP_B --target-size 5000 --checkpoint "$OUT/s0_g128_k5000.checkpoint.json" --output "$OUT/s0_g128_k5000.json"
    if [[ "$DRY_RUN" != "1" ]]; then "$PYTHON" "$ROOT/scripts/qat_phase_b6/validate_server_gate.py" s0 "$OUT/s0_g128_k5000.json"; fi ;;
  S1_K10000)
    require_gate S0_PASS.json
    run "${NUMA[@]}" "$PYTHON" "$ROOT/scripts/qat_phase_b5/run_incremental_higher_rank_recovery.py" "${workers[@]}" --samples "$ROOT/results/qat_phase_b5_2fe2s/local_sampling/dice_guided_training_path_high_angle_screen_v2.npz" --candidate dice_path_G128_L2_A0.2 --anchor-size 500 --batch-size 1000 --coefficient-core 1000 --method EN_TOP_B --target-size 10000 --checkpoint "$OUT/s1_g128_k10000.checkpoint.json" --output "$OUT/s1_g128_k10000.json"
    if [[ "$DRY_RUN" != "1" ]]; then "$PYTHON" "$ROOT/scripts/qat_phase_b6/validate_server_gate.py" promotion "$OUT/s1_g128_k10000.json" S1_K10000_GO.json; fi ;;
  S1_K25000)
    require_gate S1_K10000_GO.json
    run "${NUMA[@]}" "$PYTHON" "$ROOT/scripts/qat_phase_b5/run_incremental_higher_rank_recovery.py" "${workers[@]}" --samples "$ROOT/results/qat_phase_b5_2fe2s/local_sampling/dice_guided_training_path_high_angle_screen_v2.npz" --candidate dice_path_G128_L2_A0.2 --anchor-size 500 --batch-size 1000 --coefficient-core 1000 --method EN_TOP_B --target-size 25000 --max-iterations 25 --extend-from "$OUT/s1_g128_k10000.checkpoint.json" --checkpoint "$OUT/s1_g128_k25000.checkpoint.json" --output "$OUT/s1_g128_k25000.json"
    if [[ "$DRY_RUN" != "1" ]]; then "$PYTHON" "$ROOT/scripts/qat_phase_b6/validate_server_gate.py" promotion "$OUT/s1_g128_k25000.json" S1_K25000_GO.json; fi ;;
  S1_K50000)
    require_gate S1_K25000_GO.json
    run "${NUMA[@]}" "$PYTHON" "$ROOT/scripts/qat_phase_b5/run_incremental_higher_rank_recovery.py" "${workers[@]}" --samples "$ROOT/results/qat_phase_b5_2fe2s/local_sampling/dice_guided_training_path_high_angle_screen_v2.npz" --candidate dice_path_G128_L2_A0.2 --anchor-size 500 --batch-size 1000 --coefficient-core 1000 --method EN_TOP_B --target-size 50000 --checkpoint "$OUT/s1_g128_k50000.checkpoint.json" --output "$OUT/s1_g128_k50000.json" ;;
  S2_PROPOSALS)
    require_gate S1_K10000_GO.json
    run "$PYTHON" "$ROOT/scripts/qat_phase_b6/run_dice_compression_study.py" --generator-counts 48 64 --shots 5000 --max-states 2000000 --output "$OUT/compressed_G48_G64_proposals.json" ;;
  S2_G48|S2_G64)
    require_gate S2_PROPOSALS_GO.json
    compressed_candidate="dice_path_${STAGE#S2_}_L2_A0.2"; compressed_archive="$OUT/compressed_G48_G64_proposals.npz"
    [[ -f "$compressed_archive" ]] || { echo "REFUSED: missing regenerated compressed archive" >&2; exit 2; }
    run "${NUMA[@]}" "$PYTHON" "$ROOT/scripts/qat_phase_b5/run_incremental_higher_rank_recovery.py" "${workers[@]}" --samples "$compressed_archive" --candidate "$compressed_candidate" --anchor-size 100 --batch-size 500 --coefficient-core 100 --method EN_TOP_B --target-size 25000 --checkpoint "$OUT/${compressed_candidate}.checkpoint.json" --output "$OUT/${compressed_candidate}.json" ;;
  S3_CONTROLS|S4_DMRG) echo "REFUSED: $STAGE is declared future scope; no executable command is frozen in this correction." >&2; exit 2 ;;
  *) echo "REFUSED: unknown STAGE=$STAGE" >&2; exit 2 ;;
esac
