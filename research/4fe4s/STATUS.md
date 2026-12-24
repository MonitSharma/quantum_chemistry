# [4Fe-4S] status

## Helios-1 sampling with spin-projected selected CI · 24 December 2026

500 shots on Helios-1 (384 valid, 337.2 HQC, job `baec4515-c7f4-4959-838a-9391c104fcc6`), 12.0 M determinants, no DMRG input:

| Strings used | E (Eh) | E after spin projection (Eh) |
|---|---:|---:|
| **Helios-1 shots** | **−327.235484** | **−327.238695** |
| Same shots, orbitals shuffled (mean of 5) | −327.234997 | −327.238219 |
| One determinant, no shots | −327.234467 | −327.237671 |
| All strings, no shots | −327.236415 | −327.239622 |

- This is the lowest energy from quantum-sampled strings that we know of. Published: −327.23686 projected (arXiv:2612.29406) and −327.235076 unprojected (IBM/RIKEN).
- It is not a quantum advantage. Classical selection from all strings and DMRG (−327.240044) are lower, and most of the lead over published values comes from using more determinants.
- An error-detected 72-logical-qubit version kept 6 to 7 of 50 shots on the noisy Helios-1E emulator and is not recommended for hardware.
- Independent code confirms the full 12 M projections to 5e-10 Eh. The Helios-1 shots are below all five shuffles, by 0.26 to 0.65 mEh.
- Nothing has been submitted to the tracker. [Full report](hybrid/SPIN_PROJECTED_SCI_PREFLIGHT_20261224.md)

## Beyond-Workstation `20q → 36q` Spin+Ligand GSE-TDVP Scaling (`0` HQC) · 5 December 2026

To identify a cubane dynamics regime where classical MPS solvers lose convergence while `Helios-1` remains coherent, we extended the 20-spin ab-initio `Fe-3d` model to `24q, 28q, 32q, 36q` by adding the strongest bridging sulfur couplings from `p2b_circuit_params.npz` and ran complex `pyblock2` **2nd-order factored GSE-TDVP** (`cutoff=0.0`, `M ∈ {32, 64, 128, 256}`, SMU NUMA 2):
- **Exact `20q` validation:** Matches exact Krylov to **`≤ 1.3 × 10⁻⁴`** across all four times `t ∈ {0.8, 1.6, 2.5, 4.0}` (`|M256 − M128| = 0.0000`), resolving an earlier 2-step `Sz_L` sector-wall artifact (`v1`).
- **Classical entanglement wall (`32q–36q`):** At **`32q`** (`601M` dim, `72` edges), `M = 128 → 256` drift reaches **`0.135` (`t = 2.5`) / `0.192` (`t = 4.0`)** with `S_max = 4.966` (`1,910 s`). At **`36q`** (`9.08B` dim, `88` edges), drift reaches **`0.251` (`t = 2.5`) / `0.167` (`t = 4.0`)** with `S_max = 4.957` (`2,297 s` on 12 cores)—`3×–5×` larger than `Helios-1`'s `~0.05` shot SE—while 0-SWAP native `ZZPhase` circuits (`648–792 RZZ` at `t = 2.5`) retain **`~71%–76%`** projected `S_z=0` survival. [TDVP v2 results](../../results/track_b_spin_dynamics/spin_ligand_tdvp_results_v2.json) · [Circuit scaling design](../../results/track_b_spin_dynamics/spin_ligand_scaling_design.json) · [Script](../../scripts/track_b/benchmark_fe4s4_spin_ligand_dynamics.py)

## Cubane spin and energy on Helios-1 · 2 December 2026

Adding four Fe2–Fe3 connections to the 20-spin circuit gave a Fe3 spin of 0.249 at time 4.0. An equal-gate circuit adding four Fe1–Fe2 connections gave 0.629. The difference of 0.381 ± 0.082 agrees with the predicted 0.390. Both used 200 shots. A second measurement at time 2.5 would test whether the effect follows the predicted time dependence. [Measurements](../../results/helios1_pathways_n2_followup/fe_hw_analysis.json) · [Predictions at both times](../../results/helios1_pathways_n2_followup/fe_design.json)

A separate electronic-energy calculation combined a state selected using earlier 72-qubit hardware samples with the classical DMRG state. It lowered the energy by only 2.65 × 10⁻¹¹ Eh, below the 10⁻⁸ Eh verification tolerance. The project benchmark remains −327.24004449 Eh. [Energy check](../../results/helios1_pathways_n2_followup/checkpoint_ritz.json) · [Classical benchmark](../../results/audits/4fe4s_m3c_flagship_12_34_m3000_CERT.md)

