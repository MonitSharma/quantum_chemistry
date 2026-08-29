# 2Fe–2S Validation Findings

**Date:** 2026-08-29
**Run:** `/home/hclau/quantum_chem/quantinuum-challenge-runs/2fe2s-20260828-225117`
**Host:** `LHC-104-070`
**Status:** `STRONG_RESULT_PENDING_CERTIFICATION`

---

## Bottom line

The extended PySCF `direct_spin1` calculation reached its 1000-cycle limit at:

```text
E = -116.60560902656542 Eh
```

That is **0.184 mEh below** the public QAT HCI reference of `-116.605425 Eh`.

The result is **not yet independently certified**, because the CI vector required for
verification was never written to disk. The energy claim itself is sound — a PySCF Davidson
iterate is a Ritz value and therefore a rigorous variational upper bound — but it cannot be
*independently reproduced* from preserved artifacts, which a record claim requires.

**This is a lost audit trail, not a lost result.** Fix cost: one launch flag, ~8 hours.

---

## FCI evidence

| Check | Observation | Outcome |
|---|---|---|
| Solver | PySCF `direct_spin1` | `MS2=0` space; not automatically pure singlet |
| Stopping condition | 1000-cycle limit | `converged: false` |
| Reported energy | `-116.60560902656542 Eh` | **below QAT reference** |
| Reported `S^2` | `0.00012881776784338724` | above the planned `1e-4` gate |
| Reported multiplicity | `1.0002576023562` | near-singlet |
| CI checkpoints written | `0` | **BLOCKING** |
| Referenced vector | `.../scratch/fci_extended/result_ckpt/ci_vector.npy` | **absent** |
| Rayleigh quotient | not independently recomputed | **BLOCKING** |
| Residual | not independently recomputed | **BLOCKING** |

---

## Root cause of the missing vector

At [`chemistry/validate/run_2fe2s_fci.py:524`](chemistry/validate/run_2fe2s_fci.py):

```python
checkpoint_callback = (
    davidson_checkpoint_callback if args.save_ci_vector else None
)
```

Both the periodic checkpoint **and** the final vector save (line 617) are gated on
`--save-ci-vector`. **The run was launched without that flag.** The vector existed in memory
at the end — `solver.spin_square(civec, ...)` was computed from it — it was simply never
persisted.

**Code defect:** `result["ci_checkpoint_path"]` is assigned unconditionally at line 487,
*before* the flag is consulted. The `result.json` therefore advertises a checkpoint path that
was never written, which is exactly what sent this audit chasing an absent file. Fix: gate
the field on the flag, or record `null` when checkpointing is disabled.

---

## Assessment of the three blockers

### 1. Missing CI vector — REAL

Blocks independent recomputation of ρ, the residual, the norm, and the 1-RDM trace. The only
surviving evidence is the scalar printed by the solver. Recoverable by rerun.

### 2. Spin gate — OVER-WEIGHTED

`⟨S²⟩ = 1.288e-4` implies a triplet admixture of `⟨S²⟩/2 = 6.44e-5`, i.e. **0.0064% of the
probability**.

**The variational bound does not depend on spin purity.** `E_exact(Ms=0) ≤ ρ` holds for any
normalized trial vector in the sector. The Ms=0 sector contains the entire spin ladder; the
Rayleigh–Ritz bound applies to the sector's ground state regardless of the trial vector's S.
Spin purity affects *interpretation* (is this the same state HCI reported?), not *validity of
the inequality*.

The contamination is also shrinking:

| Run | Cycles | Solver | `⟨S²⟩` |
|---|---:|---|---:|
| production_fresh | 200 | `direct_spin0` | 9.266e-3 |
| live 2026-08-29 | 1000 | `direct_spin1` | **1.288e-4** |

A 72× reduction. Different solvers and FCIDUMPs, so suggestive rather than controlled, but
the direction is unambiguous. A state converging *toward* a triplet would show `⟨S²⟩` heading
to 2, not sitting at 1.3e-4. Oxidized [2Fe–2S] (Fe³⁺/Fe³⁺) has a textbook S=0 ground state.

The `1e-4` threshold originates in `certify_fci.sh`, which was written for a **converged
singlet certification** — a strictly stronger claim than the one-sided bound being made here.

### 3. Unconverged at the cycle limit — ENERGETICALLY NEGLIGIBLE

| Cycle | Energy (Eh) | vs QAT ref | Δ per cycle |
|---:|---:|---:|---:|
| 200 | `-116.60553498068` | −0.110 mEh | — |
| 500 | `-116.60560296000` | −0.178 mEh | −2.27e-7 |
| 1000 | `-116.60560902657` | −0.184 mEh | −1.21e-8 |

