# Infrastructure state — certification harness and machine limits

How to run the classical suite, what the machine can actually take, and what was fixed.
Last updated 2026-07-23.

---

## 1. The machine

Measured, not assumed:

| Resource | Value |
|---|---|
| RAM | 15.5 GB total, ~7 GB typically available |
| Swap | 4 GB |
| Cores | 24 logical (`nproc`) |
| ext4 free (`/`, WSL native) | ~750 GB |
| Windows mount | `/mnt/c`, 9p filesystem — **slow** |

Two consequences that have already bitten us:

- **Scratch must live on ext4.** `PYSCF_TMPDIR` is set to `~/scratch/pyscf` in all runners.
  block2's DMRG scratch is *not* covered by this — `run_dmrg_benchmarks.py` hardcodes
  `scratch = run_dir / "scratch"`, which lands under `results/` on `/mnt/c`. Known, unfixed,
  costs throughput on the DMRG stages.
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

---

## 3. Profile ceilings — what will not fit

| Runner | Profile | Stack GB | Verdict |
|---|---|---|---|
| `run_dmrg_benchmarks.py` | `laptop`, all instances | 10 | tight; 2Fe-2S OOMs before M=4000 |
| `run_n2_curve.py` | `laptop` | 8 | fits |
| `run_n2_curve.py` | `high_accuracy` | 16 | **exceeds 15.5 GB RAM — will not run** |

Measured during the 2026-07-23 2Fe-2S run: RSS 4.46 → 6.59 → 7.20 → 8.25 GB across a few
minutes at M = 1000, VSZ 18.9 GB against 15.5 GB physical. Memory tracks roughly M², so
M = 2000 projects to ~30 GB. Reaching M = 2000 on this box requires a custom profile with a
reduced stack, not the shipped `high_accuracy`.

Timing from the same run, 2Fe-2S at 8 threads: M = 500 took 89 s/sweep (20 sweeps, 31 min);
the first M = 1000 sweep took 313 s, a 3.5× ratio per doubling. Extrapolated, the full
500→4000 forward schedule plus the reverse schedule is roughly **3 days for that one stage**.
The reverse schedule runs a full `maximum_sweeps` at *each* reverse bond dimension
(`dmrg.py:903`), which is where most of that goes.

---

## 4. Why the [2Fe-2S] track is paused

Three findings from the 2026-07-23 run, in order of severity:

1. **Memory.** The M = 500→4000 schedule cannot fit in 15.5 GB. It would be OOM-killed
   around M = 2000.
2. **Runtime.** ~3 days for stage 1 alone, before Anderson, N₂, or FCI.
3. **Structural.** The reverse schedule, the DW extrapolation, *and* the observables are all
   gated on `forward_converged`, which requires the final M = 4000 stage to reach
   `converged` — DE < 1e−8 sustained over 3 sweeps (`dmrg.py:875-936`). At M = 500 the energy
   was still oscillating at ~1e−6 after 19 sweeps and burned the full 20-sweep cap. If
   M = 4000 also caps out, the run yields no extrapolation and no observables after days of
   compute.

None of these is a code defect. They are the `laptop` profile being sized for a larger
machine. Re-scoping 2Fe-2S to M ≤ 2000 with a ~6 GB stack and fewer warm-up sweeps is the
open remedy, not yet applied.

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

## 6. Excluded from the automated suite

The SQD/Helios track (`chemistry/sqd/`) is deliberately not in `run_certification.sh`. Every
file there touches Nexus credentials and needs the separate `requirements-qtm.txt`
Guppy/HUGR environment; including it would mean an unattended overnight run blocking on an
auth prompt. Run it separately after `scripts/check_environment.py` passes.
