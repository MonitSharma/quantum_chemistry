# N2 Phase C Readiness Handoff

Status: `NO_FURTHER_2FE2S_QPU_RECOMMENDED`

The B3 local audit is complete enough to close the 2Fe–2S hardware branch:
new B3 physical HQC is `0`, new B3 emulator HQC is `0`, and no B3 execution
job was submitted. The static physical-support signal persists, but the
bounded dynamic selected-CI campaign remains far outside the Tracker HCI
accuracy gate and does not justify another 2Fe–2S run.

## Transferable infrastructure

- Canonical Tracker Hamiltonian/electron-sector validation and SHA provenance.
- Explicit joint `(alpha_bits,beta_bits)` determinant representation.
- Direct Slater–Condon matrix elements and connected sparse/matrix-free Hx.
- Dynamic HCI/EN/ASCI-style selection with deterministic tie-breaking,
  candidate accounting, residual checks, and resource traces.
- Historical-sample loader with archive and decoded-array hashes.
- Zero-HQC execution boundary, physical/emulator stratum separation, and
  claim/resource ledger discipline.

## B3 blockers to carry forward

- Dice/SHCI requires a supported Linux x86_64/WSL/HPC toolchain with GNU or
  Intel OpenMP, Boost MPI/serialization, MPI, Eigen, and HDF5.
- The current Python neighbor generator is the dominant cost; a future N2
  scale-up should use compiled or cached excitation generation while retaining
  dense-oracle and matrix-free regression tests.
- Exploratory coefficient-core runs remain bounded and explicitly labeled;
  the strict B3 production benchmark uses `coefficient_core=None`, so future
  work must preserve that distinction.

## Recommended N2 first action

Run a local N2 Hamiltonian/integral and determinant-convention audit using the
same explicit-joint infrastructure. Re-establish the N2 reference energies,
then benchmark the optimized selected-CI engine at safe local checkpoints
before considering any emulator or physical workflow. Do not submit a quantum
job as part of this handoff.
