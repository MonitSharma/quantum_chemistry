# Quantum programme: where we are and what comes next

Last updated **26 December 2026 (Singapore time)**.

**Preprint PDF:** [`docs/manuscript/paper.pdf`](../docs/manuscript/paper.pdf) ([LaTeX source](../docs/manuscript/paper.tex)) · **Project webpage:** <https://monitsharma.github.io/portfolio/work/quantum-chemistry/>

## 25 December 2026: Final Certified Synthesis (`0` New Real `Helios-1` HQC)

Permanent real **`Helios-1`** cap ([`zero_new_helios1_audit.json`](../results/audits/zero_new_helios1_audit.json), `PASS`): **`30` completed jobs = `5,073.44 HQC`** (`29` Dec 1–2 jobs = `4,736.24 HQC` + Dec 24 job `baec4515-c7f4-4959-838a-9391c104fcc6` = `337.20 HQC`). All 8 new packages passed independent audit (`results/audits/`):
1. **`4fe4s_spsci_12m_helios1_CERT.json` (`PASS`):** Real `Helios-1` 72q `SPSCI` `12.0M` (`E=-327.23548354`, `E_P=-327.23869465 Eh`, `10/10` shuffles `p=1/11=0.0909`) + full 6-state **`20.0M` stretch** (`E=-327.236211 / E_P=-327.239355 Eh`, `-1.135 mEh` vs IBM/RIKEN, `-2.495 mEh` vs PrOSCI `3M`, `+40.0 µEh` vs IBM/RIKEN `D=4000` DMRG, `3/3` shuffles; classical `all-strings E_P=-327.240420 Eh`, `-0.375 mEh` below our `M=3000` DMRG; no QA claim) + final QAT packet [`docs/submissions/4fe4s_qat_packet.md`](../docs/submissions/4fe4s_qat_packet.md).
2. **`4fe4s_iceberg_74_72_2_diag_CERT.json` (`PASS_WITH_MINOR_NOTES`):** `[[74,72,2]]` X-check coherent-dephasing diagnosis (`14/50 → 16/20`, `P(X|gczn) 13/52 → 7/9`, `n_gates=0` confound disclosed).
3. **`4fe4s_emo_dmrg_CERT.json` (`PASS`):** Complete bipartite-cut 2-site Givens EMO-DMRG (`M=250 −2.012`, `M=500 −1.234 / RSS −4.94%`, `M=1000 v2 E_sw=−327.23419908 / E_ray=−327.23412737 Eh`, `−0.802 mEh` vs flagship `sw5`, `−3.735 mEh` vs `S1-EMO`).
4. **`4fe4s_dynamics_32q36q_CERT.json` (`PASS`):** `20q–36q` spin+ligand dynamics (`U(1)`-MPS TEBD `958.5× MAE` / `854.4× max` divergence at `36q/20q`, full `4/4` **`TDVP v3 M=512`** `32q S_max=5.298` / **`36q S_max=5.533`**, `|TDVP-TEBD|=0.19982`, opposite `Fe4` sign, bridging-S ablation `0.8773`/`1.0164`, `39/39` `Helios-1SC` quotes = `31,976.0 HQC`, `SelenePlus` `0.0 HQC`; v1 archived).
5. **`n2_high_d_hybrid_CERT.json` (`PASS`):** `N₂` deployable `D=9.5M` (`max_open=12`) crosses **strictly below QAT HI-VQE on ALL 4/4 primary anchors** (`−30.65` to `−115.27 µEh`; honest null `|X_Q| ≤ 0.008 µEh`).
6. **`n2_early_ftqc_helios1e_CERT.json` (`PASS`):** `37/37` `Helios-1SC` quotes (`7,702.0 HQC`), exact `[[8,6,2]]` / mid-circuit flag (`0.0 → 1.0`) / `56q` (`2Im = −0.782325`, `33.93σ`), `2` `SelenePlus` (`0.0 HQC`) receipts.
7. **`cubane_370_control_CERT.json` (`PASS_WITH_MINOR_NOTES`):** Dec 16 `370`-det Hamiltonian control (`465.71 mEh` gap verified; README typo fixed).
8. **`zero_new_helios1_audit.json` (`PASS`):** Exact 30-job / `5,073.44 HQC` hardware cap verified.

