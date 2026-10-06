# Prospective RC-HSQD-v2 design note

**Status: design only.** This note follows the committed K_C=1000 RC-HSQD-v1 primary, replication, and summary results. It does not implement or execute V2, select parameters from V1 energies, or authorize hardware/provider use.

## Motivation

The frozen v1 proposal circuit uses only particle-number-preserving Givens rotations. Starting from a Slater determinant, Givens rotations implement orbital rotations and keep the state fermionic Gaussian. The K_C=1000 result showed no incremental coherent proposal utility over the matched controls. A prospective next ansatz could introduce a diagonal density-density phase between orbital-mixing layers:

```text
Givens layer -> residual-conditioned Jastrow phase -> Givens layer
```

The Jastrow unitary is

\[
U_J=\exp\!\left(-i\sum_{p<q}\phi_{pq} n_p n_q\right),
\]

with the qubit identity

\[
n_p n_q=\tfrac14\left(I-Z_p-Z_q+Z_pZ_q\right).
\]

The first Givens layer creates orbital rotations. The density-density phases can add configuration-dependent phases to the resulting occupations, taking the state outside the fermionic-Gaussian family in general. A final Givens layer can convert those relative phases into changed configuration probabilities before sampling.

## Prospective design questions

- Define a deterministic, aggregate-residual-only rule for choosing candidate orbital pairs and phase scales.
- Specify a phase parameterization, initialization, layer order, and gate-count budget before producing any energy outcomes.
- Compare coherent Jastrow-Givens proposals against a dephased phase control, the existing feature spin-swap control, and the unchanged v1 proposal.
- Freeze samples, supports, decoder behavior, seeds, and analysis before projected energies are evaluated.
- Keep every proposer API limited to the aggregate residual-feature artifact; do not pass determinant-level external residuals into it.

Parameters must not be selected using full-CAS amplitudes, Tracker #239, post-hoc oracle supports, or energy-selected configurations. A new prospective amendment and authorization would be required before any V2 execution.

## Hardware relevance and limits

Density-density phases map to ZZ interactions, which may be relevant to trapped-ion devices with native or well-connected ZZ-style interactions. This is only a possible implementation motivation; no device mapping or execution is specified here.

Adding Jastrow phases does not by itself establish classical intractability. Classical simulation cost depends on the circuit, state representation, and parameter structure and must be assessed directly. No claim of quantum advantage follows from this ansatz or from proposal utility alone.

## Explicit non-actions

This document does not change RC-HSQD-v1, choose numerical \(\phi_{pq}\), run simulations, access oracle data, or authorize hardware, emulator, provider, cloud, HPC, or server execution.
