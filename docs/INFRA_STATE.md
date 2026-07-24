# Infrastructure state — certification harness and machine limits

How to run the classical suite, what the machine can actually take, and what was fixed.
Last updated 2026-07-24.

---

## 1. The machine

Measured, not assumed:

| Resource | Value (from 2026-07-23) | Previously |
|---|---|---|
| RAM | **25 GB total, ~23 GB available** | 15.5 GB / ~7 GB |
| Swap | **8 GB** | 4 GB |
| Cores | 24 logical (`nproc`) | unchanged |
| ext4 free (`/`, WSL native) | ~750 GB | unchanged |
| Windows mount | `/mnt/c`, 9p filesystem — **slow** | unchanged |

The RAM increase came from `C:\Users\monitsharma\.wslconfig`:

```ini
[wsl2]
memory=26GB
swap=8GB
```

This materially changes what fits — several ceilings recorded below were measured against the
old 15.5 GB and have been restated. Anything still marked as not fitting was re-checked
against 25 GB.

Two consequences that have already bitten us:

- **Scratch must live on ext4.** `PYSCF_TMPDIR` is set to `~/scratch/pyscf` in all runners.
  block2's DMRG scratch is *not* covered by this: it lives below each run's results directory.
  Generic runners still default to repository-local `results/` on `/mnt/c`, but the N₂ runner
  accepts `RESULTS_ROOT`. Pointing that variable into `$HOME` moves both results and block2
  scratch onto native ext4; the measured gain is in §2.1.
- **Memory ceilings in the profiles were written for a bigger box.** See §3.

---

## 2. Running the suite

Two entry points at the repo root:

- **`run_n2_overnight.sh`** — the current focus. N₂ ordering diagnostic plus depth run,
  sized for ~10 h. See `N2_CAMPAIGN.md` §5.
- **`run_certification.sh`** — the full classical suite (2Fe-2S DMRG, Anderson, N₂ curve,
  FCI). Paused; see §4.

Both take the same flags (`--preflight`, `--detach`, `--resume` where meaningful) and share
the launch and stop mechanics below.

Preflight only — checks paths, FCIDUMPs, disk, imports, and that scratch is on ext4:

```bash
wsl -e bash -lc 'cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge && bash run_certification.sh --preflight'
```

Launch detached (survives the terminal closing):

```bash
wsl -e bash -lc 'cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge && bash run_certification.sh --detach'
```

Flags: `--resume` (reuse MPS scratch and CI checkpoints), `--with-4fe4s` (opt in to the
flagship cluster, off by default), `--preflight`, `--detach`.

**Launching through `wsl -e` needs `--detach`.** A plain trailing `&` does not work:
`cd ... && nohup ... &` parses as `(cd ... && nohup ...) &`, so the whole chain is
backgrounded, `bash -lc` returns immediately, and WSL tears the session down before the job
starts. Nothing runs and no log appears.

**Stopping it needs the process group, not the parent.** `pkill -f run_certification.sh`
kills the supervisor and orphans the solvers. Because `--detach` uses `setsid`, the child is
a process-group leader, so negate the pid:

```bash
wsl -e bash -lc 'kill -TERM -<pid>'
```

The pid is printed at launch and written to `.suite.pid`.

Each stage is isolated: failure or non-convergence is recorded and the suite continues, so
the run always reaches the gate table. Results go to `results/certification_<UTC>/` with
per-stage logs, `run_metadata.json` (commit, branch, dirty flag, host, settings), and
`certification_gates.json`.

### 2.1 Measured N₂ speedup from native WSL result/scratch storage

The 2026-07-24 gaopt/M=1000 follow-up kept the Git checkout and FCIDUMP on `/mnt/c` but moved
the expensive run tree to ext4:

```bash
cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge
weekend_root="$HOME/n2-weekend/gaopt_m1000_s24_$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$weekend_root"
export RESULTS_ROOT="$weekend_root"
MAX_SWEEPS=24 bash run_n2_gaopt_depth.sh --preflight
MAX_SWEEPS=24 bash run_n2_gaopt_depth.sh --detach
```

This works because `run_n2_curve.py` creates block2 scratch below `RESULTS_ROOT`. The FCIDUMP
is a small initial read; repeated solver I/O no longer crosses WSL's `/mnt/c` 9p bridge.

| Run | completed sweeps | storage | wall time | average used cores | peak RSS |
|---|---:|---|---:|---:|---:|
| gaopt, 12-sweep cap | 36 | `/mnt/c` | 15,800 s | 1.87 | 21.57 GB |
| gaopt, 24-sweep cap | 68 | WSL ext4 | 7,971 s | 7.42 | 20.40 GB |

