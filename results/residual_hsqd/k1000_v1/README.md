# K_C=1000 RC-HSQD-v1 preflight

This attempt is held before residual construction, feature extraction, proposal generation, or the scientific energy comparison. The fixed one-iteration ASCI proposal generated 1000 unique determinants in about 49 seconds. Rediagonalization of that K=1000 space entered the required matrix-free `LinearOperator + eigsh` route and was interrupted for resource safety after more than eight minutes without returning a convergence result.

The frozen gate limits projected full-study solver wall time to 12 hours. A conservative flat projection using the observed solve lower bound across the 200 augmented solves is greater than 26 hours, and no converged K=1100/1500/2000 probes were obtained. Therefore `execution_gate=HOLD`: no primary or replication energy panels ran. The original three-seed primary panel and seven-seed replication panel remain frozen and unmodified.

Attempt 1 stopped earlier, before core generation, because the preflight driver looked up seed fields at the wrong JSON level. That failure and the narrow v1.1 administrative erratum are preserved in the corresponding attempt and protocol records.

No full-CAS or Tracker #239 data were accessed. No provider, cloud, emulator, hardware, or HQC action occurred.
