# Current project status

Updated: 2026-08-12

## Scope

The active branch is `main`, which contains the BUDGET-SQD fixed-budget determinant-discovery study for the `[2Fe-2S]` 30-electron/20-orbital, 40-qubit active space. The separate `autosqd` branch contains AutoSQD work.

## Authoritative disposition

`main` is closed for the current physical discovery campaign at:

`CLOSED_AFTER_DISCOVERY_50`

The authoritative closeout is [`results/budget_sqd_2fe2s/physical_h2/v2/discovery_closeout.json`](results/budget_sqd_2fe2s/physical_h2/v2/discovery_closeout.json) and the explanatory report is [`docs/BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md`](docs/BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md).

## What the evidence supports

- **Emulator:** Generation 2 has five successful independent 100-shot jobs with positive fixed-budget `K=100,r=10` gains and positive mean excess over the strongest tested matched classical continuation. Chemistry-design attribution remains unresolved because the control campaign had provider failures.
- **Physical H2-1:** The 25-shot and 50-shot discovery jobs were independently decoded. They produced 5 and 6 anchor-novel determinants, respectively, and positive `K=100,r=5` utility. The primary `r=10` endpoint was support-short in both jobs.
- **Claim boundaries:** No quantum-advantage claim, emulator-predicts-hardware claim, or chemistry-informed causal claim is supported.

## Hardware ledger

The H2-1 ledger is [`results/budget_sqd_2fe2s/physical_h2/hqc_ledger.json`](results/budget_sqd_2fe2s/physical_h2/hqc_ledger.json). It records four completed H2-1 jobs:

| Stage | Shots | Actual HQC | Result |
|---|---:|---:|---|
| Smoke | 10 | 7.98 | Engineering transfer; 7/10 sector-valid |
| HF control | 100 | 13.60 | 90% sector validity and exact-HF recovery; intermediate gate |
| v2 discovery | 25 | 12.47 | Positive `r=5` utility; 5 novel supports |
| v2 discovery extension | 50 | 19.93 | Positive `r=5` utility; 6 novel supports |

Total H2-1 spend is 53.98 HQC. The later duplicate 50-shot submission was cancelled at 0 HQC and is recorded in the duplicate audit.

The separate Helios-1 physical smoke submission remains queued with no returned result as of this update. It is not pooled with H2-1 evidence.

## Next decision

No 100-shot H2-1 job is authorized. Any future continuation must be a new prospective protocol decision with fresh H2-1SC costing, explicit support rationale, and a new authorization artifact. Physical Helios evidence remains a separate stratum.
