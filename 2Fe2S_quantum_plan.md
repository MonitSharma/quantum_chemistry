# 2Fe-2S Quantum Plan

Project plan and status for the Quantum Advantage Tracker 2Fe-2S (30e, 20o) HCI benchmark.

- Benchmark: [QAT issue 187](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/187)
- Last updated: 2026-08-29
- HPC host: `LHC-104-070`
- Run worktree: `/home/hclau/quantum_chem/quantinuum-challenge-runs/2fe2s-20260828-225117`
- Current phase: **classical result validation; no new quantum run**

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

| Calculation | Energy (Eh) | Current interpretation |
|---|---:|---|
| Public QAT HCI reference | `-116.605425` | Public comparison value |
| PySCF `direct_spin1`, 200 cycles | `-116.60553498067942` | Archived unconverged iterate |
| DMRG, `M=2000`, sweep 15 | `-116.6055614792` | Best preserved DMRG point; provisional |
| PySCF `direct_spin1`, 1000-cycle limit | `-116.60560902656542` | Unconverged scalar result; not certified |

The final FCI scalar is approximately `0.184 mEh` below the QAT reference. That comparison is numerically encouraging, but it does not replace checkpoint validation.

## What has been completed

- Reproduced the canonical FCIDUMP and verified its SHA-256 hash.
- Recorded the active-space definition, determinant count, core energy, software, and HPC provenance.
- Preserved logs and partial evidence from failed and superseded classical attempts.
- Ran the extended PySCF FCI calculation through its 1000-cycle limit.
- Ran the clean DMRG retry through sweep 15 before a Block2 memory-allocation failure.
- Created [FINDINGS.md](FINDINGS.md) and [FINDINGS.json](FINDINGS.json) documenting the current validation blocker.

## Current blockers

1. The FCI result reports `ci_checkpoints_written: 0`; the referenced `ci_vector.npy` is absent.
2. The reported `S^2` is `0.00012881776784338724`, narrowly above the planned `1e-4` singlet gate.
3. Because the vector is absent, norm, density trace, Rayleigh quotient, and direct residual cannot be recomputed.
4. DMRG cannot currently continue at the attempted memory setting without a revised memory strategy.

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

