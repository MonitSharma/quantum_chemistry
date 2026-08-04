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

## Blocked Experiments
- **Full N₂ or 4Fe-4S Hardware Submission:** Suspended. We will not run 56-qubit or 72-qubit circuits until the BUDGET-SQD pipeline is proven on 2Fe-2S.
- **Any new 40-qubit BUDGET-SQD Hardware Run:** Blocked until the current exact-joint solver, matched proposal baselines, and classical $E(K)$ curves are reviewed for an authorized experiment. The historical exploratory pilot above is preserved separately and is not current BUDGET-SQD evidence.

## Next Authorized Hardware Experiment
- **BUDGET-SQD Discovery Run (2Fe-2S, 40 Qubits):** An ensemble of exactly 8 shallow circuits, utilizing ~80 shots total. This will measure empirical novelty rate and marginal energy gain against classical baselines. (Status: local CUDA-Q evidence complete; target-specific Helios preflight is blocked by unavailable backend metadata, and physical submission remains approval-gated).

## Remaining Budgets
- **Legacy budget figures:** Historical emulator/hardware budget estimates are retained for provenance and are not an authorization or current balance.
- **Current BUDGET-SQD boundary:** no new paid emulator or physical-hardware jobs may be submitted by this task.
