# BUDGET-SQD results index

## 0. Completed 2Fe–2S classical closeout

The current live-QAT `2Fe–2S (30e,20o)` Hamiltonian has an independently
certified variational result `rho = -116.60560899122787 Eh`, with a durable
normalized CI vector and fresh Hamiltonian-action replay. This is a one-sided
bound, not an exact or fully converged eigenvalue claim. See the complete
[closeout evidence package](../results/2fe2s_classical_closeout/),
[canonical project state](../results/project_state/CANONICAL_STATUS.json) and the
[closeout evidence package](../results/2fe2s_classical_closeout/).

This is the navigation page for the evidence on `main`. It separates scientific strata and distinguishes completed results from pending or historical material.

## 0.1 2Fe–2S Block2 DMRG / MPS ladder

The M=1000 and M=2000 reference records and the live M=4000 resource probe are
summarized in the [Block2 DMRG ladder and quantum exploration guide](../research/2fe2s/classical/BLOCK2_DMRG_LADDER.md).
The M=4000 production history is live on the HPC server; consult the guide's
status command rather than treating a committed progress snapshot as current.

## 1. Executive conclusions

### Active continuation: B5 correlated-support gate

The current phase is a zero-HQC correlated-support and QAT-readiness gate. The B4 backend audit and the frozen H2-1 physical-transfer strata are complete; the corrected B5 local screens remain well above the QAT thresholds, so no emulator or physical execution is authorized from this checkpoint.

The latest basis-validated canonical local result is the G8/D32 measured-support
EN recovery: `-116.42138990799783 Eh` at `K=25000`, with explicit Rayleigh and
residual checks. It remains 158.610 mHa above the `-116.58 Eh` gate. The
previously reported `-116.45887534479947 Eh` deterministic-walk endpoint used
a natural-orbital sample archive with the canonical Hamiltonian and is retained
as a basis-mismatched diagnostic only. The historical `-116.4199865975137 Eh`
continuation also failed raw-archive reproduction and is not promoted as
canonical evidence. The public Davidson natural top-512 support is a separate
classical reference at `-116.48626027879892 Eh`; its full vector is not locally
available and is not inserted into quantum proposals or recovery.
The latest held-out guided-support graph screens were weaker: the best
completed 1,000-shot variant reached 63 unique determinants and 0.7434 guided
support weight, with no K=100 recovery because of support shortfall.

