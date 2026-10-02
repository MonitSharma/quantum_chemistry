# 2Fe-2S hybrid lane

The current user-authorized work is the [corrected zero-HQC MPS sampling
feasibility study](../../../results/2fe2s_zero_hqc_gate_20261002/README.md).
Its goal is a validated hybrid energy below the recorded HI-VQE benchmark;
it does not require beating the classical reference. The first overnight
attempt failed sampling/numerical validation and is inconclusive. Conversion,
canonicalization and distribution checks gate a fresh affordable-budget
recovery run. Paid emulator/hardware use remains on hold. This separate study
does not change the historical no-promotion decisions described below.

This lane tracks hybrid proposals, SQD/recovery studies, and matched comparisons against the certified full-CAS vector. The calibration vector is the reference for measuring support, overlap, energy, and residual behavior.

The completed dynamics study design and constraints are recorded in the [Dynamical selected-CI proposal protocol v1](DYNAMICAL_SCI_V1_PROTOCOL.md). It evaluated randomized time-evolution/Krylov proposals against the shallow residual-conditioned sampler and matched classical methods. The Phase-B full-CAS vector was reserved for post-hoc diagnostics. The study was offline; no hardware or provider use was authorized.

The study is complete. The [quantum decision record](../../../../docs/status/2FE2S_QUANTUM_DECISION_RECORD.md) records **NO PROMOTION**: dynamics did not beat the strong classical proposer or improve the fixed-budget hybrid supports in the tested panel. Keep the classical residual/two-hop proposer as the current benchmark baseline.

The [quantum sentinel plan](QUANTUM_SENTINEL_PLAN.md) is retained as historical background and is superseded for this mechanism experiment by the protocol above.

The completed [RC-HSQD K=1000 study](../../../../results/residual_hsqd/k1000_v1/science/README.md) is retained as a negative-result record. Across the primary and replication panels, its coherent proposal had lower incremental variational utility than the stronger matched controls at every tested budget. The data and source are preserved for reproducibility; this result does not displace the current classical baseline or authorize hardware.

The [RC-HSQD experiment protocol](RESIDUAL_HSQD_EXPERIMENT.md) and [prospective v2 design](RESIDUAL_HSQD_V2_DESIGN.md) document the method and possible future research. They are not the current study authority; any follow-up must meet the current protocol and decision record.


The [Block2 DMRG/MPS ladder](../classical/BLOCK2_DMRG_LADDER.md) supplies a
classical representation baseline for this quantum-utility question. Its
bond dimension is not a quantum resource, and the MPS energies do not establish
quantum advantage. Keep the sample manifest frozen before using any retained
full-CAS amplitudes for oracle-only diagnostics.
