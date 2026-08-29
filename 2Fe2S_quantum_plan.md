# 2Fe-2S Quantum Plan

Project plan and status for the Quantum Advantage Tracker 2Fe-2S (30e, 20o) HCI benchmark.

- Benchmark: [QAT issue 187](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/187)
- Last updated: 2026-08-29
- HPC host: `LHC-104-070`
- Run worktree: `/home/hclau/quantum_chem/quantinuum-challenge-runs/2fe2s-20260828-225117`
- Current phase: **classical result validation; no new quantum run**

> **Canonical status lives in [`docs/status/2FE2S_STATUS.md`](docs/status/2FE2S_STATUS.md).**
> This file is the narrative plan. For the certificate see [`FINDINGS.md`](FINDINGS.md);
> for the full attempt history see [`docs/status/CAMPAIGN_LEDGER.md`](docs/status/CAMPAIGN_LEDGER.md);
> for the HPC rerun instructions see [`docs/handoff/HPC_2FE2S_RERUN.md`](docs/handoff/HPC_2FE2S_RERUN.md).

## Executive summary

The canonical QAT Hamiltonian was reproduced on the HPC system and evaluated with two classical methods: PySCF `direct_spin1` FCI and Block2 DMRG. Both reached energies below the public QAT reference. The FCI run has now stopped at its 1000-cycle limit and produced a scalar result, but it did not preserve the CI vector needed for independent certification. The DMRG run preserved its best point before a memory-allocation failure.

The immediate deliverable is therefore not an exact energy claim. We must first obtain a validation-capable CI checkpoint, verify its spin and normalization, and recompute the Rayleigh quotient and residual. If those checks pass, we can report a one-sided variational statement:

> The exact ground-state energy in the verified `MS2=0` sector is no greater than the independently recomputed Rayleigh quotient `rho`.

The scalar FCI output itself is not being called exact or converged.

## Hamiltonian and provenance

| Item | Value |
|---|---|
| FCIDUMP | `2fe_2s_30e_20o.fcidump` |
| Header | `NORB=20`, `NELEC=30`, `MS2=0`, `ISYM=1` |
| Core energy | `-8.95570250938335 Eh` |
| Determinant dimension | `C(20,15)^2 = 240,374,016` |
| FCIDUMP SHA-256 | `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414` |
| Environment | PySCF/Block2 fallback environment on HPC |

The hash in the FCI result and the independent HPC hash agree. `direct_spin1` searches the `MS2=0` space; that does not by itself guarantee a pure singlet, so `S^2` must be checked explicitly.

## Energy record

| Calculation | Energy (Eh) | vs QAT ref | Current interpretation |
|---|---:|---:|---|
| Public QAT HCI reference | `-116.605425` | — | Public comparison value |
| PySCF FCI, archived | `-116.6054788854` | `-0.054 mEh` | Superseded |
| PySCF `direct_spin0`, 200 cyc (historical hash `bd6ef317`) | `-116.60560149015` | `-0.176 mEh` | Corroboration only; not the live Hamiltonian |
| PySCF `direct_spin1`, 200 cyc | `-116.60553498068` | `-0.110 mEh` | Superseded |
| PySCF `direct_spin1`, 500 cyc | `-116.60560296000` | `-0.178 mEh` | Superseded |
| **PySCF `direct_spin1`, 1000-cycle limit** | **`-116.60560902657`** | **`-0.184 mEh`** | **Best; unconverged, CI vector lost** |
| DMRG `M=2000`, sweep 9 | `-116.6055613213` | `-0.136 mEh` | Superseded |
| DMRG `M=2000`, sweep 15 | `-116.6055614792` | `-0.136 mEh` | Best DMRG; Block2 memory error at sweep 16 |
| OrbOpt selected CI (53,158 dets) | `-116.57890503642` | `+26.520 mEh` | Certified, superseded |
| Best quantum recovery (K=50,000) | `-116.42884505016` | `+176.58 mHa` | Closed, negative |

Every exact-space calculation is below the QAT reference. FCI sits `0.048 mEh` below DMRG,
which is the correct ordering — finite-`M` DMRG is variationally above full-space FCI. Two
independent method families agreeing to `0.048 mEh` is genuine cross-validation.

### Convergence

| Cycle | Energy (Eh) | vs QAT ref | Delta per cycle |
|---:|---:|---:|---:|
| 200 | `-116.60553498068` | `-0.110 mEh` | — |
| 500 | `-116.60560296000` | `-0.178 mEh` | `-2.27e-7` |
| 1000 | `-116.60560902657` | `-0.184 mEh` | `-1.21e-8` |

Improvement per cycle fell `18.7x` between blocks. Geometric extrapolation gives remaining
energy about `5.9e-7 Eh = 0.0006 mEh`, which is `0.32%` of the margin already held. The
*energy* is converged for practical purposes; the *residual* is not.

## What has been completed

- Reproduced the canonical FCIDUMP and verified its SHA-256 hash.
- Recorded the active-space definition, determinant count, core energy, software, and HPC provenance.
- Preserved logs and partial evidence from failed and superseded classical attempts.
- Ran the extended PySCF FCI calculation through its 1000-cycle limit.
- Ran the clean DMRG retry through sweep 15 before a Block2 memory-allocation failure.
- Created [FINDINGS.md](FINDINGS.md) and [FINDINGS.json](FINDINGS.json) documenting the current validation blocker.

## Current blockers

