# 2Fe-2S hybrid lane

This lane tracks hybrid proposals, SQD/recovery studies, and matched comparisons against the certified full-CAS vector. The calibration vector is the reference for measuring support, overlap, energy, and residual behavior.

The current forward-looking plan is the [2Fe–2S quantum residual utility sentinel](QUANTUM_SENTINEL_PLAN.md). It changes the question from “can raw QPU samples recover a good energy?” to “does a small quantum budget add utility beyond matched classical proposal mechanisms?” The full-CAS trial vector is a hidden evaluation oracle and must not influence the headline circuit, decoder, or stopping rule.

The concrete offline extension is the [Residual-Conditioned Half-Space Quantum Diagonalization experiment](RESIDUAL_HSQD_EXPERIMENT.md). It freezes the decoded joint-determinant budget, residual-feature boundary, half-space pairing decoder, and matched classical control before any quantum proposer is added. It extends the sentinel and does not authorize hardware execution.


The [Block2 DMRG/MPS ladder](../classical/BLOCK2_DMRG_LADDER.md) supplies a
classical representation baseline for this quantum-utility question. Its
bond dimension is not a quantum resource, and the MPS energies do not establish
quantum advantage. Keep the sample manifest frozen before using any retained
full-CAS amplitudes for oracle-only diagnostics.