The matched comparison is complete. Starting from the same DMRG energy, each method proposed eight singlet configurations and kept four using the same selection rule. The two halves of the archived Helios-1 measurements lowered the energy by 0.217 and 0.340 nanohartrees. The classical selection lowered it by 0.292 nanohartrees. All three gains fell below the preset 10-nanohartree threshold. This pilot found no measurable energy advantage for the hardware selections and used 0 additional HQCs. [Protocol](../../results/cubane_multispace_pilot_20261202/protocol.json) · [Results](../../results/cubane_multispace_pilot_20261202/result.json)

### What the shuffled measurements tell us

In the Kingston replay, keeping the electron counts and randomizing orbital assignments gave essentially the same recovered correlation energy as the original samples (52.17 ± 1.75 versus 52.11 mEh). Classical selection using the Hamiltonian alone recovered 128.23 mEh at the same size. The real Helios-1 circuit gave 394 correct-count shots out of 500 (78.8%), compared with 0.0094% in the Kingston data. The circuits and orbital choices differed, so the difference cannot be attributed to the processor alone. [Kingston controls](../../results/audits/4fe4s_m1_bs_sqd_attribution_CERT.md) · [Real Helios-1 shots](../../results/audits/track_a_real_helios1_CERT.md)

A separate local check used those 394 Helios shots directly, without repairing configurations. Taking the 16 most frequent strings for each spin gave 256 combinations. The original measurements gave −326.885570 Eh. Five shuffles that kept each orbital occupied just as often averaged −326.836307 Eh. Five shuffles that kept only the electron counts averaged −325.008585 Eh. The original beat all five occupation-preserving shuffles, by 49.3 mEh on average. This exploratory result shows that joint patterns helped this small calculation. The matched pilot above tests their value on top of strong DMRG. The Kingston and real Helios tests used different selection procedures and sizes. [Archived shot provenance](../../results/audits/track_a_real_helios1_CERT.md) · [Hamiltonian used for the replay](../../results/helios1_pathways_n2_followup/fe4s4_p2b.fcidump)

Using all 370 distinct accepted configurations in the separate singlet calculation gave −326.868104 Eh, 371.94 mEh above the project benchmark. A dimer-based singlet construction gave −326.868051 Eh. In the earlier Helios-2E emulator test, structured samples beat the shuffled control by 853.55 mEh, while classical selection in the same orbitals still gave a lower energy. [Singlet calculation](../../results/helios1_pathways_n2_followup/cubane_electronic_energy.json) · [Dimer calculation](../../results/helios1_pathways_n2_followup/cubane_dimer_electronic_energy.json) · [Emulator replay](../../results/audits/4fe4s_m3a_sci_replay_CERT.md)

A matched control on 16 December 2026 compared those 370 measured configurations with 370 picked from the Hamiltonian alone. Both sets used the same singlet calculation and the same expansion rule. The Hamiltonian-picked set gave 228.60 mEh above the benchmark, against 371.94 mEh for the measured set. After both sets were expanded to 740, 1,480 and 3,700 configurations, the Hamiltonian lead fell to 20.4, 16.7 and 15.8 mEh but never reversed. The measured set did beat ten occupation-preserving shuffles, by about 75 mEh on average and 55 mEh over the best one. That comparison only holds once the circuit's starting configuration, which is also the most frequent shot, is put back into every shuffle. These results do not support buying more Fe₄S₄ shots for this kind of configuration selection. The test covers one representation: p2b orbitals, one configuration per spatial occupation. The expansion ranks candidates with raw determinant terms, and the Hamiltonian selection used more classical work. It used 0 additional HQCs. [Write-up](../../results/cubane_370_hamiltonian_control_20261216/README.md) · [Results](../../results/cubane_370_hamiltonian_control_20261216/result.json) · [Script](../../scripts/hardware/cubane_370_hamiltonian_control.py)

The recommended next hardware measurement is the Fe3 spin contrast at time 2.5. The saved predictions imply a control-minus-path difference of 0.148. A larger electronic or spin model would first need a classical benchmark for this same observable. [Experiment and scaling criteria](../QUANTUM_TRACKS_ROADMAP.md#where-to-use-helios-1-next)

## Swarm Campaign Milestones (M1, M2b, M2c, M3a Project-Verified, 0 Real QPU) — 28 November 2026

Four `[4Fe–4S]` swarm milestones are verified by the project (`results/audits/`, `0` real QPU submissions; `520` `Helios-2E` emulator shots / `354.45 HQC`) and merged into `main`:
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