Manuscript & Supplementary Info: [`docs/manuscript/MANUSCRIPT.md`](../docs/manuscript/MANUSCRIPT.md) · [`docs/manuscript/SUPPLEMENTARY_INFO.md`](../docs/manuscript/SUPPLEMENTARY_INFO.md).

## December hardware & zero-HQC follow-up results

Through 2 December, 29 Helios-1 jobs used 4,736.24 hardware HQC. The cubane measurements resolved the effect of changing four spin connections (`0.381 ± 0.082` vs. `0.390` exact). For N₂, the fitted four-orbital energy at 2.00 Å was 0.78 mEh above exact. The full cubane ground-state comparison is complete: starting from the same classical state, the strongest gain from either half of the Helios shots was 0.340 nanohartrees, below the preset 10-nanohartree threshold.

Three subsequent zero-HQC studies (5–6 December) completed the immediate follow-up items:
1. **N₂ equal-HQC error detection:** On the archived `m = 3` shots at equal `638.04 HQC`, adding free logical `N_L = 2` post-selection to `[[4,2,2]] × 2` lowers error to **`+6.56 ± 3.21 mEh`** (`RMSE 7.69 mEh`), beating both raw physical `4q` (`21.82 mEh`, `B* = 50.9 HQC`) and `N = 2`-post-selected physical `4q` (`10.46 mEh`, `B* = 196.4 HQC`, `75.4%` win rate).
2. **N₂ high-`D` deployable hybrid singlets:** Scaling archived 56q `Helios-2E` VGSQD seeds to `D = 2.5M` exact `D₂h-A_g` singlets (`18.4 GiB` RAM, `⟨S²⟩ ≤ 1.44×10⁻¹⁶`) reaches `+181.2 / +325.8 / +679.7 / +571.7 µEh` above QAT HI-VQE across `1.10 / 1.50 / 2.00 / 3.00 Å` (`33×–49×` gap reduction vs. M4; `X_Q = -0.26 to +12.44 µEh` vs. matched classical EN-PT2 at `2.5M`).
3. **`[4Fe–4S]` `20q → 36q` spin+ligand GSE-TDVP entanglement wall:** Verified to `≤ 1.3×10⁻⁴` on `20q`, scaling to `32q–36q` (`601M–9.08B` dim) drives classical `M = 128 → 256` TDVP drift to `0.135–0.251` (`S_max ≈ 4.96`) while 0-SWAP `Helios-1` `RZZ` circuits retain `~71%–76%` projected `S_z=0` survival at `t = 2.5`.