| # | Blocker | Severity | Assessment |
|---|---|---|---|
| 1 | `ci_checkpoints_written: 0`; referenced `ci_vector.npy` absent | **REAL** | Blocks independent recomputation of `rho` and the residual |
| 2 | `S^2 = 0.00012881776784338724` exceeds the planned `1e-4` gate | **OVER-WEIGHTED** | See below |
| 3 | Unconverged at the 1000-cycle limit | **NEGLIGIBLE** | Extrapolated remaining energy is `0.32%` of the margin |
| 4 | DMRG Block2 memory-allocation error at sweep 16 | Real | Needs a revised memory setting; DMRG is corroboration, not the primary track |

### Root cause of blocker 1

At `chemistry/validate/run_2fe2s_fci.py:524`:

```python
checkpoint_callback = (
    davidson_checkpoint_callback if args.save_ci_vector else None
)
```

Both the periodic checkpoint and the final save (line 617) are gated on `--save-ci-vector`.
**The run was launched without that flag.** The vector existed in memory at the end —
`solver.spin_square(civec, ...)` was computed from it — it was never persisted.

**Code defect:** `result["ci_checkpoint_path"]` is assigned unconditionally at line 487,
*before* the flag is consulted, so `result.json` advertises a checkpoint that was never
written. That is what sent the audit chasing an absent file.

### Why blocker 2 is over-weighted

`S^2 = 1.288e-4` implies a triplet admixture of `S^2/2 = 6.44e-5`, i.e. `0.0064%` of the
probability.

**The variational bound does not depend on spin purity.** `E_exact(Ms=0) <= rho` holds for
any normalized trial vector in the sector. Spin purity affects interpretation, not validity
of the inequality.

The contamination is also shrinking: `9.266e-3` at 200 cycles (`direct_spin0`) to `1.288e-4`
at 1000 cycles (`direct_spin1`) — a `72x` reduction. A state converging *toward* a triplet
would show `S^2` heading to 2. Oxidized [2Fe-2S] (Fe3+/Fe3+) has a textbook `S=0` ground
state.

The `1e-4` threshold comes from `certify_fci.sh`, written for a **converged singlet
certification** — a strictly stronger claim than the one-sided bound.

## Recommended rerun configuration

| Flag | Value | Rationale |
|---|---|---|
| `--solver` | `spin0` | singlet-symmetric space; removes the `S^2` question by construction |
| `--max-space` | `14` | about `53.8 GB` resident; `max_space=8` throttled the previous run |
| `--pspace-size` | `1000` | matches `certify_fci.sh` |
| `--max-cycle` | `500` | energy plateaus well before this |
| `--save-ci-vector` | **required** | the entire point of the rerun |
| `--checkpoint-min-interval-s` | `1800` | default `120 s` writes `1.92 GB` + fsync every other cycle |
| `PYSCF_TMPDIR` | node-local scratch | not NFS |

Expected: about `8 hours`, a certified vector, no spin ambiguity, about `0.176 mEh` margin.

### Efficiency evidence

| | production_fresh | live 2026-08-29 |
|---|---|---|
| Solver | `direct_spin0` | `direct_spin1` |
| `max_space` | `20` | `8` |
| Cycles | 200 | 1000 |
| Energy (Eh) | `-116.60560149015` | `-116.60560902657` |
| Wall | `7.6 h` | about `19.4 h` |

The 1000-cycle run gained `0.0075 mEh` for `5x` the cycles and `2.6x` the wall time.
`max_space=8` is a small Davidson subspace forcing frequent restarts.

## Revised execution plan

### Phase 1 - recover validation evidence

Run a validation-capable FCI calculation that explicitly writes the final CI vector, or perform a direct-spin0/singlet-projected cross-check. Preserve the checkpoint, command, executable hash, FCIDUMP hash, and full logs in a unique output directory.

### Phase 2 - perform independent diagnostics

For the usable vector, compute:

- `spin_square` and multiplicity;
- CI-vector norm;
- one-particle density-matrix trace, expected to be 30;
- direct Rayleigh quotient `rho = <c|H|c>/<c|c>`; and
- direct residual norm `||Hc - rho c||`.

If the spin or provenance check fails, stop and document the failure. If all checks pass, report the one-sided bound `E_exact(MS2=0) <= rho` without calling `rho` exact.

### Phase 3 - optional strengthening

An `nroots=2` calculation may be used to estimate the spectral gap and attempt a Kato-Temple two-sided interval. This is optional. If the gap is not reliable, retain the one-sided result.

### Phase 4 - audit and replay

Port the certification script to HPC, remove WSL-specific assumptions, and use a bound-aware acceptance criterion. Then perform an independent replay and update the findings artifacts with the final evidence.

## Quantum work decision

No new 2Fe-2S quantum-sampling run will be started as a record-seeking effort. Prior physical and emulator sampling campaigns are documented elsewhere in the repository; they are not being treated as absent.

Any future quantum work should be a bounded methods study against the validated classical reference. It could compare determinant-support coverage, matched-budget SQD/HCI selection, shot cost, seed robustness, and failure modes. It should use no new HQC resources unless separately approved.

## Separate N2 track

N2 remains frozen until its Hamiltonian identity is resolved. The historical and live FCIDUMP hashes disagree, and the `M >= 2500` memory wall is an implementation issue. Resolve the hash difference and commit the HPC profile before spending further N2 node-hours.

## Release criteria

The result can be released as a defensible classical benchmark only after:

1. the FCIDUMP hash and execution provenance agree;
2. a CI checkpoint is present and independently readable;
3. spin, norm, trace, Rayleigh quotient, and residual are recorded;
4. the claim is explicitly labeled one-sided unless a two-sided interval is proved; and
5. the evidence is independently replayed.

Until then, the correct label is **strong but provisional classical result**.