- [B4 calibration report](BUDGET_SQD_2FE2S_B4_BACKEND_CALIBRATION.md)
- [B4 decision record](../results/qat_phase_b4_2fe2s/b4_decision_record.json)
- [B4 backend result](../results/qat_phase_b4_2fe2s/dice/production_result.json)
- [B4 sampler audit](../results/qat_phase_b4_2fe2s/sampler_audit.json)
- [canonical LUCJ structured recovery](../results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery.json)
- [canonical G8/D32 K=25,000 incremental recovery](../results/qat_phase_b5_2fe2s/recovery/canonical_g8_d32_incremental_core1000_25000.json)
- [structured recovery-axis screen](../results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery_axis_screen.json)
- [2,000-shot canonical-LUCJ continuation](../results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j8_L2_scale_4p0_2k.json)
- [canonical angle/graph follow-up: scale 6](../results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j8_L2_scale_6p0_1k.json)
- [canonical angle/graph follow-up: scale 8](../results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j8_L2_scale_8p0_1k.json)
- [canonical angle/graph follow-up: J16](../results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j16_L2_scale_4p0_1k.json)
- [canonical combined-spin control: J16](../results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_combined_j16_L2_scale_4p0_1k.json)
- [canonical same-spin control: J16](../results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_same_spin_j16_L2_scale_4p0_1k.json)
- [guided Davidson 512 support manifest](../results/qat_phase_b5_2fe2s/davidson/optimized_512_support_manifest.json)
- [guided Davidson 512 support analysis](../results/qat_phase_b5_2fe2s/davidson/optimized_512_support_analysis.json)
- [local overlap with guided Davidson support](../results/qat_phase_b5_2fe2s/davidson/optimized_512_local_overlap.json)
- [held-out guided-support correlation graph](../results/qat_phase_b5_2fe2s/correlations/guided_support_correlation_graph.json)
- [guided-support J8/L2/scale=4 screen](../results/qat_phase_b5_2fe2s/local_sampling/guided_support_sampler_screen.json)
- [guided-support angle/graph scan artifacts](../results/qat_phase_b5_2fe2s/local_sampling/)
- [Dice complete transition screen](../results/qat_phase_b5_2fe2s/local_sampling/dice_complete_transition_all_L2_screen.json)
- [Dice complete transition runner](../scripts/qat_phase_b5/run_dice_complete_transition_screen.py)
- [Dice complete transition measured-only recovery](../results/qat_phase_b5_2fe2s/recovery/dice_complete_all_G64_L2_A0p15_recovery.json)
- [primary-plus-Dice measured ensemble recovery](../results/qat_phase_b5_2fe2s/recovery/primary_plus_dice_complete_ensemble_recovery.json)
- [Dice overlap-optimized transition diagnostics](../results/qat_phase_b5_2fe2s/local_sampling/dice_overlap_optimized_transition_givens38_one_sided_screen.json)
- [large-support recovery runtime diagnostic](../results/qat_phase_b5_2fe2s/recovery/large_support_recovery_runtime_diagnostic.json)
- [measured-only recovery-order diagnostic](../results/qat_phase_b5_2fe2s/recovery/measured_recovery_ordering_screen.json)
- [bounded measured-support recovery screen](../results/qat_phase_b5_2fe2s/recovery/large_support_recovery_fast_screen.json)
- [dense cross-spin architecture runtime diagnostic](../results/qat_phase_b5_2fe2s/local_sampling/cross_spin_architecture_runtime_diagnostic.json)
- [deep EN recovery to 2,500](../results/qat_phase_b5_2fe2s/recovery/large_support_recovery_deep_2500_v2.json)
- [deep EN recovery to 5,000](../results/qat_phase_b5_2fe2s/recovery/large_support_recovery_deep_5000.json)
- [full measured-support bounded comparison](../results/qat_phase_b5_2fe2s/recovery/large_support_recovery_full_measured_2500_one_iter.json)
- [full measured-support runtime diagnostic](../results/qat_phase_b5_2fe2s/recovery/large_support_recovery_full_measured_runtime_diagnostic.json)
- [MP2-initialized LUCJ screen](../results/qat_phase_b5_2fe2s/local_sampling/mp2_initialized_lucj_screen.json)
- [MP2-derived fixed-Givens Jastrow screen](../results/qat_phase_b5_2fe2s/local_sampling/mp2_jastrow_fixed_givens_screen.json)
- [public natural-reference validation](../results/qat_phase_b5_2fe2s/reference/public_natural_reference_validation.json)
- [public natural top-512 projected-energy report](../results/qat_phase_b5_2fe2s/reference/public_natural_top512_rediagonalization.json)
- [natural-basis correlated screen](../results/qat_phase_b5_2fe2s/local_sampling/natural_basis_correlated_screen.json)
- [held-out natural target-graph screen](../results/qat_phase_b5_2fe2s/local_sampling/natural_target_graph_screen.json)
- [natural target-graph angle sweep](../results/qat_phase_b5_2fe2s/local_sampling/natural_target_graph_gjg_angle_sweep.json)
- [natural target-graph J=0.30 follow-up](../results/qat_phase_b5_2fe2s/local_sampling/natural_target_graph_gjg_j0p30.json)
- [natural target-graph J=1.00 follow-up](../results/qat_phase_b5_2fe2s/local_sampling/natural_target_graph_gjg_j1p00.json)
- [sparse natural target-graph size scan](../results/qat_phase_b5_2fe2s/local_sampling/natural_target_graph_sparse_jcount_screen.json)
- [compressed mixed-spin double screen](../results/qat_phase_b5_2fe2s/local_sampling/target_double_excitation_screen.json)
- [32-generator double runtime diagnostic](../results/qat_phase_b5_2fe2s/local_sampling/target_double_excitation_screen_J32_runtime_diagnostic.json)
- [Hamiltonian-ranked sparse double screen](../results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_double_sparse_screen.json)
- [canonical-FCIDUMP Hamiltonian double screen](../results/qat_phase_b5_2fe2s/local_sampling/canonical_hamiltonian_double_sparse_screen.json)
- [canonical Givens--double--Givens screen](../results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_screen.json)
- [canonical Givens--double--Givens G12 runtime diagnostic](../results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g12_d32.json)
- [canonical Givens--double--Givens runner](../scripts/qat_phase_b5/run_canonical_givens_double_sparse_screen.py)
- [Hamiltonian-ranked sparse high-angle screen](../results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_double_sparse_screen_high.json)
- [Hamiltonian-ranked correlated sparse screen](../results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_correlated_sparse_screen.json)
- [DMRG transition-derived sampler screen](../results/qat_phase_b5_2fe2s/local_sampling/dmrg_transition_sampler_screen.json)
- [DMRG-derived sparse double screen](../results/qat_phase_b5_2fe2s/local_sampling/dmrg_double_sparse_screen.json)
- [DMRG natural-orbital sampler screen](../results/qat_phase_b5_2fe2s/local_sampling/dmrg_natural_sampler_screen.json)
- [production DMRG M=1000 reference summary](../results/qat_phase_b5_2fe2s/reference/production_dmrg_reference_summary.json)
- [production DMRG staged result](../results/qat_phase_b5_2fe2s/dmrg/production_fiedler_seed1234/2fe_2s_30e_20o/laptop_fiedler_seed1234/result.json)
- [Hamiltonian-only rank-3 sparse screen](../results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_triple_sparse_screen.json)
- [Hamiltonian-only rank-3 sparse runner](../scripts/qat_phase_b5/run_hamiltonian_triple_sparse_screen.py)
- [20,000-shot LUCJ runtime diagnostic](../results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j8_L2_scale_4p0_20k_runtime_diagnostic.json)
- [partial SU(2)-CSF to Sz expansion diagnostic](../results/qat_phase_b5_2fe2s/dmrg/su2_sz_determinant_expansion_partial.json)
- [expanded partial-MPS spin graph](../results/qat_phase_b5_2fe2s/correlations/expanded_dmrg_spin_graph.json)
- [expanded-DMRG graph sampler screen](../results/qat_phase_b5_2fe2s/local_sampling/expanded_dmrg_spin_graph_signed_j8_mps64.json)
- [expanded-DMRG graph angle/ordering summary](../results/qat_phase_b5_2fe2s/local_sampling/expanded_dmrg_spin_graph_angle_sweep_summary.json)
- [expanded-DMRG graph scale 0.25](../results/qat_phase_b5_2fe2s/local_sampling/expanded_dmrg_spin_graph_signed_j8_mps64_s025.json)
- [expanded-DMRG graph scale 2](../results/qat_phase_b5_2fe2s/local_sampling/expanded_dmrg_spin_graph_signed_j8_mps64_s2.json)
- [expanded-DMRG graph J16](../results/qat_phase_b5_2fe2s/local_sampling/expanded_dmrg_spin_graph_signed_j16_mps64.json)
- [expanded-DMRG graph J24](../results/qat_phase_b5_2fe2s/local_sampling/expanded_dmrg_spin_graph_signed_j24_mps64.json)
- [expanded-DMRG graph canonical-LUCJ ordering](../results/qat_phase_b5_2fe2s/local_sampling/expanded_dmrg_spin_graph_signed_j8_mps64_lucj.json)
- [expanded-DMRG graph uniform-angle control](../results/qat_phase_b5_2fe2s/local_sampling/expanded_dmrg_spin_graph_uniform_j8_mps64.json)
- [expanded-DMRG direct runtime diagnostic](../results/qat_phase_b5_2fe2s/local_sampling/expanded_dmrg_spin_graph_direct_runtime_diagnostic.json)
- [dense cross-spin scale-1 runtime diagnostic](../results/qat_phase_b5_2fe2s/local_sampling/cross_spin_architecture_scale1_runtime_diagnostic.json)
- [natural-basis measured Ext-SQD recovery](../results/qat_phase_b5_2fe2s/recovery/natural_measured_recovery_g0p48_2500.json)
- [two-stratum sampler ensemble recovery](../results/qat_phase_b5_2fe2s/recovery/sampler_ensemble_recovery.json)
- [single-stratum ensemble control](../results/qat_phase_b5_2fe2s/recovery/correlated_sampler_best_10k_recovery.json)
- [matched 99-anchor ensemble ablation](../results/qat_phase_b5_2fe2s/recovery/sampler_ensemble_recovery_anchor99_5000.json)
- [sampler ensemble recovery runner](../scripts/qat_phase_b5/run_sampler_ensemble_recovery.py)
- [higher-rank recovery runner](../scripts/qat_phase_b5/run_higher_rank_recovery_screen.py)
- [higher-rank recovery summary](../results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_summary.json)
- [higher-rank recovery runtime diagnostics](../results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_runtime_diagnostics.json)
- [higher-rank EN recovery, K=2,500](../results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_core500_2500.json)
- [higher-rank ASCI recovery, K=2,500](../results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_core500_asci_2500.json)
- [higher-rank EN recovery, K=5,000](../results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_core500_batch1000_5000.json)
- [higher-rank EN recovery, K=10,000](../results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_core500_batch1000_10000.json)
- [higher-rank EN recovery, K=15,000](../results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_core500_15000.json)
- [K=15,000 ordered determinant manifest](../results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_core500_15000_determinants.json)
- [incremental higher-rank EN recovery, K=25,000](../results/qat_phase_b5_2fe2s/recovery/incremental_higher_rank_recovery_25000.json)
- [K=25,000 ordered determinant manifest](../results/qat_phase_b5_2fe2s/recovery/incremental_higher_rank_recovery_25000_determinants.json)
- [incremental higher-rank EN recovery, core=1,000, K=15,000](../results/qat_phase_b5_2fe2s/recovery/incremental_higher_rank_recovery_core1000_15000.json)
- [core=1,000 ordered determinant manifest](../results/qat_phase_b5_2fe2s/recovery/incremental_higher_rank_recovery_core1000_15000_determinants.json)
- [diverse measured-anchor recovery screen](../results/qat_phase_b5_2fe2s/recovery/diverse_anchor_recovery_screen.json)
- [diverse measured-anchor recovery runner](../scripts/qat_phase_b5/run_diverse_anchor_recovery.py)
- [low-rank factorized pair screen](../results/qat_phase_b5_2fe2s/local_sampling/low_rank_pair_factorized_screen.json)
- [low-rank factorized pair runner](../scripts/qat_phase_b5/run_low_rank_pair_factorized_screen.py)
- [spin-exchange sparse screen](../results/qat_phase_b5_2fe2s/local_sampling/spin_exchange_sparse_screen.json)
- [spin-exchange occupied--virtual coverage rerun](../results/qat_phase_b5_2fe2s/local_sampling/spin_exchange_sparse_cross_coverage.json)
- [spin-exchange asymmetric coverage rerun](../results/qat_phase_b5_2fe2s/local_sampling/spin_exchange_asymmetric_coverage.json)
- [interleaved Givens/mixed-double screen](../results/qat_phase_b5_2fe2s/local_sampling/interleaved_double_givens_screen.json)
- [interleaved Givens/mixed-double runner](../scripts/qat_phase_b5/run_interleaved_double_givens_screen.py)
- [three-body Jastrow screen](../results/qat_phase_b5_2fe2s/local_sampling/three_body_jastrow_screen.json)
- [three-body Jastrow runner](../scripts/qat_phase_b5/run_three_body_jastrow_screen.py)
- [independent-spin uniform random-angle control](../results/qat_phase_b5_2fe2s/local_sampling/independent_spin_givens_screen.json)
- [independent-spin uniform random-angle runner](../scripts/qat_phase_b5/run_independent_spin_givens_screen.py)
- [randomized correlated-double ensemble screen](../results/qat_phase_b5_2fe2s/local_sampling/randomized_double_ensemble_high_screen.json)
- [randomized correlated-double ensemble runner](../scripts/qat_phase_b5/run_randomized_double_ensemble_screen.py)
- [randomized ensemble incremental recovery](../results/qat_phase_b5_2fe2s/recovery/incremental_randomized_ensemble_core1000_10000.json)
- [shared-angle spin-adapted double-group screen](../results/qat_phase_b5_2fe2s/local_sampling/spin_adapted_double_group_screen.json)
- [shared-angle spin-adapted double-group runner](../scripts/qat_phase_b5/run_spin_adapted_double_group_screen.py)
- [multi-reference seeded double screen](../results/qat_phase_b5_2fe2s/local_sampling/multireference_seeded_double_screen.json)
- [multi-reference seeded double runner](../scripts/qat_phase_b5/run_multireference_seeded_double_screen.py)
- [stochastic Hamiltonian walk screen](../results/qat_phase_b5_2fe2s/local_sampling/stochastic_hamiltonian_walk_screen.json)
- [stochastic Hamiltonian walk reproducibility pilot](../results/qat_phase_b5_2fe2s/local_sampling/stochastic_hamiltonian_walk_pilot_20260815.json)
- [stochastic Hamiltonian walk runner](../scripts/qat_phase_b5/run_stochastic_hamiltonian_walk_screen.py)
- [broader-anchor L2/T=0.5 recovery](../results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_L2_T0p5_core1000_10000.json)
- [Hamiltonian-walk incremental recovery](../results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_10000.json)
- [Hamiltonian-walk incremental recovery, K=25,000](../results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_25000.json)
- [Hamiltonian-walk incremental recovery, K=50,000](../results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_50000.json)
- [Hamiltonian-walk incremental recovery, K=100,000](../results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_100000.json)
- [held-out adaptive Jastrow follow-up](../results/qat_phase_b5_2fe2s/local_sampling/adaptive_jastrow_followup_20260815.json)
- [spin-exchange sparse runner](../scripts/qat_phase_b5/run_spin_exchange_sparse_screen.py)
- [density-assisted hopping screen](../results/qat_phase_b5_2fe2s/local_sampling/density_assisted_hopping_screen.json)
- [density-assisted hopping, 20,000-shot replay](../results/qat_phase_b5_2fe2s/local_sampling/density_assisted_hopping_s045_20k.json)
- [rank-4 pair-transfer screen](../results/qat_phase_b5_2fe2s/local_sampling/rank4_pair_transfer_hamiltonian_core8_screen.json)
- [partial-DMRG expanded-support mapping diagnostic](../results/qat_phase_b5_2fe2s/dmrg/dmrg_expanded_support_mapping_diagnostic.json)
- [heterogeneous G-J-G runner](../scripts/qat_phase_b5/run_heterogeneous_gjg_screen.py)
- [heterogeneous G-J-G full-scaffold runtime diagnostic](../results/qat_phase_b5_2fe2s/local_sampling/heterogeneous_gjg_screen.json)
- [heterogeneous G-J-G eight-pair scale-2 confirmation](../results/qat_phase_b5_2fe2s/local_sampling/heterogeneous_gjg_8pair_s2_5k_screen.json)
- [heterogeneous G-J-G spin-asymmetric confirmation](../results/qat_phase_b5_2fe2s/local_sampling/heterogeneous_gjg_8pair_spin_asym_5k_screen.json)
- [higher-rank HCI control, K=2,500](../results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_core500_hci_2500.json)
- [measured-anchor sweep, EN core 99](../results/qat_phase_b5_2fe2s/recovery/measured_anchor_sweep_en_core99_k2500.json)
- [measured-anchor sweep, EN core 500 runtime diagnostic](../results/qat_phase_b5_2fe2s/recovery/measured_anchor_sweep_en_k2500_runtime_diagnostic.json)
- [higher-rank semantic replay diagnostic](../results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_core500_batch1000_5000_optimized.json)
- [CCSD-seeded LUCJ local runtime diagnostic](../results/qat_phase_b5_2fe2s/local_sampling/ccsd_seeded_lucj_runtime_diagnostic.json)
- [cross-spin Jastrow angle-sweep summary](../results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_cross8_angle_sweep_summary.json)
- [dense onsite cross-spin LUCJ screen](../results/qat_phase_b5_2fe2s/local_sampling/cross_spin_architecture_onsite_j20_s4_250.json)
- [dense shifted cross-spin LUCJ runtime diagnostic](../results/qat_phase_b5_2fe2s/local_sampling/cross_spin_architecture_shifted_j20_s4_250_runtime_diagnostic.json)
- [single-candidate cross-spin selector](../scripts/qat_phase_b5/run_cross_spin_architecture_screen.py)
- [narrow LUCJ direct cuTensorNet screen](../results/qat_phase_b5_2fe2s/local_sampling/new_correlated_sampler_LUCJ_J8_L1_S1p5_250_direct.json)
- [narrow LUCJ Aer runtime diagnostic](../results/qat_phase_b5_2fe2s/local_sampling/new_correlated_sampler_LUCJ_J8_L1_S1p5_250_aer_runtime_diagnostic.json)
- [20-edge cross-spin G-J-G screen, 250 shots](../results/qat_phase_b5_2fe2s/local_sampling/cross_spin_j20_L1_S4_250.json)
- [20-edge cross-spin G-J-G confirmation, 2,000 shots](../results/qat_phase_b5_2fe2s/local_sampling/cross_spin_j20_L1_S4_2000.json)
- [core-2,000 recovery runtime diagnostic](../results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core2000_10000_runtime_diagnostic.json)
- [combined-spin J16/L1 G-J-G screen](../results/qat_phase_b5_2fe2s/local_sampling/combined_j16_L1_S4_2000.json)
- [spin-complete double angle-0.45 screen](../results/qat_phase_b5_2fe2s/local_sampling/spin_complete_double_M32_S16_A0p45.json)
- [adaptive Jastrow-angle runner](../scripts/qat_phase_b5/run_adaptive_jastrow_screen.py)
- [adaptive Jastrow runtime diagnostic](../results/qat_phase_b5_2fe2s/local_sampling/adaptive_jastrow_runtime_diagnostic.json)
- [production M=1000 MPS extraction runner](../scripts/qat_phase_b5/extract_saved_dmrg_reference.py)
- [production M=1000 MPS extraction runtime diagnostic](../results/qat_phase_b5_2fe2s/dmrg/production_m1000_extraction_runtime_diagnostic.json)
- [B5 recovery table](../results/qat_phase_b5_2fe2s/tables/table_06_recovery.csv)

