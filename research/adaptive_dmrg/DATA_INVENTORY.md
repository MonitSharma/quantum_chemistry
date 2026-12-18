# N₂ archive inventory

Snapshot on 15 December 2026, Singapore time. Scope is classical 14-electron, 28-orbital ground-state DMRG. [File manifest](../../results/adaptive_dmrg/inventory.csv) gives local paths, byte counts and SHA-256 values. [Server snapshot](../../results/adaptive_dmrg/server.json) records selected remote file hashes, wrapper markers and directory sizes. Local raw hashes depend on checkout line endings. Receipt and QAT comparisons normalize CRLF to LF.

## Authority and custody

| Location | Evidence and use |
|---|---|
| Local `main` at `9c89049804a8b62294b90607b8fc41bf1f240b9f` | MonitSharma/quantum_chemistry, with pre-existing changes including status pages and audit certificates. Input hashes describe this working copy. The [ledger](../../results/project_state/CANONICAL_STATUS.json) and individual receipts supersede the September planning context. |
| SMU `/home/hclau/quantum_chemistry_main` | `main` at `cf3762f`. October D₂h NO and refined-NO runs remain untracked under `results`. Compact copies live locally under [server_campaigns_20261006](../../results/server_campaigns_20261006/). |
| SMU `/home/hclau/swarm_runs/n2/m2_high_m/R*/scratch` | November KET and replay files. [High-M archive](../../results/n2_swarm/high_m/) holds progress, replay and fit diagnostics. All 19 October/November progress and replay pairs match the remote copies after LF normalization. No tensor was loaded or re-evaluated here. |
| SMU `/home/hclau/quantum_chemistry_n2` | Historical `n2` at `38614df`. Use the [October manifest](../../results/reviews/20261006/N2_SERVER_ARCHIVE_MANIFEST.json) for original logs, retained tensors and server-only paths. The new snapshot lists scratch files by directory. Old absolute paths in receipts can be obsolete. |
| SMU `/home/hclau/quantum_chemistry` | Historical `2fe2s` at `8665b4a` and shared Python environment. No synchronization, branch changes or calculations. |

The SMU name was LHC-104-070. All three worktrees contained existing changes or untracked files. The [N₂ status](../n2/STATUS.md) and [M2 report](../n2/MILESTONE2_HIGH_M_REPORT.md) locate the current classical curve. Later small active-space hardware experiments do not update these reference energies.

## What the tables cover

| Source under results | Run or summary rows | Stages | Observed sweeps | Interpretation |
|---|---:|---:|---:|---|
| production_fresh/n2_curve | 1 | 2 | 40 | Early 0.80 Å run |
| thread_calibration_20260723T095556Z | 3 | 6 | 30 | 3.00 Å thread tests |
| n2_overnight_20260723T113441Z | 7 | 16 | 192 | Order, depth and seeds |
| n2_3p0_gaopt* | 2 | 6 | 104 | GAOPT and longer schedule, two entropy arrays |
| n2_phase2 | 33 | 102 | 1,636 | Memory, ordering, production, corrective, interrupted, follow-up and directional work, including two prepared clones |
| n2_d2h_no_feasibility_20261005 | 5 | 20 | 0 | Stage logs, including an M=3000 memory failure. Rebuilt PySCF Hamiltonian without tensor verification |
| n2_dissociation_curve.json | 9 | 18 | 0 | Legacy aggregate M=250/500. Overlap with other runs is unknown |
| server_campaigns_20261006/n2* | 10 | 89 | 366 | Nine ladders and a fresh 1.50 Å refined ladder |
| n2_swarm/high_m | 9 | 23 | 131 | November continuations only |
| **Total** | **79** | **282** | **2,499** | **63 identifiers with individual sweeps, nine distinct distances** |

These are archive records, not independent samples. H₄ smoke tests, selected-CI, teacher projections, variational quantum, emulator and hardware outputs are excluded from the MPS trajectories. In particular the teacher validation residual measures a sparse projected state. Other materials in the manifest provide context. Archived curve summaries, METADATA copies, inherited ladders and duplicate compressed audit logs are not new experiments.

The other programmes are future external tests. [2Fe–2S](../2fe2s/STATUS.md) has a 30e/20o variational record with residual qualifications. [4Fe–4S](../4fe4s/STATUS.md) has a 54e/36o finite-M result with strong dependence on orbital localization and spin pairing. Neither supplies independent validation observations here.

## Hamiltonians, states and implementation

