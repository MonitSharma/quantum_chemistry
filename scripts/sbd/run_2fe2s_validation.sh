#!/usr/bin/env bash
# Validate the RIKEN SBD tensor-product-basis eigensolver on the 2Fe-2S truth curve.
# Runs SBD and the unpenalized project product-space solver on the same S x S spaces, one
# size at a time, on one NUMA node. Optionally waits for another job (WAIT_PID_FILE) to finish.
#
# Usage (server): SBD_ROOT=/home/hclau/sbd_validation nohup bash scripts/sbd/run_2fe2s_validation.sh \
#                   > $SBD_ROOT/validation.log 2>&1 &
# Inputs are made first with make_2fe2s_sbd_inputs.py into $SBD_ROOT/inputs_2fe2s.
set -u
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
D="${SBD_ROOT:?set SBD_ROOT to the SBD toolchain directory}"
export PATH="$D/env/bin:$PATH"
X="$D/sbd/apps/chemistry_tpb_selected_basis_diagonalization/diag"
I="${INPUTS:-$D/inputs_2fe2s}"; R="${RUNS:-$D/runs_2fe2s}"; mkdir -p "$R"
PY="${PY:-/home/hclau/quantum_chemistry/.venv/bin/python}"
SA="${STAGE_A:-$REPO/results/2fe2s_product_space_campaign_20261006T034951Z/stage_A}"
NODE="${NODE:-3}"; RANKS="${RANKS:-4}"; THREADS="${THREADS:-4}"; SIZES="${SIZES:-2000 3000 7000}"
TOL="${TOL:-1.0e-6}"; BLOCK="${BLOCK:-20}"; ITER="${ITER:-50}"

if [ -n "${WAIT_PID_FILE:-}" ]; then
  echo "=== $(date -u +%FT%TZ) waiting for PID $(cat "$WAIT_PID_FILE") to finish"
  while kill -0 "$(cat "$WAIT_PID_FILE")" 2>/dev/null; do sleep 60; done
fi
echo "=== $(date -u +%FT%TZ) start; SBD commit $(git -C "$D/sbd" rev-parse HEAD); node $NODE; $RANKS ranks x $THREADS threads"
for N in $SIZES; do
  echo "=== $(date -u +%FT%TZ) SBD N=$N"
  /usr/bin/time -v numactl --cpunodebind="$NODE" --membind="$NODE" mpirun --bind-to none -np "$RANKS" \
    -x OMP_NUM_THREADS="$THREADS" "$X" --fcidump "$I/fcidump_2fe2s_no.txt" --adetfile "$I/adets_$N.txt" \
    --method 0 --block "$BLOCK" --iteration "$ITER" --tolerance "$TOL" --adet_comm_size 2 --bdet_comm_size 2 \
    --task_comm_size 1 --shuffle 0 --carryover_type 0 --rdm 0 > "$R/sbd_N$N.log" 2> "$R/sbd_N$N.time"
  grep -E "Energy =" "$R/sbd_N$N.log" | tail -1
  grep -E "Maximum resident|Elapsed \(wall" "$R/sbd_N$N.time"
  echo "=== $(date -u +%FT%TZ) project solver, unpenalized, N=$N"
  (cd "$REPO/scripts/sbd" && OMP_NUM_THREADS=$((RANKS * THREADS)) NUMBA_NUM_THREADS=$((RANKS * THREADS)) \
     numactl --cpunodebind="$NODE" --membind="$NODE" "$PY" psci_reference_2fe2s.py --stage-a "$SA" \
     --sbd-inputs "$I" --sizes "$N") 2>&1 | grep -v "^  it " | tail -2
done
echo "=== $(date -u +%FT%TZ) validation finished"
