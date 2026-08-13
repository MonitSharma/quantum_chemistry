# B4 mature-backend calibration checkpoint

Date: 2026-08-13
Branch: `main`
Status: active continuation; no hardware or emulator jobs were submitted.

## What was completed

The official [Dice SHCI](https://github.com/sanshar/Dice) source was built under WSL2/Linux from upstream commit `f0f0850de73f2f02953ff6552315889d47255b6f`. The build used GCC 11.4, OpenMPI 4.1.2, Eigen 3.4, and locally extracted Boost 1.74 development packages. The binary SHA-256 is recorded in `results/qat_phase_b4_2fe2s/backend_manifest.json`.

The initial input audit found that Dice requires an `end` delimiter after the reference determinant block. The corrected input is tracked in `results/qat_phase_b4_2fe2s/dice/input_epsilon1_sweep.dat`. Because Dice exits a schedule when no determinant is added at the current threshold, the production calibration uses the lower-start input `input_epsilon1_low_start.dat`.

## Production calibration result

Using the canonical Tracker FCIDUMP, eight MPI ranks, and the lower-start schedule, Dice completed 12 variational iterations and deterministic PT without an error:

| quantity | value |
|---|---:|
| variational determinants | 715,288 |
| variational energy | −116.5173219984 Eh |
| deterministic PT energy | −116.5178537976 Eh |
| refreshed Tracker HCI | −116.605425 Eh |
| variational gap to HCI | 88.1030016 mHa |
| PT gap to HCI | 87.5712024 mHa |

The result is materially stronger than the earlier internal dynamic-SCI endpoint, so the mature backend gate is no longer “backend unavailable.” It does not yet establish the final QAT claim: the backend calibration and sampler comparison remain incomplete, and the result is still above the live HCI reference.

The existing internal trajectory remains certified at K=250 and K=500 with residuals below `4×10⁻¹³`; a fresh larger-cap calibration attempt was stopped after a local runtime bound because the stricter connected-neighbor implementation became CPU-bound. This is recorded in `results/qat_phase_b4_2fe2s/backend_calibration.json` and is a classical resource limitation, not a quantum-resource event.

## Resource boundary

This checkpoint used no Quantinuum provider calls, no emulator HQC, and no physical HQC. It does not authorize a hardware run. The historical B3 report remains a record of the earlier blocked backend state; this B4 document is the current continuation record.

## Next gated work

1. Run independent PySCF/oracle and determinant-sector checks against the mature-backend output.
2. Calibrate the internal dynamic-SCI solver against the Dice energy/determinant trajectory, including explicit residual and convergence certificates.
3. Audit the SQD sampler integration and frozen primary circuit against the refreshed Tracker provenance.
4. Only after those gates pass, prepare a minimal emulator smoke decision; physical execution remains disabled until the QAT evidence package is complete.

The fail-closed machine gate is `results/qat_phase_b4_2fe2s/physical_transfer_gate.json`; validate it with `python scripts/validation/validate_qat_phase_b4.py`.

The larger-cap retry was also bounded and stopped after approximately nine minutes despite diagonal-energy caching. This remains a classical scaling limitation, not a quantum-resource event.
