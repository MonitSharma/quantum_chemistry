# HPC state

Server: `LHC-104-070`, account `hclau`.

## Current 2Fe–2S closeout state (2026-08-30)

The isolated closeout run completed normally at Davidson cycle 499/500 on NUMA
node 3. Its durable CI vector and independent certificate are recorded in
`results/2fe2s_classical_closeout/`; the vector remains outside Git at
`/home/hclau/quantum_chem/2fe2s-classical-closeout-a451077/fci_spin0_ci_vector.npy`.
The closeout lock must remain held until the evidence package is safely
preserved; no quantum/HQC, N₂, or 4Fe–4S work was started by this campaign.

## Current phase2 execution

The preservation-sensitive historical repository remains untouched. Current
tracked execution uses:

- development mirror: `/home/hclau/quantum_chem/quantinuum-challenge-dev`
- exact-SHA execution clone: `/home/hclau/quantum_chem/quantinuum-challenge-exec`

At the latest audit, two protected N₂ DMRG jobs were running in the
preservation-sensitive exact execution clone: 3.00 A on NUMA node 1 (PID
1988930) and 2.00 A on NUMA node 2 (PID 2114342). The active 2Fe campaign has a
targeted replay on NUMA node 3 (PID 2133627) and a bounded streaming profile on
NUMA node 0 (PID 2139420), both detached and provider-free. The development
mirror is synchronized to GitHub `development` commit `5821b0b`; active
scientific jobs retain their original exact execution SHAs for provenance.

Repository: `/home/hclau/quantum_chem/quantinuum-challenge`.

The audit observed the checkout at weekend head
`6f53b03e05db97fdabcfc56c68f3b5a4c0325dc3`, on
`research/weekend-budget-sqd-discovery`, with tracked files clean but many
untracked B6/B7/B8/B9/weekend result trees. Those results are preservation
sensitive and are classified `ARCHIVED` or `REDUNDANT_BUT_PRESERVE` pending a
file-level inventory; none may be deleted by cleanup.

Verified archives:

- `~/quantum_chem/qat_b8_b9_20260821.tar.gz`, SHA-256
  `0b20451961d2be8fd14ad19c3ef2bc13dfc5fad855a3901673d94f16d63f4cd5`.
- `~/quantum_chem/weekend_budget_sqd/archive/weekend_1bf0b4d_results.tar.gz`,
  SHA-256 `8ab0651896a2848c70c4a35ce566d16d53a1f42c90ac0ce99679be250f27f222`.

Both passed `tar -tzf` readback. The earlier audit found no active chemistry
process, Slurm job, or crontab; that observation predates the current detached
phase2 jobs.
The isolated TrimCI environment and other virtual environments remain for
historical reproducibility. Future execution should fetch an exact GitHub
`development` SHA, run in an isolated environment, and archive compact results
without developing source independently on HPC. The HPC `origin` remote is now
configured for authenticated GitHub SSH, and `git fetch origin` successfully
resolved `origin/development` to synchronization baseline
`origin/development` now tracks the current phase2 commits. The execution
clone is not fast-forwarded during active scientific runs.
The checkout remains on the historical branch rather than switching because
untracked scientific results require protection.
