# Offline residual-sampler design

Status: **RESIDUAL_ARCHITECTURE_DEFINED; CIRCUIT_IMPLEMENTATION_REQUIRED; PROVIDER_PREFLIGHT_HOLD**

The retrospective classical RA-BSQD upper-bound test passed: a frozen K=100 2Fe2S core
gained about 26.2 mHa from 100 residual determinants and about 51.0 mHa from
1,000 retrospective residual determinants. The future quantum role is
therefore narrowly defined, but still requires an executable offline circuit
and prospective gate: propose novel residual determinants beyond the
fixed classical core, then compare the exact projected energy against a
matched classical proposer at the same determinant and shot budgets.

Two serious offline candidates are retained:

1. **Number-preserving residual LUCJ/Jastrow sampler.** Start from the frozen
   COO core, use particle-number-preserving entanglers, and optimize or select
   against a frozen residual utility with a novelty/coverage penalty.
2. **Classical preselection plus residual exploration.** Use the classical
   residual utility to restrict chemically meaningful occupations, then apply
   a shallow number-preserving sampler only to the residual complement.

The primary metric is

`DeltaE_Q(B) = E(C union Q_B) - E(C)`

with `Q_B` deduplicated, sector-recovered, and compared against a matched
classical residual proposer. Novel determinant count, entropy, or rank alone
does not constitute quantum utility.

Prospective budgets are 100, 250, 500, and 1,000 shots. No circuit was sent to
a provider, emulator, or QPU. Exact native-gate compilation and pricing remain
provider-preflight tasks.
