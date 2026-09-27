# 2Fe–2S selected-CI and AFQMC research

This directory records classical selected-space research and the subsequent CPU-only ph-AFQMC calibration for the frozen CAS(30e,20o) problem.

- [Fulqrum Q1 protocol](FULQRUM_PROTOCOL.md): frozen inputs, determinant conventions, numerical gates, and execution rules.
- [Fulqrum Q1 benchmark report](../../../results/fulqrum_q1_2fe2s/REPORT.md): solver validation, scaling, backend/thread/NUMA study, and Q2 motivation.
- [Q2 AFQMC protocol status](Q2_AFQMC_PROTOCOL.md): internal gates, tested settings, and why no production protocol was frozen.
- [Q2 AFQMC report](../../../results/afqmc_q2_2fe2s/REPORT.md): parity, trial quality, stability evidence, resource use, and decision.

## Current decision

Q1 validated the classical Fulqrum selected-CI workflow. Q2 validated the Hamiltonian bridge and multideterminant trial representation, but exploratory ph-AFQMC did not reach an internally stable equilibrium in the bounded scans. Q2 is classified **AFQMC_CALIBRATION_NO_GO**. No bias curve, threshold K, or quantum opportunity claim is supported. Q2 did not use a reference energy, QPU, emulator, or simulated quantum samples.
