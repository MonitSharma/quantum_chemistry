# Existing-code changes required

## 1. `scripts/runners/run_fe2s2_gpu.py`

Replace the two current `sys.path.insert` calls with:

```python
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "chemistry" / "sqd"))
sys.path.insert(0, str(ROOT / "chemistry" / "reduced"))
```

The current paths resolve under `scripts/runners/chemistry/...`, not the
repository root.

Also replace hard-coded values (`shots=200`, output path, MPS settings) with CLI
arguments. Prefer MPS environment variables in the shell before Python starts.

## 2. `chemistry/reduced/run_reduced.py`

Change `sample(...)` to accept a target and use the supplied seed as a real
CUDA-Q seed on exact statevector targets:

```python
def sample(tqc, n_shots, seed=1, target="nvidia"):
    ...
    cudaq.set_target(target)
    if target != "tensornet-mps":
        cudaq.set_random_seed(seed)
    result = cudaq.sample(kernel, shots_count=n_shots)
```

The existing function currently uses `seed` only to shuffle an already sampled
histogram. For MPS, retain a recorded post-hoc permutation seed because the
backend does not guarantee reproducible random seeding.
