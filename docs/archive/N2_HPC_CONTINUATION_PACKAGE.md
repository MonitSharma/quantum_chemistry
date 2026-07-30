# N2 fresh HPC forward package

## Why this is not a workstation task

The canonical R=3.0 Angstrom gaopt M=1000 runs measured
20.40-23.12 decimal GB (19.00-21.53 GiB) under the 25 GiB WSL memory
limit. An M-squared capacity estimate projects about 45.9 GB (42.7 GiB) at
M=1500 and 81.6 GB (76.0 GiB) at M=2000. Those projections are sizing
estimates, not measured HPC requirements, but both exceed this WSL machine.

The saved M=1000 energy `-108.961272389335 Ha` remains a valid variational
bound, but its strict stable-sweep convergence gate is false. No extrapolated
value is certified.

The HPC target is one **fresh, independent, forward-only** R=3.0 calculation
on a node with at least 128 GiB RAM and Linux-local or parallel scratch. It is
not a continuation from the laptop M=1000 MPS: the longer schedule has a
different configuration hash, so the runner deliberately starts a new state.

## Frozen scientific input

- Hamiltonian: tracker N2 cc-pVDZ CAS(14e,28o), R=3.0 Angstrom.
- Required FCIDUMP SHA-256:
  `5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb`.
- Ordering: `gaopt`.
- Seed: `1234`.
- Forward bond dimensions: 250, 500, 1000, 1500, 2000.
- Reverse/extrapolation schedule: none.
- Strict energy gate: three consecutive changes at or below `1e-8 Ha`.
- Maximum sweeps per stage: 30.
- Promotion memory gate: checkpoint and stop before the next bond dimension
  when measured peak RSS has reached 110 GiB.

`run_n2_curve.py --profile hpc_forward` encodes the forward schedule and a
32 GB block2 stack allocation. The 128 GiB node envelope includes the block2
stack, native tensor allocations, Python/OS overhead and safety margin.

## Exact dirty-worktree source handoff

The required HPC implementation is not represented by the repository's current
base commit alone. It is frozen without committing user changes by
`results/goal_execution/HPC_HANDOFF_SOURCE_MANIFEST.json`. Before launching,
copy the listed files from this workspace to the compute checkout and verify
every SHA-256 in that manifest. A clean checkout without that overlay does not
contain the `hpc_forward` profile or the inter-stage RSS gate.

The environment used to validate the handoff interface was Python 3.11.13,
block2 0.5.3, NumPy 2.4.6 and psutil 7.2.2. Use an equivalently controlled
environment on HPC and archive `pip freeze` with the run. The source manifest,
not the dirty Git status, is the executable identity for this handoff.

## Exact command

Set `RUN_ROOT` once. Re-running the same command with the same root,
configuration and intact scratch tree resumes an interrupted HPC run. Changing
the root starts another independent run.

```bash
set -euo pipefail

REPO=/path/to/quantinuum-challenge-with-handoff-overlay
FCIDUMPS=/path/to/quantum-advantage-tracker/data/variational-problems/hamiltonians/n2_ccpvdz
PYTHON=/path/to/pinned-block2-venv/bin/python
RUN_ROOT=${RUN_ROOT:-/scratch/$USER/n2_r3_gaopt_hpc_forward_v1}

cd "$REPO"
test "$(sha256sum "$FCIDUMPS/n2_3-00_14e_28o.fcidump" | cut -d' ' -f1)" = \
  "5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb"
"$PYTHON" - <<'PY'
import hashlib
import json
from pathlib import Path

manifest = json.loads(
    Path("results/goal_execution/HPC_HANDOFF_SOURCE_MANIFEST.json").read_text()
)
for item in manifest["files"]:
    path = Path(item["path"])
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != item["sha256"]:
        raise SystemExit(f"source hash mismatch: {path}: {actual}")
print("HPC handoff source hashes verified")
PY
mkdir -p "$RUN_ROOT"

env OMP_NUM_THREADS=8 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  "$PYTHON" chemistry/validate/run_n2_curve.py \
    --fcidump-dir "$FCIDUMPS" \
    --results-dir "$RUN_ROOT" \
    --bonds 3.0 \
    --profile hpc_forward \
    --orderings gaopt \
    --seeds 1234 \
    --threads 8 \
    --min-sweeps 6 \
    --max-sweeps 30 \
    --energy-tol 1e-8 \
    --davidson-tol 1e-9 \
    --max-rss-before-next-bond-gib 110 \
    --compute-observables

"$PYTHON" chemistry/validate/summarize_n2.py "$RUN_ROOT"
```

Do not add `--force`. The checkpoint, scratch directory, Hamiltonian and
complete configuration hash must all match for same-run resumption. If scratch
is lost, preserve the JSON as historical evidence and start a new `RUN_ROOT`;
do not call that a resume.

## Enforced stop and reporting rules

- The runner samples process-tree RSS and checks the 110 GiB threshold before
  every subsequent forward bond-dimension stage. If the threshold is reached
  after M=1500, it saves a partial checkpoint and does not begin M=2000.
- Apply a scheduler memory limit as an independent hard boundary. The
  in-process gate cannot protect against an abrupt allocation spike within a
  stage.
- Stop if the FCIDUMP hash, electron/orbital count or spin is inconsistent.
- Label every stage that misses the stable-sweep gate as non-converged.
- Report measured M=1500/M=2000 energies as variational bounds.
- Do not report a discarded-weight extrapolation from this forward-only run.
- If M=2000 still fails, preserve the checkpoint and report final energy and
  sweep deltas; do not turn a resource limit into a convergence claim.

Archive `result.json`, `n2_dissociation_curve_v2.json`, the intact scratch
tree or an explicit statement that it was intentionally omitted, sweep
histories, resource usage, 1-RDM, natural occupations, `pip freeze`, scheduler
stdout/stderr, the source manifest and the exact command.
