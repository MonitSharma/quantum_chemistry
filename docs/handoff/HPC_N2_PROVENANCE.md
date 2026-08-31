# Handoff prompt — N2 provenance resolution and memory strategy (HPC session)

> Paste everything below the line into a chat window that has SSH access to `LHC-104-070`.

---

## Context

You have SSH access to HPC host `LHC-104-070`, account `hclau`. You are working on the
Quantum Advantage Tracker N2 / cc-pVDZ (14e, 28o) dissociation-curve benchmark.

Repository `MonitSharma/quantinuum-challenge`, branch `development` (HEAD `15b8050`).
Server checkouts:

- development mirror: `/home/hclau/quantum_chem/quantinuum-challenge-dev`
- exact-SHA execution clone: `/home/hclau/quantum_chem/quantinuum-challenge-exec`
- isolated N2 run worktree: `/home/hclau/quantum_chem/quantinuum-challenge-runs/n2-20260828-225044`
- verified Python: `/home/hclau/quantum_chem/weekend_budget_sqd/.venv/bin/python` (imports `pyblock2`)

**Deliverable:** the nine-point curve at R = 0.80, 0.90, 1.00, 1.10, 1.20, 1.50, 2.00, 2.50,
3.00 Å.

**Targets at 3.00 Å:**

```
strict target      : E < -108.9614972 Eh
QAT HCI reference  : E = -108.9614962 Eh   (Qunova Computing / RIKEN, 40 nodes Xeon 8480+)
QAT best quantum   : E = -108.9612287 Eh   (HI-VQE)
```

## Current state

| Job | PID | Node | Detail |
|---|---|---|---|
| DMRG 3.00 Å | 2146203 (earlier 1988930) | node 1, CPUs 18–35 | M=2000 in progress |
| DMRG 2.00 Å | 2114342 | node 2, CPUs 36–53 | exhausted 20-sweep allowance, `converged: false` |

Completed 3.00 Å stages under the `hpc_record` profile:

| M | Final energy (Eh) | Discarded weight | Zero-noise spread | Sweeps | Status |
|---:|---:|---:|---:|---:|---|
| 500 | -108.96035287593486 | 2.6267185e-5 | 8.2968e-7 | 30 | not converged |
| 1000 | -108.96127302956698 | 4.0699051e-6 | 6.4325e-7 | 30 | not converged |
| 2000 | in progress | — | — | — | running |
| 3000, 4000 | not started | — | — | — | pending |

M=1000 is **0.2242 mEh above** the strict target. A later sweep-17 checkpoint reached
`-108.9614556595 Eh` — **0.0405 mEh above** the QAT reference. The 2.00 Å run's best
variational energy is `-108.98513296418952 Eh` with final sweep-to-sweep deltas around
3.7e-9 Eh against a strict 1e-10 Eh outer criterion.

## Read this before doing anything else

**There is an unresolved FCIDUMP provenance conflict. Resolve it before spending another
node-hour on production DMRG.**

The archived N2 approach record states the frozen 3.00 Å FCIDUMP in use is:

```
5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb
```

But `results/classical_record_campaign/TARGET_LEDGER.json` — which is where the
`-108.9614972 Eh` target comes from — pins the 3.00 Å instance to a **different** file, and
`results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json` records the relationship explicitly:

```
id  : n2_3-00_14e_28o
live QAT snapshot sha256      : ec6ce6eff33f73f521004a919fcbd8e2d38601fa0df44892529ce306a3862d0e
historical_frozen_hash        : 5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb
matches_historical_frozen_hash: false
```

Compounding this, `results/classical_record_campaign/EXPERT_WRITEUP.md` §7 refers to
"our `ec6ce6...` FCIDUMP" — so the project's two most recent documents disagree about which
file the campaign is actually running on.

**The margin being fought for is 0.0405 mEh. A regenerated or reformatted integral file can
easily shift a total energy by more than that.** This may be entirely benign — two FCIDUMPs
can encode identical physics with different formatting or precision — but it must be proven,
not assumed.

