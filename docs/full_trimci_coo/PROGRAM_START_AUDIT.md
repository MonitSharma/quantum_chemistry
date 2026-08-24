# Full TrimCI/COO program start audit

Audit date: 2026-08-24

## Repository synchronization

| Location | Branch/state | SHA |
|---|---|---|
| Local Windows | `development` | `3ed4a7165fe50f14d89acf3a3599f3cfc88249ba` |
| GitHub `origin/development` | `development` | `3ed4a7165fe50f14d89acf3a3599f3cfc88249ba` |
| HPC clean development mirror | `development` | `3ed4a7165fe50f14d89acf3a3599f3cfc88249ba` |
| HPC execution clone | detached at development | `3ed4a7165fe50f14d89acf3a3599f3cfc88249ba` |

The historical HPC repository `/home/hclau/quantum_chem/quantinuum-challenge`
was not repurposed. It remains on
`research/weekend-budget-sqd-discovery` at
`6f53b03e05db97fdabcfc56c68f3b5a4c0325dc3` with preservation-sensitive
untracked B6/B7/B8/B9/weekend result trees.

## Live-QAT refresh

The local QAT audit checkout is at committed HEAD
`e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1`, unchanged from the handoff
snapshot. Its working tree has unrelated pre-existing changes; it was treated
read-only. Committed FCIDUMP files were hashed directly:

- 2Fe2S: `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`
- 4Fe4S: `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af`
- N2 geometries: the nine hashes recorded in `results/full_trimci_coo/UPSTREAM_PROVENANCE.json`.

No QAT files were edited, and no provider, emulator, QPU, or HQC action was
performed.

## Preconditions

- Historical research worktree preserved; no destructive cleanup used.
- New science is isolated to the clean HPC mirrors and separate campaign
  directories.
- The next execution must use an exact development SHA and a machine-readable
  manifest before any production calculation.
- The resource ledger starts at provider calls `0`, emulator HQCs `0`, and
  physical HQCs `0`.

The audit passes. Scientific execution may proceed to upstream implementation
archaeology and bounded reproduction setup, but not to a target-QAT production
claim until the official reproduction and independent replay gates pass.
