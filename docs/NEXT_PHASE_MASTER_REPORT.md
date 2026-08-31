# Quantinuum Challenge / Budget-SQD — Next-Phase Master Report

Audit date: 2026-08-26  
Development HEAD at final pre-package synchronization audit: `6e9826a94fd132ee1f34a03f7f5e76b6521adde3`  
Branch: `development`

## Executive decision

The authorized classical program is complete through offline residual-sampler
design. Full-COO integration is reproduced and independently replayed. The
4Fe4S numerical replay is valid but remains on a public-reference
comparability hold. The 2Fe2S K10 result does not justify K50 promotion. N2
representative pilots are certified for replay, but the full curve is not
promoted. Classical residual Budget-SQD is promising; the tested ML proposer
is rejected. AFQMC is blocked by missing HPC software. No provider, emulator,
or physical QPU operation was performed.

## 1. Synchronization and provenance

- Local, GitHub `origin/development`, HPC development mirror, and HPC
  execution mirror were synchronized at the audit SHA above before this
  report.
- Live-QAT snapshot commit: `e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1`.
- Frozen TrimCI upstream commit: `438dafd51c1680a67cdcf85f2dd96497e004540a`
  (`v0.2.0`, full COO phases enabled).
- Historical HPC worktree was not cleaned or repurposed. Temporary execution
  artifacts were preserved in dated `/home/hclau/quantum_chem/archives/`
  directories.

Exact live input hashes:

- 2Fe2S: `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`
- 4Fe4S: `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af`
- N2 1.10 Å: `af0a4908868e1f69bcb552a42065282b014ba51cf28a3a404c94cc06bd8280c0`
- N2 2.00 Å: `f36afb43835798d38da75cd5fe58b873be3f359861c626a2f3fa20a06d273f2a`

## 2. Official reproduction and full COO verification

The official Hubbard-ring reproduction passed the predeclared `1e-6 Eh`
gate: reported energy was approximately `-2.102748483462073 Eh` versus the
documented `-2.1027484 Eh`, with 36 determinants and independent replay.
Wavefunction, orbital, integral, manifest, and certificate artifacts are in
`results/full_trimci_coo/upstream_reproduction/`.

The live production runner verifies `enable_phase1=true` and
`enable_phase2=true`, persists determinants, coefficients, wavefunction,
orbital rotation, transformed one-/two-electron integrals, checkpoints,
environment, and SHA-256 manifests. The project-side replay uses the
Slater–Condon Hamiltonian and restores compact FCIDUMP ERIs before orbital
transformation.

## 3. 4Fe4S validation

K10k full COO completed in `3716.114289 s` with:

- variational energy: `-327.0426859012167 Eh`
- PT2 energy: `-327.0724849889195 Eh`
- determinant count: `10000`
- nFCI: `8862957169158400`
- independent replay error: `3.98e-13 Eh`
- replay residual: `1.7352e-03`

The residual is explicitly reproduced as the upstream `energy_tol` Davidson
stopping diagnostic, so replay is `PASS_JUSTIFIED_FOR_REPLAY`, not a strict
residual pass. The overall external reproduction claim remains
`4FE4S_REPRODUCTION_HOLD_PENDING_COMPARABILITY`: no apples-to-apples
published full-COO K10 reference exists. The observed value is between the
retained approximate `-326.913 Eh` and `-327.175 Eh` method/scale references.

## 4. 2Fe2S ladder and compactness

The authorized K10k full COO run completed in `1428.184377 s`:

- variational energy: `-116.43161861936538 Eh`
- PT2 energy: `-116.44172196726352 Eh`
- independent replay: `-116.43161861936579 Eh`
- replay error: `-4.12e-13 Eh`
- determinant count: `10000`
- residual: `2.2280e-03`, qualified by the upstream `energy_tol` stop

The previously validated 53,158-determinant Phase-0+OrbOpt baseline was
`-116.52766829291882 Eh`; K10 is higher by `96.050 mHa`. Therefore K50,
K200, and K1M were not authorized or run. Absolute remaining error does not
override the promotion rule.

The K10 coefficient mass was `W1=0.2946`, `W10=0.6211`, `W100=0.8507`,
`W1000=0.9717`; 90/95/99/99.9% mass required 192/517/2325/5830
determinants. Certified compact-core projected energies for K=1/10/100/500
are in `results/full_trimci_coo/qat_2fe2s_k10k/COMPACT_CORE.json`.

## 5. N2 representative validation

