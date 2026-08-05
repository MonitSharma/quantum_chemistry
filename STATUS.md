# Project Status

## Current Goal
Pivot the project from full ground-state distribution reconstruction to an HQC-efficient determinant discovery ensemble for [2Fe–2S]. The focus is **BUDGET-SQD**: testing whether shallow Helios circuits can contribute determinants that improve a fixed-size variational subspace more efficiently than matched classical proposal methods.

## Current Claims
- **Resource-efficient Classical Baseline:** Our 56-Qubit N₂ baseline using low-cost classical tensor networks (M=1000 DMRG) achieved an energy of `-108.961272 Ha`. This beats the top quantum hardware score on the QAT (HI-VQE: `-108.961229 Ha`) but trails the leading classical submission (HCI: `-108.9614962 Ha`).
- **Hardware Pilot (2Fe-2S):** An exploratory run on Quantinuum's Helios-1 architecture retained symmetry-valid support at massive depth (~453 native 2-qubit gates), showing that routing overhead matters significantly for deep quantum chemistry.

## Superseded or Invalidated Results
- **"Mathematically Verified" Superiority:** Claims of absolute mathematical superiority for the spanning ansatz are retracted. It must be empirically validated against matched classical baselines in a resource-bounded setting.
- **Hardware Topology Claims:** The claim that all-to-all connectivity is strictly mandatory based *only* on the IBM vs Quantinuum comparison is toned down. The topology tax is severe, but other variables (error rates, compilers) also differed.
- **Flawless Reconstruction Claim:** 8 surviving shots from the Quantinuum run passed parity checks and allowed the S-CORE algorithm to latch onto a signal, but they were not "flawless" or a complete reconstruction of the ground state.

## Deferred Experiments
- **Full N₂ or 4Fe-4S Hardware Submission:** Suspended. We will not run 56-qubit or 72-qubit circuits until the BUDGET-SQD pipeline is proven on 2Fe-2S.
- **Any new 40-qubit BUDGET-SQD Hardware Run:** Deferred. Phase two and phase three emulator evidence are complete; the package now records a reproducible candidate-specific fixed-budget result, unresolved chemistry-design attribution, and provider parsing failures. No new emulator or physical jobs are authorized in this closeout.

## Current Phase-Three Disposition
- **Emulator proof of concept:** Complete. Generation 2 has five successful independent 100-shot jobs and exceeds the matched classical continuation under the frozen fixed-budget analysis, with emulator-only qualifications.
- **Chemistry-design attribution:** Unresolved. The matched ablation campaign is incomplete because several provider jobs failed with the recorded end-of-stream parsing error; the conservative candidate-specific outcome is retained.
- **Physical Helios execution:** Deferred until package integrity, attribution evidence, provider reliability, and the exact physical question are separately predeclared.

## Remaining Budgets
- **Legacy budget figures:** Historical emulator/hardware budget estimates are retained for provenance and are not an authorization or current balance.
- **Current BUDGET-SQD boundary:** no new paid emulator or physical-hardware jobs may be submitted by this task. The zero-HQC integrity audit and manuscript closeout are the active work.