Additional signal: the plan documents the header as `ORBSYM=1,1,1,...` (all ones). N2 is
D2h-symmetric, so an all-ones orbital-symmetry line is atypical and is consistent with a
regenerated file. The existing analysis treats this purely as a symmetry-labelling quirk. It
should also be read as a provenance signal.

## Your tasks, in strict priority order

### Task 1 — Resolve the FCIDUMP identity (blocking)

1. Locate both files on the server. Likely locations:
   - `/home/hclau/quantum_chem/weekend_budget_sqd/inputs/hamiltonians/n2_ccpvdz/n2_3-00_14e_28o.fcidump`
   - whatever path the live 3.00 Å job actually opened — get this from the job's
     `result.json`, its `run_metadata.json`, or `/proc/2146203/cmdline` and
     `ls -l /proc/2146203/fd` while it is still alive.
2. `sha256sum` both. Establish **which hash the running job is actually using.** This is the
   single most important fact to determine — the documents conflict, so trust the process,
   not the prose.
3. If they are two distinct files, diff them physically — not just byte-wise. Reuse the
   parser-audit approach already validated in this project (it was used for the c1/d2h
   comparison, where it correctly returned `h1e` / `g2e` / `ecore` differences of exactly 0.0):
   - parse both with `pyblock2` / PySCF
   - compare `h1e` max-abs difference
   - compare `g2e` max-abs difference
   - compare `ecore`
   - compare `norb`, `nelec`, `ms2`, `orbsym`
4. **Decision rule:**
   - If the integrals are numerically identical → provenance is fine. Record the audit as a
     JSON artifact, update the archived approach record to cite both hashes and explain the
     relationship, and continue.
   - If they differ at all → **the current 3.00 Å campaign is running against the wrong
     Hamiltonian.** Stop, report immediately, and do not restart production until the correct
     file is identified. Quantify how large the integral differences are so the impact on
     0.0405 mEh can be judged.

Whichever way it lands, write the result to
`results/classical_record_campaign/n2/FCIDUMP_PROVENANCE_AUDIT.json` with both hashes, both
paths, all comparison metrics, the git SHA of the audit code, and a plain-language verdict.

### Task 2 — Commit the production profile to version control

The archived N2 approach record specifies a profile named **`hpc_record`**:

```
forward M   : 500, 1000, 2000, 3000, 4000
reverse M   : 4000, 3000, 2000, 1000
stack arena : 12.0 GB
threads     : 18
ordering    : gaopt
seed        : 1234
Davidson tol: 1e-10
zero-noise  : 8 sweeps
max sweeps  : 30 per stage
NUMA        : node1, CPUs 18-35, membind node1
```

**A repository-wide search finds `hpc_record` only in the prose of that markdown file.** It
does not exist in `chemistry/validate/run_n2_curve.py`, whose `profile_settings()` defines
only `smoke`, `laptop`, `high_accuracy`, `overnight`, `overnight_deep`, and `hpc_forward` —
and `hpc_forward` stops at M=2000 with an empty reverse schedule.

The profile that produced the authoritative N2 numbers exists only on the exec clone. That is
a reproducibility hole in a campaign whose entire value is auditability.

Find the actual profile definition on the server, and commit it to `development` in
`run_n2_curve.py` (or wherever the running job reads it from) so the published numbers are
reproducible from a clean checkout.

### Task 3 — Preserve and characterise what is running

Do **not** interrupt PIDs 2146203 and 2114342. Let them reach a natural stopping point.

While they run, collect and archive for each:
- full sweep history (energy, discarded weight, wall time per sweep)
- peak RSS from the monitoring artifacts, **not** from an instantaneous `ps` snapshot
- the final `result.json` when written
- exact command line, NUMA binding, thread counts, git execution SHA

Then produce a memory-scaling model: measured RSS as a function of M for M = 500, 1000, 2000,
so the M=3000 and M=4000 requirement can be **forecast rather than discovered by OOM**.

### Task 4 — Diagnose the convergence wall honestly

The evidence says the remaining 3.00 Å error is **truncation error, not sweep-count error**:

- discarded weight is stuck at 1e-6 to 4e-6; the revised gate demands ≤ 1e-7
- the 2.00 Å run burned 20 sweeps with deltas at 3.7e-9 Eh, still short of 1e-10 Eh
- M=2000 already reaches ~90 GiB RSS on a 128–129 GiB node

