# [4Fe-4S] status

## Swarm Campaign Milestones (M1, M2b, M2c, M3a SMU-Certified, 0 Real QPU) — 28 November 2026

Four `[4Fe–4S]` swarm milestones are independently SMU-certified (`results/audits/`, `0` real QPU submissions; `520` `Helios-2E` emulator shots / `354.45 HQC`) and merged into `main`:
- **M1 Full-Pool BS-SQD Attribution Manuscript (`4fe4s_m1_bs_sqd_attribution_CERT.md`):** Scaled `REC` vs `REC_SHUF` vs zero-sample `H` (PT2) through `K = 2048` (`d = 4.19M`, `21/21` persisted states independently replayed): `REC` (`52.11 mEh`) ≈ bit-shuffled noise `REC_SHUF` (`52.17 ± 1.75 mEh`), while zero-sample PT2 `H` captures `128.23 mEh` (`-327.209148 Eh`, `34.1 mEh` below QAT TrimCI). Manuscript: [BS_SQD_ATTRIBUTION_AND_NO_GO_MANUSCRIPT.md](hybrid/BS_SQD_ATTRIBUTION_AND_NO_GO_MANUSCRIPT.md).
- **M2b Unbiased 3-Root SA-DMRG Spin-Basin Audit (`4fe4s_m2b_spin_basin_CERT.md`):** Formally resolves the provisional P3 spin-basin ordering — in the unbiased Lane A Fiedler ER basis (`M=1000`, `3/3` split roots `ΔE = 0.0`, `max|<i|j>| = 6.66e-16`, `max|<S²>| = 1.83e-13`), **all 3 lowest singlets** (`-327.224027 / -327.209627 / -327.208876 Eh`, gaps `0 / +14.40 / +15.15 mEh`) belong unambiguously to **`Fe1–Fe2 | Fe3–Fe4`** (`+3.79..+3.81`). Report: [MILESTONE2B_SPIN_BASIN_AUDIT_REPORT.md](MILESTONE2B_SPIN_BASIN_AUDIT_REPORT.md).
- **M2c COO+PT2 (`4fe4s_m2c_coo_pt2_CERT.md`):** `12/12` states up to `d = 10.24M` (`-327.125239 Eh`, `10×–16×` compression over P2b). Report: [MILESTONE2C_COO_PT2_10M_REPORT.md](MILESTONE2C_COO_PT2_10M_REPORT.md).
- **M3a 72-Qubit `Helios-2E` + QRE-SCI (`4fe4s_m3a_helios2e_72q_CERT.md`, `4fe4s_m3a_sci_replay_CERT.md`):** `QSystemErrorModel` achieves **`74.0%` `(27,27)` sector survival (`7,872×` higher than `ibm_kingston`)**, recovers exact `Fe1–Fe2|Fe3–Fe4` (`+8.53`), and crushes bit-shuffled noise by `+853.6 mEh` at `K=512`. Report: [MILESTONE3_HELIOS2E_SQDMRG_REPORT.md](hybrid/MILESTONE3_HELIOS2E_SQDMRG_REPORT.md).
- **M3b SqDMRG Attribution & Balanced-Fragment `12_34` `M=2000` (`MILESTONE3B_SQDMRG_AND_M2000_REPORT.md` — 29 Nov 2026):** All 6 `M=1000` causal arms finished, fresh-replayed (`ΔE ≤ 6.8e-13`), and exact 2-RDM spin-checked (`<S²> ≤ 1.3e-13`), proving 1-body `occ_total` seeding traps SU(2) DMRG `+5.15..+17.55 mEh` higher while unseeded `12_34` balanced-fragment Fiedler reaches `-327.233568 Eh` (`M=1000`) and **`-327.23826068 Eh` at `M=2000`** (`<S²> = 1.51e-13`, `Fe1–Fe2 | Fe3–Fe4`, `-1.26 mEh` below Lane A `M=2000`, `-3.19 mEh` below BS-SQD).
- **M3c Flagship Balanced-Fragment `12_34` `M=3000` Certified (`4fe4s_m3c_flagship_12_34_m3000_CERT.md` — 30 Nov 2026):** Zero-noise 2-site→1-site `M=3000` polish + independent fresh-process replay + exact 2-RDM spin check (`80 GiB` stack) achieved **`-327.24004449465826 Eh`** (`ΔE = +6.25×10⁻¹³ Eh`, `norm = 1.0000000000000018`, `ΔE_rdm = -3.41×10⁻¹³ Eh`, **`⟨S²⟩ = 2.96×10⁻¹⁴`**, `Fe1–Fe2 | Fe3–Fe4`). Beats published **Li & Chan `D=4000` (`-327.239637 Eh`) by `-0.408 mEh`** at 25% smaller `M`, beats Lane A `M=3000` by `-0.469 mEh`, and beats published **BS-SQD (`-327.235076 Eh`) by `-4.97 mEh`**.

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
- State: `flagship_12_34_m3000_certified`
- Hamiltonian: `4fe_4s_54e_36o`
- Certified energy: `null`
- Exploratory energy: `-327.24004449465826 Eh` (`SU(2) DMRG M3000, P2b split-localized NOs with balanced-fragment 12_34 Fiedler ordering (unseeded occs=None); zero-noise 2-site->1-site polish; independent replay & exact 2-RDM spin check`, unconverged)
- Blocker: Balanced-fragment 12_34 M=3000 (-327.24004449 Eh, replay dE=6.25e-13, <S^2>=2.96e-14) now beats Li-Chan D=4000 by -0.408 mEh, Lane A M=3000 by -0.469 mEh, BS-SQD by -4.97 mEh, and QAT TrimCI by -65.04 mEh; Option 1 orbital-optimization (S1-EMO) diagnostic is running on SMU to test closing the remaining 6.99 mEh gap to EMO-DMRG D=20,000.
- Next experiment: Complete Option 1 EMO-DMRG M=1000 gate on SMU, then proceed to Option 2 (manuscript synthesis & portfolio update) and Option 3 (user-authorized surgical Helios experiment).
<!-- CANONICAL-STATUS:END -->
