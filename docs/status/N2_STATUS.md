# N2 Status

Completed follow-up: 2026-10-05. Current replayed energies are −109.06261017679297 Eh (0.90 Å, M3000) and −108.96148285727604 Eh (3.00 Å, M2500). The 3.00 Å retained stability gate failed; no automatic M3000 escalation occurred. See the current review at `research/n2/phase2/production/FOLLOWUP_20261005_REVIEW.md` and canonical ledger. Earlier dated sections below remain historical.

> Historical status snapshot dated 2026-08-29. Its memory limits, active-job labels and blocker diagnoses do not describe the October server campaign. See [current N₂ status](../../research/n2/STATUS.md) and [refinement audit](../../research/n2/phase2/production/REFINEMENT_20261001_REVIEW.md). Preserved as historical evidence.

**Benchmark:** [QAT issue 188](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/188) — N2 / cc-pVDZ (14e, 28o) dissociation curve
**Status:** `BLOCKED_ON_PROVENANCE`
**Last updated:** 2026-08-29

---

## Headline

Two blockers, one of which invalidates the campaign if it resolves badly:

1. **The campaign documents disagree about which FCIDUMP is in use**, and one of the two
   hashes is flagged in the project's own manifest as *not* the live QAT Hamiltonian.
2. **The M ≥ 2500 memory wall is structural.** More sweeps cannot close the remaining
   0.0405 mEh, because that error is truncation error, not sweep-count error.

The nine-point deliverable is at 2 of 9 points, both unconverged.

---

## Target

| Item | Value |
|---|---|
| Geometries required | R = 0.80, 0.90, 1.00, 1.10, 1.20, 1.50, 2.00, 2.50, 3.00 Å |
| Strict target (3.00 Å) | E < −108.9614972 Eh |
| QAT classical reference | −108.9614962 Eh (HCI, Qunova Computing / RIKEN, 40 nodes Xeon 8480+) |
| QAT quantum best | −108.9612287 Eh (HI-VQE) |
| Runtime of reference | 4,844.57 s classical |

**All nine geometries have published QAT HCI and HI-VQE submissions.** The complete
geometry-indexed reference curve is maintained in `benchmarks/reference_results/N2_QAT_REFERENCE.json`.
Benchmark gaps must always be computed against the reference at the same bond length.

---

## BLOCKER: FCIDUMP provenance conflict

The archived N2 approach record states the frozen 3.00 Å FCIDUMP is:

```
5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb
```

But [`TARGET_LEDGER.json`](../../results/classical_record_campaign/TARGET_LEDGER.json) — the
source of the −108.9614972 Eh target — pins 3.00 Å to a **different** file, and
[`HAMILTONIAN_MANIFEST.json`](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json)
records the relationship explicitly:

```
id                            : n2_3-00_14e_28o
live QAT snapshot sha256      : ec6ce6eff33f73f521004a919fcbd8e2d38601fa0df44892529ce306a3862d0e
historical_frozen_hash        : 5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb
matches_historical_frozen_hash: false
```

The two most recent documents contradict each other:

| Document | Claims the campaign uses |
|---|---|
| `docs/archive/root_legacy/N2_quantum_approach.md` | `5c80d819…` (historical frozen) |
| `EXPERT_WRITEUP.md` §7 | "our `ec6ce6...` FCIDUMP" |

**The margin being fought for is 0.0405 mEh.** A regenerated or reformatted integral file can
shift a total energy by more than that. This may be benign, but it must be proven.

Corroborating signal: the header reports `ORBSYM=1,1,1,...` (all ones). N2 is D2h-symmetric,
so an all-ones orbital-symmetry line is atypical and is consistent with a regenerated file.
The existing analysis treats this purely as a symmetry-labelling quirk; it is also a
provenance signal.

### Evidence that raises the prior this is benign

