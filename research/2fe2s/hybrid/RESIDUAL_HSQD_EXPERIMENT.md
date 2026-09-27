# Residual-Conditioned Half-Space Quantum Diagonalization (RC-HSQD)

Status: **OFFLINE_PROTOCOL_FROZEN_FOR_ENGINEERING; QUANTUM_PROPOSER_NOT_IMPLEMENTED; NO_HARDWARE_ACTION_AUTHORIZED**

This document is a scoped extension of, and is subordinate to, the [2Fe–2S quantum residual utility sentinel](QUANTUM_SENTINEL_PLAN.md). It does not replace or rewrite the sentinel.

## Scientific question and primary quantity

For a frozen classical selected-CI core `C`, proposer `M`, and decoded additions `D_M(B)`, define

```text
G_M(B) = E(C) - E(C union D_M(B))
X_Q(B) = G_RC-HSQD(B) - G_matched-classical(B)
```

Lower variational energy is better. Positive `X_Q(B)` means RC-HSQD supplied greater variational gain than its equally informed, equally decoded classical control. It must replicate across declared seeds and pass equal decoder and solver treatment.

## Budget semantics

`B` is exactly the number of unique, novel, decoded **joint alpha/beta determinants**. Shots, spin strings, unique strings, pairs examined, and pre-screen candidates are reported separately. A support shortfall is reported with the actual count; no padding or fallback is permitted.

## Core and budget scales

- `K_C=100` is an engineering/debugging core only; it supports no scientific conclusion.
- `K_C=1000` is the intended primary core scale. This is a preregistered experimental design choice, not an established optimum. Do not tune it from future proposer performance.
- Primary budget ladder: `B=[100,250,500,1000]`.
- Engineering budget ladder: `B=[25,50,100]`.

Construct cores prospectively from the pinned Hamiltonian using the declared classical ASCI procedure. Never select a core from retained full-CAS amplitudes or determinant rankings.

## Information boundary

### Prospective inputs allowed to both proposers

- pinned Hamiltonian and public scalar reference values;
- frozen core determinants and coefficients;
- aggregate residual artifact `residual-features-v1`: alpha/beta occupation marginals, within-spin pair moments, excitation-class residual weights, residual norm, hashes, and schema metadata;
- declared random seeds and frozen decoder configuration.

### Prospective inputs forbidden

- retained full-CAS or Tracker #239 coefficients, amplitudes, determinant rankings, or support lists;
- individual external residual determinants or couplings, including `candidate_determinants` and `candidate_couplings` from `external_residual.py`;
- exact residual ranking or any information derived from a final Davidson vector beyond public scalar reference values.

The compression boundary is `external residual -> aggregate residual features -> proposer`. The feature artifact is validated against privileged field names; proposer APIs accept the aggregate artifact, not the individual residual result.

### Post-freeze diagnostics only

After proposal streams, decoded supports, configurations, and hashes are immutable, retained full-CAS coefficients or determinant-level residuals may be used only for explicitly labelled oracle diagnostics such as `W_trial(S)` or residual capture. Such diagnostics cannot change the primary score or any frozen setting.

## Comparison hierarchy

1. Sector-valid random floor.
2. Matched residual-feature classical proposer (**primary classical control**): same aggregate feature artifact, spin representation, pairing rule, cap, novelty logic, decoded budget, and rediagonalizer as RC-HSQD.
3. Ordinary half-space proposer without residual conditioning.
4. Future RC-HSQD proposer.
5. Stronger HCI/ASCI classical reference.
6. DMRG/MPS reference where available.
7. Exact top-`|r_a|` residual selection: oracle/upper-bound diagnostic only, never the fair primary control.

The shared primary decoder pairs alpha and beta strings by the deterministic product `f_alpha * f_beta`, applies one preregistered candidate cap, removes core determinants, deduplicates, and returns the first `B` candidates under deterministic tie-breaking. Its cap is set from computational tractability/support saturation only, never energy outcomes.

## Reproducibility and resource reporting

Report raw alpha/beta sample counts, unique strings, candidate pairs considered/generated, cap, support, seed, proposer/feature/core/decoder hashes, and separate sampling, pairing, screening, and rediagonalization runtimes. Record peak RSS where practical. Local 20-qubit statevector simulation is an algorithm-development tool and is not evidence of quantum advantage.

The `K_C=1000` preregistration freezes the core method, feature schema, proposer version, decoder/pairing rule and cap, seed/replicate policy, shortfall rule, Hamiltonian hash, source hashes, and `oracle_access=false` before its primary run.

After the engineering gate, the frozen configuration is recorded in [RESIDUAL_HSQD_PREREGISTRATION.json](RESIDUAL_HSQD_PREREGISTRATION.json). The completed `K_C=100` engineering record is in [`results/residual_hsqd/k100_engineering/`](../../../results/residual_hsqd/k100_engineering/); it is not evidence of quantum utility.

## Hardware boundary and success criterion

No hardware, provider, emulator, HQC, or Helios action is authorized by this document. The first offline milestone is a technically valid `K_C=100` engineering pass. Any later positive `X_Q(B)` is an algorithm-utility result, not a quantum-advantage claim; it must replicate under identical decoding and budget treatment before any future provider preflight is considered.
