# N₂ 24q/28q local scaling study

> **Completed result (2026-07-27):** the fair fixed-policy comparison freezes
> 24q reps2 and 28q reps3. At the largest matched prefixes, 24q reps2 gives
> `9.104 +/- 0.643 mHa` at 5,000 shots; 28q reps3 gives
> `10.172 +/- 0.369 mHa` at 10,000 shots. Reps3 was not promoted for 24q
> because its 10.7% improvement did not win every seed and required 42.4% more
> two-qubit gates. It was promoted for 28q because it reduced mean error by
> 90.5% and won every seed. The commands below are retained for reproduction,
> not as the next campaign action.

This study diagnoses and repairs determinant-discovery collapse separately from
the ansatz tournament and from Helios submission. It never submits a quantum job.

The driver records raw support concentration, particle-valid samples, unique
joint determinants, the postselection product-space dimension, and the recovered
S-CORE support. Postselection and S-CORE energies are always reported separately.

## Recommended staged execution in WSL

Set the retained-analysis directory once:

```bash
cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge
PY=/home/monitsharma/.venv-block2/bin/python
ANALYSIS=/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z/R3p0000/gaopt_seed1234/retained_mps_analysis
OUT="$ANALYSIS/scaling_24q_28q"
```

Start with a bounded 24q diagnostic:

```bash
OMP_NUM_THREADS=8 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  "$PY" chemistry/reduced/optimize_n2_scaling.py \
  --analysis-dir "$ANALYSIS" --out-dir "$OUT/24q_stage1" \
  --sizes 24q --reps 2 3 --parameter-jitters 0 0.01 \
  --initialization-seeds 0 1 2 --sampling-seeds 1 2 3 \
  --shots 2000 5000 --score-iters 3 \
  --score-inits hf --noise 0.03
```

Then run the 28q collapse diagnosis. Larger shot counts are deliberate because
the earlier 2,000-shot result recovered only about 127 configurations:

```bash
OMP_NUM_THREADS=8 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  "$PY" chemistry/reduced/optimize_n2_scaling.py \
  --analysis-dir "$ANALYSIS" --out-dir "$OUT/28q_stage1" \
  --sizes 28q --reps 2 3 --parameter-jitters 0 0.01 \
  --initialization-seeds 0 1 2 --sampling-seeds 1 2 3 \
  --shots 2000 5000 10000 --score-iters 3 \
  --score-inits hf --noise 0.03
```

Both commands are resumable. Sample streams are cached, individual evaluations
are atomically written, and rerunning the identical command skips completed
work. `--max-new-evaluations N` can bound a session. Do not change a command's
grid while reusing its explicit output directory; use a new stage directory.

After selecting the best repetition/jitter setting, use a new output directory
and hold that circuit setting fixed while sweeping the recovery controls:

```bash
OMP_NUM_THREADS=8 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  "$PY" chemistry/reduced/optimize_n2_scaling.py \
  --analysis-dir "$ANALYSIS" --out-dir "$OUT/24q_recovery_tuning" \
  --sizes 24q --reps 3 --parameter-jitters 0.01 \
  --initialization-seeds 1 --sampling-seeds 1 2 3 \
  --shots 2000 5000 --score-iters 1 3 5 \
  --score-inits hf measured --score-caps 0 500 \
  --noise 0.03
```

The values `--reps 3 --parameter-jitters 0.01 --initialization-seeds 1` above
are placeholders. Replace them with the selected stage-one candidate; do not
select a candidate by looking at the recovery-tuning results.

## Promotion criteria

For 24q, promote a configuration only when multiple sampling seeds show:

- mean S-CORE error below 5 mHa;
- improvement over postselection under the predeclared recovery setting;
- determinant support continuing to grow with shots;
- no single bitstring dominating the sample distribution.

For 28q, first require monotonic growth in valid and recovered joint
configurations from 2,000 to 10,000 shots. If support remains nearly flat, more
shots alone are not a repair; change the circuit repetitions or perturbation
scale before considering Helios-1E.

The primary outputs are `SCALING_RESULTS.json` and `SCALING_SUMMARY.md`. Frozen
candidate parameters and pair lists are retained under `candidates/`.
