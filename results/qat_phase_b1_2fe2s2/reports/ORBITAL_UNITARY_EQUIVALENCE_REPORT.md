# Orbital-unitary equivalence report

## Decision

`B1_UNITARILY_EQUIVALENT`

The initial Phase-B exact-array audit correctly detected non-identical integral
representations. This representation-aware audit establishes that the RHF
working Hamiltonian is a complete 20-orbital unitary representation of the
canonical Tracker Hamiltonian.

Evidence:

- Full `20 x 20` real orbital matrix archived and hashed.
- Maximum `|C^T C-I|`: `2.0872192862952943e-14`.
- Singular-value range: `[0.9999999999999801, 1.000000000000016]`.
- Forward `h1` maximum error: `0 Eh`.
- Forward chemist-ERI maximum error: `2.220446049250313e-16 Eh`.
- Independent NumPy-einsum/PySCF ERI cross-check: `2.220446049250313e-16 Eh`.
- Inverse `h1` maximum error: `2.6833223143452045e-13 Eh`.
- Inverse ERI maximum error: `1.7957857423311907e-14 Eh`.
- Complete 400-state `(Nalpha,Nbeta)=(1,1)` spectrum maximum difference:
  `1.900701818158268e-13 Eh`.

The historical physical samples may therefore be interpreted in the RHF basis,
subject to the separate seed-basis certificate.