* [Nine QAT FCIDUMPs](../../benchmarks/hamiltonians/qat_n2_ccpvdz/) and nine live files under `/home/hclau/quantum_chem/weekend_budget_sqd/inputs/hamiltonians/n2_ccpvdz` have separate hashes. We checked live hashes against the ledger, QAT against receipts and rotated files against their replay hashes. A hash identifies bytes. Equivalence requires a transformation and tensor checks.
* [U matrices and certificate](../../results/n2_swarm/u_equivalence/) map QAT, live and natural orbital representations. Use `U_qat_to_refined_no` for the refined 1.50 Å branch. Local checks found max |UᵀU−I| ≤ 1.34×10⁻¹⁵ for the selected matrices. The original 0.80–1.00 Å D₂h preparations exceeded the 10⁻¹² Eh tensor threshold. November rotated QAT directly for these three. Preserve both outcomes.
* [October worker](../../scripts/server/n2_d2h_no_worker.py) builds canonical orbitals, obtains a 1-RDM, diagonalizes by irrep, rotates integrals and reorders orbitals. Canonical M=250/500 have stage energies only. Each NO run starts with 12 M=250 sweeps summarized by one energy. The M=500–4000 ladder ends with a two-site pass and three one-site passes during polish. [Refinement](../../scripts/server/n2_refine_no.py) reuses the earlier state to construct a new basis and repeats optimization through 5000. [October replay](../../scripts/server/n2_replay.py) computes ⟨H⟩/⟨1⟩.
* The [high-M driver](../../scripts/n2_swarm/n2_high_m_campaign.py) copies the source scratch and inherits the reported ladder. The actual source is the **polished** KET. October polish must be restored from the parent. November adds six M=5000 sweeps except at 1.50 Å, then six M=6000 where scheduled, eight at 2.00 Å. Short bonds end at 5000. Five further passes polish the state. The server driver variants differ from the repository version. The schedule function was checked in both, and the archived one-site restart is consistent with the log and tail weights. The key `two_site_sweep_energy` alone cannot establish a two-site update. The [block2 API](https://block2.readthedocs.io/en/latest/api/pyblock2.html) conditions the switch on the initial dot count.
* [Historical driver](../../chemistry/validate/dmrg.py) stores optimizer and sometimes in-memory retained energies separately. [Fresh audits](../../results/audits/n2_m2_full_9geoms_independent_verify.json) cover the nine finals only. The analysis used archived receipts. Scratch sizes and file presence do not verify tensor contents.

## Reading the CSV files

All tables are under [results/adaptive_dmrg](../../results/adaptive_dmrg/). Blank means unavailable or inapplicable. Zero is a recorded value or an explicit schedule setting. Arrays and objects use JSON. Energies are Eh unless marked µEh, R_A is Å, times are seconds unless marked hours, disk is bytes and RSS is GiB.

| File | Key and interpretation |
|---|---|
| runs.csv | Join by run for R, CAS, parent, representation, status, hashes, orbital order, threads, clock boundaries, memory and scratch. All 19 recent records include server paths. Snapshot bytes are current logical file sizes, distinct from peak disk. The 3.00 Å interrupted worker and two prepared clones inherited parent resource counters. These are blanked. The interrupted process-tree peak survives separately. |
| stages.csv | (run, stage) in execution order, including repeated M, summaries and failures. Reported totals remain at stage level. RSS can be a running high-water mark. Do not sum it. |
| sweeps.csv | (run, stage, sweep), one-based within stage. M is requested, actual_M comes from block2 where present. Positive improvement is previous minus current in µEh, reset at stage boundaries. Retained values are separate from optimizer energies. Noise and Davidson thresholds labeled driver are reconstructed settings. Legacy two_site_inferred follows the random-MPS default and driver, without a logged dot observation. Only zero-noise October two-site ladder rows qualify for the DW screen. |
| log_pairs.csv | 559 sweep pairs matched by campaign and ordered M/energy sequences at log precision. Block2 elapsed time is cumulative within a call. solver_s differences use the printed sweep counter reset. Only 26 follow-up rows have separate sweep wall timings. No interpolation of missing times or directions. |
| replays.csv | 56 observations including 19 worker replays, nine second audits, legacy checks, two interrupted-state evaluations and gauge controls. scope and source distinguish comparisons. Audit delta compares against worker replay. Other matched deltas compare with the source value. Gauge-only identifiers have no optimizer rows. Legacy report values retain their original normalization convention. Missing gate results remain blank. |
| occupations.csv | 43 arrays. Basis inputs, replay eigenvalues, historical analyses and rounded feasibility inputs have different roles. Replay values must never reach prefix models. Two GAOPT best-state vectors of 27 bipartite entropies supply run-level means and maxima. No per-sweep entropy or energy variance was recovered. |
| endpoints.csv | Ten October checkpoints with final labels and diagnostic features. Both 1.50 Å rows share a target. High-M ladder gaps are optimizer differences. |
| paired.csv, policies.csv, logo.csv | Geometry-level stopping outcomes, aggregate metrics and exploratory held-out predictions, respectively. All are development outputs. |

The build verifies input structure and fails on missing required files. An optional new observation can be made after the mandated preflight with `Get-Content -Raw scripts/adaptive_dmrg/snapshot.py | ssh smu_server python3 -`. Save a separate candidate and compare it before changing the frozen snapshot. The normal build never connects to the host.

## Additional forecasting tables

[prefix_inputs.csv](../../results/adaptive_dmrg/prefix_inputs.csv) and [prefix_labels.csv](../../results/adaptive_dmrg/prefix_labels.csv) join by R_A and prefix_M. Keep them separate until scoring or constructing training folds. prefix_predictions and prefix_errors add a target, while prefix_probabilities, prefix_calibration, screen_pairs and screen_policies use tolerance. The pair tables include R_A and summaries average over held-out geometries. See [early forecasts](EARLY_FORECASTS.md) for precise labels and model settings.
