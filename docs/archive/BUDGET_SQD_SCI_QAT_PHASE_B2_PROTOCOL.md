# BUDGET-SQD SCI QAT Phase B.2 Protocol

Status: `FROZEN_ZERO_HQC_PROTOCOL`

This protocol defines the local-only Phase B.2 production SCI audit. It does
not authorize Quantinuum, IBM, emulator, provider-costing, or any other remote
execution. The hard resource limits are:

```text
new_real_hqc_spent = 0
new_emulator_hqc_spent = 0
new_physical_jobs_submitted = 0
new_emulator_jobs_submitted = 0
new_provider_calls = 0
new_provider_costing_calls = 0
submission_permitted = false
```

## Admission certificate

Phase B.1 is authoritative. The admission decision is
`B1_UNITARILY_EQUIVALENT`, using the canonical Tracker Hamiltonian
`2fe_2s_30e_20o` and the RHF representation certified in
`results/qat_phase_b1_2fe2s2/validation/physical_seed_basis_certificate.json`.
The canonical Tracker FCIDUMP SHA-256 is
`bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`.
Historical B-R outputs remain immutable inputs and are not overwritten.

## Primary representation

The primary SCI space is a set of explicit joint determinants
`(alpha_bits, beta_bits)` in the `(15,15)` sector. A quantum seed of size
`r` contributes exactly `r` joint determinants, plus the common HF reference
only if the same reference is included in every method. The primary path does
not materialize missing Cartesian products of alpha and beta strings.

The primary physical ordering is measurement-only:

1. frequency descending;
2. first-seen shot index ascending;
3. deterministic `(alpha, beta)` ID ascending.

No Hamiltonian reranking is allowed in the primary quantum result.

## Frozen inputs

The five independent historical physical inputs are `H2_v2_25`, `H2_v2_50`,
and `H2_v3_confirm_01` through `H2_v3_confirm_03`. Each job remains an
independent replicate. The frozen sample paths, hashes, valid-sector counts,
and measurement ordering are copied into the B2 provenance artifacts.

## Solver gate

The production solver must support arbitrary explicit joint determinant sets,
Slater–Condon matrix elements, matrix-free or sparse Hamiltonian application,
and independently replayed variational Rayleigh quotients. Solver validation
must include diagonal, single, same-spin double, opposite-spin double,
disconnected, phase, nested-space, and monotonicity checks against a PySCF
reference on small systems.

Before any primary seed comparison, a pure-classical production curve must
reach within 5 mHa of live Tracker HCI or converge smoothly toward that gate
with a documented extrapolation. Otherwise the result is
`B2_PRODUCTION_SCI_SOLVER_BLOCKED` and no quantum-seed conclusion is inferred.

## Comparators and outputs

The frozen downstream schedule includes ASCI/HCI-style, EN2/CIPSI-style,
HF-coupling, diagonal-connected, random connected, and excitation-matched
random proposals at exact matched joint cardinality. Primary outputs include
target crossings, proposal evaluations, SCI iterations, determinant counts,
wall time, memory, seed survival, classical rediscovery, random controls,
oracle diagnostics, figures, tables, and a claim ledger.

All B2 artifacts live under `results/qat_phase_b2_2fe2s/`.
