# BUDGET-SQD [2Fe–2S] final report

## Implemented and repaired

The exact-joint determinant representation, full PySCF projected-matrix oracle, portable resource accounting, classical proposal campaign with common provenance, eight executable number-preserving circuits, local ideal/noisy sample ingestion, one- and multi-iteration S-CORE ablation, Nexus-native Guppy/HUGR Helios costing, exact-joint augmentation benchmark, block2 DMRG smoke and CSF coefficient extraction adapter, and hardware safety gates are implemented. Legacy hardware artifacts were preserved.

## Validation and numerical work

The WSL `.venv-qtm` environment was used with the RTX 3070 visible through WSL. CUDA-Q 0.15.0 selected the local NVIDIA `tensornet-mps` target and sampled all eight frozen circuits for 80 total local GPU shots; all observed shots were particle-valid. This is local GPU evidence, not emulator or physical-hardware evidence. Core tests pass; the campaign generated all requested K values and 20 independent stochastic seeds. Each row records determinant hashes, proposal and solver runtimes, peak memory, residual, requested/effective eigensolver tolerances, software versions, and separate proposal/solver convergence status. The package also retains unconverged-row counts, full successful energy distributions, 95% confidence-interval summaries, adjacent-K marginal gains, and Jaccard overlap matrices from independently regenerated joint supports. Rows marked `not_converged` are not certified. The local sampling campaign ran 80 noisy synthetic-control shots and produced particle-valid rates, unique support, and duplicate statistics for all eight circuits. A separate WSL `.venv-block2` run completed a measured SU(2) DMRG smoke at bond dimensions 16 and 32, producing a portable CSF coefficient table; it is partial and not a converged reference.

## Quantum/S-CORE local evidence

The local sparse fixed-sector simulator produced ideal and bit-flip-corrupted streams without cloud calls. One frozen S-CORE iteration and a three-iteration non-primary ablation are recorded in `score_ablation.json`. The augmentation benchmark records raw-valid quantum additions against a matched classical control at K=100 and r in {1,2,5,10,20,50}; fallbacks are explicitly recorded. These are local proxy results, not emulator or physical-hardware evidence.

## Scientific interpretation

The reported reference is external selected-CI/HCI, not exact FCI. The primary comparison is over the supplied joint determinant list; Cartesian dimensions remain secondary diagnostics. No quantum advantage, chemical accuracy, complete reconstruction, or causal topology claim is supported by this local campaign alone.

## Helios-1SC costing

The supported Nexus-native route is complete: each frozen candidate is emitted as an exactly equivalent Guppy program, compiled locally to HUGR, uploaded through `qnx.hugr.upload`, and costed with `qnx.hugr.cost_confidence(system_name="Helios-1")` at 10, 100, and 200 shots. The exact two-qubit decomposition agrees with Qiskit `XXPlusYYGate` to below 1.2e-15 Frobenius error and uses two CNOTs per hop instead of the former four-CNOT approximation. Exact estimates, confidence values, HUGR references, hashes, project, versions, and timestamp are in `helios_syntax_checker_costs.json`. No paid job or execution was submitted.

## Remaining scientific limitations

Dice/SHCI is unavailable, the canonical CCSD diagnostic did not converge and is retained only as an unconverged diagnostic, direct block2 MPS sampling is not exposed by the installed driver (the available sampling adapter is weighted resampling of the measured CSF coefficient table), production DMRG convergence and certified full DMRG top-K/sampling curves are incomplete, mutual-information source data are absent, and physical approval is absent.

## Hardware boundary

No paid emulator or physical job was submitted. Any submission remains disabled.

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
