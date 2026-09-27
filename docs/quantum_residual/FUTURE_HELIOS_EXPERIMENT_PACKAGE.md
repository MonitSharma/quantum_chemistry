# Future Helios experiment package

Status: **RESIDUAL_ARCHITECTURE_DEFINED; SENTINEL_PLAN_ADOPTED; CIRCUIT_IMPLEMENTATION_REQUIRED; PROVIDER_PREFLIGHT_HOLD**

This package is a future handoff only and is not yet provider-preflight-ready.
It does not authorize provider access,
syntax validation, emulator execution, or physical execution.

## Frozen classical handoff

- Primary target: 2Fe2S live-QAT FCIDUMP, SHA-256
  `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`.
- Frozen core: certified coefficient-ranked K=100 COO core.
- Classical control: residual-utility proposer and strong-coefficient proposer
  at matched budgets 100/250/500/1000.
- Incremental metric: `DeltaE(B)=E(C union Q_B)-E(C)`.
- Required sector recovery: `Nalpha=15`, `Nbeta=15`, determinant uniqueness,
  and duplicate removal.

## Future preflight and shot ladder

Before any Helios request, obtain human approval and report exact circuit
syntax, mapping, native gates, two-qubit count, depth, parameters, and cost.
The prospective shot ladder is 100, 250, 500, then 1,000 shots. The first
physical tranche should be 50–100 shots only after preflight and should be
evaluated immediately against the matched classical control.

The full-CAS trial vector is an evaluation oracle only. It must not be used to
choose circuit parameters, tune the decoder, or decide when to stop before the
sample manifest is frozen. The headline metric is the matched incremental
utility difference `X_Q(B) = G_Q(B) - G_C(B)`, not novelty count or final energy
alone. The detailed design and approval gates are in
[`research/2fe2s/hybrid/QUANTUM_SENTINEL_PLAN.md`](../../research/2fe2s/hybrid/QUANTUM_SENTINEL_PLAN.md).

> **Historical package:** This proposal predates and does not govern the
> [Dynamical SCI v1 protocol](../../research/2fe2s/hybrid/DYNAMICAL_SCI_V1_PROTOCOL.md).
> Hardware/provider use is forbidden during v1 Stages 1–3. Any later hardware
> proposal requires separate review and authorization.

## Decision rules

- If `DeltaE_Q(B)` is not better than the matched classical residual proposer,
  stop.
- If useful incremental improvement is observed, permit at most one
  preregistered follow-up tranche.
- Do not infer utility from novelty count, entropy, or rank distributions alone.

Current ledger is zero for provider calls, emulator HQCs, and physical HQCs.
