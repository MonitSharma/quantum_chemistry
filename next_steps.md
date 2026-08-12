# Next steps after the Phase-B-R zero-HQC SCI run

This file is the handoff note for continuing the run from another machine.

## Current state

- Working branch: `main`
- Historical Phase-B stop preserved at: `99f5d3a39a64badb1ff1c08ac4d224704d8dcf56`
- B1 Hamiltonian decision: `B1_UNITARILY_EQUIVALENT`
- B-R result: `BR_SCI_COMPLETED_NO_QUANTUM_SEED_BENEFIT`
- Hardware recommendation: `SCI_SIGNAL_TOO_WEAK_STOP_HARDWARE`
- New real HQC spent: `0`
- New emulator HQC spent: `0`
- New physical jobs submitted: `0`
- Provider calls and costing calls: `0`

## What was run

The canonical live Tracker FCIDUMP was resolved against the historical RHF representation by a full 20-orbital unitary-equivalence audit. The forward and inverse one-/two-electron tensor transformations and a complete 400-determinant many-body spectrum check passed at numerical precision.

The zero-HQC SCI restart then used the proven RHF representation of the canonical Tracker Hamiltonian, frozen historical H2 samples, and the same PySCF selected-CI schedule for every seed:

- 20 active orbitals, `(Nalpha, Nbeta) = (15, 15)`;
- five independent frozen H2 jobs plus their union;
- five matched classical proposal families: ASCI proposal, HF-coupling, MP2 proxy, diagonal-connected, and uniform;
- ten downstream random matched controls plus 1,000 random seed-level robustness controls;
- common initial 3×3 alpha/beta spin-string space, Cartesian dimension 9;
- two deterministic SCI expansion cycles;
- `select_cutoff = 0.005` and `ci_coeff_cutoff = 1e-4`.

## Main result

The best local SCI energy was:

```text
-116.399934612 Eh
```

It came from the ASCI proposal. The live Tracker HCI reference is:

```text
-116.605425 Eh
```

So the best local SCI result remained approximately `205.490 mHa` above the reference and no SCI trajectory crossed the target. The best quantum-seed result was approximately `-116.399764211 Eh`, which did not beat the ASCI proposal and was essentially the same as the HF-only counterfactual at the reported precision.

Interpretation: the B1 representation problem is solved, the historical H2 samples are decodable in the RHF SCI basis, and the local SCI pipeline is reproducible. This run does not establish a downstream quantum-seed advantage, chemistry-design attribution, or justification for another hardware campaign.

## Important generated files

Primary restart package:

- `results/qat_phase_b_restart_2fe2s/campaign_manifest.json`
- `results/qat_phase_b_restart_2fe2s/resource_accounting.json`
- `results/qat_phase_b_restart_2fe2s/solver/solver_summary.json`
- `results/qat_phase_b_restart_2fe2s/seeds/seed_manifest.json`
- `results/qat_phase_b_restart_2fe2s/trajectories/sci_trajectories.csv`
- `results/qat_phase_b_restart_2fe2s/trajectories/sci_trajectories.json`
- `results/qat_phase_b_restart_2fe2s/survival/seed_survival.json`
- `results/qat_phase_b_restart_2fe2s/matched_classical/matched_classical_runs.json`
- `results/qat_phase_b_restart_2fe2s/ablations/counterfactual_ablations.json`
- `results/qat_phase_b_restart_2fe2s/ablations/random_seed_robustness.json`
- `results/qat_phase_b_restart_2fe2s/ablations/leave_one_job_out_support.json`
- `results/qat_phase_b_restart_2fe2s/tracker_comparison/live_tracker_comparison.json`
- `results/qat_phase_b_restart_2fe2s/tracker_comparison/electronic_structure_comparison.json`
- `results/qat_phase_b_restart_2fe2s/reports/table_final_sci_comparison.md`
- `results/qat_phase_b_restart_2fe2s/reports/table_final_sci_comparison.csv`
- `results/qat_phase_b_restart_2fe2s/reports/table_discovery_trajectories.csv`
- `results/qat_phase_b_restart_2fe2s/figures/` — eight generated PNG figures
- `results/qat_phase_b_restart_2fe2s/validation/phase_b_restart_validation.json`

B1 provenance and admission evidence:

- `results/qat_phase_b1_2fe2s2/hamiltonian/`
- `results/qat_phase_b1_2fe2s2/provenance/`
- `results/qat_phase_b1_2fe2s2/validation/physical_seed_basis_certificate.json`
- `results/qat_phase_b1_2fe2s2/reports/PHASE_B1_FINAL_REPORT.md`
- `docs/BUDGET_SQD_SCI_QAT_PHASE_B1_HAMILTONIAN_RESOLUTION.md`
- `docs/BUDGET_SQD_SCI_QAT_PHASE_B_RESTART_PROTOCOL.md`
- `docs/BUDGET_SQD_SCI_QAT_PHASE_B_RESTART_FINAL_REPORT.md`

## Validation on the next machine

From the repository root, run:

```bash
python scripts/validation/validate_qat_phase_b1.py
python scripts/validation/validate_qat_phase_b_restart.py
```

The expected restart validation result is `PASS`, with zero new HQC and `submission_permitted: false`.

To inspect the result without rerunning anything:

```bash
cat results/qat_phase_b_restart_2fe2s/reports/table_final_sci_comparison.md
cat results/qat_phase_b_restart_2fe2s/resource_accounting.json
cat results/qat_phase_b_restart_2fe2s/validation/phase_b_restart_validation.json
```

The SCI rerun is optional because all scientific outputs are committed. If it is needed for reproducibility, use the repository's PySCF environment and run:

```bash
python scripts/qat_phase_b_restart/run_sci_campaign.py
python scripts/qat_phase_b_restart/run_counterfactual_ablations.py
python scripts/qat_phase_b_restart/summarize_sci_campaign.py
python scripts/validation/validate_qat_phase_b_restart.py
```

Do not run a provider submission or costing script as part of this handoff.

## Recommended next steps

1. Pull `main` and verify the B1 and B-R validators.
2. Review the final comparison table, live Tracker comparison, and the eight figures.
3. Keep all experimental artifacts and historical H2 samples frozen.
4. Complete the manuscript around the defensible claims: representation resolution, reproducible fixed-schedule SCI, and the negative downstream-seed result.
5. Do not submit another Helios-1, Helios-1SC, H2-1, H2-1E, or H2-1H job unless a new prospective protocol is approved after this closeout.
6. Do not use “quantum advantage” in the title or principal claim.

The current conservative stopping point is intentional: the evidence is useful and reproducible, but it does not justify spending additional HQCs.
