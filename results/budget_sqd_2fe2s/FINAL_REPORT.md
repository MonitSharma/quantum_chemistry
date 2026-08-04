# BUDGET-SQD [2Fe–2S] final report

## Implemented and repaired

The exact-joint determinant representation, full PySCF projected-matrix oracle, portable resource accounting, classical proposal campaign with common provenance, eight executable number-preserving circuits, local ideal/noisy sample ingestion, frozen BUDGET-SQD S-CORE policy/ablation wrapper, Nexus-native Guppy/HUGR Helios costing, exact-joint augmentation benchmark, block2 DMRG smoke and CSF coefficient extraction adapter, structural curve metadata refresh, and hardware safety gates are implemented. Legacy hardware artifacts were preserved.

## Validation and numerical work

The default WSL suite passes with 34 tests, and the integration-marked suite independently passes with 19 tests (34 deselected).

The WSL `.venv-qtm` environment was used with the RTX 3070 visible through WSL. CUDA-Q 0.15.0 selected the local NVIDIA `tensornet-mps` target and sampled all eight frozen circuits for 80 total local GPU shots; all observed shots were particle-valid. This is local GPU evidence, not emulator or physical-hardware evidence. Core tests pass; the campaign generated all requested K values and 20 independent stochastic seeds. Future exact-joint rows record sampled peak-RSS interval/method provenance; the existing rows retain their measured peak RSS, residual, requested/effective eigensolver tolerances, software versions, and separate proposal/solver convergence status. The refresh tooling can add a clearly labelled Slater–Condon structural connectivity count without recomputing certified eigenvalues; a numerical matrix nnz remains distinct and is not fabricated. The package also retains unconverged-row counts, full successful energy distributions, 95% confidence-interval summaries, adjacent-K marginal gains, and Jaccard overlap matrices from independently regenerated joint supports. Rows marked `not_converged` are not certified. The local sampling campaign ran 80 noisy synthetic-control shots and produced particle-valid rates, unique support, and duplicate statistics for all eight circuits. A separate WSL `.venv-block2` run completed a measured SU(2) DMRG smoke at bond dimensions 16 and 32, producing a portable CSF coefficient table; it is partial and not a converged reference.

## Quantum/S-CORE local evidence

The local sparse fixed-sector simulator produced ideal and bit-flip-corrupted streams without cloud calls. One frozen S-CORE iteration and a three-iteration non-primary ablation are recorded in `score_ablation.json`. The augmentation benchmark records raw-valid quantum additions against a matched classical control at K=100 and r in {1,2,5,10,20,50}; fallbacks are explicitly recorded. These are local proxy results, not emulator or physical-hardware evidence.

## Scientific interpretation

The reported reference is external selected-CI/HCI, not exact FCI. The primary comparison is over the supplied joint determinant list; Cartesian dimensions remain secondary diagnostics. No quantum advantage, chemical accuracy, complete reconstruction, or causal topology claim is supported by this local campaign alone.

## Helios-1SC costing

The supported Nexus-native route is complete: each frozen candidate is emitted as an exactly equivalent Guppy program, compiled locally to HUGR, uploaded through `qnx.hugr.upload`, and costed with `qnx.hugr.cost_confidence(system_name="Helios-1")` at 10, 100, and 200 shots. The exact two-qubit decomposition agrees with Qiskit `XXPlusYYGate` to below 1.2e-15 Frobenius error and uses two CNOTs per hop instead of the former four-CNOT approximation. Exact estimates, confidence values, HUGR references, hashes, project, versions, and timestamp are in `helios_syntax_checker_costs.json`. No paid Helios-1SC execution was submitted in this costing step; historical Helios-1E jobs are reported separately below.

## Remaining scientific limitations

The original external FCIDUMP source was not present; the packaged canonical FCIDUMP was generated deterministically from the frozen NPZ and is provenance-limited to that source. Dice/SHCI is unavailable, the canonical CCSD diagnostic did not converge and is retained only as an unconverged diagnostic, direct block2 MPS sampling is not exposed by the installed driver (the available sampling adapter is weighted resampling of the measured CSF coefficient table), production DMRG convergence and certified full DMRG top-K/sampling curves are incomplete, mutual-information source data are absent, and physical approval is absent.

## Hardware boundary

Historical Helios-1E emulator jobs from the continuation record were submitted after the local promotion gate; their predicted campaign cost and provider-reported actual costs are preserved in `emulator_budget_ledger.json`. No physical Helios job was submitted, and no hardware approval artifact was created. The current repository boundary is stricter: `run_helios_1e_campaign.py` refuses `--execute`, so no new paid emulator or hardware job can be created by this task.

## Continuation-plan scientific results

The benchmark was corrected so primary augmentation never pads quantum support. Supported rows are evaluated exactly; insufficient support is recorded as `support_shortfall`. The prior padded experiment is retained separately as `augmentation_diagnostic_with_fallback.json`.

Matched same-method and common-ASCI classical continuation families were generated over K={100,250,500,1000} and r={1,2,5,10}. The comparison uses the same exact-joint solver and common anchor definitions; classical support shortfalls remain explicit.

Three chemistry-informed circuit generations were tested locally. The source data are ASCI rank-weighted transitions, exact HF single-excitation matrix elements, normalized Hamiltonian aggregates, and an explicitly labelled MO-locality proxy. Validated mutual information, converged CCSD, and orbital Fe/S labels were unavailable and were not invented. Two candidates passed the complete local promotion gate after fixing a local Givens state-update bug; the gate used held-out validation seeds and strict no-fallback gains.

## Helios-1E evidence

Both promoted candidates completed 10-shot smoke/25-shot discovery execution on Helios-1E using the documented 40-qubit MPS configuration. The top candidate, `generation_1_hf_mst`, completed 100-shot finalist validation and an independent 100-shot replication with identical HUGR and parameters. Its raw strict no-fallback gain was positive in both jobs and exceeded the strongest certified common-ASCI continuation at supported r=5. The second candidate’s 100-shot validation failed with provider parser error code 1000 and provider-confirmed zero HQC; the failure is preserved and was not retried blindly. Including two zero-charge configuration probes, total predicted campaign cost is 158 HQC, below the 250-HQC hard cap.

These are promising, bounded emulator observations—not a claim of quantum advantage. Emulator validity was 90–91% for the replicated candidate, and further emulator validation would be needed before any stronger scientific conclusion.

See `goal_initial_audit.json`, `strong_classical_augmentation.json`, `circuit_generations.json`, `local_support_growth.json`, `local_screening_results.json`, `helios_1e_analysis.json`, `emulator_budget_ledger.json`, `final_comparison_table.csv`, `ITERATION_LOG.md`, and `NEXT_DECISION.md` for provenance and individual-job results.

## Next commands

```bash
source .venv-qtm/bin/activate
python -m pytest -q
python -m pytest -q -m integration tests/test_oracle_pyscf.py tests/test_fcidump_roundtrip.py
python scripts/validation/run_local_sampling_campaign.py
python scripts/validation/generate_proposal_supports.py
python scripts/validation/check_wsl_cuda.py
python scripts/validation/check_wsl_cudaq.py
python scripts/validation/run_cudaq_local_sampling.py --shots 10
PYTHONPATH=. /home/monitsharma/.venv-block2/bin/python scripts/validation/run_dmrg_smoke.py
python scripts/validation/validate_result_package.py
python -m chemistry.budget_sqd.compile_helios_metrics
```
