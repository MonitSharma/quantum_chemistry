# Documentation index

Start at the [repository README](../README.md). This page is the full index.

Older documents remain in the repository because they are part of the research provenance.
They are **not current instructions** unless linked in the "Current" sections below.

---

## Current status

| Document | Purpose |
|---|---|
| [`status/CAMPAIGN_LEDGER.md`](status/CAMPAIGN_LEDGER.md) | **Master ledger** — every approach, result, success, failure, ranked next steps |
| [`status/2FE2S_STATUS.md`](status/2FE2S_STATUS.md) | 2Fe–2S: results, blockers, rerun config, claim discipline |
| [`../research/2fe2s/classical/BLOCK2_DMRG_LADDER.md`](../research/2fe2s/classical/BLOCK2_DMRG_LADDER.md) | 2Fe–2S Block2 MPS ladder, resource probe, and quantum/SQD exploration guide |
| [`status/N2_STATUS.md`](status/N2_STATUS.md) | N2: provenance conflict, memory wall, nine-point schedule |
| [`status/4FE4S_STATUS.md`](status/4FE4S_STATUS.md) | 4Fe–4S: hold rationale, what a credible attack needs |
| [`status/QUANTUM_SAMPLING_CLOSEOUT.md`](status/QUANTUM_SAMPLING_CLOSEOUT.md) | ~30 falsified sampler families, hardware ledger, negative ablations |
| [`../results/project_state/CANONICAL_STATUS.json`](../results/project_state/CANONICAL_STATUS.json) | Current machine-readable disposition |
| [`../results/2fe2s_classical_closeout/`](../results/2fe2s_classical_closeout/) | 2Fe–2S certificate |

## HPC handoff

| Document | Task |
|---|---|
| [`handoff/HPC_2FE2S_RERUN.md`](handoff/HPC_2FE2S_RERUN.md) | Rerun FCI with the CI vector preserved, then certify |
| [`handoff/HPC_N2_PROVENANCE.md`](handoff/HPC_N2_PROVENANCE.md) | Resolve the FCIDUMP identity; scope the memory strategy |

## Reviews

| Document | Purpose |
|---|---|
| [`reviews/TECHNICAL_REVIEW_2026-08-29.md`](reviews/TECHNICAL_REVIEW_2026-08-29.md) | Independent review of the 2Fe–2S and N2 plans |

## Operations

| Document | Purpose |
|---|---|
| [`02_REQUIREMENTS_AND_SETUP.md`](02_REQUIREMENTS_AND_SETUP.md) | Environment setup |
| [`03_RUNNING_LOCAL_GPU_CUDA_Q.md`](03_RUNNING_LOCAL_GPU_CUDA_Q.md) | Local simulation workflow |
| [`04_RUNNING_HELIOS_HARDWARE.md`](04_RUNNING_HELIOS_HARDWARE.md) | Controlled hardware preflight |
| [`server/LHC-104-070_SERVER_RUNBOOK.md`](server/LHC-104-070_SERVER_RUNBOOK.md) | HPC runbook |
| [`repository/HPC_STATE.md`](repository/HPC_STATE.md) | Live server state, checkouts, node locks |
| [`repository/BRANCHING_POLICY.md`](repository/BRANCHING_POLICY.md) | Branch policy |
| [`repository/MAIN_PROMOTION_GATE.md`](repository/MAIN_PROMOTION_GATE.md) | Promotion gate to `main` |
| [`RESULTS_INDEX.md`](RESULTS_INDEX.md) | Evidence, claims, ledgers, result locations |
| [`REPOSITORY_MAP.md`](REPOSITORY_MAP.md) | Active vs historical directories |

## Method and campaign reports (retained, current)

| Document | Purpose |
|---|---|
| [`BUDGET_SQD_2FE2S_METHOD.md`](BUDGET_SQD_2FE2S_METHOD.md) | Fixed-budget method and claim boundaries |
| [`BUDGET_SQD_2FE2S_B5_MASTER_PROTOCOL.md`](BUDGET_SQD_2FE2S_B5_MASTER_PROTOCOL.md) | B5 protocol |
| [`BUDGET_SQD_2FE2S_QAT_FINAL_ATTACK_REPORT.md`](BUDGET_SQD_2FE2S_QAT_FINAL_ATTACK_REPORT.md) | B5 final attack report |
| [`BUDGET_SQD_2FE2S_FINAL_QAT_CAMPAIGN_REPORT.md`](BUDGET_SQD_2FE2S_FINAL_QAT_CAMPAIGN_REPORT.md) | Requirement-by-requirement closeout |
| [`BUDGET_SQD_2FE2S_B4_BACKEND_CALIBRATION.md`](BUDGET_SQD_2FE2S_B4_BACKEND_CALIBRATION.md) | Dice SHCI backend calibration |
| [`BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md`](BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md) | H2-1 v2 discovery closeout |
| [`BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V3_R5_CONFIRMATION.md`](BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V3_R5_CONFIRMATION.md) | H2-1 v3 confirmation |
| [`BUDGET_SQD_H2_V3_CONFIRMATION_CLOSEOUT.md`](BUDGET_SQD_H2_V3_CONFIRMATION_CLOSEOUT.md) | H2-1 v3 closeout |
| [`residual_phase2/RESIDUAL_PHASE2_FINAL_REPORT.md`](residual_phase2/RESIDUAL_PHASE2_FINAL_REPORT.md) | Streaming residual engine report |
| [`HARDWARE_COMPARISON_RESULTS.md`](HARDWARE_COMPARISON_RESULTS.md) | IBM heavy-hex topology study |
| [`QUANTINUUM_BUDGET_SQD_PROJECT_HANDOFF.md`](QUANTINUUM_BUDGET_SQD_PROJECT_HANDOFF.md) | Full project handoff |

## Phase reports (historical evidence, retained)

`qat_phase_b7/`, `qat_phase_b8/`, `qat_phase_b9/`, `full_trimci_coo/`, `weekend_budget_sqd/`,
`overnight/`, `quantum_residual/`, `ra_bsqd/`, `ml_proposal/`, `afqmc_sqd/`,
`classical_record_campaign/`, `offline_quantum_v2/` — per-phase evidence retained for
provenance. The consolidated view is
[`status/QUANTUM_SAMPLING_CLOSEOUT.md`](status/QUANTUM_SAMPLING_CLOSEOUT.md).

## Archive

[`archive/`](archive/) contains superseded roadmaps, runbooks, protocols, and status pages.
They are retained for provenance and are **not** current instructions. Notably archived on
2026-08-29: `01_RESULTS_AND_STATUS.md`, `N2_PHASE_C_READINESS.md`, the H2 physical protocol
v1/v2 series, the B1/B2/B3/B-restart protocol pages, and superseded B5 gap reports — all
superseded by the `status/` directory.

## Evidence hierarchy

When documents disagree, use this order:

1. [`status/CAMPAIGN_LEDGER.md`](status/CAMPAIGN_LEDGER.md) and the per-system `status/` pages.
2. [`../results/project_state/CANONICAL_STATUS.json`](../results/project_state/CANONICAL_STATUS.json) and the machine-readable campaign ledgers under
   `results/classical_record_campaign/`.
3. Validation output from the repository scripts.
4. Older narrative reports and archived plans.

**Live job state on HPC always beats any committed ledger.** The ledgers lag the server; see
[`repository/HPC_STATE.md`](repository/HPC_STATE.md).
