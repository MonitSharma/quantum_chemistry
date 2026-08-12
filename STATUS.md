# Current project status

Updated: 2026-08-12

## Scope

The active branch is `main`, which contains the BUDGET-SQD fixed-budget determinant-discovery study for the `[2Fe-2S]` 30-electron/20-orbital, 40-qubit active space. The separate `autosqd` branch contains AutoSQD work.

## Authoritative disposition

Protocol v2 is closed for the current physical discovery campaign at:

`CLOSED_AFTER_DISCOVERY_50`

The authoritative closeout is [`results/budget_sqd_2fe2s/physical_h2/v2/discovery_closeout.json`](results/budget_sqd_2fe2s/physical_h2/v2/discovery_closeout.json) and the explanatory report is [`docs/BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md`](docs/BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md).

The current project disposition is:

`V3_CONFIRMATION_FINAL_SLOT_PENDING_ANALYSIS`

Protocol v3 is a separate prospective `K=100,r=5`, 50-shot H2-1 replication
study. It does not redefine or rescue the historical v2 `r=10` primary
endpoint. See [`docs/BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V3_R5_CONFIRMATION.md`](docs/BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V3_R5_CONFIRMATION.md) and the v3 ledger at [`results/budget_sqd_2fe2s/physical_h2/v3/hqc_ledger.json`](results/budget_sqd_2fe2s/physical_h2/v3/hqc_ledger.json).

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

### Protocol v3

Fresh H2-1SC costing is 21 HQC at 95% confidence for each 50-shot primary
job. Confirm-01 (`ff8d886e-17a0-432e-8862-833de8ea2214`) completed after the
exact-name Nexus duplicate check at 19.93 HQC. It returned 33/50
particle-sector-valid shots and 9 anchor-novel r=5 determinants. Its positive
fixed-budget utility did not exceed the registered classical continuation
(registered excess `-0.00151075981952431 Eh`), so it is a valid negative
scientific result and is not retried. The v3 primary cap is 70 HQC for at most
three independent jobs. Confirm-02 (`374c9acb-bf59-4b4a-ba9a-9ad07a69e3a2`)
completed at 19.93 HQC with 35/50 particle-sector-valid shots and 7
anchor-novel r=5 determinants. Its positive fixed-budget utility again did not
exceed the registered classical continuation (registered excess
`-0.0014357335185621878 Eh`). The two completed v3 jobs have 2/2 support
feasibility, 2/2 positive GQ, and 0/2 registered-classical wins; v3 finalized
spend is 39.86 HQC and confirm-03 (`33844313-1560-463d-bb51-5d2730aca448`)
is submitted as the final predeclared slot, pending recovery. No fourth job is
authorized.

The separate Helios-1 physical smoke submission remains queued with no returned result as of this update. It is not pooled with H2-1 evidence.

## Next decision

Recover and analyze confirm-03, then close v3 without submitting another job.
Do
not submit a 100-shot H2-1 rescue, shuffled/random-tree controls, or any new
Helios job. The optional near-zero control is not automatic and requires the
v3 evidence gate after primary results.