[Zero-HQC results and scaling tables](QUANTUM_TRACKS_ROADMAP.md#zero-hqc-follow-up-analyses-and-beyond-workstation-scaling-56-december-2026) · [Dec 2 hardware results](QUANTUM_TRACKS_ROADMAP.md#helios-1-follow-up-on-2-december-2026) · [Proposed experiments](QUANTUM_TRACKS_ROADMAP.md#where-to-use-helios-1-next)

## 28 November 2026: Multi-Agent Swarm Campaign — 17 Project Audits Passed (`0` Real QPU)

All planned 40q, 56q, and 72q **Quantinuum `Helios-2E` emulator** suites (`4,620` shots / `2,837.91 HQC`, **`0` real hardware QPU submissions**) and classical/hybrid campaigns across all three QAT benchmarks have been independently verified by the read-only `auditor` (`results/audits/`, `17` formal `PASS` certificates, `0` defects). Live campaign ledger: [SWARM_CAMPAIGN_STATUS.md](SWARM_CAMPAIGN_STATUS.md).

- **[2Fe–2S] CAS(30e,20o) [40q] — 4/4 Milestones Project-Verified & Merged:**
  - Deployable **Core-Optimized Orbitals (COO from DMRG M=500 NOs) + noisy `Helios-2E` `QSystemErrorModel` shots + Arm A** singlet at `D = 10,000,000` (4.16% of FCI): **`-116.60558238 Eh`** (**`+26.74 µEh`** above exact FCI `-116.60560912 Eh`, `<S²> = 2.39e-17`, physical residual `9.82e-9 Eh`; beats prior Arm A by `0.211 mEh`, QAT HCI by `0.157 mEh`, HI-VQE by `0.803 mEh`, and BS-SQD by `1.618 mEh`). Cert: [`2fe2s_m4_part_b2_hybrid_singlet_CERT.md`](../results/audits/2fe2s_m4_part_b2_hybrid_singlet_CERT.md).
  - Closed the ordinary-DMRG 2-site→1-site transition audit ([`MILESTONE1_DMRG_TRANSITION_AUDIT.md`](2fe2s/MILESTONE1_DMRG_TRANSITION_AUDIT.md)), certified 40q `Helios-2E` MPS `χ=128` convergence vs exact `ffsim` ([`MILESTONE2_HELIOS2E_MPS_CALIBRATION.md`](2fe2s/MILESTONE2_HELIOS2E_MPS_CALIBRATION.md)), proved `>2×` COO determinant compression ([`MILESTONE3_COO_VS_DMRG_NO.md`](2fe2s/MILESTONE3_COO_VS_DMRG_NO.md)), and validated both honest 4-arm `X_Q ≤ 0` and live zero-ancilla phase-sensitive mixed estimation on `Helios-2E` ([`MILESTONE4_SPIN_ADAPTED_QRE_REPORT.md`](2fe2s/MILESTONE4_SPIN_ADAPTED_QRE_REPORT.md)).
- **N₂ cc-pVDZ CAS(14e,28o) [56q, ALL 9/9 Geometries] — 4/4 Milestones Project-Verified & Merged:**
  - **9/9 Gate-1 exact orthogonal `U` tensor proofs** (`≤ 6.29e-13 Eh`; all 3 legacy short-bond `0.80–1.00 Å` floors remediated via `--mode qat-direct` to `≤ 2.66e-15 Eh`).
  - **9/9 High-`M` SU(2) DMRG (`M=5000–6000`)** beating QAT HCI by **`-9.5` to `-18.8 µEh`** and QAT HI-VQE by **`-64.7` to `-281.0 µEh`** everywhere (`max|ΔE| = 2.84e-14 Eh`, `max|<S²>| = 6.71e-16`; cert: [`n2_m2_full_9geoms_CERT.md`](../results/audits/n2_m2_full_9geoms_CERT.md)).
  - **9/9 WP0.1 oracle teachers** (`D ≈ 35k`, `7/7 PASS`) and **9/9 `Helios-2E` 56q VGSQD + D2h-COO + mixed estimators** (`18/18` persisted states independently replayed `PASS`; cert: [`n2_m4_part_b2_final_9geoms_CERT.md`](../results/audits/n2_m4_part_b2_final_9geoms_CERT.md)).
- **[4Fe–4S] CAS(54e,36o) [72q] — 4 Milestones Project-Verified & Merged (Flagship `M=2000→3000` Running Unattended on SMU):**
  - **M1 Publishable BS-SQD Attribution & No-Go Manuscript:** Full-pool `K=512..2048` (`d=4.19M`, `21/21` states replayed): `REC` (`52.11 mEh`) ≈ bit-shuffled `REC_SHUF` (`52.17 ± 1.75 mEh`) vs zero-sample PT2 `H` (`128.23 mEh`, `-327.209148 Eh`); [`BS_SQD_ATTRIBUTION_AND_NO_GO_MANUSCRIPT.md`](4fe4s/hybrid/BS_SQD_ATTRIBUTION_AND_NO_GO_MANUSCRIPT.md), cert: [`4fe4s_m1_bs_sqd_attribution_CERT.md`](../results/audits/4fe4s_m1_bs_sqd_attribution_CERT.md).
  - **M2b Unbiased 3-Root SA-DMRG Spin-Basin Audit:** Formally resolves the provisional spin-basin ordering — all 3 lowest singlets (`0 / +14.40 / +15.15 mEh`, `max|<i|j>| = 6.66e-16`, `max|<S²>| = 1.83e-13`) lie unambiguously in **`Fe1–Fe2 | Fe3–Fe4`** ([`MILESTONE2B_SPIN_BASIN_AUDIT_REPORT.md`](4fe4s/MILESTONE2B_SPIN_BASIN_AUDIT_REPORT.md), cert: [`4fe4s_m2b_spin_basin_CERT.md`](../results/audits/4fe4s_m2b_spin_basin_CERT.md)).
  - **M2c COO+PT2 (`d=10.24M`) & M3a 72q `Helios-2E`:** `10×–16×` COO compression over P2b (`4fe4s_m2c_coo_pt2_CERT.md`), and 72q `Helios-2E` under `QSystemErrorModel` achieves **`74.0%` `(27,27)` sector survival (`7,872×` higher than `ibm_kingston`)**, recovers exact `Fe1–Fe2|Fe3–Fe4`, and crushes bit-shuffled noise by `+853.6 mEh` at `K=512` (`4fe4s_m3a_helios2e_72q_CERT.md`, `4fe4s_m3a_sci_replay_CERT.md`).
  - **Historical SMU continuation (subsequently completed 30 November):** Balanced-fragment `12_34` SU(2) DMRG (`M=1000` replayed `-327.233568 Eh`, `-1.89 mEh` below polished P2b `M=1000` and `-3.09 mEh` below Lane A `M=1000`) completed `M=2000 → M=3000` at **`-327.24004449 Eh`** (certified 30 Nov, `4fe4s_m3c_flagship_12_34_m3000_CERT.md`).

---

**24 November: new external result checked, 0 HQC.** IBM + RIKEN's broken-symmetry SQD
(arXiv:2611.04496) raised the best quantum-assisted 4Fe–4S energy to −327.235076 Eh, 4.5 mEh above our
DMRG. In a VM-scale check, raw in-sector 4Fe–4S hardware strings and rank-matched random controls gave
similar energies. Hamiltonian-driven selection beat raw sampled selection by 26–80 mEh at matched
size across the two clusters. Their
extrapolation fails on exact 2Fe–2S. Details:
[note](4fe4s/hybrid/BS_SQD_LITERATURE_NOTE.md), [results](4fe4s/hybrid/bs_sqd_zenodo/README.md),
[comment](4fe4s/hybrid/EXTRAPOLATION_COMMENT.md). The 4Fe–4S hybrid target is now: beat −327.235
variationally, with a sample contribution shown against Hamiltonian-driven selection at equal d.

### Next steps (planned 24 November)

1. **Overnight, laptop (0 HQC):** `research/4fe4s/hybrid/bs_sqd_zenodo/scripts/run_overnight.sh`. On the full
   pools to K = 2048 (d ≈ 4×10⁶), it compares SQD-style recovery of hardware rows against the same
   recovery of bit-shuffled rows, and both against no-sample PT2 selection. REC ≈ REC_SHUF would indicate
   little sensitivity to the original orbital assignments in that test.
2. **Share the extrapolation comment** with the authors or on the tracker, after the overnight data are in.
3. **SMU, when free:** extend 4Fe–4S lane A to M = 4000–5000. Li–Chan D = 4000 is 0.06 mEh below our
   M = 3000, and this is the bar any hybrid must clear. Then scale PT2 selection with spin completion in
   the BS-UHF basis to d = 10⁷–10⁸ as the matched classical control.
4. **Helios stays on hold** until some sampler beats PT2 selection at matched d on 2Fe–2S. The design
   remains direction D (Hamiltonian evolution, residual projection, coupling-weighted ranking).
5. **Write-up:** combine the Givens no-go, the BS-SQD sample check and the extrapolation comment into one
   note on what hardware samples contribute to SQD on Fe–S clusters.
6. **N₂:** the retained-MPS gate (STATUS.md) is still the critical path for a family-wide claim.

**Resumed with user authorization on 6 November.** Validation and representation fixes passed 20 regression tests. The bounded low-shot reconstruction
campaign launched under nohup on SMU at 16:59 Singapore time on 6 November. Twenty sample files are frozen. Four finite-M DMRG runs and their replays finished at 17:48 on 6 November; the controller stopped at the fragment-capacity gate. Nothing from this batch is still running. DMRG convergence/transition auditing remains open. The latest execution record and gates are in
[the hybrid campaign plan](HYBRID_CAMPAIGN_20261106.md). Historical results below remain unchanged.
The current hardware allocation is **15,000 HQC**: at most 500 for an evidence-gated pilot,
then at most 2,500 additional for replicated follow-up, with 12,000 reserved pending measured results.
This supersedes the older hardware envelopes; it does not allocate emulator credits.

## In one paragraph

Classical results provide useful references, but baseline convergence and resource comparisons remain open.
For 2Fe–2S we also have a full-space reference for validation. We now want to find out whether the Helios quantum computer can add
something useful. The plan is to use it as a **sampler**: it prepares a quantum state and is measured
many times, and each measurement gives one electron configuration (a determinant). A classical computer
then solves the chemistry exactly inside the set of configurations collected. The question is whether
the quantum samples, possibly helped by machine learning, find a better set of configurations than
classical methods can at the same cost. Before spending any quantum credit, we are building and checking
the classical half of that pipeline. That is Phase 0.

## What we hope to achieve

Three separate results, which we will always report separately:

1. **Best hybrid energy.** The lowest checked energy on the exact 2Fe–2S, N₂ and 4Fe–4S Hamiltonians,
   with spin and convergence verified. For 2Fe–2S, the stated target is to beat the recorded HI-VQE
   minimum (approximately −116.604779 Eh in the current Table 3) with a genuine singlet, after auditing Hamiltonian equivalence. Earlier values below are historical.
   The full list of quantum/hybrid results to beat, with who reported them, is in
   [QUANTUM_COMPETITION.md](QUANTUM_COMPETITION.md) (checked 13 November 2026). The paper's CASCI
   −116.605609 Eh equals our full-space reference, which confirms the Hamiltonian match; the spin
   comparison remains open because HI-VQE reports no ⟨S²⟩.
2. **Best prepared quantum state.** How good the state actually run on Helios is.
3. **A demonstrated quantum contribution.** The headline result we are after: a reproducible case where
   adding Helios samples beats an equally strong classical-only workflow at the same total cost.
   This is the one that would make the work stand out.

Order of molecules: **2Fe–2S first.** It is the only one where we know the exact answer and can simulate
particle-number-conserving circuits in this active-space sector on the server, subject to resources. Then **N₂**, to test whether recipes carry across the bond curve. Then
**4Fe–4S**, the flagship hardware target.

## What we did on 4 November

| Step | Result |
|---|---|
| Checked the external proposal against the code | Its claims hold. The current circuits were never trained on energy, and circuit "C" is mathematically the same as circuit "A" with doubled angles, so it should be retired. |
| Wrote the plan | [QUANTUM_PROGRAMME_PLAN.md](QUANTUM_PROGRAMME_PLAN.md): 4 phases, each ending in a pass/fail gate. |
| **WP0.1 Teacher packages** | Five stored 2Fe–2S wavefunctions are now packaged with hashes, orbital and bit-order metadata. All five reproduce their recorded energies in a fresh process. **Gate passed.** |
| Found why earlier 2Fe states failed the spin test | None of the earlier selected spaces was "spin complete". A spin-complete space contains every way of arranging the unpaired electrons' spins. Without it, an exact singlet cannot be represented. |
| **WP0.2 Spin completion, counts** | Making a space spin complete multiplies its size by about 2–3. The solves that tested it finished overnight (below). |
| **WP0.3 Teacher-sampling control, counts** | Even perfect sampling of the exact answer finds few distinct configurations: 10 million shots find about 244,000. Spin completion supplies most of the missing weight. Any quantum circuit must beat this baseline. |
| Committed and synced | Commit `a34d09a` is on GitHub `main`, and the server checkout `quantum_chemistry_main` is at the same commit. |

No quantum credit (HQC) has been spent on this chemistry campaign. Historical H₂ hardware experiments are separate.

## What we learned overnight (5 November)

All three server jobs finished between 22:13 and 02:12 and every solve converged. Details are in the
[Phase 0 records](../results/phase0_20261104/README.md).

1. **The spin problem is solved.** Every spin-complete space gave an exact singlet (⟨S²⟩ ≈ 10⁻¹⁷) that is a
   true solution of the physical Hamiltonian, and each one reproduced in a fresh process to 4×10⁻¹³ Eh.
   These are the **first retained 2Fe–2S states that pass the full Stage 1 gate.** WP0.2 passed.
2. **Spin safety has a small, shrinking cost.** At equal size, the spin-complete space is 0.57 mEh higher than
   a plain space of 2.7 million configurations, 0.14 mEh at 7.8 million and 0.02 mEh at 24 million. The plain
   spaces are lower only because they are not singlets.
3. **How good a spin-safe space can get.** With configurations chosen using the exact answer, 7.8 million
   gives 0.67 mEh below HI-VQE and 24 million gives 0.90 mEh below HI-VQE, only 0.03 mEh above exact.
   Because the exact answer was used to choose them, this is a ceiling, not a claim.
4. **Sampling alone is not enough.** Perfect sampling of the exact answer, with spin completion, reaches only
   2.9 mEh above exact at 10 million shots: still **2.0 mEh short of HI-VQE.** Taking the best configurations
   directly does better at the same size (1.15 mEh above exact). So any quantum workflow also needs a
   classical step that grows the sampled set using the Hamiltonian. A circuit that only copies its teacher
   cannot beat this.

## What we learned on 5 November (day)

1. **A much faster solver.** Storing only the couplings that exist inside the chosen space made solves
   50–540× faster with identical answers, for spaces up to about 5 million configurations.
2. **The spread between sampling seeds is tiny.** At 10 million shots, ideal sampling lands 2.94 mEh above
   exact, with a standard deviation of 0.0075 mEh over 5 seeds.
3. **Growing the set with the Hamiltonian ("Arm A") is worth far more than extra shots.** From 10⁵ ideal shots
   it reaches 1.31 mEh above exact at 2.27 million configurations. Sampling alone needs 100 times more shots
   to reach only 2.94 mEh.
4. **The orbitals decide everything.** In the original (canonical) orbitals, every cheap classical start
   (Hartree–Fock, or DMRG at M = 50–200) slides into a wrong state about 73 mEh above exact. In natural
   orbitals from a fresh DMRG at M = 500 (3.5 minutes, no exact answer used), even a single determinant grows
   into the right answer.
5. **A classical singlet below HI-VQE.** In those orbitals, Arm A at 7.85 million configurations gives
   −116.6053717 Eh: 0.24 mEh above exact and **0.69 mEh below the recorded HI-VQE value**. It passes every
   check, including independent replay, and took about 2 hours on one node. No quantum samples were used.
6. **What this means for the quantum side.** With good orbitals, the classical route finds the same
   configuration set from almost any start. For the tested 2Fe–2S recipe and sizes, changing the starting set supplied little gain. Its chances are in smaller final spaces, in N₂ and 4Fe–4S (where the exact-residual
   shortcut used here is unavailable), and in cases where cheap orbitals are wrong.

## Status

**Resumed: see the dated hybrid campaign record for live job receipts and status commands.**

| Item | Where it is |
|---|---|
| Code, records, docs | Validated fixes `ce1dc2f`, detached runner `bd110d0`; GitHub main includes compact launch evidence and updated docs |
| Large vectors (not in git) | Server `~/phase0_scratch/out/` (1.2 GB total), including the 7.85-million-configuration state in `arm_a_record/`; hashes are in the committed records |
| Current campaign and logs | Server `~/hybrid_runs/20261106_lowshot_v1/`; see the dated campaign record for the live status command |
| Quantum credit spent in this campaign | 0 HQC |

## Historical resume guidance

1. Check the server is free: CPU, memory per NUMA node, and running jobs (see the [server access guide](../docs/server/SMU_SERVER_ACCESS.md)).
2. Run from the committed checkout (`~/quantum_chemistry_main`) rather than the scratch copies. Then results trace
   to a commit. The scratch copy `~/phase0_scratch/repo2` matches commit `96f7230` and can be removed.
3. Resource guide from Phase 0. One 2Fe–2S Arm A run up to 2.3 million configurations needs one NUMA node
   (18 threads, about 45–63 GiB, 20–30 min). The 7.85-million run took 2 h at 66 GiB peak. Run one large job per node.
4. Pick up the next step from the decisions below.

## Current checklist

Historical energy differences above use the then-recorded literature value; the current HI-VQE minimum changes the Arm A difference to about 0.593 mEh, pending Hamiltonian audit.

### Phase 0: build and check the classical half (0 HQC)
- [x] Validation exit codes, orbital/core identity, random initialization and sparse occupations fixed; 20 tests pass
- [x] Four realistic shot counts × five seeds frozen from the retained deployable state
- [ ] Ordinary DMRG at M=500/1000, two seeds, with retained checkpoints and independent replay (completed; finite-M convergence audit remains open)
- [ ] Low-shot energy comparisons: initial full sweep exceeds the exact-fragment cap; retain the gate and evaluate the feasible 1,000-shot subset/compressed backend
- [x] Plan written and checked against the code
- [x] WP0.1 teacher packages for 2Fe–2S, gate passed
- [x] WP0.2 spin-completion code and size measurements
- [x] WP0.2 solves finished; **singlet gate passed**, with fresh-process replay
- [x] WP0.3 sampling-control code and counts
- [x] WP0.3 control energies at 10⁵ / 10⁶ / 10⁷ shots (one seed)
- [x] Phase 0 README updated with final numbers. The code that ran is byte-identical to commit `a34d09a` plus the replay script.
- [x] Faster solver for sparse spaces (`detlist` backend): 50–540× faster on the controls, identical energies,
  every matrix element checked against PySCF. It covers spaces up to about 5 million configurations; larger
  spaces use the old full-grid solver automatically.
- [x] Control energies for seeds 1–4: the spread is tiny (0.0075 mEh standard deviation at 10⁷ shots). The bar a
  circuit must beat at 10⁷ shots is 2.94 mEh above exact.
- [x] Arm A expansion machinery: score outside configurations with the Hamiltonian and grow in spin-safe steps.
  From a good starting set (10⁵ ideal shots of the exact answer) it reaches 1.31 mEh above exact at 2.27 million
  configurations. Sampling alone needs 100 times more shots to reach only 2.94 mEh.
- [x] Tried a deployable start from cheap DMRG (M = 50–200, under 1 minute each). It fails the same way as a
  single determinant: everything lands about 73 mEh above exact, on a different electronic state. The cheap
  starts hold only 1–9% of the true ground state, because in the original (canonical) orbitals the true state
  is extremely spread out.
- [x] Deployable Arm A with DMRG natural orbitals: **works.** A fresh DMRG at M = 500 (3.5 min) gives orbitals
  almost identical to the exact ones. Arm A in that basis reaches 1.28 mEh above exact at 2.27 million
  configurations in about 20 min, without the exact answer. That is 0.35 mEh short of HI-VQE and better than
  every sampling result so far.
- [x] **Deployable singlet below HI-VQE.** At 7.85 million configurations the energy is −116.6053717 Eh: 0.24 mEh
  above exact and **0.69 mEh below the recorded HI-VQE value**. It is a clean singlet, replayed independently,
  built without the exact answer, and took about 2 hours on one server node. It is purely classical. It becomes
  the bar for the quantum arms. Calling it a record still needs the Stage 0 audit of how HI-VQE was defined.
- [ ] Stage 0 audit of the HI-VQE comparison (Hamiltonian, spin, energy definitions), so the comparison can be
  stated firmly. **Partly done 13 November:** Hamiltonian confirmed, because the paper's CASCI
  −116.605609 Eh equals our full-space vector. The target is the paper's best case, −116.604779 Eh
  (Table 3), which is variational. Still open: spin, since HI-VQE reports no ⟨S²⟩ and its
  ansatz is not spin-adapted. See [QUANTUM_COMPETITION.md](QUANTUM_COMPETITION.md).
- [ ] Teacher packages for N₂ and 4Fe–4S (convert the stored DMRG states)

### Phase 1: train real circuits in exact 2Fe–2S simulation (0 HQC)
- [ ] Complementary UCJ proposals trained for downstream reconstructed utility; prepared-state energy is a diagnostic
- [ ] Spin-preserving circuit (spin-free rotations plus Jastrow on a singlet reference)
- [ ] Compressed-and-compiled teacher state at several gate budgets
- [ ] Compare orbital bases (localized, natural, preparation-oriented)
- [ ] Free Helios cost quotes for each candidate
- [ ] **Gate:** replicated ideal improvement against direct teacher sampling, Hamiltonian proposals, circuit ablations and ordinary DMRG, accounting for total resources

### Phase 2: machine-learning proposals (0 HQC)
- [ ] Cluster-aware recovery on existing samples
- [ ] Small joint generative proposer, compared with the existing residual ranker
- [ ] Transformer only if the small model shows a reproducible gain
- [ ] **Gate:** beats the residual baseline on held-out seeds and geometries

### Phase 3: the four-arm experiment and evidence-gated Helios pilot
- [ ] Arms A–D in exact simulation: classical alone, plus ML, plus quantum, plus both
- [ ] Freeze the acceptance thresholds before any hardware run
- [ ] Free validation/costing of frozen finalists; no paid emulator allocation is assumed
- [ ] Helios pilot ≤500 HQC only after the ideal gate; replicated follow-up ≤2,500 additional HQC; preserve 12,000 HQC pending measured evidence

### Phase 4: later pilots
- [ ] Small coherent-correction (2–4 state) experiment on 2Fe–2S
- [ ] Mixed-estimator pilot on 2Fe–2S

## Remaining decisions driven by evidence

- Establish the ordinary-DMRG comparison and finish the HI-VQE Hamiltonian/spin audit.
- Use the fragment-capacity census to choose a feasible subset or validate a compressed representation before claiming a complete low-shot comparison.
- Carry successful complementary proposals into frozen, costed ideal comparisons before the authorized conditional hardware pilot.
- Transfer only a successful recipe to N₂ and 4Fe–4S.

## Words used here

- **Determinant / configuration:** one specific arrangement of electrons in orbitals. One quantum measurement gives one.
- **Teacher:** a stored classical wavefunction used to train or judge quantum methods.
- **Oracle lane / deployable lane:** results that used the exact answer (useful for diagnosis only)
  versus results that did not (these can support claims).
- **Spin complete:** the configuration set contains every spin arrangement of its unpaired electrons.
  This is needed for a clean singlet.
- **Residual:** how far a computed state is from being an exact solution in its space. Smaller is better.
- **Gate:** a pre-agreed pass/fail test at the end of a step. If it fails, we stop and record it.
- **HQC:** Helios quantum credits.