The 2Fe–2S instance has the **same** live/historical split (`e95634a8…` vs `bd6ef317…`,
`matches_historical_frozen_hash: false`). Both files produce total energies around
−116.6056, agreeing to 7.5e-6 Eh — despite one recording `ecore: 0.0` and the other
`ecore: −8.9557`. That is consistent with the same physical Hamiltonian written with the core
energy folded in differently.

This does **not** settle N2. It means the likely outcome is a convention difference rather
than a wrong Hamiltonian — but the diff must still be run.

### Required audit

Reuse the parser-audit approach already validated on the c1/d2h comparison:

| Check | Requirement |
|---|---|
| `h1e` max abs difference | report |
| `g2e` max abs difference | report |
| `ecore` difference | report |
| `norb`, `nelec`, `ms2`, `orbsym` | report |
| Which hash the running job actually opened | **determine from the process, not the prose** |

Write to `results/classical_record_campaign/n2/FCIDUMP_PROVENANCE_AUDIT.json`.

---

## Results

### 3.00 Å DMRG (`hpc_record` profile)

| M | Energy (Eh) | Discarded weight | Zero-noise spread | Sweeps | Status |
|---:|---:|---:|---:|---:|---|
| 500 | −108.96035287593 | 2.627e-5 | 8.297e-7 | 30 | not converged |
| 1000 | −108.96127302957 | 4.070e-6 | 6.433e-7 | 30 | not converged |
| 2000 | in progress | — | — | — | running |
| 3000 | — | — | — | — | not started |
| 4000 | — | — | — | — | not started |

Gap of the M=1000 point to targets:

| Comparison | Gap |
|---|---:|
| vs strict target −108.9614972 | +0.2242 mEh |
| vs QAT reference −108.9614962 | +0.2232 mEh |

Strict-restart checkpoint at sweep 17: **−108.9614556595 Eh**, only **+0.0405 mEh** above the
QAT reference. Earlier strict M=2000 run reached −108.9614557 Eh (+0.0415 mEh).

### 2.00 Å DMRG

| Field | Value |
|---|---|
| Best variational energy | −108.98513296419 Eh |
| `converged` | false |
| `status` | partial |
| `final_variational_energy` | null |
| Final sweep-to-sweep delta | ~3.7e-9 Eh |
| Strict outer criterion | 1e-10 Eh |
| Sweeps | 20 (allowance exhausted) |

A valid **unconverged variational bound**, not a converged solution. No QAT submission exists
for 2.00 Å.

### Other N2 attempts

| Method | Energy (Eh) | vs QAT ref | Status |
|---|---:|---:|---|
| TrimCI explicit K=10k | −108.91872689117 | +42.769 mHa | completed, weak |
| TrimCI explicit K=50k | — | — | monotonicity failure, rejected |
| Phase-0 K1k selected CI | −108.79664095867 | +164.86 mHa | strict redial, residual 8.571e-14 |

---

## Symmetry validation — PASSED

The original acceptance idea (independently optimized c1 and d2h M=500 agreeing to 1e-9 Eh)
was found to be physically inappropriate: two finite-M optimizations can retain different MPS
states for the same Hamiltonian. Corrected audit:

| Check | Result |
|---|---|
| `h1e` max abs difference | **0.0** |
| `g2e` max abs difference | **0.0** |
| `ecore` difference | **0.0** |
| orbital symmetry metadata equal | **true** |
| Shared retained MPS, both MPOs | −108.96011691311 Eh, **zero difference** |

Independent M=500 optimizations: c1 −108.9602643468, d2h −108.9602500710 — 1.43e-5 Eh apart,
both with discarded weight ≈ 2e-5.

**Conclusion:** the c1/d2h discrepancy was finite-M optimization variance, not a parser bug.
Production label is **c1**; no D2h speedup is claimed.

---

## BLOCKER: the memory wall is structural

