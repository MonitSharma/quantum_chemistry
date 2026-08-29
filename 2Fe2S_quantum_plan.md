# 2Fe2S quantum plan

Status and forward plan for the Quantum Advantage Tracker [2Fe–2S (30e, 20o) HCI benchmark](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/187).

**Status timestamp:** 2026-08-29 12:36 (Singapore time)  
**Status:** Classical campaign still running; no certified final energy yet.

## Executive summary

We have reproduced the benchmark Hamiltonian on the HPC system, stopped and archived the superseded nested selected-CI campaign, and launched two independent classical tracks:

1. near-exact DMRG on node 0; and
2. full-CI Davidson diagonalization in the singlet sector on node 3.

Both current jobs are still running. Their energies are already below the public QAT reference, but neither result is yet certified because the FCI residual and independent replay requirements are unfinished.

## Hamiltonian and provenance

- Hamiltonian: `2fe_2s_30e_20o`
- FCIDUMP: `2fe_2s_30e_20o.fcidump`
- Header: `NORB=20`, `NELEC=30`, `MS2=0`, `ISYM=1`
- Active space: 30 electrons in 20 orbitals, singlet sector
- Full determinant dimension: `C(20,15)^2 = 240,374,016`
- FCIDUMP SHA-256: `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`
- `ECORE`: `-8.95570250938335 Eh`
- HPC host: `LHC-104-070`
- Isolated run worktree: `/home/hclau/quantum_chem/quantinuum-challenge-runs/2fe2s-20260828-225117`

The calculation is being performed in the verified isolated worktree and fallback environment containing PySCF and Block2/PySCF support. Node 0 and node 3 are reserved by the campaign while the runs are active.

## Energies obtained so far

All values below use the same FCIDUMP convention and are total energies unless explicitly noted.

| Calculation | Energy (Eh) | Status | Notes |
|---|---:|---|---|
| Public QAT HCI reference | `-116.605425` | Public reference | QAT issue provides no public error bounds or convergence trace. |
| Earlier PySCF direct-spin1 FCI, max cycle 200 | `-116.60553498067942` | Unconverged | Archived; stopped at the 200-cycle limit. |
| DMRG clean retry, latest completed point | `-116.6055613213` | Provisional variational DMRG point | M=2000, zero noise, sweep 9; discarded weight `1.16849e-5`. |
| Best observed completed DMRG segment | about `-116.6055615` | Provisional | Must be retained and checked against the final provenance record. |
| Current PySCF direct-spin1 FCI iterate | `-116.60560296` | Unconverged provisional | Davidson cycle 500; residual approximately `4.59e-4`. |

Relative to the QAT reference, the current FCI iterate is lower by approximately `0.17796 mEh`, and the latest completed DMRG point is lower by approximately `0.13632 mEh`. The FCI and DMRG values differ by approximately `0.04164 mEh`, which is encouraging but is not by itself a convergence proof.

## How the classical calculations work

### DMRG

The Block2 DMRG run uses the Fiedler orbital ordering, seed 1234, and the HPC bond-dimension schedule beginning at `M=500`, `1000`, `2000`, `4000`, and higher values where memory permits. The current clean retry uses a reduced 12 GB stack arena, single-threaded BLAS, and CPU/memory binding to node 0. At M=2000 it has completed the noisy sweeps and is now in zero-noise sweeps with a Davidson threshold of `1e-10`.

DMRG supplies a variational approximation at fixed bond dimension, while discarded-weight extrapolation is an estimate rather than a strict variational bound. The current discarded weight is about `1.17e-5`; higher-M behavior is still required.

### Full CI

The FCI run uses PySCF `direct_spin1.FCI` in the `MS2=0` sector with `nroots=1`, `max_space=8`, `pspace_size=1000`, Davidson-only iterations, and approximately 90 GB of allowed memory. The production run is configured for 1000 cycles.

The reported energy is improving slowly, but the residual is still around `10^-4`, whereas the certification target is below `1e-10`. The current runner also predates the residual-recording patch; a residual-aware runner has been prepared and compiled for the final validation/replay stage.

