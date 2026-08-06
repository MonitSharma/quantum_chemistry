# AutoSQD overnight campaign

The campaign in `scripts/runners/run_autosqd_overnight.py` first builds one
maximum-shot CUDA-Q pool for each N2 candidate and seed. It then replays fixed
prefixes through equal allocation, novelty allocation, and the editable policy
in `chemistry/auto_sqd/experiment.py`.

Run a small smoke test from WSL:

```bash
PYTHONUNBUFFERED=1 .venv-qtm/bin/python \
  scripts/runners/run_autosqd_overnight.py \
  --analysis-dir analysis/retained_mps_analysis \
  --sizes 16q --variants S D1 --seeds 11 \
  --max-shots-per-candidate 128 --shot-budgets 128 \
  --chunk 32 --noise 0.03 --target nvidia \
  --policies equal experiment --out-dir results/autosqd_smoke
```

Use `--cache-only` to generate pools without replay and `--replay-only` to
reuse existing pools. Policy code sees only deployment-safe diagnostics; the
reference energy is used only in the final summaries.
