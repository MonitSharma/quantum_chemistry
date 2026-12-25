# 2Fe-2S quantum lane

The December Helios-1 experiment measured a phase-sensitive interference signal of +0.1180 ± 0.0208 in 500 shots. We use this system to calibrate measurements against an exact reference. [Hardware result](../STATUS.md#helios-1-phase-measurement-and-calibration)

## October preparation studies

**Strategy review, 2026-10-05:** [docs/STRATEGY_REVIEW_20261005.md](../../../docs/STRATEGY_REVIEW_20261005.md).
New zero-HQC product-space runs in natural orbitals reach −116.5951 Eh at 12.25M determinants,
10.5 mEh above Phase B. That is ~140 mEh below every canonical-basis sampled result.
An ideal-sampling coverage bound shows that hardware shots can only supply the head of the
needed half-string set. See [the evidence](../../../results/product_space_sci_2fe2s_20261005/README.md).

Current design: [Helios-1 correlated sampling and 4Fe–4S transfer plan](HELIOS_1_TRANSFER_PLAN.md).
The [zero-HQC follow-up](../../../results/2fe2s_zero_hqc_gate_20261002/README.md)
completed: conversion/sampling passed, but no sampled case passed all acceptance
gates. The 1 October attempt remains inconclusive. No paid HQC was spent.
The old 20-qubit scaffold quotes cannot price this new 40-qubit proposal.

[Zero-HQC preparation evidence](../../../results/2fe2s_helios_preparation_20261002/README.md)
now includes an independent spin/backend audit, matching public SQD Hamiltonian,
bounded public-sample replay, three compiled joint 40-qubit probes with free SC
quotes, and a completed ideal initialization scan. A small sampled-space singlet
passed numerical checks but remains 382.922 mEh above HI-VQE. Circuit fitting,
matched controls and promotion tests remain open; no HQCs were spent.

This page is the entry point for exploring quantum and hybrid approaches to
the CAS(30e,20o) benchmark. The DMRG ladder is a **classical** MPS reference;
it can help assess determinant support and proposal utility, but it is not a
quantum result or evidence of quantum advantage.

Start with the [quantum exploration guide](EXPLORATION_GUIDE.md) and its pinned Hamiltonian identity caveat, then read the
[Dynamical SCI v1 protocol](../hybrid/DYNAMICAL_SCI_V1_PROTOCOL.md). The
[quantum sentinel plan](../hybrid/QUANTUM_SENTINEL_PLAN.md) is historical for
this mechanism study.
The plan calls for a frozen classical core, a matched classical proposer, and
an immutable sample decoder before any quantum comparison. Existing historical
and external quantum results are indexed in [the 2Fe–2S results page](../RESULTS.md).

No provider, emulator, or physical-QPU execution is authorized by this
reference update. Any such run requires its separate preflight and approval.
