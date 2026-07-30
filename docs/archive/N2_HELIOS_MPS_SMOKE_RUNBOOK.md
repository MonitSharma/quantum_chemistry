# N2 24q/28q Helios-1E MPS smoke runbook

> **Preparation status (2026-07-27):** both dry-runs pass without creating a
> Nexus resource. No 24q/28q MPS-emulator job has been submitted. Run 24q first
> and approve 28q only after checking shot count, sector validity, runtime and
> approximation behavior. A successful 10-shot smoke establishes plumbing,
> not bond-dimension convergence or scientific accuracy.

This path is for the frozen 24q-reps2 and 28q-reps3 finalists. It uses
`MatrixProductStateSimulator`, not a dense statevector, and is deliberately
limited to ten ideal shots.

The selected configuration is:

- `precision=64`;
- `chi=256`;
- `zero_threshold=1e-12`;
- `NoErrorModel`;
- `HeliosRuntime`;
- no user seeds, because Helios-1E rejects ignored seeds.

This is an approximate calculation. A bond is truncated when it would exceed
`chi=256`, and very small values are discarded. The smoke test validates Nexus
plumbing, result tags and particle-sector behavior. Its energy must not be
reported as an exact-emulator result.

Helios-1SC predicted 47 HQC for 24q and 83 HQC for 28q at ten shots. With the
fixed 5% margin, the job guards are 49.35 and 87.15 HQC. The runner also applies
hard caps of 55 and 95 HQC.

## Safe dry runs

```bash
cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge

ANALYSIS=/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z/R3p0000/gaopt_seed1234/retained_mps_analysis

./.venv-qtm/bin/python chemistry/sqd/run_n2_finalist_mps_smoke.py \
  --analysis-dir "$ANALYSIS" --size 24q --stage dry-run

./.venv-qtm/bin/python chemistry/sqd/run_n2_finalist_mps_smoke.py \
  --analysis-dir "$ANALYSIS" --size 28q --stage dry-run
```

Dry-run compiles the exact frozen HUGR locally, validates hashes and the Nexus
schema, and creates no Nexus resource.

## Explicitly approved launch commands

Run only after reviewing the corresponding preparation JSON and explicitly
approving the spend:

```bash
./.venv-qtm/bin/python chemistry/sqd/run_n2_finalist_mps_smoke.py \
  --analysis-dir "$ANALYSIS" --size 24q --stage submit \
  --approve-submit HELIOS-1E-MPS-10 --wait

./.venv-qtm/bin/python chemistry/sqd/run_n2_finalist_mps_smoke.py \
  --analysis-dir "$ANALYSIS" --size 28q --stage submit \
  --approve-submit HELIOS-1E-MPS-10 --wait
```

Launch 24q first. Review completion, shot count and particle-sector validity
before separately approving 28q. Do not interpret either smoke energy as a
scientific comparison until bond-dimension convergence is measured.
