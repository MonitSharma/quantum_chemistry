# 2Fe2S quantum plan

Status and forward plan for the Quantum Advantage Tracker [2Fe–2S (30e, 20o) HCI benchmark](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/187).

**Status timestamp:** 2026-08-29 13:19 (Singapore time)
**Status:** The classical campaign has produced a verification-ready variational upper-bound candidate. Direct checkpoint diagnostics and provenance checks are now the priority; another record-seeking quantum run is not.

## Executive summary

We reproduced the canonical QAT Hamiltonian on the isolated HPC worktree and launched two independent classical tracks:

1. near-exact DMRG on node 0; and
2. full-CI Davidson diagonalization with PySCF `direct_spin1` on node 3.

Both jobs are still active. Their reported energies are below the public QAT reference. The important update from the technical review is that a Davidson iterate can be used as a rigorous Rayleigh–Ritz upper bound on the lowest eigenvalue in the searched sector, even before the residual reaches an arbitrary tight threshold—provided the checkpoint vector is explicitly validated, normalized, and its Rayleigh quotient is recomputed.

Our immediate target is therefore a carefully scoped statement of the form:

> The exact ground-state energy of this Hamiltonian in the verified `MS2=0` sector is at most the independently recomputed Rayleigh quotient `rho`.

This is not a claim that the printed iterate is the exact energy. A two-sided energy interval would require additional evidence, such as a measured first-excited-state gap and a Kato–Temple bound or a substantially tighter residual.

## Hamiltonian and provenance

- Hamiltonian: `2fe_2s_30e_20o`
- FCIDUMP: `2fe_2s_30e_20o.fcidump`
- Header: `NORB=20`, `NELEC=30`, `MS2=0`, `ISYM=1`
- Active space: 30 electrons in 20 orbitals
- Full determinant dimension: `C(20,15)^2 = 240,374,016`
- FCIDUMP SHA-256: `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`
- `ECORE`: `-8.95570250938335 Eh`
- HPC host: `LHC-104-070`
- Isolated run worktree: `/home/hclau/quantum_chem/quantinuum-challenge-runs/2fe2s-20260828-225117`

The calculation is being performed in the verified isolated worktree and fallback environment containing PySCF and Block2/PySCF support. Node 0 and node 3 remain reserved while the current jobs are active. The campaign has a hard constraint of no provider calls, emulator HQC, or physical HQC for this classical verification phase.

## Energies obtained so far

All values use the same FCIDUMP convention and are total energies unless explicitly noted.

| Calculation | Energy (Eh) | Status | Notes |
|---|---:|---|---|
| Public QAT HCI reference | `-116.605425` | Public reference | No public error bounds or convergence trace were found in the benchmark material. |
| Earlier PySCF `direct_spin1` FCI, max cycle 200 | `-116.60553498067942` | Archived unconverged iterate | Stopped at the 200-cycle limit. |
| DMRG clean retry, latest previously completed point | `-116.6055613213` | Provisional variational point | `M=2000`, zero noise, sweep 9; discarded weight `1.16849e-5`. |
| Best observed completed DMRG segment | about `-116.6055615` | Provisional | Must be checked against the final provenance record. |
| Current PySCF `direct_spin1` FCI iterate | `-116.60560459` | Active, unverified | Davidson cycle 537; residual about `3.77e-4` at the latest snapshot. |

The current FCI iterate is about `0.1796 mEh` below the QAT reference; the latest completed DMRG point is about `0.1363 mEh` below it. The FCI and DMRG values differ by roughly `0.043 mEh`, which is encouraging but not itself a certification.

## What has been done

- Verified the HPC host, NUMA layout, isolated worktree, software environment, and canonical FCIDUMP.
- Recorded the FCIDUMP hash, header, electron/orbital counts, core energy, and determinant count.
- Identified, terminated gracefully, and archived the superseded nested selected-CI campaign with its partial evidence.
- Preserved run logs, commands, scratch directories, and node-lock provenance.
- Ran and archived multiple DMRG recovery attempts after memory/MKL-related failures without deleting partial evidence.
- Launched the current clean DMRG retry and extended full-CI Davidson calculation.
- Prepared and compiled a residual-aware FCI runner for the validation/replay stage.
- Reviewed the project plan against the HPC execution notes. That review changes the priority from “converge first, quantum second” to “verify the existing variational result first.”

## What is running now

### DMRG — node 0

- Process: `2950648`
- Ordering: Fiedler
- Bond dimension: `M=2000`
- Current stage: zero-noise sweeps; still CPU-active at the latest snapshot
- Latest completed energy documented before the current sweep: `-116.6055613213 Eh` (sweep 9)
- Latest completed discarded weight: `1.16849e-5`

### FCI — node 3

- Process: `2652252`
- Solver: PySCF `direct_spin1.FCI`
- Sector: `MS2=0`, `nroots=1`
- Latest snapshot: Davidson cycle 537, energy `-116.60560459 Eh`, residual about `3.77e-4`
- Configured maximum: 1000 Davidson cycles
- No final `result.json` has been produced by this active run yet.