Both pilots used full COO at K=1,000 and passed all structural replay checks.
The generic residual rule is fail-closed, while upstream logs justify replay
through the explicit `energy_tol` stopping diagnostic.

| geometry | variational energy (Eh) | wall time (s) | replay error (Eh) | 99% mass |
|---|---:|---:|---:|---:|
| 1.10 Å | `-108.92377447293883` | `12654.316147` | `3.41e-13` | 287 dets |
| 2.00 Å | `-108.91727735041401` | `5152.826307` | `-1.85e-13` | 274 dets |

N2 compactness was `W1/W10/W100 = 0.4488/0.9495/0.9755` at 1.10 Å and
`0.4106/0.9140/0.9747` at 2.00 Å. Full-curve promotion was not justified.

## 6. AFQMC and ML diagnostics

AFQMC-SQD was not run: the frozen HPC venv contains PySCF 2.14.0 but neither
`ipie` nor an AFQMC package. This is documented as an environment block;
AFQMC remains diagnostic/nonvariational only.

A leakage-controlled linear occupation-feature transfer proposer was trained
on N2 1.10 Å and tested on 2.00 Å. It underperformed the strong-coefficient
control by 23.9, 30.9, and 23.6 mHa at budgets 100, 250, and 500. It is
rejected for the final algorithm. Evidence is in
`results/ml_proposal/n2_transfer_20260826/`.

## 7. Classical RA-BSQD falsification gate

The frozen core was 2Fe2S K=100 and the retrospective candidate pool was the
next 1,000 determinants of the certified K10 state. Residual-utility,
strong-coefficient, and random controls were evaluated at B=100/250/500/1000
with exact projected diagonalization.

Residual utility lowered the core by approximately 26.2/36.5/43.5/51.0 mHa
at those budgets. This passes the critical classical question and classifies
the route as `RESIDUAL_BUDGET_SQD_PROMISING`; it is not evidence of quantum
advantage because the candidates were retrospective classical determinants.

## 8. Offline quantum package

The offline package defines two candidate architectures: a primary
number-preserving LUCJ/Jastrow residual sampler and a secondary
classical-preselection-plus-residual-exploration design. It freezes
`DeltaE_Q(B)=E(C union Q_B)-E(C)`, the matched classical controls, and shot
budgets 100/250/500/1000. Design resource ranges are recorded for 40-qubit
2Fe2S, 56-qubit N2, and 72-qubit 4Fe4S mappings. Exact native compilation and
pricing are intentionally deferred to provider preflight.

A future Helios handoff is prepared in
`docs/quantum_residual/FUTURE_HELIOS_EXPERIMENT_PACKAGE.md` and
`results/quantum_residual/FUTURE_HELIOS_EXPERIMENT_PACKAGE.json`. It freezes
the 2Fe2S K=100 core, matched classical controls, a 50–100-shot first
physical tranche, and immediate stop rules. It is not submitted.

## 9. Resources, tests, and claims

Recorded production wall-clock sum for 4Fe4S, 2Fe2S, and the two N2 pilots is
approximately `6.38 h` of single-thread-equivalent wall time; replay,
compact-core, RA, and ML diagnostics add additional HPC time not tracked by a
scheduler ledger. Peak recorded production RSS was approximately 4.18 GB for
N2 1.10 Å, 3.74 GB for N2 2.00 Å, 678 MB for 4Fe4S, and 335 MB for 2Fe2S.

The targeted HPC suite passed `30/30`. The broad suite recorded 143 passed,
13 failures, 19 deselected, and 8 warnings; failures are legacy B7/control,
optional correlated-backend, executable-pool, and Cartesian-solver issues,
not a claim that the broad suite is green.

Supported claims: official reproduction, full-COO artifact persistence,
independent replay qualification, certified compactness, classical residual
utility, and an offline future-sampler design.

Unsupported claims: exact 4Fe4S public reproduction, K50/K200/K1M results,
full N2 curve, AFQMC energy, ML improvement, quantum advantage, hardware
advantage, unique quantum determinant information, or practical quantum
speedup.

Resource ledger throughout: `provider_calls=0`, `emulator_hqc=0`,
`physical_hqc=0`.

## 10. Recommended next action

Final verification of this report and, only if desired, an explicit provider
preflight approval. The exact preflight must compile the frozen offline
architecture, report native gate/depth/resource data, and preserve the
matched classical `DeltaE(B)` controls. No provider, emulator, or QPU command
should be run before that approval.