**More sweeps at M=2000 cannot close a gap that originates in finite bond dimension.**
Confirm or refute this from the sweep history: if energy-vs-sweep has plateaued while
discarded weight is flat, it is truncation-limited and the schedule must reach higher M.

Also extract, if a reliable extrapolation is possible from the M = 500/1000/2000 points:
the discarded-weight-vs-energy trend and an estimate of the M required to reach ≤ 1e-7.
Report the extrapolated energy **as a separate estimate only** — never as a variational
result.

### Task 5 — Scope the memory work (do not launch it blind)

**Do not launch a naive M=2500 or M=3000 run on a single NUMA node.** It is expected to exceed
the 120 GiB safety ceiling.

One major lever is **already pulled**: `chemistry/validate/dmrg.py` defaults to `symm="SU2"`
(around line 620), the spin-adapted representation, which is the large win over `SZ`. Do not
"discover" this as a new idea.

Evaluate and cost the remaining options, in rough order of effort:

1. **Disk-backed MPS / tensor storage** — block2 supports spilling to scratch. Cheapest to
   try. Requires fast node-local scratch, not NFS.
2. **MPO compression / bond-dimension-adaptive MPO** — reduces operator memory.
3. **DBSS (dynamic bond-dimension selection)** — targets a discarded weight rather than a
   fixed M; often reaches a given accuracy at lower peak memory.
4. **Distributed / multi-node tensors** — highest effort, highest ceiling.

Deliver a short written recommendation with an estimated memory ceiling and implementation
cost for each, plus the one you would pick. **Do not implement any of them in this session
without checking back** — this is a scoping task.

### Task 6 — State the schedule reality

The deliverable is nine geometries. Two have received deep treatment, both unconverged; seven
have had no production treatment. After Tasks 1–5, give an honest estimate of what remains,
including whether the seven easier geometries can reuse a lower-M schedule (they are far less
multireference than 3.00 Å and should be much cheaper — the measured per-sweep cost at
R=0.8 Å is roughly 1/1.6 of R=3.0 Å at equal M).

## Hard constraints

- **Zero provider calls, zero emulator HQC, zero physical HQC.** Classical-only.
- **Do not interrupt the running DMRG jobs.** Do not aggressively share their NUMA resources.
  Nodes 0 and 3 may be in use by the separate 2Fe–2S workflow — check before binding anything.
- **Preserve all partial evidence.** Archive partial artifacts and document the exact failure
  before any recovery attempt. Never delete a log or scratch directory.
- A DMRG energy at finite M is a **variational upper bound**. Discarded-weight extrapolation
  is an **estimate**, not a bound — report the two separately and never conflate them.
- Do not write `converged: true` unless the full zero-noise tail satisfies the outer criterion.
  The current conservative behaviour is correct; preserve it.
- Use unique output directories. Record the exact git SHA that executed.

## Explicit non-goals for this session

- **Do not start the CAS(6,6) quantum-assisted DMRG pilot yet.** It is a reasonable methods
  experiment, but (a) it must not be built on an unverified FCIDUMP — Task 1 gates it, and
  (b) it targets the wrong bottleneck: a better initial MPS changes the optimization
  trajectory, it does not reduce the truncation error achievable at a given bond dimension,
  which is what is actually blocking 3.00 Å.
- **Do not** attempt to close the 3.00 Å gap by increasing sweep counts at M=2000.
- **Do not** touch the 2Fe–2S jobs or the 4Fe–4S workflow.

## Report back

1. **Which FCIDUMP hash the running 3.00 Å job is actually using**, and the full integral-diff
   verdict between `5c80d819…` and `ec6ce6ef…`. This is the headline.
2. Whether `hpc_record` has been recovered and committed.
3. Sweep histories, peak RSS by M, and the memory-scaling model.
4. Truncation-limited vs sweep-limited verdict, with the evidence.
5. Your recommended memory strategy with costs.
6. An honest schedule estimate for the remaining seven geometries.
7. Anything contradicting the state above — especially if the PIDs are gone, the jobs have
   finished, or the completed-stage energies differ from those listed.
