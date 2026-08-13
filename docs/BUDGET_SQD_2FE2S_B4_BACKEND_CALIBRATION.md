# B4 mature-backend calibration checkpoint

Date: 2026-08-13
Branch: `main`
Status: final zero-HQC resource disposition; no hardware or emulator jobs were submitted.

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

The result is materially stronger than the earlier internal dynamic-SCI endpoint, so the mature backend gate is no longer “backend unavailable.” The independent PySCF selected-CI backend reaches `−116.4049140571 Eh` at a 51,984-determinant selected space, and the 676-determinant cross-backend replay agrees within `1.68×10⁻⁹ Eh`. Dice reaches `−116.5277641139 Eh` at 1,573,366 determinants before the next threshold is killed by the local memory limit. These are classical reference/calibration results, not the final QAT claim; the best classical variational result remains above the live HCI reference.

The existing internal trajectory remains certified at K=250 and K=500 with residuals below `4×10⁻¹³`; a fresh larger-cap calibration attempt was stopped after a local runtime bound because the stricter connected-neighbor implementation became CPU-bound. This is recorded in `results/qat_phase_b4_2fe2s/backend_calibration.json` and is a classical resource limitation, not a quantum-resource event.

## Resource boundary

This checkpoint used no Quantinuum provider calls, no emulator HQC, and no physical HQC. It does not authorize a hardware run. The historical B3 report remains a record of the earlier blocked backend state; this B4 document is the current continuation record.

## B4 audit disposition

The independent PySCF/oracle, determinant-sector, sampler-provenance, and
five-stream seeded-SCI checks are complete. The remaining gate is scientific:
produce a hardware-realistic sampler that improves fixed-K SCI utility, then
verify its local compilation and resource envelope. Until that happens, no
emulator or physical execution is authorized.

The independent, HF-excluded target manifold and five-stream coverage audit are in `results/qat_phase_b4_2fe2s/target_manifold.json`. It shows that historical physical streams provide only 3–6 unique hits each in the top-1000 correlated target set, with approximately 9–26% of valid shots landing there. This is a support-limited diagnosis, not a claim that the final sampler redesign has been tested.

The fail-closed machine gate is `results/qat_phase_b4_2fe2s/physical_transfer_gate.json`; validate it with `python scripts/validation/validate_qat_phase_b4.py`.

## Local sampler redesign screen

Two zero-HQC diagnostics were added after the target-manifold audit. Scaling the
frozen generation-2 angle by 2 increased ideal local support to 125 unique valid
determinants, but the exact projected K=100 energy was only `-116.2326046212`
Eh, far above the live Tracker target. A targeted mixed-spin double-excitation
screen reached 617 unique ideal determinants at its largest 80-gate,
`theta=0.30` setting, but its exact projected K=100 energy was only
`-116.2882523003` Eh. Its nominal 16-two-qubit-per-gate value is only planning
metadata: a generic local synthesis used 94 CX gates and a structured exact
decomposition used 25 CX gates per excitation, making the 80-gate variant
clearly noncompetitive as a hardware design. These screens
therefore diagnose support/utility trade-offs but do not authorize a provider
execution or establish a hardware-ready redesign.

The machine-readable diagnostics are
`results/qat_phase_b4_2fe2s/sampler_redesign_local_screen.json`,
`results/qat_phase_b4_2fe2s/double_excitation_sampler_screen.json`, and
`results/qat_phase_b4_2fe2s/double_gate_decomposition_estimate.json`.

## Layered Givens and marginal-trained variants

At the more relevant K=500 endpoint, 10,000-shot local screens found the best
untrained repeated-Givens candidate at two layers and angle scale 2:
`-116.3192138699 Eh`, with 1,693 unique valid determinants. A three-layer
variant increased support but did not improve the energy. A three-layer circuit
whose angles were fitted to the independent target-manifold one-body marginal
reached `-116.3318878984 Eh` at K=500 and `-116.2660763006 Eh` at K=100.
These remain approximately 273 mHa above the live HCI reference.

Local basis-gate transpilation gives 76 CX for one layer, 152 CX for two
layers, and 228 CX for three layers. The K=1,000 trajectory did not complete
within the bounded local run and is recorded as a resource boundary, so no
claim is made from an uncompleted K=1,000 solve.

Artifacts:

- `results/qat_phase_b4_2fe2s/local_sampler_k500_screen.json`
- `results/qat_phase_b4_2fe2s/layered_givens_k500_screen.json`
- `results/qat_phase_b4_2fe2s/givens_target_marginal_optimization.json`
- `results/qat_phase_b4_2fe2s/layered_givens_compilation.json`
- `results/qat_phase_b4_2fe2s/layered_endpoint_trajectory_abort.json`

The attempted layered `K=1,000` trajectory was bounded and stopped after approximately ten minutes despite diagonal-energy caching. This remains a classical scaling limitation, not a quantum-resource event.

## Final zero-HQC sampler disposition

The follow-up screens tested the remaining low-cost hypotheses before opening
an emulator gate. Independent alpha/beta angle scaling did not improve the
best symmetric two-layer result. Four compact mixed-spin partitions recovered
only 73 ideal / 78 noisy ranked determinants; adding the best Givens stream
reached `-116.3128091953 Eh` at `K=500`. Signed coefficient-weighted doubles
improved the direct `K=100` endpoint only to `-116.2858010031 Eh` at an
estimated 1,280 two-qubit gates. Multi-reference starts were also weaker than
the HF baseline.

These results close the current zero-HQC sampler redesign gate. The formal
disposition is
`results/qat_phase_b4_2fe2s/final_programme_disposition.json`:
`2FE2S_QAT_PATH_VALID_HQC_EXTENSION_REQUIRED`. The full requirement audit is
in `docs/BUDGET_SQD_2FE2S_FINAL_QAT_CAMPAIGN_REPORT.md`. No emulator or
physical job is authorized from the current candidate set.
