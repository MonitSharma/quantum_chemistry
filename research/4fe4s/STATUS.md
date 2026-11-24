# [4Fe-4S] status

## New comparator and hardware-sample check — 24 November 2026

- IBM + RIKEN BS-SQD ([arXiv:2611.04496](https://arxiv.org/abs/2611.04496)) reports **−327.235076 Eh**
  (variational, d = 3×10¹⁰, ibm_kingston samples). It is now the best quantum-assisted entry on this
  Hamiltonian, 59 mEh below HI-VQE and **4.50 mEh above our M = 3000 DMRG**. Our state still leads.
  Their extrapolation (−327.244468 ± 1.05) uses an ansatz that fails on exact 2Fe–2S
  ([comment](hybrid/EXTRAPOLATION_COMMENT.md)).
- Their Zenodo data were verified and their BS-UHF reproduced (−327.08091697, ⟨S²⟩ 8.877). Their FCIDUMP is
  the tracker Hamiltonian in another basis.
- Zero-HQC check on a VM ([results](hybrid/bs_sqd_zenodo/README.md)): at d = 65,536, in-sector hardware
  strings give 0.08 mEh of correlation, a rank-matched random control gives 0.02 mEh, and
  Hamiltonian-driven selection without samples gives 80.3 mEh. No canonical value changes.

## Lane A at M = 3,000 — harvested 3 November 2026

- **Finished 9 October** (after the checkpoint): −327.2395754 Eh at M = 3,000, polished and
  replayed (Δ 1e-13), ⟨S²⟩ = 1.5e-13, Fe1–Fe2 / Fe3–Fe4 coupling, discarded weight 5.5e-5.
  2.58 mEh below M = 2,000; 7.5 mEh above the best published finite value.
  [Records](../../results/server_campaigns_20261008/README.md). Not to be relaunched.
- **Spin-basin gaps are provisional:** lane A at M = 1,000 is 7.4 mEh below the P3 run in the
  same coupling, more than the 2.4 and 5.1 mEh gaps.
- Next: G2 needs P2b at M = 2,000 and 3,000.

## Checkpoint — 8 October 2026

- **P2b done:** split-localized natural orbitals in the ground basin, −327.2316746 Eh at M = 1,000
  (replayed), 1.0 mEh below lane A at equal M. [Records](../../results/server_campaigns_20261008/README.md).
- **Paused** at the [checkpoint](../CHECKPOINT_20261008.md); only lane A's M = 3,000 extension is
  still running. G2 needs P2b at M = 2,000.

## Spin basins P3 and next runs — 8 October 2026

- **Gate G3 met at M = 1,000.** One run per Fe-pair coupling, each replayed and
  spin-checked: Fe1–Fe2 / Fe3–Fe4 is lowest (−327.2231060 Eh), Fe1–Fe4 / Fe2–Fe3
  +2.4 mEh, Fe1–Fe3 / Fe2–Fe4 +5.1 mEh. [Records](../../results/server_campaigns_20261007/README.md).
- P2 stopped at M = 2,000 (12.4 mEh above lane A, basin trap); its spin check of the
  interrupted state is invalid. Running: lane A to M = 3,000 and P2b in the ground basin.

## Server baseline P1 — 7 October 2026

- **Gate G1 passed.** SU(2) DMRG, ER-localized orbitals, M = 2,000:
  **−327.2369974 Eh**, polished and replayed to 7e-13 Eh, 62.0 mEh below
  QAT TrimCI. [Records](../../results/server_campaigns_20261006/README.md).
- Lane B (occupation-biased start) is 10 mEh higher at M = 1,000 with 18
  open orbitals; P3 later placed it in the Fe1–Fe3 coupling.
- The canonical block below now carries the replayed P1 energy (ledger
  harvest of 7 October).

## Pre-run experiments — 6 October 2026

Six workstation-scale experiments ([report](prerun/README.md)) changed the
picture, but promoted nothing: the canonical block below is unchanged until a
server run passes replay (gate G1 in [PLAN.md](PLAN.md)).

- **Hamiltonian identity resolved.** The live QAT FCIDUMP is `4ef1d575…`
  (LF). The recorded `6ab501c8…` is the same file with CRLF line endings.
- **New best exploratory energy: −327.21534 Eh** (SU(2) DMRG, M = 400,
  ER-localized orbitals, not replayed). That is 40 mEh below QAT TrimCI and
  172 mEh below the K = 10k TrimCI value in the block below.
- **Broken-symmetry UHF** gives −327.0899 Eh from one determinant, 47 mEh
  below the K = 10k selected space.
- **Canonical orbitals trap DMRG** 390–1,000 mEh above the localized result
  at equal M; freezing localized ligand orbitals costs 0.37–0.81 Eh.
- **Next:** P1, a server DMRG baseline in localized orbitals with replay,
  once the N2 and 2Fe-2S campaigns release their NUMA nodes.

<!-- CANONICAL-STATUS:BEGIN -->
- State: `p2_lane_a_m3000_replayed`
- Hamiltonian: `4fe_4s_54e_36o`
- Certified energy: `null`
- Exploratory energy: `-327.2395754389692 Eh` (`SU(2) DMRG M3000, ER-localized orbitals (plan P1 lane A extended from its M2000 state); one-site polish; independent replay`, unconverged)
- Blocker: The replayed M3000 state (Fe1-Fe2|Fe3-Fe4 spin pattern) is 64.6 mHa below QAT TrimCI, matches Li-Chan D=4000 to 0.06 mHa, and is 7.5 mHa above the best published finite DMRG (-327.247036, not audited against the tracker FCIDUMP). Energy against discarded weight still drifts (4-point -327.2442, last 3 points -327.2446 Eh), so no limit is quoted.
- Next experiment: Classical work closed on 4 Nov 2026 (research/CHECKPOINT_20261104.md); 4Fe-4S is the flagship quantum target. Deferred classical items: gate G2 (P2b split-NO set at M2000 and M3000) and the P4 selected-space truth curve. Do not relaunch lane A M3000; it finished on 9 Oct 2026.
<!-- CANONICAL-STATUS:END -->
