# 2Fe-2S hybrid lane

This lane tracks hybrid proposals, SQD/recovery studies, and matched comparisons against the certified full-CAS vector. The calibration vector is the reference for measuring support, overlap, energy, and residual behavior.

The current authoritative study plan is the [Dynamical selected-CI proposal protocol v1](DYNAMICAL_SCI_V1_PROTOCOL.md). It tests randomized time-evolution/Krylov proposals as the primary mechanism, with the shallow residual-conditioned sampler and matched classical methods as controls. The Phase-B full-CAS vector is reserved for post-hoc diagnostics. Stages 1–3 are offline; hardware and provider use are forbidden, and completing Stage 3 does not authorize a hardware study.

The [quantum sentinel plan](QUANTUM_SENTINEL_PLAN.md) is retained as historical background and is superseded for this mechanism experiment by the protocol above.


The [Block2 DMRG/MPS ladder](../classical/BLOCK2_DMRG_LADDER.md) supplies a
classical representation baseline for this quantum-utility question. Its
bond dimension is not a quantum resource, and the MPS energies do not establish
quantum advantage. Keep the sample manifest frozen before using any retained
full-CAS amplitudes for oracle-only diagnostics.
