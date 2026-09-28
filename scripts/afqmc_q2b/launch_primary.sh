#!/usr/bin/env bash
set -euo pipefail
ROOT=/home/hclau/quantum_chemistry
cd "$ROOT"
source .venv/bin/activate

OUT="$ROOT/results/afqmc_q2b_2fe2s"
mkdir -p "$OUT/equilibration/tau20"
RANKS=8
WALKERS=1024
SEEDS=(2801 2802 2803)
STEP=5
BLOCKS=800
DT=0.005
NODES=0-3
CAP_CORE_HOURS=100
EST_SEC_PER_TAU=156.13
EST_JOB_CORE_HOURS=$(python -c "print($RANKS * ($EST_SEC_PER_TAU * 20 + 120) / 3600)")
printf 'controller_pid\t%s\n' "$$" > "$OUT/equilibration/controller.pid"
printf 'started_utc\t%s\n' "$(date -u +%FT%TZ)" > "$OUT/equilibration/progress.tsv"
printf 'rank_layout\t%d ranks, 2 per NUMA node; nodes %s\n' "$RANKS" "$NODES" >> "$OUT/equilibration/progress.tsv"
printf 'estimate_core_hours_per_run\t%.3f\n' "$EST_JOB_CORE_HOURS" >> "$OUT/equilibration/progress.tsv"
printf 'cap_core_hours\t%d\n' "$CAP_CORE_HOURS" >> "$OUT/equilibration/progress.tsv"

export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 OMP_DYNAMIC=FALSE
mkdir -p "$OUT/equilibration/launches"

for K in 100 1000; do
  for SEED in "${SEEDS[@]}"; do
    LABEL="equilibration/tau20"
    RUN="$OUT/$LABEL/k${K}_w${WALKERS}_seed${SEED}_r${RANKS}"
    mkdir -p "$RUN"
    COMPLETE="$RUN/completed.json"
    if [[ -f "$COMPLETE" ]]; then
      printf 'SKIP_COMPLETE\tK=%d\tseed=%d\n' "$K" "$SEED" | tee -a "$OUT/equilibration/progress.tsv"
      continue
    fi
    if [[ -f "$RUN/estimators.h5" ]]; then
      printf 'STOP_INCOMPLETE_ESTIMATOR\tK=%d\tseed=%d\tpath=%s\n' "$K" "$SEED" "$RUN/estimators.h5" | tee -a "$OUT/equilibration/progress.tsv"
      exit 2
    fi
    USED=$(awk -F '\t' '$1=="cumulative_physical_core_hours" {v=$2} END {print v+0}' "$OUT/equilibration/progress.tsv")
    LEFT=$((6))
    PROJECTED=$(python -c "print(($USED + $LEFT * $EST_JOB_CORE_HOURS))")
    if python -c "import sys; sys.exit(0 if float(sys.argv[1]) > float(sys.argv[2]) else 1)" "$PROJECTED" "$CAP_CORE_HOURS"; then
      printf 'STOP_PROJECTED_CORE_HOURS\tprojected=%s\tcap=%d\n' "$PROJECTED" "$CAP_CORE_HOURS" | tee -a "$OUT/equilibration/progress.tsv"
      exit 3
    fi

    CMD="numactl --cpunodebind=$NODES --membind=$NODES mpiexec -np $RANKS -bind-to core -map-by numa python -u scripts/afqmc_q2b/run_q2b.py --k $K --total-walkers $WALKERS --seed $SEED --dt $DT --steps-per-block $STEP --blocks $BLOCKS --label $LABEL"
    printf '%s\n' "$CMD" > "$RUN/command.txt"
    printf 'START\t%s\tK=%d\tseed=%d\tglobal_walkers=%d\tper_rank=%d\ttau=20\n' "$(date -u +%FT%TZ)" "$K" "$SEED" "$WALKERS" "$((WALKERS / RANKS))" | tee -a "$OUT/equilibration/progress.tsv"
    export Q2_NUMA_BINDING="CPU and memory nodes $NODES; $RANKS ranks mapped by NUMA, one thread per rank"
    export Q2_EXACT_LAUNCH="$CMD; OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 OMP_DYNAMIC=FALSE"
    START=$(date +%s)
    ( eval "$CMD" ) > "$RUN/run.log" 2>&1 &
    CHILD=$!
    printf '%s\n' "$CHILD" > "$RUN/running.pid"
    python -u scripts/afqmc_q2b/monitor_q2b_memory.py --pattern scripts/afqmc_q2b/run_q2b.py --output "$RUN/memory_samples.csv" --interval 2 &
    MONITOR=$!
    trap 'kill "$CHILD" "$MONITOR" 2>/dev/null || true; wait "$CHILD" 2>/dev/null || true; wait "$MONITOR" 2>/dev/null || true; rm -f "$RUN/running.pid"; exit 130' INT TERM
    if wait "$CHILD"; then STATUS=0; else STATUS=$?; fi
    kill "$MONITOR" 2>/dev/null || true
    wait "$MONITOR" 2>/dev/null || true
    trap - INT TERM
    END=$(date +%s)
    rm -f "$RUN/running.pid"
    ELAPSED=$((END - START))
    JOB_CORE_HOURS=$(python -c "print($ELAPSED * $RANKS / 3600)")
    USED=$(awk -F '\t' '$1=="cumulative_physical_core_hours" {v=$2} END {print v+0}' "$OUT/equilibration/progress.tsv")
    TOTAL=$(python -c "print($USED + $JOB_CORE_HOURS)")
    printf 'END\t%s\tK=%d\tseed=%d\tstatus=%d\twall_seconds=%d\tjob_core_hours=%.4f\t' "$(date -u +%FT%TZ)" "$K" "$SEED" "$STATUS" "$ELAPSED" "$JOB_CORE_HOURS" | tee -a "$OUT/equilibration/progress.tsv"
    printf 'cumulative_physical_core_hours\t%.6f\n' "$TOTAL" >> "$OUT/equilibration/progress.tsv"
    if [[ "$STATUS" -ne 0 || ! -f "$COMPLETE" ]]; then
      printf 'STOP_FAILED_OR_INCOMPLETE\tK=%d\tseed=%d\n' "$K" "$SEED" | tee -a "$OUT/equilibration/progress.tsv"
      exit 4
    fi
    if python -c "import sys; sys.exit(0 if float(sys.argv[1]) >= float(sys.argv[2]) else 1)" "$TOTAL" "$CAP_CORE_HOURS"; then
      printf 'STOP_CORE_HOUR_CAP\tcumulative=%s\tcap=%d\n' "$TOTAL" "$CAP_CORE_HOURS" | tee -a "$OUT/equilibration/progress.tsv"
      exit 5
    fi
  done
done
printf 'PRIMARY_TAU20_COMPLETE\t%s\n' "$(date -u +%FT%TZ)" | tee -a "$OUT/equilibration/progress.tsv"
