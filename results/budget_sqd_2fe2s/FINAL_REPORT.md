# BUDGET-SQD [2Fe-2S] final report

## Implemented and repaired

The exact-joint determinant representation, full PySCF projected-matrix oracle, portable resource accounting, classical proposal campaign, eight executable number-preserving circuits, local ideal/noisy sample ingestion, one- and multi-iteration S-CORE ablation, non-submitting Helios preflight, and exact-joint augmentation benchmark are implemented. Legacy hardware artifacts were preserved.

## Validation and numerical work

The WSL `.venv-qtm` environment was used with the RTX 3070 visible through WSL. Core tests pass; the campaign generated all requested K values and 20 independent stochastic seeds. Each row records determinant hash, runtimes, peak memory, residual, and convergence status. Rows marked `not_converged` are not certified. The local sampling campaign ran 80 noisy synthetic-control shots and produced particle-valid rates, unique support, and duplicate statistics for all eight circuits.

## Quantum/S-CORE local evidence

The local sparse fixed-sector simulator produced ideal and bit-flip-corrupted streams without cloud calls. One frozen S-CORE iteration and a three-iteration non-primary ablation are recorded in `score_ablation.json`. The augmentation benchmark records raw-valid quantum additions against a matched classical control at K=100 and r in {1,2,5,10,20,50}; fallbacks are explicitly recorded. These are local proxy results, not emulator or physical-hardware evidence.

## Scientific interpretation

The reported reference is external selected-CI/HCI, not exact FCI. The primary comparison is over the supplied joint determinant list; Cartesian dimensions remain secondary diagnostics. No quantum advantage, chemical accuracy, complete reconstruction, or causal topology claim is supported by this local campaign alone.

## Blockers

The target-specific Helios-1SC compiler could not retrieve backend metadata in the current WSL credentials/environment, so preflight is `BLOCKED_BACKEND_UNAVAILABLE` rather than a fabricated compile pass. Dice/SHCI and block2 are unavailable, mutual-information source data are absent, and physical approval is absent.

## Hardware boundary

No paid emulator or physical job was submitted. Any submission remains disabled.

## Next commands

```bash
source .venv-qtm/bin/activate
python -m pytest -q tests/test_budget_sqd_core.py tests/test_oracle_pyscf.py
python scripts/validation/run_local_sampling_campaign.py
python -m chemistry.budget_sqd.build_circuit_pool
python -m chemistry.budget_sqd.compile_helios_metrics
```