| Question | Answer | Evidence |
|---|---|---|
| Did the emulator produce a reproducible candidate-specific result? | Yes, with emulator-only qualifications | [`results/budget_sqd_2fe2s/FINAL_REPORT.md`](../results/budget_sqd_2fe2s/FINAL_REPORT.md), [`candidate_fixed_budget_summary.json`](../results/budget_sqd_2fe2s/candidate_fixed_budget_summary.json) |
| Did physical H2-1 produce useful determinants? | Yes for the secondary `r=5` endpoint | [`v2/discovery_closeout.json`](../results/budget_sqd_2fe2s/physical_h2/v2/discovery_closeout.json) |
| Did physical H2-1 establish the primary `r=10` endpoint? | No; support was 5/10 and 6/10 in the two discovery jobs | [`primary_25/analysis.json`](../results/budget_sqd_2fe2s/physical_h2/v2/discovery/primary_25/analysis.json), [`primary_50/analysis.json`](../results/budget_sqd_2fe2s/physical_h2/v2/discovery/primary_50/analysis.json) |
| Did the study establish quantum advantage? | No | [`claim_audit.json`](../results/budget_sqd_2fe2s/physical_h2/claim_audit.json) |
| Is chemistry-informed design causality established? | No; emulator controls were incomplete | [`CLAIM_LEDGER.md`](../results/budget_sqd_2fe2s/CLAIM_LEDGER.md), [`generation_2_provider_failure_analysis.md`](../results/budget_sqd_2fe2s/generation_2_provider_failure_analysis.md) |
| Is the new v3 physical replication complete? | Yes, with qualification: 3/3 support-feasible and positive GQ, 1/3 registered-classical wins | [`v3/hqc_ledger.json`](../results/budget_sqd_2fe2s/physical_h2/v3/hqc_ledger.json), [`v3/protocol.json`](../results/budget_sqd_2fe2s/physical_h2/v3/protocol.json) |