The node locks must remain in place until the relevant checkpoints, logs, hashes, and validation artifacts are preserved and independently checked. Do not use the reserved nodes for the unrelated N2 campaign.

## Revised verification strategy

### 1. Validate the existing FCI checkpoint first

Run non-destructive diagnostics against the newest usable CI vector:

- verify `spin_square`, multiplicity, and the intended singlet sector;
- verify the one-particle density-matrix trace is 30;
- verify the CI-vector norm is one within tolerance;
- recompute the Rayleigh quotient `rho = <c|H|c>/<c|c>` directly from the checkpoint;
- recompute the true residual norm directly rather than trusting the log; and
- record the exact executable, script, FCIDUMP hash, checkpoint path, and command.

`direct_spin1` searches the `MS2=0` space and is not automatically a pure singlet calculation. If the spin gate fails, stop the bound claim and use a singlet-projected/direct-spin0 cross-check before proceeding.

### 2. Make the claim match the evidence

If the spin, normalization, provenance, and Rayleigh-quotient checks pass, freeze the one-sided result:

`E_exact(MS2=0) <= rho`.

Report the margin relative to the QAT reference and threshold, but do not label `rho` itself “exact” or “converged.” The current residual is not a reason to discard a valid variational upper bound; it only limits how tightly we can locate the eigenvalue.

### 3. Optional stronger bound

An `nroots=2` run is optional. If it provides a reliable gap, combine the measured gap and residual in a Kato–Temple analysis. The review estimates a break-even gap of approximately `1.184e-3 Eh` for the current residual and QAT margin. If the gap is too small or poorly resolved, retain the one-sided bound and do not manufacture a two-sided interval.

### 4. Cross-check and audit

Port `chemistry/validate/certify_fci.sh` to the HPC environment, replacing WSL-specific paths, using node-local scratch, and relaxing its hard convergence gate to the variational-bound check. Report the actual cross-solver difference rather than failing on an unjustified `1e-8` agreement requirement. Then produce `FINDINGS.md` and `FINDINGS.json` containing spin, trace, norm, Rayleigh quotient, residual, optional gap, DMRG comparison, provenance, and the exact claim wording.

An independent replay remains required for release-quality evidence, but it should replay the validated calculation and its diagnostics—not force an arbitrary residual target before any result can be reported.

## Quantum direction

No new 2Fe–2S quantum-sampling run has started within this current campaign. This wording is deliberate: prior physical/emulator sampling campaigns exist and are documented in `STATUS.md`; they are not being silently treated as absent.

The review recommends retiring 2Fe–2S quantum sampling as a record-seeking path. Earlier experiments falsified roughly 30 sampler architectures; the strongest verified zero-HQC recovery was `-116.42884505 Eh`, about `151 mEh` above the local classical gate, while the hardware campaign used `113.77 HQC` and produced no valid shots at the deep circuit. Therefore we will not spend new HQC on trying to beat the classical result.

If quantum work is revived, it should be a bounded methods/calibration study against the validated classical reference: determinant-support coverage, matched-budget classical SQD/HCI comparisons, shot cost, seed robustness, and failure modes. Any improvement must be measured against the same Hamiltonian and a clearly stated determinant budget; it should not be presented as a replacement for the classical bound.

## Separate N2 track

N2 is frozen until its Hamiltonian identity is resolved. The historical `N2_quantum_approach.md` hash (`5c80…`) disagrees with the live manifest hash (`ec6ce…`), so the byte/integral difference must be identified before more N2 node-hours are spent. The `hpc_record` profile also needs to be committed to version control. The `M>=2500` memory wall is an implementation issue, not evidence that more blind runs will solve the problem; a small CAS(6,6) quantum-assisted initialization pilot can be considered only after provenance is fixed.

## Revised execution order

1. Preserve the active 2Fe–2S checkpoints and complete non-destructive spin, trace, norm, Rayleigh-quotient, and residual diagnostics.
2. Validate the FCIDUMP hash and execution provenance; stop the bound claim if either fails.
3. Freeze the one-sided variational result if the diagnostics pass.
4. Optionally measure `nroots=2` and attempt a Kato–Temple/two-sided analysis.
5. Port the certification script and perform a direct-spin0/cross-solver check where useful.
6. Write `FINDINGS.md`/`FINDINGS.json`, then perform an independent replay.
7. Keep new 2Fe–2S quantum sampling retired as a record-seeking activity; revisit only as a clearly labeled calibration study.
8. Resolve N2 provenance and memory blockers separately.
9. Release the node locks only after all evidence is preserved and verified.

## Submission position

At present, the numbers are strong but provisional. After the checkpoint checks pass, the defensible submission is a variational upper-bound result below the public QAT reference—not an “exact FCI energy” claim. A stronger approximate-energy or exact-energy statement requires the additional two-sided evidence described above.
