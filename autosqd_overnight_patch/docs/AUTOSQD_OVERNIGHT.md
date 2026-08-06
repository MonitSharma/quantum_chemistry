# AutoSQD overnight CUDA-Q validation

This patch is additive and local-only. It does not call Quantinuum Nexus.

## Why this structure

1. CUDA-Q builds each circuit state and produces one immutable maximum-shot pool.
2. Every policy consumes nested prefixes from exactly the same cached pools.
3. S-CORE and the projected solver are evaluated after each action.
4. The LLM-editable surface is restricted to:
   - circuit choice,
   - shot chunk choice,
   - recovery settings,
   - stopping.
5. Reference energy is used only in the final summary, never exposed to the policy.

## Apply

Copy the patch directory into the repository root, preserving paths.

## Environment check

```bash
cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge
git checkout codex/budget-sqd-2fe2s-final-validation
git checkout -b autosqd-local-overnight

.venv-qtm/bin/python - <<'PY'
import cudaq
print("CUDA-Q:", getattr(cudaq, "__version__", "unknown"))
print("GPUs:", cudaq.num_available_gpus())
print("Has nvidia:", cudaq.has_target("nvidia"))
print("Has MPS:", cudaq.has_target("tensornet-mps"))
PY
```

## Five-minute smoke test

```bash
PYTHONUNBUFFERED=1 .venv-qtm/bin/python \
  scripts/runners/run_autosqd_overnight.py \
  --analysis-dir analysis/retained_mps_analysis \
  --sizes 16q \
  --variants S D1 \
  --seeds 11 \
  --max-shots-per-candidate 128 \
  --shot-budgets 128 \
  --chunk 32 \
  --noise 0.03 \
  --target nvidia \
  --policies equal experiment \
  --out-dir results/autosqd_smoke
```

Required smoke gates:

- both cache `.npy` files exist;
- every run has `events.jsonl` and `summary.json`;
- no NaN energy is written;
- `shots_consumed <= shot_budget`;
- the experiment policy tries both candidates before early stopping.

## Overnight launch

```bash
bash scripts/runners/run_autosqd_overnight.sh
tail -f logs/autosqd_overnight.log
```

## Optional 28-qubit continuation

Use cache-only first:

```bash
PYTHONUNBUFFERED=1 .venv-qtm/bin/python \
  scripts/runners/run_autosqd_overnight.py \
  --analysis-dir analysis/retained_mps_analysis \
  --sizes 28q \
  --variants S D1 D2 Truncated-LUCJ Spanning-Ansatz \
  --seeds 11 \
  --max-shots-per-candidate 2048 \
  --target nvidia \
  --cache-only \
  --out-dir results/autosqd_overnight_28q
```

Then replay without touching the GPU:

```bash
PYTHONUNBUFFERED=1 .venv-qtm/bin/python \
  scripts/runners/run_autosqd_overnight.py \
  --analysis-dir analysis/retained_mps_analysis \
  --sizes 28q \
  --variants S D1 D2 Truncated-LUCJ Spanning-Ansatz \
  --seeds 11 \
  --shot-budgets 512 1024 2048 \
  --chunk 64 \
  --noise 0.0 0.03 \
  --target nvidia \
  --replay-only \
  --out-dir results/autosqd_overnight_28q
```

## Optional 40-qubit Fe-S feasibility check

Do not use the N2 controller result as evidence for Fe-S yet. First repair the
existing `scripts/runners/run_fe2s2_gpu.py` root path and make its shot count,
output directory, bond dimension, and cutoffs CLI parameters. Run independent
MPS convergence caches at bond dimensions 64, 128, and 256. Do not treat bond
dimension as a deployable policy action; it is a simulator-accuracy audit.

Suggested shell settings:

```bash
export CUDAQ_MPS_MAX_BOND=128
export CUDAQ_MPS_ABS_CUTOFF=1e-8
export CUDAQ_MPS_RELATIVE_CUTOFF=1e-8
export CUDA_VISIBLE_DEVICES=0
```

## Morning acceptance criteria

The experiment is useful only if all are true:

1. Cached pools are immutable and hash recorded.
2. Equal, novelty, and editable policies use identical pools.
3. No policy receives `e_fci` or error-to-reference as an input.
4. At least two seeds complete.
5. At equal budget, policy rankings are not determined by one seed only.
6. The editable policy either improves median best error or reaches the equal
   baseline's energy with fewer shots.
7. Event logs explain every circuit choice, recovery cap, and stop decision.

A failed improvement is still informative: it says the action space or online
diagnostics are not yet sufficient, before any hardware budget is spent.
