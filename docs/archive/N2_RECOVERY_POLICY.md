# N₂ cached recovery-policy protocol

> **Frozen outcome (2026-07-27):** tuning seeds 1-2 selected HF
> initialization, one S-CORE iteration, no cap and recovery seed 0. Locked seed
> 3 agreed with the selection. Extra iterations, measured initialization and
> the tested determinant caps degraded the result. Do not select an iteration
> after inspecting validation energy. Canonical copies are
> `../results/RECOVERY_POLICY_RESULTS.json` and
> `../results/RECOVERY_POLICY_SUMMARY.md`.

`chemistry/reduced/reprocess_n2_recovery.py` evaluates S-CORE recovery using
already cached 24q and 28q sample streams. It never builds a circuit, samples a
simulator, or submits a Nexus job.

The default statistical split is:

- sampling seeds 1 and 2: tuning;
- sampling seed 3: locked validation.

The policy grid is the Cartesian product of:

- S-CORE iterations 1, 2, 3 and 5;
- Hartree–Fock and measured-occupation initialization;
- no determinant cap, 500 joint determinants and 1,000 joint determinants;
- fixed base recovery seed 0.

One policy is selected by mean absolute energy error across both sizes and all
shot prefixes on the tuning split. That policy is then applied unchanged to the
held-out seed. Validation-set rankings are emitted only for audit and must not
be used to change the selected policy.

Run in WSL:

```bash
ANALYSIS=/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z/R3p0000/gaopt_seed1234/retained_mps_analysis
SCALING="$ANALYSIS/scaling_24q_28q"
OUT="$SCALING/recovery_policy_v1"

OMP_NUM_THREADS=8 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  /home/monitsharma/.venv-block2/bin/python \
  chemistry/reduced/reprocess_n2_recovery.py \
  --analysis-dir "$ANALYSIS" \
  --source-dirs \
    "$SCALING/24q_reps3_confirm_v2" \
    "$SCALING/28q_reps3_confirm_v2" \
  --out-dir "$OUT"
```

`RECOVERY_POLICY_RESULTS.json` contains every iteration trajectory, determinant
count, seed statistic and source-sample checksum.
`RECOVERY_POLICY_SUMMARY.md` contains the frozen policy and held-out result.

The `joint_determinants` field is the actual number of configurations passed to
`solve_fermion`. The `alpha_beta_cartesian_dimension` field is the exact product
of unique alpha and beta strings. These are deliberately reported separately;
the Cartesian envelope is not the actual joint solver dimension.
