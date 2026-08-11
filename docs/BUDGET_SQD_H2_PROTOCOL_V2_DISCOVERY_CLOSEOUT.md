# BUDGET-SQD H2-1 Protocol v2 discovery closeout

Status: `CLOSED_AFTER_DISCOVERY_50`

Protocol v1 remains frozen and closed conservatively. Protocol v2 was opened prospectively after a zero-HQC forensic audit verified the bit ordering, alpha/beta mapping, qubit-to-classical-bit mapping, HF circuit construction, raw-result reproducibility, and circuit lineage. The 90% HF result is treated as an empirical physical baseline; nominal calibration agreement is not claimed.

## Executed campaign

The frozen candidate was `generation_2_hybrid_angle_3`, using the unchanged scientific HUGR `82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b`. H2-1 and Helios remain separate strata. No angle retuning, Hamiltonian reranking, classical padding, or emulator supplementation was used.

| Job | Shots | Sector-valid | HF exact | Unique anchor-novel | r5 utility | r10 status | Actual HQC |
|---|---:|---:|---:|---:|---:|---|---:|
| `h2_v2_discovery_25` | 25 | 19/25 (0.76) | 13/25 | 5 | `GQ=0.01325952 Eh`, `ΔGbest=0.01174721 Eh` | support shortfall (5/10) | 12.47 |
| `h2_v2_discovery_50` | 50 | 34/50 (0.68) | 27/50 | 6 | `GQ=0.00580034 Eh`, `ΔGbest=0.00428803 Eh` | support shortfall (6/10) | 19.93 |

The two jobs were analyzed independently; their shots were not pooled. The v2 discovery increment was 32.40 HQC, below the 50-HQC hard ceiling. A later duplicate submission caused by a timed-out local write was cancelled while queued at 0 HQC and is explicitly recorded in the duplicate audit.

## Decision

The final physical gate is `H2_R5_SUPPORTED_R10_UNSUPPORTED_EVALUATE_UTILITY`: the secondary `K=100,r=5` endpoint has positive utility on both discovery jobs, but the primary `K=100,r=10` endpoint is not support-feasible. Therefore no 100-shot replication was submitted or authorized. The result supports a candidate-specific physical H2-1 secondary-endpoint signal, not the preregistered primary fixed-budget superiority claim.

The package does not claim quantum advantage, emulator-to-hardware prediction, or chemistry-informed causal attribution. Any future 100-shot campaign requires a new prospective authorization and fresh costing.