The workloads are not identical, so this is not a controlled filesystem microbenchmark.
Even so, the ext4 run completed 1.89× as many sweeps in 0.50× the wall time: about **3.7×
aggregate sweep throughput**. The CPU-time/wall-time ratio shows the mechanism—eight block2
threads remained busy instead of waiting on 9p I/O.

For future block2 work:

- keep `RESULTS_ROOT`, solver scratch and large checkpoints under `$HOME` or another WSL ext4
  path;
- keep `THREADS=8` and BLAS threads pinned to one;
- prevent Windows sleep while the detached process runs;
- copy only compact JSON, CSV, NPY, NPZ and logs back to the repository;
- never commit scratch/MPS trees.

---

## 3. Profile ceilings — what will not fit

| Runner | Profile | Stack GB | Verdict at 25 GB |
|---|---|---|---|
| `run_dmrg_benchmarks.py` | `laptop`, all instances | 10 | fits to ~M=1500; M=4000 still out of reach |
| `run_n2_curve.py` | `laptop` | 8 | fits |
| `run_n2_curve.py` | `overnight`, M≤1000 | 12 | fits; 20.40 GB RSS measured at R=3.0 |
| `run_n2_curve.py` | `overnight_deep`, M≤1500 | 12 | **does not fit** at R=3.0 |
| `run_n2_curve.py` | `high_accuracy`, M≤2000 | 16 | **does not fit** at R=3.0 |

Measured during the 2026-07-23 2Fe-2S run (20 orbitals): RSS 4.46 → 6.59 → 7.20 → 8.25 GB
across a few minutes at M = 1000. Memory tracks roughly M², which projects to:

| M | projected RSS (20 orbitals) | fits in 25 GB? |
|---|---|---|
| 1000 | 8.3 GB (measured) | yes |
| 1500 | ~19 GB | yes, tight |
| 2000 | ~33 GB | no |
| 4000 | ~130 GB | no |

N₂ has 28 orbitals rather than 20. M=1000 is now measured at 20.40 GB RSS for R=3.0.
Using the observed M² trend only as a capacity estimate gives roughly 45.9 GB at M=1500 and
81.6 GB at M=2000. Those profiles are not viable under the 26 GiB WSL cap. Do not interpret
the nominal stack allocation as total process memory.

Timing from the same run, 2Fe-2S at 8 threads: M = 500 took 89 s/sweep (20 sweeps, 31 min);
the first M = 1000 sweep took 313 s, a 3.5× ratio per doubling. Extrapolated, the full
500→4000 forward schedule plus the reverse schedule is roughly **3 days for that one stage**.
The reverse schedule runs a full `maximum_sweeps` at *each* reverse bond dimension
(`dmrg.py:903`), which is where most of that goes.

---

## 4. Why the [2Fe-2S] track is paused

Three findings from the 2026-07-23 run. **The first is now partly relieved by the RAM
increase; the other two stand unchanged and are the real blockers.**

1. **Memory — partly relieved.** At 15.5 GB the M = 500→4000 schedule would have been
   OOM-killed around M = 2000. At 25 GB, M = 1500 now fits (~19 GB projected). M = 2000
   (~33 GB) and M = 4000 (~130 GB) remain out of reach, so the shipped schedule still cannot
   complete — but a re-scoped M ≤ 1500 run is now viable where it previously was not.
2. **Runtime — unchanged, and no longer fixable by throwing cores at it.** ~3 days for stage 1
   alone at 8 threads. More RAM does not make sweeps faster, and *neither do more threads* —
   see §7. Only 8 of 24 cores are used because using more is measurably not better.
3. **Structural — unchanged.** The reverse schedule, the DW extrapolation, *and* the
   observables are all gated on `forward_converged`, which requires the final forward stage
   to reach `converged` — DE < 1e−8 sustained over 3 sweeps (`dmrg.py:875-936`). At M = 500
   the energy was still oscillating at ~1e−6 after 19 sweeps and burned the full 20-sweep
   cap. If the top stage also caps out, the run yields no extrapolation and no observables
   after days of compute.

None of these is a code defect. They are the `laptop` profile being sized for a different
machine. Re-scoping 2Fe-2S to M ≤ 1500 with more threads is the open remedy, not yet applied.

---

## 5. Fixes applied 2026-07-23

In `run_2fe2s_fci.py`:

