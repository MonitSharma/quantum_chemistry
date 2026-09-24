# RC-HSQD quantum stage preregistration amendment

This versioned amendment supplements (and does not rewrite) the original
pre-quantum preregistration. Its exact frozen configuration and source hashes
are recorded in `RESIDUAL_HSQD_QUANTUM_PREREGISTRATION.json`.

The circuit uses separate fixed-number 20-qubit alpha and beta sectors, two
layers of greedily matched real Givens rotations, and the feature-derived
occupied-to-virtual score and fixed angle map in the JSON record. The offline
sparse sector simulator uses the existing `_apply_givens` convention. Qiskit
uses `XXPlusYYGate(theta, beta=pi/2)`, whose single-excitation block and
resulting two-layer probabilities are checked against the sparse simulator.
The historical circuit-pool convention (`2*theta`, beta zero) differs and is
left intact as historical evidence.

The depth-matched dephased control applies the same references, edge schedule,
layer order, and transition probabilities as the coherent arm, with an
independent deterministic RNG. The feature-blind arm uses seeded uniform
occupied/virtual matchings with exactly the coherent gate count in each layer
and fixed p=0.25. All arms use the existing shared decoder.

The engineering run is bounded to K_C=100, B=25/50/100, three declared seeds,
and 512 samples per spin sector. Oracle access and provider/hardware calls are
forbidden; K_C=1000 is not authorized by this amendment. No energy outcomes
were read when this amendment was created.
