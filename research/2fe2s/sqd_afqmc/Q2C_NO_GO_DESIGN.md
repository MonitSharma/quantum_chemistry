# 2Fe–2S hybrid downstream metric after Q2c

Q2c classified the tested ph-AFQMC population as nonstationary. The project should remove standard ph-AFQMC from the primary downstream evaluator role. Q2c did not establish that all AFQMC methods fail; it established that this guide/setup did not qualify within the fixed, bounded study.

## Recommended evaluation path

Helios or simulated SQD/CSQD
        ↓
joint 40-bit samples
        ↓
recovery / filtering
        ↓
Fulqrum projected variational solve
        ↓
variational energy

This path evaluates the quantum-generated (or simulated) many-body samples directly in the recovered variational subspace. It preserves the joint alpha/beta determinant bitstrings and is not restricted to the Arm-A candidate universe used by the Stage 2b classical determinant proposer. Fulqrum provides the exact projected variational solve for that recovered subspace, so the resulting energy is variational for the selected space. Classical sample generators matched to the quantum sampling budget remain essential controls.

The Stage 2b result remains important: classical residual-plus-two-hop selection was stronger than determinant-proposal dynamics. The new path changes the source of the candidate subspace from a classical Hamiltonian-connected proposal to samples from the full many-body state. It does not imply those samples will improve the energy; recovery, coverage, subspace size, and matched classical sampling must be measured.

This is a design note only. Do not begin Q3 or contact a quantum provider without a separate user decision.

## Update — 2026-11-09

[arXiv:2611.08151](https://arxiv.org/abs/2611.08151) reaches chemical accuracy with QC-QMC on the same CAS(30e,20o) problem using NOCI surrogates trained on hardware overlap data from FCI-taught circuits. The evaluation path above stays primary until a reference-blind Q2d trial test passes stationarity. See the [Q2d literature note](Q2D_LITERATURE_NOTE.md).