Improvement per cycle fell **18.7×** between blocks. Geometric extrapolation gives remaining
energy ≈ **5.9e-7 Eh = 0.0006 mEh** — **0.32% of the margin already held**. The *energy* is
converged for practical purposes; the *residual* is not, and it is the residual the `1e-10`
gate was measuring.

---

## Provenance — PASSED

| Item | Value |
|---|---|
| FCIDUMP | `2fe_2s_30e_20o.fcidump` |
| Header | `NORB=20`, `NELEC=30`, `MS2=0`, `ISYM=1` |
| SHA-256 from `result.json` | `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414` |
| Independent HPC SHA-256 | `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414` |
| Live QAT snapshot hash | **matches** |
| Core energy | `-8.95570250938335 Eh` |
| Determinant dimension | `240,374,016` |

---

## DMRG cross-check

| Item | Value |
|---|---|
| Method | Block2 DMRG, Fiedler ordering, M=2000 |
| Best preserved point | `-116.6055614792 Eh` (sweep 15) |
| Discarded weight | `1.17111e-5` |
| Outcome | Block2 memory-allocation error during sweep 16 |
| Movement sweeps 9 → 15 | `-1.579e-7 Eh` (plateaued) |

FCI sits **0.0475 mEh below** DMRG. This is the correct ordering — finite-M DMRG is
variationally above full-space FCI — and constitutes genuine cross-method validation.

---

## Recommended rerun

| Parameter | Value | Rationale |
|---|---|---|
| `--solver` | `spin0` | singlet-symmetric space; removes the `⟨S²⟩` question by construction |
| `--max-space` | `14` | ~53.8 GB resident; `max_space=8` was throttling convergence |
| `--pspace-size` | `1000` | matches `certify_fci.sh` |
| `--max-cycle` | `500` | energy plateaus well before this |
| `--save-ci-vector` | **required** | the entire point of the rerun |
| `--checkpoint-min-interval-s` | `1800` | default 120 s writes 1.92 GB + fsync every other cycle |
| `PYSCF_TMPDIR` | node-local scratch | not NFS |

Expected: **~8 h**, a certified vector, no spin ambiguity, ~0.176 mEh margin retained.

### Why this configuration

| | production_fresh | live 2026-08-29 |
|---|---|---|
| Solver | `direct_spin0` | `direct_spin1` |
| `max_space` | **20** | **8** |
| Cycles | 200 | 1000 |
| Energy (Eh) | `-116.60560149015` | `-116.60560902657` |
| Wall | 7.6 h | ~19.4 h |

The 1000-cycle run gained **0.0075 mEh** for 5× the cycles and 2.6× the wall time.
`max_space=8` is a small Davidson subspace forcing frequent restarts.

Memory at 1.92 GB per CI vector (PySCF holds ~2×`max_space`):

| `max_space` | RAM if fully resident |
|---:|---:|
| 8 | 30.8 GB |
| **14** | **53.8 GB** |
| 20 | 76.9 GB |

---

## Claims

**Claim A — gap-independent, rigorous, already true:**

> The exact ground-state energy of the QAT 2Fe–2S (30e, 20o) Hamiltonian with SHA-256
> `e95634a8…` in the Ms=0 sector is at most **−116.6056090 Eh**, established as a
> Rayleigh–Ritz variational upper bound. This is **0.184 mEh below** the published HCI
> reference of −116.605425 Eh.

This is what should be submitted, once the vector exists to back it.

**Claim B — gap-dependent, NOT established:**

> The exact FCI energy is −116.60561 ± X.

Requires a measured `E₂` (`nroots=2`). Kato–Temple break-even gap is **1.184e-3 Eh**;
[2Fe–2S] has a low-lying spin ladder and the Ms=0 gap may fall below that. Do not assert a
two-sided bracket until measured.

**Never claim "exact" or "converged" unless Claim B is proven.**

---

## Required next actions

1. Preserve all FCI and DMRG logs, scratch data, hashes, and node-lock provenance.
2. Rerun FCI with `--save-ci-vector` per the configuration table above.
3. Recompute `⟨S²⟩`, norm, 1-RDM trace, Rayleigh quotient, and residual **directly from the
   vector** — do not trust the log.
4. Report `E_exact(MS2=0) ≤ ρ` only after those checks pass.
5. Fix the `ci_checkpoint_path` unconditional-record defect.
6. Optional: `nroots=2` and Kato–Temple only if a reliable gap is obtained.

No new 2Fe–2S quantum-sampling run should be started as a record-seeking activity. Reserved
node locks should not be released until the evidence is preserved and verified.

**Handoff prompt:** [`docs/handoff/HPC_2FE2S_RERUN.md`](docs/handoff/HPC_2FE2S_RERUN.md)
**Full status:** [`docs/status/2FE2S_STATUS.md`](docs/status/2FE2S_STATUS.md)
