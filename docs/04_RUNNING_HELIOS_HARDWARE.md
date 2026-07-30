# Submitting to Quantinuum Helios Hardware

Once we have locally validated our S-CORE recovery logic and Ansatz depth via the GPU, we promote the exact same frozen circuits to the Quantinuum physical hardware (`Helios-1`).

Because the Helios trapped-ion hardware uses an entirely different native gate set (with all-to-all connectivity) compared to our local CUDA-Q simulation, we must compile the circuit to **HUGR** via Guppy.

## Prerequisites
1. You must have valid QNexus authentication (`qnexus login`).
2. You must have sufficient Hardware Quantum Credits (HQC) allocated to your project.
3. The circuit must be pre-frozen into a Guppy Python script (usually stored in `analysis_*` folders).

## Execution Scripts

All cloud submission scripts are located in `scripts/hardware/`.

### 1. Cost Checking (Syntax Validation)
Before submitting a multi-thousand dollar hardware job, we always dry-run it against the syntax checker (`Helios-1SC`). This emulator perfectly mimics the compiler logic of the physical hardware without consuming real shots.

```bash
.venv-qtm/bin/python scripts/hardware/cost_fe2s2_hardware.py
```
This script uploads the 40-qubit 2Fe-2S HUGR package, executes it on `Helios-1SC`, and outputs the exact HQC cost.

### 2. Noisy Emulation (Helios-1E)
To verify that our S-CORE error mitigation survives the trapped-ion noise model, we submit jobs to the Noisy Emulator (`Helios-1E`). This simulates the physical noise floor exactly.

```bash
# Run the 56-qubit N2 noisy emulation
.venv-qtm/bin/python scripts/hardware/run_real_56q_noisy.py

# Run the 40-qubit 2Fe-2S noisy emulation
.venv-qtm/bin/python scripts/hardware/run_fe2s2_noisy.py
```

### 3. Physical Hardware Execution
Once the Noisy Emulator proves that S-CORE can recover the chemical accuracy, we submit to the live physical hardware!

```bash
.venv-qtm/bin/python scripts/hardware/run_fe2s2_hardware.py
```
> [!WARNING]
> Live hardware runs are queued. Use the `scripts/utils/check_job.py` scripts to poll the QNexus API for your job status instead of waiting synchronously.