## 2. Frozen scientific definition

- Candidate: `generation_2_hybrid_angle_3`
- Active space: 30 electrons / 20 orbitals / 40 qubits
- Primary endpoint: `K=100, r=10`
- Secondary endpoint: `K=100, r=5`
- Scientific HUGR lineage: `82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b`
- Quantum support ordering: frequency descending, first-seen shot ascending, then determinant integers
- No Hamiltonian reranking, angle optimization, classical padding, or cross-stratum pooling

Protocol and methods:

- [`BUDGET_SQD_2FE2S_METHOD.md`](BUDGET_SQD_2FE2S_METHOD.md)
- [`BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V2.md`](BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V2.md)
- [`BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md`](BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md)
- [`BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V3_R5_CONFIRMATION.md`](BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V3_R5_CONFIRMATION.md)
- [`BUDGET_SQD_H2_V3_CONFIRMATION_CLOSEOUT.md`](BUDGET_SQD_H2_V3_CONFIRMATION_CLOSEOUT.md)

## 3. Results by stratum

### Emulator: Helios-1E

The emulator result is candidate-specific. Generation 2 has five successful independent 100-shot jobs, positive fixed-budget gains at the primary endpoint, and positive mean excess over the strongest matched classical continuation. It does not establish chemistry-design attribution because several matched controls failed with the provider’s end-of-stream error.

