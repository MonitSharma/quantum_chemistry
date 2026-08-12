# Hamiltonian-equivalence audit

## Result

`QAT_SCI_HAMILTONIAN_MISMATCH`

The live Tracker source was retrieved on 2026-08-12. Both sources identify a
20-spatial-orbital, 30-electron singlet with `(N_alpha,N_beta)=(15,15)` and
`E_core=0`. That identity match is necessary but not sufficient.

The public Tracker FCIDUMP has SHA-256
`bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7` and
959,069 bytes. The repository canonical FCIDUMP has SHA-256
`0c743f3d5ef692d68483574eee558144c3ca1c776d0d611bacf3aa1731000992` and
959,085 bytes. The first integral values already differ, so the sources are
not byte-identical.

No reproducible orbital permutation, sign convention transformation, or
constant-energy transformation has yet established numerical equivalence.
The committed comparison script reports a maximum absolute one-electron
integral difference of `1.8322029228190484e-4 Eh` and a maximum restored
two-electron integral difference of `4.3212619800489516e-5 Eh` at a declared
`1e-10 Eh` equivalence tolerance.
Accordingly, the Phase B protocol stops here for Tracker claims, absolute
energy comparisons, hardware authorization, and QAT submission preparation.

The existing BUDGET-SQD physical evidence remains frozen and unchanged. No
new HQC was spent, no Helios job was touched, and no Phase B hardware job is
authorized.

## Required resolution before continuation

An owner must supply or identify a canonical integral source that is exactly
the public Tracker Hamiltonian, then rerun the full equivalence audit. Until
that happens, results from the repository NPZ cannot be described as solving
the live Tracker instance.
