# N2 quantum approach

> **Canonical status lives in [`docs/status/N2_STATUS.md`](docs/status/N2_STATUS.md).**
> This file is the narrative approach document. For the full attempt history see
> [`docs/status/CAMPAIGN_LEDGER.md`](docs/status/CAMPAIGN_LEDGER.md); for the HPC
> instructions see [`docs/handoff/HPC_N2_PROVENANCE.md`](docs/handoff/HPC_N2_PROVENANCE.md).
>
> **BLOCKING ISSUE:** the SHA-256 quoted below (`5c80d819...`) is the *historical frozen*
> hash. The live QAT 3.00 A Hamiltonian is `ec6ce6ef...`, and
> `results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json` records
> `matches_historical_frozen_hash: false`. `EXPERT_WRITEUP.md` section 7 refers to
> "our `ec6ce6...` FCIDUMP", so the campaign documents contradict each other. The margin
> being chased is `0.0405 mEh`. Resolve this before spending further node-hours.

## Executive summary

This document describes a hybrid quantum–HPC approach for the stretched N2 / cc-pVDZ benchmark. The full 14-electron, 28-orbital problem should remain on HPC. Quantinuum hardware should be used only for the difficult, strongly correlated valence sector near the dissociation region, with the resulting information supplied to the full-space DMRG calculation as an improved starting point or orbital/configuration guide.

The current HPC campaign is still running. It has not yet produced a certified converged result, and no record claim should be made at this stage.

## Benchmark and acceptance targets

The target is the nine-point N2 / cc-pVDZ curve for 14 electrons in 28 orbitals at:

`R = 0.80, 0.90, 1.00, 1.10, 1.20, 1.50, 2.00, 2.50, 3.00 Å`

The strict 3.00 Å target is:

`E < -108.9614972 Eh`

The QAT tracker HCI reference is:

`E = -108.9614962 Eh`

The frozen 3.00 Å FCIDUMP used by the current campaign has SHA-256:

`5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb`

Its raw header reports:

```text
ORBSYM=1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,
ISYM=1,
```

The all-ones orbital-symmetry line means that this particular frozen file does not provide nontrivial orbital-symmetry labels to block-sparsify the calculation. The parser audit showed that c1 and d2h produce identical Hamiltonian tensors for this input, so the honest production label is c1 and no D2h speedup is claimed.

## What has been done so far

### HPC and repository setup

- Connected to the verified HPC host `LHC-104-070`.
- Confirmed Linux and `/usr/bin/numactl`.
- The originally specified Python path was absent; the verified fallback environment is:
  `/home/hclau/quantum_chem/weekend_budget_sqd/.venv/bin/python`
- Confirmed that this environment imports `pyblock2`.
- Created and used the isolated detached worktree:
  `/home/hclau/quantum_chem/quantinuum-challenge-runs/n2-20260828-225044`
- Preserved the shared checkouts and previous strict c1 artifacts.
- Reserved node1 only, using CPUs 18–35 and memory node1. Node0 and node3 remain reserved for the separate 2Fe2S workflow.

### Corrected symmetry validation

The original acceptance idea required independently optimized c1 and d2h M=500 energies to agree within `1e-9 Eh`. That criterion was found to be too strict and physically inappropriate: two finite-bond-dimension optimizations can retain different MPS states even when they represent exactly the same Hamiltonian.

The corrected validation was:

1. Parse the same FCIDUMP with c1 and d2h.
2. Compare the one-electron integrals, two-electron integrals, core energy, electron/site counts, and orbital-symmetry metadata.
3. Evaluate one shared retained MPS with both MPOs.
4. Treat independently optimized M=500 energy differences as a diagnostic spread, not as a hard failure gate.

The parser audit found:

```text
h1e maximum absolute difference: 0.0
g2e maximum absolute difference: 0.0
ecore difference:                 0.0
orbital symmetry metadata equal:  True
```

Using the same retained MPS, the c1 and d2h expectation energies were both:

`-108.96011691311432 Eh`

with zero measured difference. This validates that the c1/d2h discrepancy seen in independent optimizations was finite-M optimization variation, not a Hamiltonian parsing error.

The independent correct-input M=500 diagnostic runs were approximately:

| Run | Energy (Eh) | Difference from the other run |
|---|---:|---:|
| c1 | `-108.9602643468` | — |
| d2h | `-108.9602500710` | `~1.43e-5 Eh` |

Both had discarded weights around `2e-5`, so neither was production-converged.

### Earlier classical baselines

Before the current production campaign, the existing strict runs established:

| Calculation | Energy (Eh) | Comment |
|---|---:|---|
| Earlier M=1000 run | `-108.961272` | Approximately `0.224 mEh` above the strict target |
| Earlier strict M=2000 run | `-108.9614557` | Approximately `0.0415 mEh` above the strict target |

These runs demonstrated that the benchmark is close to the target, but they did not satisfy the final certification requirements.

## Current production campaign

The new production profile is `hpc_record`:

- Forward bond dimensions: `M = 500, 1000, 2000, 3000, 4000`
- Reverse schedule: `M = 4000, 3000, 2000, 1000`
- Block2 stack arena: `12.0 GB`
- Threads: `18`
- Ordering: `gaopt`
- Seed: `1234`
- Davidson tolerance: `1e-10`
- Zero-noise sweeps: `8`
- Maximum sweeps per stage: `30`
- NUMA binding: node1, CPUs 18–35, memory node1

The current run is at 3.00 Å and is using the frozen tracker input.

### Completed stages

| Bond dimension | Final energy (Eh) | Discarded weight | Final-three zero-noise spread | Sweeps | Stage status |
|---:|---:|---:|---:|---:|---|
| 500 | `-108.96035287593486` | `2.6267185e-5` | `8.2968e-7 Eh` | 30 | Not converged |
| 1000 | `-108.96127302956698` | `4.0699051e-6` | `6.4325e-7 Eh` | 30 | Not converged |
| 2000 | Pending | Pending | Pending | In progress | Running |
| 3000 | Pending | Pending | Pending | Not started | Pending |
| 4000 | Pending | Pending | Pending | Not started | Pending |

The latest completed M=1000 energy is above the targets by:

- `0.0002241704 Eh` = `0.2241704 mEh` above `-108.9614972 Eh`;
- `0.0002231704 Eh` = `0.2231704 mEh` above `-108.9614962 Eh`.

The live result JSON currently reports:

```text
status: running
converged: false
final_variational_energy: null
completed_bond_dimensions: [500, 1000]
```

The live process is detached from a terminal and continues on node1. The node1 lock remains held. The most recent process snapshots showed active multi-threaded CPU use and approximately 50–90 GiB RSS; the final peak value will be taken from the completed result and monitoring artifacts, not from an intermediate snapshot.

### Why it is not a converged result yet

The current JSON is explicitly not converged because:

- M=2000 has not completed;
- M=3000 and M=4000 have not run;
- the largest-M discarded weight has not been measured;
- the reverse schedule and extrapolation are absent;
- the independent retained-MPS replay is absent; and
- `final_variational_energy` is still null.

The revised gate requires the largest-M discarded weight to be at most `1e-7`, together with a reported final-three-sweep spread, reverse-schedule residual, and independent replay. The largest-M energy will be the variational result; any extrapolation will be reported only as a separate estimate.

## What the QAT repository contains

The QAT tracker repository provides:

- the nine frozen N2 FCIDUMP Hamiltonians;
- metadata identifying them as baseline benchmark instances; and
- a submitted 3.00 Å HCI reference result.

The QAT submission record for 3.00 Å is:

```text
name:                  [N_2] (14e, 28o) 3.0A HCI
method:                HCI
energy:                -108.9614962 Eh
runtimeClassical:      4844.57
computeResources:      40 nodes of Intel Xeon Platinum 8480+
institutions:          Qunova Computing, RIKEN
```

This is an HCI reference submission, not the current DMRG result. It does not contain a DMRG `result.json` or `converged: true` field. It should therefore be treated as a benchmark reference, not as evidence that our current HPC calculation has converged.

## Proposed quantum-assisted approach

### Core idea

Do not run the full 14e/28o Hamiltonian on Quantinuum hardware. Instead, use quantum hardware for the strongly correlated valence sector that becomes difficult near `R = 2.5–3.0 Å`, then use the quantum output to improve the initialization of the full HPC DMRG calculation.

