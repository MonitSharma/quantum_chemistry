# BUDGET-SQD [2Fe-2S] final report

## Implemented and repaired

The exact-joint determinant representation, portable resource accounting, PySCF oracle regression, classical proposal campaign, deterministic eight-circuit manifest, non-submitting Helios preflight, and augmentation protocol are implemented. Legacy hardware artifacts were preserved.

## Validation and numerical work

The WSL `.venv-qtm` environment was used. Core validation passed and the campaign generated the requested K values and 20 independent stochastic seeds. Each row records determinant hash, runtimes, peak memory, residual, and convergence status. Rows marked `not_converged` are not certified.

## Scientific interpretation

The reported reference is external selected-CI/HCI, not exact FCI. The primary comparison is over the supplied joint determinant list; Cartesian dimensions remain secondary diagnostics. No quantum advantage, chemical accuracy, complete reconstruction, or causal topology claim is supported by this local campaign alone.

## Blockers

No validated quantum sample stream is present for a new BUDGET-SQD augmentation comparison. Dice/SHCI and block2 are unavailable in this environment, and mutual-information source data are absent. PySCF CCSD diagnostics are not promoted if unconverged.

## Hardware boundary

No paid emulator or physical job was submitted. The preflight is dry-run only. Physical Helios is not ready because the human approval artifact is absent and the compiled target-specific preflight has not been run. Emulator submission is also not ready until the final circuit package and sample-ingestion validation are approved.

## Next commands

```bash
source .venv-qtm/bin/activate
python -m pytest -q tests/test_validation.py tests/test_oracle_pyscf.py
python -m chemistry.budget_sqd.build_circuit_pool
python -m chemistry.budget_sqd.compile_helios_metrics
```
