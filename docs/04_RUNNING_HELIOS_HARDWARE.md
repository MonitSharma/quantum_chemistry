# Helios hardware: controlled, non-submitting preflight

This page is retained as an operational reference, but the current BUDGET-SQD
task stops before cloud submission. The live target is not currently authorized.
Use the dry-run safety gate and the generated preflight package first; do not
interpret syntax-checker availability as evidence of a physical result.

Once we have locally validated our S-CORE recovery logic and Ansatz depth via the GPU, we promote the exact same frozen circuits to the Quantinuum physical hardware (`Helios-1`).

Because the Helios trapped-ion hardware uses an entirely different native gate set (with all-to-all connectivity) compared to our local CUDA-Q simulation, we must compile the circuit to **HUGR** via Guppy.

## Prerequisites
1. You must have valid QNexus authentication (`qnexus login`).
2. You must have sufficient Hardware Quantum Credits (HQC) allocated to your project.
3. The circuit must be pre-frozen into a Guppy Python script (usually stored in `analysis_*` folders).

## Execution Scripts

All cloud submission scripts are located in `scripts/hardware/`.

### 1. Cost Checking (Syntax Validation)
Before any future authorized job, run the non-submitting preflight against the
syntax checker (`Helios-1SC`). It may be unavailable without Quantinuum backend
metadata; in that case the result must remain explicitly blocked.

```bash
.venv-qtm/bin/python scripts/hardware/cost_fe2s2_hardware.py
```
This script is a dry run and prints the safety decision and any available HQC
estimate. It does not upload or execute a job.

### 2. Noisy emulation (future authorized step)
No emulator job is submitted by the current task. Any future emulator command
must retain the same protocol/system/circuit hashes and pass the safety gate.

```bash
# Run the 56-qubit N2 noisy emulation
.venv-qtm/bin/python scripts/hardware/run_real_56q_noisy.py

# Run the 40-qubit 2Fe-2S noisy emulation
.venv-qtm/bin/python scripts/hardware/run_fe2s2_noisy.py
```

### 3. Physical hardware execution (requires human approval)
The current task must not submit. A future run requires an explicit `--submit`,
an explicit target, the exact predicted HQC, and the human-created approval file
`docs/operations/approvals/ALLOW_FE2S2_BUDGET_SQD_HARDWARE.txt`. Do not create that file here.

```bash
.venv-qtm/bin/python scripts/hardware/run_fe2s2_hardware.py
```
> [!WARNING]
> The legacy commands below are not an authorization. Use
> `scripts/hardware/run_budget_sqd_helios.py` and verify its dry-run output
> before any separately approved submission.
