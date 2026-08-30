# QAT Chemistry Benchmark Campaign

This repository records classical and quantum investigations of the QAT
chemistry benchmarks. The 2Fe–2S classical campaign is now complete and ready
for human review; no new quantum/HQC run is planned.

## 2Fe–2S result

For the current live QAT `2fe_2s_30e_20o` Hamiltonian
(`e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`), the
independent certificate gives:

```text
rho = -116.60560899122787 Eh
E0(MS=0) <= rho
```

This is `0.183991 mEh` below the accepted QAT HCI reference
`-116.605425 Eh`. The result is a variational upper bound, not an exact or
fully converged eigenvalue claim: the Davidson solver stopped at its 500-cycle
limit with `converged=false`.

The saved vector is `15504 x 15504` float64, has SHA-256
`e748ecf8f9d94c317ed4d5430801fc4653c7bf9e6a6cf221de472f19b57876d7`, and is
stored durably on HPC rather than committed to Git.

## Status by system

| System | Status |
|---|---|
| 2Fe–2S | `2FE2S_QAT_SUBMISSION_READY_FOR_HUMAN_REVIEW` |
| Quantum sampling for 2Fe–2S | `CLOSED_NEGATIVE` |
| N₂ | Preserved historical campaign; untouched by this closeout |
| 4Fe–4S | No new work in this closeout |

Provider/HQC calls for this closeout: zero.

## Evidence and documentation

- [FINDINGS.md](FINDINGS.md) and [FINDINGS.json](FINDINGS.json)
- [2Fe–2S evidence package](results/2fe2s_classical_closeout/)
- [QAT issue draft](results/2fe2s_classical_closeout/submission/QAT_ISSUE_BODY.md)
- [2Fe–2S status](docs/status/2FE2S_STATUS.md)
- [2Fe–2S plan](2Fe2S_quantum_plan.md)
- [Campaign ledger](docs/status/CAMPAIGN_LEDGER.md)