Primary artifacts:

- [`helios_1e_phase3_jobs.json`](../results/budget_sqd_2fe2s/helios_1e_phase3_jobs.json)
- [`fixed_budget_quantum_reanalysis.json`](../results/budget_sqd_2fe2s/fixed_budget_quantum_reanalysis.json)
- [`independent_job_fixed_budget_statistics.json`](../results/budget_sqd_2fe2s/independent_job_fixed_budget_statistics.json)
- [`matched_classical_continuations_v3.json`](../results/budget_sqd_2fe2s/matched_classical_continuations_v3.json)
- [`generation_2_provider_failure_analysis.md`](../results/budget_sqd_2fe2s/generation_2_provider_failure_analysis.md)
- [`figures/`](../results/budget_sqd_2fe2s/figures/)

### Physical H2-1

H2-1 is a separate physical-transfer stratum. The smoke and HF control are baseline/diagnostic jobs. Protocol v2 then ran one 25-shot discovery job and one independently analyzed 50-shot extension.

| Job | Returned | Sector-valid | Anchor-novel | Fixed-budget result |
|---|---:|---:|---:|---|
| Smoke | 10 | 7 | 1 | Diagnostic only |
| HF control | 100 | 90 | n/a | Intermediate HF gate |
| v2 discovery | 25 | 19 | 5 | `r=5`: `GQ=0.01325952 Eh`, `ΔGbest=+0.01174721 Eh` |
| v2 extension | 50 | 34 | 6 | `r=5`: `GQ=0.00580034 Eh`, `ΔGbest=+0.00428803 Eh` |