## What has been done

- Verified the HPC host, NUMA layout, isolated worktree, software fallback environment, and canonical FCIDUMP.
- Recorded the FCIDUMP hash and header/convention information.
- Confirmed the full-CI determinant count and the feasibility of a one-node calculation.
- Identified the exact superseded nested `B=2500` process, terminated it gracefully, and archived its artifacts with `SUPERSEDED.md`.
- Preserved run logs, commands, scratch directories, and node-lock provenance.
- Ran and archived multiple DMRG recovery attempts after memory/MKL-related failures without deleting partial evidence.
- Launched the current clean DMRG retry and the extended full-CI Davidson calculation.
- Prepared and compiled a residual-aware FCI runner for the final/replay stage.

## What is running now

### DMRG — node 0

- Process: `2950648`
- Command: `run_dmrg_benchmarks_retry_stack12.py`
- Ordering: Fiedler
- Bond dimension: `M=2000`
- Current stage: zero-noise sweep 10 in progress
- Latest completed energy: `-116.6055613213 Eh` (sweep 9)
- Latest completed discarded weight: `1.16849e-5`
- Runtime at the status timestamp: about 1 hour 56 minutes

### FCI — node 3

- Process: `2652252`
- Solver: PySCF `direct_spin1.FCI`
- Current cycle: 500
- Current energy: `-116.60560296 Eh`
- Current residual: approximately `4.59e-4`
- Configured maximum: 1000 Davidson cycles
- Runtime at the status timestamp: about 9 hours 43 minutes

Both processes are CPU-active. No final `result.json` has been produced by either current run yet; the only result JSON currently present is the archived unconverged 200-cycle FCI result.

## Current interpretation

The numerical values are good: both classical tracks are below the QAT reference, and they are close to one another. However, the result is not yet a certified ground-state energy. In particular:

- the FCI residual is not close to `1e-10`;
- the DMRG calculation has not completed its higher-bond-dimension schedule;
- the two methods have not yet been formally cross-validated;
- an independent replay has not yet been completed; and
- no quantum sampling run has started.

Therefore, the current numbers may be described as reproducible provisional classical results, not as an exact or fully solved benchmark.

## Next steps

### 1. Finish the classical baseline

Let the current DMRG and FCI jobs reach a natural stopping point. Preserve every log and use unique output directories. If a run fails, archive the partial artifacts and document the exact failure before recovery.

### 2. Run residual-aware validation

Run the prepared FCI script that records the explicit residual norm and full provenance. The acceptance target is residual `<1e-10`.

### 3. Complete DMRG cross-checks

Record the largest-M variational energy, discarded-weight behavior, and reverse-schedule extrapolation. Run the GAOPT ordering if node availability and the current campaign state permit it.

### 4. Independent replay and audit

Repeat the accepted classical calculation from the same FCIDUMP hash and compare energy, residual, discarded weight, package versions, and command provenance. Then write `FINDINGS.md` with the certified energy, QAT margin, wall time, and memory cost.

### 5. Start the quantum experiment

Only after the classical baseline is validated, use quantum sampling of determinants as a controlled enhancement rather than as a replacement for the baseline. The planned experiment is:

- sample determinants from a quantum-generated or quantum-assisted distribution;
- combine the sampled support with HCI/selected-CI determinant selection;
- compare against classical SQD/HCI at matched determinant budgets;
- measure energy error, support size, shot cost, and robustness across seeds; and
- keep the classical certified energy as the reference.

This is where a genuine contribution could arise: an auditable classical benchmark followed by a reproducible quantum-subsampling protocol that demonstrates whether quantum sampling improves determinant coverage or energy convergence for this specific 2Fe–2S Hamiltonian.

## Submission position

The current result could be submitted as a **provisional** lower-energy classical result if the destination accepts unconverged values and transparent labels. It should not yet be submitted as an exact/ certified FCI result. The recommended shareable claim after validation is:

> Reproducible classical calculations on the exact QAT FCIDUMP produce an energy below the public HCI reference, with explicit convergence, residual, provenance, and independent-replay evidence.