- **The Davidson checkpoint callback now actually fires.** PySCF's FCI solvers never read a
  `solver.callback` attribute — `direct_spin1.py` and `direct_spin0.py` contain no reference
  to `callback`. The hook only reaches `lib.davidson1` when forwarded through
  `kernel(**kwargs)`. Passing `callback=` to `solver.kernel(...)` was the fix.
- **Correct locals key.** `lib.davidson1` calls back from two sites; `x0` is a 2-D
  `(nroots, ndet)` array at the in-loop site and a list at the later one. There is no `civec`
  or `ci0` in its locals. Index it, never truth-test it.
- **Atomic checkpoint writes on ext4.** `np.save` truncates in place, so an interrupt left a
  corrupt file — precisely the case checkpointing exists for. Now temp file + `os.replace`,
  written under `$PYSCF_TMPDIR/<stem>_ckpt/`. Added `--checkpoint-min-interval-s`
  (default 120): a 1.9 GB vector written every Davidson cycle was ~1 TB of I/O at
  `max_cycle 500`.
- **Thread variables.** `OMP_NUM_THREADS` follows `--threads`; the BLAS variables use
  `setdefault` so a deliberate `MKL_NUM_THREADS=1` from the shell survives instead of being
  overwritten to 8 and oversubscribing 8×8.

In `certify_fci.sh`: warm-start now searches the checkpoint and analysis paths and picks the
**newest by mtime**, so an interrupted run's checkpoint beats an older completed vector.
`MAX_MEMORY_MB` default 12000 → 7000 (12 GB exceeded free RAM). Stale `git_tag` v1 → v2.

In `certify_dmrg.sh`: `|| echo` guards on stages 1–3, so a non-converged stage (exit 1) no
longer aborts the whole suite via `set -e`.

Added `.gitattributes` pinning `*.sh` and `*.py` to LF. `core.autocrlf=true` would otherwise
rewrite the scripts to CRLF on the next checkout and WSL bash would fail with
`$'\r': command not found`.

Verification: the FCI fixes were tested end-to-end on an H8/STO-3G system — 26 checkpoints
written, energy matching stock PySCF to 1.1e−11, checkpoint↔final vector overlap
1.000000000000, and a warm start from the checkpoint into `direct_spin0` reproducing the
identical energy.

---

## 7. Threads do not help — do not re-litigate this

Measured 2026-07-23 with `chemistry/validate/calibrate_threads.sh`, N₂ at R = 3.0 Å, 24 cores
available, BLAS pinned to 1 thread:

| Threads | s/sweep @ M=250 | speedup | s/sweep @ M=500 | speedup | efficiency |
|---|---|---|---|---|---|
| 8 | 86.6 | 1.00× | 242.0 | 1.00× | 100% |
| 16 | 81.9 | 1.06× | 257.4 | **0.94×** | 47–53% |
| 24 | 80.9 | 1.07× | 251.8 | **0.96×** | 32–36% |

At M = 500 — the regime that dominates production cost — 16 and 24 threads are **slower than
8**. block2's OpenMP does not scale on a 28-orbital problem at these bond dimensions; there is
not enough work per renormalized-operator block, and memory bandwidth saturates.

**Use `THREADS=8`.** The runner warns if you set anything else. This closes off what looked
like the biggest lever on wall time: the only remaining ways to shorten a run are fewer
sweeps, fewer bond dimensions, fewer geometries, or splitting across nights.

Untested variant, if someone wants to revisit: letting MKL thread the dense linear algebra
(`MKL_NUM_THREADS > 1`) instead of block2's own OpenMP. Every runner currently pins BLAS to 1
to prevent oversubscription, so this has never been measured. Each configuration costs ~28 min
to test.

### Per-sweep cost is geometry-dependent

| Geometry | M=250 | M=500 | ratio per doubling |
|---|---|---|---|
| R = 0.8 Å | 53.9 s | 207.0 s | 3.84× |
| R = 3.0 Å | 86.6 s | 242.0 s | 2.79× |

R = 3.0 Å costs ~1.6× more per sweep at M = 250 than R = 0.8 Å. The stretched geometry is
strongly multireference, so Davidson does more work per sweep. Any estimate built from
equilibrium-geometry timings will be optimistic for the dissociated end of the curve — which
is exactly where the interesting physics is. Size overnight runs from geometry-matched
numbers.

---

## 6. Excluded from the automated suite

The SQD/Helios track (`chemistry/sqd/`) is deliberately not in `run_certification.sh`. Every
file there touches Nexus credentials and needs the separate `requirements-qtm.txt`
Guppy/HUGR environment; including it would mean an unattended overnight run blocking on an
auth prompt. Run it separately after `scripts/check_environment.py` passes.