Primary artifacts:

- [`physical_h2/README.md`](../results/budget_sqd_2fe2s/physical_h2/README.md)
- [`hqc_ledger.json`](../results/budget_sqd_2fe2s/physical_h2/hqc_ledger.json)
- [`physical_experiment_table.csv`](../results/budget_sqd_2fe2s/physical_h2/physical_experiment_table.csv)
- [`v2/discovery_closeout.json`](../results/budget_sqd_2fe2s/physical_h2/v2/discovery_closeout.json)
- [`forensics_v1/`](../results/budget_sqd_2fe2s/physical_h2/forensics_v1/)

#### V3 prospective confirmation

V3 is a completed confirmatory stratum. It used exactly 50 shots per independent
H2-1 job, at most three sequential primary jobs, and `K=100,r=5` as the
new-study primary endpoint. Fresh H2-1SC costing was 21 HQC/job at 95%
confidence; all three jobs completed, with 3/3 support-feasible results, 3/3
positive `GQ` values, 1/3 registered-classical wins, and finalized spend of
59.79 HQC.

Zero-HQC artifacts already completed:

- [`v3/zero_hqc_analysis/`](../results/budget_sqd_2fe2s/physical_h2/v3/zero_hqc_analysis/)
- [`v3/classical_robustness/`](../results/budget_sqd_2fe2s/physical_h2/v3/classical_robustness/)
- [`v3/figures/`](../results/budget_sqd_2fe2s/physical_h2/v3/figures/)
- [`v3/tables/`](../results/budget_sqd_2fe2s/physical_h2/v3/tables/)
- [`v3/costing/V3_COST_REPORT.md`](../results/budget_sqd_2fe2s/physical_h2/v3/costing/V3_COST_REPORT.md)

