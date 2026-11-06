# Hybrid chemistry campaign from 6 November 2026

The objective is an accurate hybrid quantum–classical result in which Helios samples improve
the final energy or the classical work required. Start on 2Fe–2S, transfer to selected N₂
geometries, then consider 4Fe–4S. The user authorized this sequence, documentation updates,
GitHub synchronization, and detached SMU execution on 6 November.

## Current milestone

Validation and representation fixes are implemented. The first SMU regression run passed **19 tests in 12.97 seconds**, including all prior fixtures,
negative validation commands, sparse sampling, orbital-identity rejection, seeded block2
initialization, 36-orbital matrix-element parity, fragment-product parity and retained ordinary-DMRG
replay. A repeated run exposed insufficient final 1-RDM precision; tighter noise-free optimization
fixed it without relaxing test tolerances. Earlier failed evidence is retained on SMU.
The expanded campaign suite then passed **20 tests in 22.98 seconds**, including shared frozen samples, all three reconstruction workers, and controller resume without resampling. No paid job has been submitted.

The legacy full-grid backend now explicitly refuses unsupported encodings and oversized grids.
The new sparse backend stores alpha and beta occupations separately and looks up only retained
determinants. It supports up to 63 spatial orbitals without a full-space position array;
the selected CSR matrix can still be too large. This is representation support, not a claim
that a 4Fe–4S production calculation is already affordable.

Teacher packages accept the retained masked-vector format and a portable paired-occupation
format, with direct sampling and coefficient lookup. Classical Arm A reads Hamiltonian metadata
without opening an oracle wavefunction. New DMRG orbital/core files record basis identity and
Hamiltonian-only provenance; absent provenance is labelled unverified, never inferred deployable.
Validation commands return failure after writing their diagnostic JSON. Arm A stops on a failed
physical gate. DMRG seeds now initialize block2.Random before the initial MPS is created.

## Execution order and gates

1. Finish regression tests, then run ordinary SU(2) DMRG comparisons with retained checkpoints,
   physical expectations and fresh-process replay. Compare multiple initialization seeds and
   finite bond dimensions; replay alone does not establish ground-state convergence.
2. Use identical saved samples at 1,000, 3,000, 10,000 and 30,000 shots across five seeds to compare
   spin-complete selection, Hamiltonian expansion and fragment reconstruction. Start with the
   retained deployable sparse state. Its preparation cost is part of the classical comparator.
3. Train complementary circuits on downstream reconstructed utility and compare against direct
   classical sampling, Hamiltonian proposals and correlation ablations. Count training costs.
4. Only a replicated ideal improvement over the strong classical controls can advance to hardware.
   Freeze circuits, compiled hashes, acquisition/postselection rules, costs and endpoints first.
5. Transfer only successful recipes to N₂ and 4Fe–4S; retain every failed gate.

The first fragment implementation is an **exact capped fragment product**, not SqDMRG/MPS.
It retains all local spin components, permits the observed local charge sectors, and constrains
global electron counts. Hamiltonian matrix elements come from the original integrals and complete
fermionic operator action. Count sector size before allocation. Products above the cap are recorded
as capacity failures; they must not be silently truncated or described as completed SqDMRG runs.
If every tested product exceeds the cap, the campaign records a capacity gate; projected MPS and local-state compression must be evaluated before a meaningful fragment comparison can proceed. A capacity failure is not evidence against the hybrid method.

Scientific gates: normalized physical Rayleigh energy, |S²| < 1e-5, projected residual < 1e-7 Eh
for selected-space solves, explicit solver convergence, and fresh-process replay within 1e-8 Eh.
MPS runs report their own optimization/convergence diagnostics; do not substitute a projected
determinant residual or infer convergence from a low energy. Compare error against time, peak RAM,
shots and HQC; equal determinant counts alone do not equate different representations.

## Hardware budget

User-reported allocation: **15,000 hardware HQC**. An initial pilot may use at most **500 HQC**
after the ideal gate, with at most **2,500 additional HQC** for replicated follow-up. Preserve
the remaining **12,000 HQC** until the measured evidence justifies production. Historical emulator
balances are separate; this campaign has no newly allocated paid emulator budget. Free costing
does not authorize an arbitrary paid target. Check exact backend names and maintain an append-only
ledger of actual charges plus unresolved maximum-cost commitments.

## Server execution and reconnection

Use `smu_server`, hostname `LHC-104-070`, and `/home/hclau/quantum_chemistry_main` on `main`.
Before launch recheck processes, CPUs, NUMA memory and scheduler availability. Use one bounded
campaign per selected CPU/NUMA allocation. Long jobs run under `nohup` with stdin detached,
dedicated logs and recorded PIDs, then are checked after the launching SSH session has ended.
Large vectors and checkpoints remain on SMU; compact results, launch receipts, gates and docs
are committed. Do not clean existing result directories or rerun controllers to obtain status.

The initial isolated regression directory is `/home/hclau/quantum_fix_test_20261106_TaZnWS`.
The initial test PID was 2001431; this is historical evidence, not proof that a job is running.
Production launch paths and read-only status commands will be appended when launched.

## Comparison updates

The fresh 6 November replay of the 7,846,183-determinant singlet gives
−116.60537170592809 Eh, 0.2374 mEh above the full-space reference. All checks pass.
See `results/reviews/20261106/`. The current HI-VQE Table 3 minimum is approximately
−116.604779 Eh, making the numerical difference about 0.593 mEh, not 0.690 mEh.
Hamiltonian/spin audit remains required before a record comparison. Historical numbers in archived
records are not rewritten. Neither this classical state nor a teacher-sampling replay establishes
quantum benefit.

