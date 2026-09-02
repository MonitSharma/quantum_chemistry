# Phase 2 execution audit

Recorded on 2026-09-03 from the `development` branch.

## Starting state

- Branch: `development`; working tree was clean before this audit.
- Repository branches: `main`, `development`, and `autosqd` only.
- All nine live N2 FCIDUMP hashes are recorded in the canonical state and the
  reference ledger.
- The historical 3.00 A FCIDUMP with SHA-256 `5c80...` was not recovered;
  equivalence to the live `ec6ce6...` file is therefore **NOT_ESTABLISHED**.
- The ordering panel, retained-MPS audit, and bounded memory gate are recorded
  under `results/n2_phase2/`.

## Baseline evidence

The completed Fiedler `M=250,500,1000,1500,2000` curve has independent replay
reports for all nine geometries. Hamiltonian, sector, ordering, checkpoint-load,
and expectation-evaluation checks pass. The energy-match gate at `1e-8 Ha`
fails for every original checkpoint because the source result recorded a
different sweep state from the persisted checkpoint. Consequently all nine
points remain `EXPLORATORY`; none is promoted as an HCI crossing.

## Corrective execution

The DMRG driver now persists the best Ritz MPS after each sweep, installs that
state as the canonical checkpoint, and makes replay compare against
`persisted_checkpoint_energy`. A fresh targeted run for `0.90 A` and `3.00 A`
was launched with the frozen `n2_production_v1` settings and automatic
post-run replay. Its remote process and log are retained under the production
results area; no previous checkpoint or result was overwritten.

## Remaining gates

The targeted run must finish and pass retained-state energy matching before any
claim is made about beating HCI. After that, use replayed energies to rank the
curve, then run the transfer-panel representation work. The existing ordering
panel is not a full orbital-representation tournament.