### Physical Helios-1

One 10-shot smoke job was submitted using the frozen scientific HUGR. The provider status remains queued as of 2026-08-12; no raw result or final cost exists. It must not be pooled with H2-1.

Artifacts:

- [`physical_phase4/jobs/H1/submission.json`](../results/budget_sqd_2fe2s/physical_phase4/jobs/H1/submission.json)
- [`physical_phase4/jobs/H1/status.json`](../results/budget_sqd_2fe2s/physical_phase4/jobs/H1/status.json)
- [`physical_phase4/program_manifest.json`](../results/budget_sqd_2fe2s/physical_phase4/program_manifest.json)

### Historical/legacy observations

Earlier N2, spanning-ansatz, IBM, S-CORE, and 4Fe-4S materials are preserved for provenance. They are not evidence for the current BUDGET-SQD claims. Start with [`docs/archive/`](archive/) only when historical context is needed.

## 4. Machine-readable ledgers and validation

- Emulator budget: [`emulator_budget_ledger_phase3.json`](../results/budget_sqd_2fe2s/emulator_budget_ledger_phase3.json)
- Physical H2-1 budget: [`physical_h2/hqc_ledger.json`](../results/budget_sqd_2fe2s/physical_h2/hqc_ledger.json)
- Claim audit: [`physical_h2/claim_audit.json`](../results/budget_sqd_2fe2s/physical_h2/claim_audit.json)
- H2 package validation: [`physical_h2/validation.json`](../results/budget_sqd_2fe2s/physical_h2/validation.json)
- Reproducibility manifest: [`REPRODUCIBILITY_MANIFEST.json`](../results/budget_sqd_2fe2s/REPRODUCIBILITY_MANIFEST.json)
- V3 protocol validator: [`validate_h2_v3_protocol.py`](../scripts/validation/validate_h2_v3_protocol.py)

The tracked `.npz` files under the BUDGET-SQD result package are the raw sample arrays and canonical Hamiltonian inputs required for reanalysis. Larger or transient simulator caches remain ignored by design.
