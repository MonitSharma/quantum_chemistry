# Corrected zero-HQC feasibility follow-up — 2026-10-02

Current state: **RUNNING DIAGNOSTICS; PAID EXECUTION ON HOLD**.

The 1 October run was inconclusive: sampled occupations disagreed with the
certified MPS, no returned point passed both solver and singlet gates, and
recovery never started. See the [review](../2fe2s_zero_hqc_gate_20261001/REVIEW_20261002.md).
The raw negative decision is not a validated method no-go.

## Repair and gates

1. Known-distribution fixture: two explicit determinants with probabilities
   0.36 and 0.64. **Passed**, including valid determinant encoding.
2. Original SU2 checkpoint replay: norm **1.000000000000002**, energy
   **−116.60554090347244 Eh**, consistent with its independent replay certificate.
   Moving its center preserved energy to about 1.2e−13 Eh and its occupations.
3. Converted SZ checkpoint: check norm, energy and occupations before and after
   a full one-site canonicalization sweep. Then verify 8,192 stochastic draws
   against the original MPS occupations. **Pending.**
4. Only after every diagnostic passes, draw fresh independent spin streams for
   three fixed seeds, validate their occupation convention, and run recovery
   at **228, 330 and 590 shots per spin**.

The first SZ expectation attempt exceeded its 4 GB Block2 workspace allocation.
It was stopped by the native allocator; no chemistry recovery started. The SZ
diagnostic was restarted with 24 GB Block2 workspace under the same 64 GiB
process cap. Failed attempt logs and status are preserved.

Canonicalization is a candidate repair, not an established root cause until
the state-parity and sampled-distribution gates pass. If they fail, the
pipeline stops without launching production energy calculations.

## Numerical corrections

Recovery explicitly targets S²=0 with a 0.5 Eh spin penalty, permits up to
500 Davidson cycles with a 48-vector subspace, and sets residual tolerance
1e−8 Eh. Physical Rayleigh energy is independently evaluated without the
penalty. Penalized eigenvalue/residual, physical projected residual, solver
convergence and S² are reported separately. A returned solver result does
not count as a passing converged singlet result automatically.

The common alpha/beta support includes HF; the HF-only control has identical
bounded recovery. Two expansion steps each add at most 256 half-strings,
with a 1,400-string cap. Source MPS files remain untouched and fingerprinted.
This finite-budget experiment does not rule out other samplers or recovery.

Focused tests: **2 passed** on the server. They check physical versus penalized
energy accounting and agreement with exact FCI on a small full-support fixture.

## Detached execution

Server: `smu_server`, hostname `LHC-104-070`, branch `2fe2s`.
SZ diagnostic PID: **3999322**. Guarded pipeline PID: **3999328**.
Both run under nohup with dedicated logs. Eight threads on spare physical
CPUs 18–25; BLAS threads one; 64 GiB address-space cap. Each chemistry stage
has a ten-hour timeout. Existing server edits and N2 work are preserved.

```powershell
ssh smu_server 'cd /home/hclau/quantum_chemistry && bash scripts/validation/status_2fe2s_corrected_pipeline.sh'
```

Server output root:
`/home/hclau/quantum_chemistry/results/2fe2s_zero_hqc_gate_20261002/`.
Inspect `pipeline_status.json`, `diagnostic/nohup.log`, `diagnostic/sz.json`,
`production/sample_validation.json`, `recovery/recovery_result.json` and
`pipeline.nohup.log`. The status JSON records completion or the failing stage.

No paid emulator or QPU jobs are authorized by the launcher. HQC spent: **0**.
The [free scaffold quotes](../2fe2s_zero_hqc_gate_20261001/costing/cost_report.json)
remain structural estimates; fitted circuits must be requoted before paid use.
