# Milestone 1: [2Fe–2S] Ordinary-DMRG 2-Site to 1-Site Transition Audit

**Verdict:** `AUDIT_CLOSED_PHYSICAL_TRUNCATION_CONFIRMED` (4/4 cases audited, all fresh-process replays passed: `True`, variational 1-site monotonicity: `True`).

## Root Cause Resolution

The previously observed +0.41-0.42 mEh (M=500) and +0.10 mEh (M=1000) jump between the 2-site sweep energy and the 4-sweep 1-site polish is 100% explained by SVD truncation of the 2-site tensor back to fixed bond dimension M (discarded weight ~3.6e-4 at M=500, ~7.9e-5 at M=1000). Independent fresh-process evaluation of the retained PRE_1SITE MPS proves its physical <H> is ALREADY higher than the pre-truncation 2-site sweep eigenvalue by +0.45 mEh (M=500) / +0.11 mEh (M=1000). Subsequent 1-site DMRG sweeps lower the physical expectation monotonically within the bond-dimension-M manifold (DW ~ 1e-16), confirming zero software defect. Additionally, 4 sweeps of 1-site polish was unconverged; continuing pure 1-site sweeps lowers the physical energy further while preserving exact singlet S^2 < 1e-14.

## Quantitative Decomposition (All Energies Replayed Independently in Fresh Processes)

| Case | 2-Site Sweep E (Eh) | `PRE_1SITE` Phys E (Eh) | Truncation Gap (mEh) | `POST_1SITE_4SW` Phys E (Eh) | 4-Sweep Gain vs Pre (mEh) | `POST_1SITE_CONV` Phys E (Eh) | Conv Gain vs 4sw (mEh) | Max Replay `|dE|` (Eh) | Max `|<S²>|` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M500_seed7` | -116.6041029021 | -116.6036482704 | +0.4546 | -116.6036795582 | -0.0313 | -116.6037086118 | -0.0291 | 1.42e-14 | 2.09e-15 |
| `M500_seed19` | -116.6040934632 | -116.6036489639 | +0.4445 | -116.6036816582 | -0.0327 | -116.6036992462 | -0.0176 | 2.84e-14 | 1.26e-15 |
| `M1000_seed7` | -116.6053559382 | -116.6052493010 | +0.1066 | -116.6052567034 | -0.0074 | -116.6052588829 | -0.0022 | 1.42e-14 | 2.93e-15 |
| `M1000_seed19` | -116.6053607432 | -116.6052526539 | +0.1081 | -116.6052601598 | -0.0075 | -116.6052619383 | -0.0018 | 2.84e-14 | 2.21e-15 |

## Provenance & Gate Verification

- Pinned canonical FCIDUMP SHA-256 (LF): `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`
- Basis: deployable DMRG M=500 natural orbitals (`dmrg_no_M500.npz`, `transformation_sha256: 2451be27c38f00bc6be90a4db46e378b07b5659136a18d4ddb6410d9f6a029c9`, orthogonality error `< 3e-15`).
- All 4 retained checkpoints per case (`PRE_1SITE`, `POST_1SITE_4SW`, `POST_1SITE_CONV`, `DIRECT_1SITE_CONV`) are preserved on SMU under `/home/hclau/swarm_runs/fe2s2/m1_dmrg_transition/` and independently replayed in fresh Python processes.
- Resource ledger: `0` QPU/emulator HQC spent; SMU NUMA 3 (`nice -n 10 numactl --cpunodebind=3 --membind=3`, 12 threads).
