# [4Fe-4S] status

## Server baseline P1 — 7 October 2026

- **Gate G1 passed.** SU(2) DMRG, ER-localized orbitals, M = 2,000:
  **−327.2369974 Eh**, polished and replayed to 7e-13 Eh, 62.0 mEh below
  QAT TrimCI. [Records](../../results/server_campaigns_20261006/README.md).
- Lane B (occupation-biased start) is 10 mEh higher at M = 1,000 with 18
  open orbitals; a P3 spin check is running. P2 (split-localized natural
  orbitals, M to 3,000) is running.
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
- State: `p1_dmrg_baseline_g1_passed`
- Hamiltonian: `4fe_4s_54e_36o`
- Certified energy: `null`
- Exploratory energy: `-327.2369973765813 Eh` (`SU(2) DMRG M2000, ER-localized orbitals (plan P1 lane A); one-site polish; independent replay`, unconverged)
- Blocker: The replayed M2000 state is 62.0 mHa below QAT TrimCI but 2.6-10.0 mHa above published finite DMRG; M4000 would need about 640 GiB, beyond the 503 GiB server.
- Next experiment: P2: split-localized natural orbitals and a four-point M500-M3000 extrapolation (running); P3: spin-basin check of the 10 mHa lane-B deficit (running).
<!-- CANONICAL-STATUS:END -->