The quantum result is an accelerator or guide. The final certified energy must still come from the full-space variational DMRG calculation.

### Active-space choice

Start with a reduced active space at `R = 3.0 Å`:

- first choice: CAS(6,6), covering the most important bonding, antibonding, and valence pi orbitals;
- expanded pilot: CAS(8,8) if the hardware and sampling budget support it;
- optional follow-up: a larger valence active space if the smaller pilot demonstrably improves the DMRG initialization.

The active orbitals must be selected from the same frozen Hamiltonian and documented by their indices, occupations, and one-particle energies. The all-ones FCIDUMP `ORBSYM` line must not be treated as evidence of nontrivial D2h block structure.

### Quantum calculation

Use a small symmetry-aware VQE or ADAPT-style ansatz. The pilot should include:

- state preparation for the correct electron number and spin sector;
- measurement grouping and sufficient shots;
- symmetry or particle-number post-selection where available;
- hardware-aware compilation;
- error mitigation and uncertainty estimates; and
- a classical noiseless reference for the same active-space Hamiltonian.

The most useful outputs are not only the noisy energy. They are:

- dominant occupation bitstrings;
- approximate configuration probabilities or amplitudes;
- the active-space 1-RDM;
- orbital occupations;
- natural-orbital rotations; and
- an uncertainty estimate for the active-space energy.

### Quantum-to-HPC interface

The quantum output can be used in several progressively stronger ways:

1. **Natural-orbital initialization:** diagonalize the measured 1-RDM and use the resulting orbital rotation to make the active-space correlation more compact for DMRG.
2. **Configuration-informed initial MPS:** convert the dominant measured bitstrings into a sparse configuration superposition and use it to initialize the full MPS in the selected orbital ordering.
3. **Amplitude-informed seed:** when amplitudes are available from a classically simulated or reconstructed circuit, initialize the active-space part of the MPS with those coefficients and embed it into the full 28-orbital state.
4. **Ordering and bond-dimension guidance:** use occupations, mutual-information proxies, or configuration weights to decide which orbital ordering and bond-dimension schedule deserve priority.

Measured hardware samples alone may not provide exact amplitudes, so the first implementation should use dominant bitstrings plus the measured 1-RDM. This is more robust than treating a noisy hardware energy as a direct correction to the full DMRG energy.

### Evaluation of whether the quantum part helped

Run a controlled comparison at `R = 3.0 Å`:

| Variant | Initialization | Measurements |
|---|---|---|
| Classical baseline | Existing gaopt MPS | Energy, sweeps, discarded weight, wall time |
| Quantum-assisted | Active-space quantum-informed MPS/orbitals | Same measurements |

The quantum-assisted route is useful only if it shows at least one reproducible improvement:

- reaches the classical baseline energy in fewer sweeps;
- reaches a given discarded weight faster;
- obtains a lower energy at the same M and sweep budget; or
- reduces the required maximum bond dimension.

The final energy must still pass the full DMRG certification gate. A noisy quantum energy by itself cannot replace the variational bound, discarded-weight evidence, reverse extrapolation, or independent replay.

## Planned next steps

1. Let the current 3.00 Å HPC campaign finish without interruption.
2. Verify its M=2000–4000 stages, discarded weights, reverse schedule, and independent replay.
3. Run the required 2.00 Å calculation sequentially under the node1 ownership rules.
4. Complete the remaining seven geometries only after the 3.00 Å point is verified.
5. In parallel, prepare a separate CAS(6,6) quantum-assisted pilot at 3.00 Å using the same frozen Hamiltonian.
6. Compare the quantum-informed initialization against the existing classical gaopt initialization at modest bond dimensions.
7. If the pilot improves convergence, use it as an additional initialization path for the high-M full-space calculations.
8. Publish the final curve only after every geometry has a converged `result.json`, independent replay, and complete provenance.

## Current conclusion

The hybrid idea is technically feasible and worth testing, but it should be framed as a quantum-assisted DMRG initialization experiment. The current HPC run is the authoritative route to the final benchmark result. At present, the QAT HCI number is a reference, the current DMRG result is incomplete, and no converged nine-point curve has yet been certified.
