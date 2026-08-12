# BUDGET-SQD SCI QAT Phase-B-Restart Closeout

Status: `BR_SCI_COMPLETED_NO_QUANTUM_SEED_BENEFIT`

Hardware recommendation: `SCI_SIGNAL_TOO_WEAK_STOP_HARDWARE`

This closeout is local-only. It added zero real HQC, zero emulator HQC, zero provider calls, zero costing calls, and submitted zero physical jobs.

## Decision gate

The historical Phase-B stop at commit `99f5d3a39a64badb1ff1c08ac4d224704d8dcf56` remains preserved. Phase B.1 recovered the canonical live Tracker FCIDUMP and replayed the historical RHF preparation. The full 20-orbital transform is orthogonal to numerical precision; the forward one- and two-electron tensor residuals are at machine precision, the inverse replay is below `3e-13 Eh`, and the complete 400-determinant `(1,1)` many-body spectrum agrees below `2e-13 Eh`. The decision is therefore `B1_UNITARILY_EQUIVALENT`, not byte identity.

The historical H2 samples are admitted to SCI in the RHF basis under the physical-seed certificate. The decoder is frozen as the first 20 measured bits for alpha and the next 20 for beta. No bit permutation or Hamiltonian reranking was applied.

## Restart design

The restart uses the canonical Tracker Hamiltonian represented in the proven RHF basis, PySCF `selected_ci.kernel_fixed_space` followed by two deterministic `enlarge_space` cycles, and identical settings for all seeds:

| Setting | Value |
|---|---:|
| Active orbitals | 20 |
| Electrons | (15, 15) |
| Quantum jobs | 5 independent frozen H2 jobs + union |
| Classical methods | ASCI proposal, HF-coupling, MP2 proxy, diagonal-connected, uniform |
| Random controls | 1,000 seed-level replicates; 10 downstream SCI replicates |
| Seed spin space | matched 3 x 3 Cartesian space, dimension 9 |
| SCI selection cutoff | 0.005 |
| CI coefficient cutoff | 1e-4 |
| Expansion cycles | 2 |

All five independent physical H2 jobs were processed separately before the union. The matched classical runs use the same initial Cartesian dimension and the same downstream solver schedule. Random controls are reported as a distribution, not as a selected favorable comparison.

## Results

The best local SCI energy was `-116.399934612 Eh`, from the ASCI proposal. The live Tracker HCI reference is `-116.605425 Eh`; the best local SCI result is therefore `205.490 mHa` above that reference and no local trajectory crossed the target. The best quantum-seed result was `-116.399764211 Eh`, equal to the representative HF-only counterfactual to the reported precision and `0.170401 mHa` above the ASCI proposal.

The five independent physical seeds had a small spread under the fixed schedule, but none established a quantum-seed improvement over the strongest matched classical proposal. The random controls were substantially more variable and did not change that conclusion. Four of the five independent jobs supplied five tracked determinants under the matched-spin pilot schedule; `H2_v3_confirm_01` supplied four. In that job, three of four tracked joint determinants survived (`0.75`), with `360435:621559` filtered from the final selected support. Support survival alone is not evidence of energetic usefulness.

The conclusion is deliberately narrow:

1. The canonical Hamiltonian representation problem is resolved.
2. The historical H2 measurements can be decoded reproducibly in the RHF SCI basis.
3. The local fixed-schedule SCI pipeline runs and produces reproducible trajectories.
4. This restart does not show a downstream quantum-seed advantage or target-energy crossing.
5. No new hardware execution is justified by this evidence.

## Required ablations and robustness

The package contains HF-only, random-replacement, and strongest-classical-replacement counterfactual records. It also contains a five-job leave-one-out support diagnostic and 1,000 random seed-level controls. These are measurement/support diagnostics unless explicitly labelled downstream SCI; they are not presented as additional quantum executions.

## Resource and reproducibility accounting

The machine-readable resource ledger records `new_real_hqc_spent=0`, `new_emulator_hqc_spent=0`, `new_physical_jobs_submitted=0`, `provider_calls=0`, and `costing_calls=0`. The exact Hamiltonian hash, frozen sample hashes, seed manifest, solver settings, trajectories, survival records, tables, figures, and validation result are stored under `results/qat_phase_b_restart_2fe2s/`.

## Final claim boundary

The package supports a representation-resolution result and a reproducible local SCI analysis. It does not support a claim of quantum advantage, chemistry-design attribution, target-energy recovery, or readiness for a new Helios/H2 campaign. The correct next state is manuscript/report closeout and preservation of the zero-HQC audit, not another hardware submission.
