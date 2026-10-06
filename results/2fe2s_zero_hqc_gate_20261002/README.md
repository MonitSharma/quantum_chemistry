# Zero-HQC follow-up closeout — 2026-10-02

State: **COMPLETE; NO ACCEPTED CROSSING; PAID EXECUTION ON HOLD**.

All 10 cases / 30 stages completed in **5.973 hours**. No sampled case passed
all energy, convergence and singlet gates. Only one-determinant HF was solver-
converged. Best raw physical energy **−116.42539164869234 Eh** is **179.290 mEh
above** the recorded HI-VQE comparison. This is not an accepted singlet or a
quantum result, and does not establish an algorithm-wide no-go.

| Best raw sampled point | Value |
|---|---:|
| Seed / shots per spin | 20261003 / 590 |
| Recovery iteration / half strings | 2 / 919 |
| Product dimension | 844,561 |
| Physical projected residual | 0.0901515 Eh |
| Penalized solver residual | 8.7968e−8 Eh |
| S² | 0.015768 |
| Solver converged | False |

The expanded HF-only control's best raw energy is −116.39456769199508 Eh and
also fails validation. Its 30.824 mEh raw difference from the best sampled point
is not accepted sampler utility; supports are unequal and both fail gates.

## Checks that passed

- Known two-determinant sampler fixture: probabilities 0.36/0.64 reproduced.
- Original SU2 checkpoint replay: norm 1.000000000000002, energy
  −116.60554090347244 Eh, matching its replay certificate and cached occupations.
- Converted/canonicalized SZ state: energy difference from source about 6e−14 Eh;
  occupation parity passed. 8,192 diagnostic draws passed occupation validation.
- Production: 24,576 joint draws, valid electron sector; maximum occupation error
  0.0088765 electrons under the six-standard-error plus 0.003 rule.
- Source checkpoint fingerprints unchanged. Two focused numerical tests passed.

The revised canonicalization path passed these checks. A controlled ablation
has not established the exclusive cause of the original failure; occupation
validation also does not prove every feature of the joint sampling distribution.
The earlier 4 GB SZ workspace failure was preserved; the successful diagnostic
used 24 GB within a 64 GiB process address-space limit.

## Interpretation and next direction

Physical energy was evaluated without the spin penalty. Its residual differs
materially from the penalized operator's residual. No returned eigenvalue should
be promoted merely because the latter is small. The next backend audit must
verify physical H, spin action and spin-completion requirements independently.
Do not repeat this independent-spin recovery campaign.

The [Helios-1 transfer plan](../../research/2fe2s/quantum/HELIOS_1_TRANSFER_PLAN.md)
proposes a bounded joint 40-qubit correlated-circuit study. It remains a design,
not an implemented or hardware-ready finalist. The goal is a comparable quantum
benchmark and transfer to 4Fe–4S; beating the classical record is not required.

## Reproducible evidence and plots

[Summary](CLOSEOUT_SUMMARY.json), [all stages](recovery_stages.csv),
[raw recovery result](recovery/recovery_result.json),
[sample validation](production/sample_validation.json),
[conversion diagnostic](diagnostic/sz.json), [terminal status](pipeline_status.json).

![Recovery closeout](../../research/2fe2s/figures/zero_hqc_recovery_closeout.png)

![Sampling validation](../../research/2fe2s/figures/zero_hqc_sampling_validation.png)

Regenerate locally: `python scripts/validation/plot_2fe2s_zero_hqc_closeout.py`.
The [original failed attempt review](../2fe2s_zero_hqc_gate_20261001/REVIEW_20261002.md)
remains preserved. Historical core-oracle `RUNNING` manifests are launch-era
metadata; the final gate report, not those files, defines its completed outcome.

## Detached job record

Host `LHC-104-070`, branch `2fe2s`, repository `/home/hclau/quantum_chemistry`.
Pipeline PID 3999328 and recovery worker 4015471 exited after completion.
They ran under nohup with dedicated logs, eight cores on CPUs 18–25, one BLAS
thread and a 64 GiB process address-space cap. Chemistry stages had ten-hour
timeouts. Existing N2 jobs and server working files were preserved.

```powershell
ssh smu_server 'cd /home/hclau/quantum_chemistry && bash scripts/validation/status_2fe2s_corrected_pipeline.sh'
```

Server output: `/home/hclau/quantum_chemistry/results/2fe2s_zero_hqc_gate_20261002/`.
Logs and large vectors remain server-local. Provider calls **0**, HQC spent **0**.
The [old free quotes](../2fe2s_zero_hqc_gate_20261001/costing/cost_report.json)
price unfitted separate 20-qubit scaffolds, not the new joint 40-qubit proposal.