| Observation | Value |
|---|---|
| RSS at M=2000 | ~90 GiB |
| Node memory | 128–129 GiB |
| Safety ceiling | 120 GiB |
| Discarded weight achieved | 1e-6 … 4e-6 |
| Discarded weight required | ≤ 1e-7 |

A naive M=2500 is plausibly above the ceiling and cannot simply be launched.

**The remaining 3.00 Å error is truncation error, not sweep-count error.** More sweeps at
M=2000 cannot close a gap that originates in finite bond dimension. Supporting evidence: the
2.00 Å run burned 20 sweeps with deltas at 3.7e-9 Eh and still missed the 1e-10 Eh criterion.

### Memory levers

| Lever | Status |
|---|---|
| **SU2 spin adaptation** | **already default** (`dmrg.py:620`) — the big win over SZ is already taken |
| Disk-backed MPS / tensor storage | not attempted; cheapest next try; needs fast node-local scratch |
| MPO compression | not attempted |
| DBSS (dynamic bond dimension) | not attempted; targets a discarded weight rather than fixed M |
| Distributed / multi-node tensors | not attempted; highest effort, highest ceiling |

This is an implementation project, not a parameter change or a queue-time problem.

---

## Reproducibility gap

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

A repository-wide search finds `hpc_record` **only in the prose of that markdown file**. It
does not exist in `chemistry/validate/run_n2_curve.py`, whose `profile_settings()` defines
only `smoke`, `laptop`, `high_accuracy`, `overnight`, `overnight_deep`, and `hpc_forward` —
and `hpc_forward` stops at M=2000 with an empty reverse schedule.

**The profile that produced the authoritative N2 numbers exists only on the HPC exec clone.**
It must be committed to `development`.

---

## Quantum-assisted DMRG proposal — good design, wrong bottleneck

The proposal (use hardware for the strongly correlated valence sector near dissociation, feed
the measured 1-RDM and dominant bitstrings back as DMRG initialization) is well constructed:

- correctly refuses to let a noisy hardware energy substitute for a variational bound
- prefers dominant bitstrings + measured 1-RDM over reconstructed amplitudes
- four-tier escalation ladder (natural-orbital init → configuration-informed MPS →
  amplitude-informed seed → ordering/schedule guidance)
- properly controlled evaluation table with four falsifiable success criteria

**But it targets the wrong axis.** Of the four success criteria — fewer sweeps, faster to a
given discarded weight, lower energy at fixed M/sweeps, reduced required M — only the fourth
would matter, and it is the one a better initialization is *least* able to deliver. A superior
starting MPS changes the optimization trajectory; it does not change the truncation error
achievable at a given bond dimension.

Keep it as a CAS(6,6) methods pilot. Do not let it compete with the memory work, and do not
start it until the FCIDUMP question is resolved — a pilot on the wrong Hamiltonian inherits
the same defect.

---

## Schedule reality

| Item | Status |
|---|---|
| Geometries with deep treatment | 2 of 9 (2.00 Å, 3.00 Å) |
| Geometries converged | **0 of 9** |
| Geometries with no production treatment | 7 |

The seven remaining geometries are far less multireference than 3.00 Å and should be
substantially cheaper — measured per-sweep cost at R=0.8 Å is roughly 1/1.6 of R=3.0 Å at
equal M. But none has been run at production settings.

---

## Next steps

1. **Determine which FCIDUMP the running job actually opened** and integral-diff the two
   candidates. **Blocking.**
2. Commit the `hpc_record` profile to version control.
3. Preserve and characterise the running jobs; build a measured RSS-vs-M model so M=3000/4000
   is forecast rather than discovered by OOM.
4. Confirm truncation-limited vs sweep-limited from the sweep history.
5. Scope the memory strategy — do not launch M≥2500 blind.
6. Only then: schedule the remaining seven geometries.

**Handoff prompt:** [`docs/handoff/HPC_N2_PROVENANCE.md`](../handoff/HPC_N2_PROVENANCE.md)