Sources: [SqDMRG](https://arxiv.org/html/2611.05975v1),
[HI-VQE](https://arxiv.org/html/2601.06935v2),
[block2 custom Hamiltonians](https://block2.readthedocs.io/en/latest/tutorial/custom-hamiltonians.html).

## Bounded runner milestone

`scripts/phase0/run_lowshot_campaign.py` freezes samples at all four shot counts for five seeds, then runs ordinary SU(2) DMRG at M=500 and M=1000 for seeds 7 and 19, each with fresh-process replay. These finite-M runs establish measured controls, not a ground-state convergence claim. The retained source and orbital identity are pinned. Three orbital partitions are counted before choosing any from energies.

The initial exact-product cap is 250,000 determinants and selected CSR storage is capped at 8 GiB. If no partition fits every case, the runner stops after the DMRG controls and retains the census. Otherwise it compares sampled spin completion, exact fragment products and Hamiltonian expansion using identical input files. Resource failures are explicit results, not valid energy comparisons.

The SMU launcher uses CPUs 54–71 on NUMA node 3, only after measured availability is checked, with a 70 GiB observed-RSS limit, one hour per child and twelve hours per invocation. It requires at least 78 GiB free on that node, a clean tracked main checkout and a new output directory. It records the source revision, commands, PIDs, individual logs and exit codes. Successful jobs are reusable; interrupted or failed jobs require a new directory. The controller contains no hardware submission step.

## Launched campaign and first census

Launched on 6 November at 16:59 Singapore time from commit `bd110d08e390f9d9e7e48fd91978663c977661e8` under `nohup`. Output: `/home/hclau/hybrid_runs/20261106_lowshot_v1`; controller PID 2010575. A new SSH connection verified the controller was alive with parent PID 1 after the launch session ended. PID values and the committed status snapshot are historical receipts; always check live state. All nine pre-existing untracked result directories were preserved.

All 20 sample files are frozen (four shot counts, five seeds). The three fragment partitions have these fixed-sector dimensions:

| Partition | Smallest | Largest | Cases within 250,000 |
|---|---:|---:|---:|
| Contiguous halves | 79,156 | 3,034,471 | 5 / 20 |
| Alternating orbitals | 184,839 | 7,981,242 | 4 / 20 |
| Blocks of five orbitals | 11,174,989 | 103,461,581 | 0 / 20 |

Spin-completed sampled spaces range from 6,298 to 99,882 determinants. The four ordinary DMRG runs and four fresh-process replays finished successfully; the controller stopped at its recorded capacity gate on 6 November at 17:48:43 Singapore time. No partition fits every case. Circuit training and hardware were not run. The five 1,000-shot contiguous-half cases do fit and are suitable for a subsequent bounded comparison; larger cases require a separately justified cap or a compressed fragment backend. No reconstruction-energy conclusion follows from these counts.

Read-only reconnect command, run from your local terminal:

```powershell
ssh smu_server 'cd /home/hclau/quantum_chemistry_main && /home/hclau/quantum_chemistry/.venv/bin/python scripts/phase0/status_lowshot_campaign.py --out /home/hclau/hybrid_runs/20261106_lowshot_v1'
```

Evidence: [launch receipt](../results/hybrid_20261106/LAUNCH_RECEIPT.json), [frozen census](../results/hybrid_20261106/census.json), and [runner validation](../results/hybrid_20261106/RUNNER_VALIDATION.json).

## Completion review — 7 November

The batch finished in 49 minutes 20 seconds on 6 November. All nine jobs (preparation, four optimizations, four replays) exited zero. A live check on 7 November found no campaign controller or DMRG worker running. All four retained states have unit norm within 3e-15, singlet S² within 4e-15 and replay energy differences at most 1.5e-14 Eh. No HQC was spent.

| M | Seed | Retained physical energy (Eh) | Error to full reference (mEh) | Optimization minutes | Final minus preceding sweep (mEh) |
|---:|---:|---:|---:|---:|---:|
| 500 | 7 | -116.6036795582 | 1.9296 | 4.22 | 0.4233 |
| 500 | 19 | -116.6036816582 | 1.9275 | 4.13 | 0.4118 |
| 1000 | 7 | -116.6052567034 | 0.3524 | 19.97 | 0.0992 |
| 1000 | 19 | -116.6052601598 | 0.3490 | 19.73 | 0.1006 |

**Baseline convergence remains open.** The sweep logs report an unmet 1e-10 tolerance. The final one-site refinement energies are higher than the preceding two-site sweep energies by about 0.41–0.42 mEh at M=500 and 0.10 mEh at M=1000. A two-site local sweep energy and a retained truncated-state expectation need not be the same quantity. We must retain and evaluate checkpoints on both sides of that transition before attributing this difference to a software bug or claiming a converged comparison. The existing `passed` flags certify the stated physical/replay checks, not ground-state or finite-M optimization convergence.

The best retained M=1000 state is 0.3490 mEh above the full reference and 0.1115 mEh above the previous Arm A state, with about 20 minutes optimization and 13.5 GiB peak RSS; these are solver costs, not complete end-to-end costs including the orbital preparation. This is useful baseline evidence, not quantum benefit.

Next: audit and converge the retained DMRG comparison, then evaluate the feasible five-seed 1,000-shot fragment subset. Larger cases still need a validated compressed backend or a separately justified cap. No low-shot reconstruction energy comparison or proposal training has run in this batch.

Evidence: [completion review](../results/hybrid_20261106/COMPLETION_REVIEW.json), [final controller state](../results/hybrid_20261106/status_final.json), and the four `dmrg_*` reference/replay pairs in that results directory.
