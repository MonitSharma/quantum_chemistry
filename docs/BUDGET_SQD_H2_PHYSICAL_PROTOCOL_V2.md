# BUDGET-SQD H2-1 physical-transfer protocol v2

## Prospective amendment

Protocol v1 stopped conservatively after the HF control because its preregistered Wilson lower-bound threshold was not satisfied. The subsequent zero-HQC forensic audit independently verified classical-bit ordering, alpha/beta mapping, qubit-to-classical-bit mapping, HF circuit construction, raw-result reproducibility, and circuit lineage. The ten HF deviations were dispersed single-bit events rather than evidence of a systematic decoding or mapping failure.

Job-time H2-1 calibration remains unavailable. Protocol v2 therefore treats the measured 90% HF exact-state/sector recovery as an empirical physical baseline and permits a limited discovery-stage continuation without asserting that the HF result matches nominal device calibration. This is not a claim that the HF control passed v1.

## Frozen science and retained safeguards

The candidate remains `generation_2_hybrid_angle_3`; the primary endpoint remains `K=100,r=10`; the secondary remains `K=100,r=5`. The frozen scientific HUGR lineage, ASCI anchor, exact projected solver, measurement-derived ranking, no physical angle optimization, no Hamiltonian reranking, no classical padding/fallback, and separate H2-1/Helios strata are unchanged.

## Discovery gate

The next proposed stage is exactly one `DISCOVERY_25` job on H2-1. `submission_permitted=false` until a fresh cost is recorded and a separate authorization is created. The discovery-stage incremental physical-spend ceiling is 50 HQC, a hard ceiling rather than a target. The 25-shot cost gate is 20 HQC maximum. No 50-shot or 100-shot job is authorized simultaneously.

After the 25-shot job, count unique particle-sector-valid determinants outside the frozen `A_{K-r}` ASCI anchor. At least 10 supports both r=5 and r=10; 5–9 supports only r=5 pending its fixed-budget utility; fewer than 5 permits at most one independently analyzed 50-shot job after fresh cost verification. A 50-shot support shortfall stops H2-1 as `PHYSICAL_SUPPORT_LIMITED_ON_H2_1`.

No 100-shot replication, near-zero control, shuffled-angle control, or random-tree control is automatic. Those require a positive, scientifically useful preceding signal and fresh prospective gates.

This amendment was prepared with zero additional HQC and does not authorize physical execution.
