# [4Fe–4S] cubane · CAS(54e,36o)

> **Preprint PDF:** [`docs/manuscript/paper.pdf`](../../docs/manuscript/paper.pdf) · **Project webpage:** <https://monitsharma.github.io/portfolio/work/quantum-chemistry/>

**The best replayed classical project result is −327.24004449 Eh**, balanced-fragment `12_34` SU(2) DMRG in P2b split-localized natural orbitals at bond dimension `M = 3000` (certified 30 November 2026, `ΔE = 6.25×10⁻¹³ Eh`, `⟨S²⟩ = 2.96×10⁻¹⁴`; [`4fe4s_m3c_flagship_12_34_m3000_CERT.md`](../../results/audits/4fe4s_m3c_flagship_12_34_m3000_CERT.md)). It is **65.04 mEh below QAT TrimCI**, **0.408 mEh below published Li–Chan DMRG `D = 4,000`**, **0.469 mEh below our earlier Lane A `M = 3000` (−327.2395754 Eh)**, and **4.97 mEh below IBM/RIKEN BS-SQD (−327.235076 Eh)**. The decisive change was the orbital basis and balanced-fragment topology: the same solver in the tracker's canonical orbitals stays trapped 390–1,000 mEh higher.

**Certified 25 December 2026 Additions (`0` new real `Helios-1` HQC; permanent cap `30 jobs = 5,073.44 HQC`):**
- **Real `Helios-1` 72q `SPSCI` `12.0M` + Full 6-State `20.0M` Stretch (`PASS`, [`4fe4s_spsci_12m_helios1_CERT.md`](../../results/audits/4fe4s_spsci_12m_helios1_CERT.md)):** Dec 24 job `baec4515-c7f4-4959-838a-9391c104fcc6` (`337.20 HQC`, `384/500` valid) gives `12M` `E = −327.23548354 / E_P = −327.23869465 Eh` (`10/10` shuffles `p = 1/11 = 0.0909`) and **`20.0M` `E = −327.236211 / E_P = −327.239355 Eh`** (**`−1.135 mEh`** vs IBM/RIKEN, **`−2.495 mEh`** vs PrOSCI `3M`, **`+40.0 µEh`** vs IBM/RIKEN `D=4000` DMRG, `3/3` shuffles `+0.640/+0.602 mEh`, `1-det` `−1.093/−1.089 mEh`), while classical **`20M` `all-strings`** hits **`E_P = −327.240420 Eh`** (`−0.375 mEh` below our `M=3000` DMRG). **No quantum advantage claim.** QAT packet: [`docs/submissions/4fe4s_qat_packet.md`](../../docs/submissions/4fe4s_qat_packet.md).
- **Complete Bipartite-Cut 2-Site Givens EMO-DMRG (`PASS`, [`4fe4s_emo_dmrg_CERT.md`](../../results/audits/4fe4s_emo_dmrg_CERT.md)):** `M = 250` **`−2.012 mEh`** vs `fixed m1`, `M = 500` **`−1.234 mEh`** `E_ray` (`RSS −4.94%`), `M = 1000 v2` **`E_sw = −327.23419908 Eh` / `E_ray = −327.23412737 Eh`** (replay `dE = 5.68×10⁻¹⁴ Eh`, **`−0.802 / −0.704 / −0.631 mEh`** vs flagship `sw5/sw6/1-site`, **`−3.735 mEh`** vs `S1-EMO`, `Fe = [5,5,5,5]`, `Fe_IPR = 0.9481`).
- **`20q–36q` Spin+Ligand Dynamics (`PASS`, [`4fe4s_dynamics_32q36q_CERT.md`](../../results/audits/4fe4s_dynamics_32q36q_CERT.md)):** Independent `U(1)`-MPS TEBD vs `TDVP v2` diverges **`958.5×` MAE / `854.4×` max** (`36q/20q`, `t = 4.0`). Full `4/4` **`TDVP v3 M=512`** completed: `32q S_max = 5.298` (`|TDVP-TEBD| = 0.04538`) and **`36q S_max = 5.533`** (`|TDVP-TEBD| = 0.19982`, opposite `Fe4` sign `−0.0405` vs `+0.0234`). Bridging-S ablation `0.8773` (`32q`) / `1.0164` (`36q`); `39/39` `Helios-1SC` quotes (`31,976.0 HQC`), `SelenePlus` (`0.0 HQC`); v1 archived.
- **`[[74,72,2]]` X-Check Diagnosis (`PASS_WITH_MINOR_NOTES`, [`4fe4s_iceberg_74_72_2_diag_CERT.md`](../../results/audits/4fe4s_iceberg_74_72_2_diag_CERT.md)):** Coherent dephasing dominates X-check inversion (`14/50 → 16/20`, `P(X|gczn) 13/52 → 7/9`, `n_gates=0` confound disclosed); bare 72q `SPSCI` (`0.878 HQC/usable`) remains preferred (`1.625×` encoding overhead).
- **Dec 16 `370`-Det Hamiltonian Control (`PASS_WITH_MINOR_NOTES`, [`cubane_370_control_CERT.md`](../../results/audits/cubane_370_control_CERT.md)):** Reference singlet gap verified at `465.71 mEh` (typo fixed in README).

![4Fe-4S energy landscape](figures/current/fe4s4_energy_landscape.png)

*Energies relative to QAT TrimCI (−327.175 Eh), sorted. Vermilion diamonds: quantum-assisted
entries (IBM SQD, HI-VQE, and the 24 November best, BS-SQD −327.235076 Eh); dark blue: the replayed
M = 3000 state, 4.5 mEh below BS-SQD and 0.06 mEh above Li–Chan D = 4000; light blue: other project
results, including the zero-HQC no-sample selection at d = 65,536; purple: published classical values
(the BS-SQD paper's integrals equal the tracker Hamiltonian; the others are not audited). Data:
[`figures/current/fe4s4_energy_landscape.csv`](figures/current/fe4s4_energy_landscape.csv).*

### Swarm Campaign Results (Project-Verified M1, M2b, M2c, M3a — 28 November 2026, 0 Real QPU)

![Full-pool BS-SQD attribution benchmark](figures/current/bs_sqd_fullpool_attribution.png)

*Full-pool BS-SQD attribution up to K = 2048 (d = 4.19M, 21/21 states replayed by the project): hardware recovery (`REC`, 52.11 mEh) matches bit-shuffled noise (`REC_SHUF`, 52.17 ± 1.75 mEh), whereas zero-sample PT2 (`H`) reaches 128.23 mEh (−327.209148 Eh, 34.1 mEh below QAT TrimCI). Manuscript: [hybrid/BS_SQD_ATTRIBUTION_AND_NO_GO_MANUSCRIPT.md](hybrid/BS_SQD_ATTRIBUTION_AND_NO_GO_MANUSCRIPT.md) · [Certificate](../../results/audits/4fe4s_m1_bs_sqd_attribution_CERT.md).*

![4Fe-4S COO compression and 72-qubit Helios-2E benchmark](figures/current/fe4s4_coo_and_helios2e_72q.png)

*Core-Optimized Orbitals (`COO+PT2` to d = 10.24M, 10×–16× compression over P2b) and 72-qubit `Helios-2E` (`QSystemErrorModel` achieves **74.0% `(27,27)` sector survival = 7,872× `ibm_kingston`**, unambiguously recovers `Fe1–Fe2 | Fe3–Fe4`, and beats bit-shuffled noise by +853.6 mEh at K = 512). Extending the unseeded balanced-fragment `12_34` ordering to `M = 2000` reached **`−327.23826068 Eh`** (`<S²> = 1.51×10⁻¹³`, −1.26 mEh below Lane A `M = 2000`, −3.19 mEh below BS-SQD; subsequent zero-noise `M = 3000` continuation completed at `−327.24004449 Eh`, certified 30 Nov). Reports: [M2b Unbiased 3-Root SA-DMRG Spin-Basin Audit](MILESTONE2B_SPIN_BASIN_AUDIT_REPORT.md) · [M2c COO+PT2](MILESTONE2C_COO_PT2_10M_REPORT.md) · [M3a 72q Helios-2E](hybrid/MILESTONE3_HELIOS2E_SQDMRG_REPORT.md) · [M3b SqDMRG & Balanced-Fragment M=2000](MILESTONE3B_SQDMRG_AND_M2000_REPORT.md).*

### Public BS-SQD samples and extrapolation (24 November 2026)

![BS-SQD sample check](figures/current/bs_sqd_sample_check.png)

*(a) In-sector orbital occupations of the ibm_kingston pool are flat at ~0.75 against the BS-UHF
reference step. (b) Excitation ranks are shifted modestly below the uniform mean, with no rank-0 or
rank-1 strings. (c) 4Fe-4S
correlation captured at matched size: no-sample PT2 selection against hardware strings and rank-matched
random strings. (d) 2Fe-2S error at matched size, with the paper's one-pass and multi-step values.
Details: [hybrid/bs_sqd_zenodo/README.md](hybrid/bs_sqd_zenodo/README.md).*

![Extrapolation check](figures/current/extrapolation_check.png)

*(a) The paper's Gaussian-in-log d ansatz fitted to this project's exact-known 2Fe-2S Arm A ladder
lands below FCI. (b) The paper's own 2Fe-2S numbers against FCI. See
[hybrid/EXTRAPOLATION_COMMENT.md](hybrid/EXTRAPOLATION_COMMENT.md).*

## A. What is the problem?

The [4Fe–4S]²⁺ cubane holds four iron centres bridged by sulfur, with nominally 22 electrons in 20 Fe
3d orbitals coupled through 16 sulfur orbitals. Its low-energy states are spin-coupled,
mixed-valence and nearly degenerate, which makes the active space hard for every method class.
The tracker records a classical TrimCI value (−327.175 Eh, about 6.2×10⁷ determinants) and a
hybrid SQD value (−326.913 Eh). The programme asks for a replayable classical baseline on the
tracker's own Hamiltonian before any quantum result is interpreted.

## B. Benchmark definition

| Quantity | Value |
|---|---|
| Active space | CAS(54 electrons, 36 spatial orbitals); ECORE = 0; C1 orbital symmetry |
| Sector | `Nα = Nβ = 27`, `MS = 0`; target the S = 0 ground state |
| Fixed-MS determinants | C(36,27)² = 8,862,957,169,158,400 |
| Hamiltonian ID | `4fe_4s_54e_36o` |
| FCIDUMP SHA-256, live tracker file (LF) | `4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53` |
| Same file with CRLF line endings | `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af` |

The two hashes are one Hamiltonian: converting the live LF file to CRLF reproduces `6ab501c8…`
exactly (checked 6 October 2026). `MS = 0` is not `S = 0`; the DMRG here is spin-adapted, so
its states are exact singlets by construction.

## C. Current answer

### Server DMRG baseline, plan phase P1 (6–7 October 2026)

![4Fe-4S DMRG convergence](figures/current/fe4s4_dmrg_convergence.png)

*(a) Energy relative to QAT TrimCI against bond dimension: laptop pre-run (light blue), the two
server lanes (lane A extended to M = 3000) and P2b split-localized natural orbitals (green); dotted
lines are published finite values. (b) Lane A and P2b energies against the last sweep's discarded
weight, with a straight-line fit through lane A that still drifts and is not quoted. The
dash-dot line in (a) is the best quantum-assisted energy (BS-SQD, −327.235076 Eh). Data:
[`figures/current/fe4s4_dmrg_convergence.csv`](figures/current/fe4s4_dmrg_convergence.csv).*

| Lane | Start | M = 500 (Eh) | M = 1000 (Eh) | M = 2000 (Eh) | Polished, replayed (Eh) | Peak memory |
|---|---|---:|---:|---:|---:|---:|
| A | random singlet | −327.2203721 | −327.2304815 | −327.2370068 | −327.2369974 (Δ 7×10⁻¹³) | 160 GiB |
| A, extended | from lane A's M = 2000 state | | | M = 3000: −327.2396068 | **−327.2395754** (Δ 1×10⁻¹³) | 374 GiB |
| B | biased to pre-run occupations | −327.2028370 | −327.2204465 | stopped by its 115 GiB gate | −327.2203028 (Δ 4×10⁻¹³) | 36 GiB |

- **Gate G1 passed** (retained energy ≤ −327.230 Eh, replay within 10⁻⁹ Eh, singlet). The
  ledger now records lane A as the project's best exploratory 4Fe–4S energy, labelled
  VALIDATED: a replayed finite-M state, not a converged limit.
- **M = 3000 extension (9 October):** 2.58 mEh below M = 2000, discarded weight 5.5×10⁻⁵,
  ⟨S²⟩ = 1.5×10⁻¹³, same Fe1–Fe2 / Fe3–Fe4 coupling. Six sweeps took 8.4 h on 54 threads and the
  polish 3.1 h more. [Records](../../results/server_campaigns_20261008/README.md).
- **Extrapolation:** lines through the lane-A points against discarded weight give −327.2442
  (four points), −327.2446 (last three) and −327.2454 Eh (last two). The estimate still drifts
  with the points chosen, so no limit is quoted; gate G2 needs a second orbital set.
- **Lane B is 10 mEh higher at equal M**, with 18 instead of 20 open natural orbitals: P3 showed
  it sits in a different spin basin (below).
- **Cost:** M = 1000 took 1.1 h and 42 GiB; M = 2000 took 6.7 h and 160 GiB on 18 threads;
  M = 3000 peaked at 374 GiB. Memory grows about as M², so M = 4000 (about 640 GiB) does not fit
  the 503 GiB server.

### A better orbital set in the ground basin, P2b (8 October 2026)

Split-localized natural orbitals (P2's set) rerun with an ordering for the Fe1–Fe2 / Fe3–Fe4
basin reached **−327.2316746 Eh at M = 1000**, polished and replayed (Δ 1×10⁻¹³), and its spin
check confirms the ground basin. That is 1.0 mEh below lane A at the same M, with a discarded weight
of 3.4×10⁻⁵ against 1.5×10⁻⁴: in the right basin these orbitals converge faster.
[Records](../../results/server_campaigns_20261008/README.md).

### Spin basins, plan phase P3 (7 October 2026)

![4Fe-4S spin basins](figures/current/fe4s4_spin_basins.png)

*(a) Replayed singlet energies of the three Fe-pair couplings at M = 1000, relative to the lowest.
(b–d) Fe–Fe spin correlations ⟨S_A·S_B⟩ from each state's 2-RDM; positive (red) pairs are
ferromagnetically aligned. Data: [`figures/current/fe4s4_spin_basins.csv`](figures/current/fe4s4_spin_basins.csv).*

The [4Fe–4S]²⁺ singlet couples two ferromagnetic Fe pairs antiparallel, and four irons can be
paired three ways. One run per pairing, each biased by an orbital ordering that keeps a pair's
d orbitals together, landed in the intended coupling (checked from its 2-RDM, total ⟨S²⟩ ≤ 2×10⁻¹³):

| Coupling | M = 1000, replayed (Eh) | Above lowest (mEh) |
|---|---:|---:|
| **Fe1–Fe2 / Fe3–Fe4** | **−327.2231060** | 0 |
| Fe1–Fe4 / Fe2–Fe3 | −327.2207235 | +2.4 |
| Fe1–Fe3 / Fe2–Fe4 | −327.2180522 | +5.1 |

**Gate G3 is met at M = 1000:** the lowest run is Fe1–Fe2 / Fe3–Fe4, the coupling of the
headline state, with the other two 2.4 and 5.1 mEh higher. **This ordering is provisional.** Each
coupling had one run, and lane A, in the same coupling, reached −327.2304815 Eh at M = 1000:
7.4 mEh below this map's lowest run. Run-to-run spread is therefore larger than the gaps, which
are not excitation energies. Settling the order needs comparable convergence for each coupling,
state overlaps and explicit root tracking. P1 lane B's 10 mEh deficit came from sitting in the Fe1–Fe3 coupling with
localized valence, and the first P2 run's constant 12.4 mEh offset is consistent with the same kind of
basin trap. [Records](../../results/server_campaigns_20261007/README.md).

### Pre-run experiments (6 October 2026)

Six laptop-scale experiments ([report](prerun/README.md)) explained why earlier attempts stalled
and set up P1:

- **Structure:** ER localization yields 20 Fe 3d orbitals in four sites of five, 4 thiolate and
  12 bridging (μ₃) sulfur orbitals; direct Fe–Fe exchange is below 1 mEh.
- **Mean field:** one broken-symmetry UHF determinant (−327.0899 Eh) already beats the earlier
  10,000-determinant selected space by 47 mEh.
- **Orbitals:** at M = 400, localized orbitals give −327.21534 Eh; canonical ones stay trapped
  0.39–1.0 Eh higher in a nearly closed-shell state.
- **Spin coupling:** the DMRG singlet pairs two ferromagnetic Fe pairs antiparallel, with local
  Fe spins near S = 2; UHF prefers a different pairing.
- **No shortcuts:** no configuration state function carries more than 0.1% of the singlet, and
  freezing 16 or 12 localized ligand orbitals costs 0.81 or 0.37 Eh.

![DMRG convergence by orbital basis](figures/prerun_dmrg_bases.png)

### Published context

| Calculation | Energy (Eh) | − QAT TrimCI (mEh) | Note |
|---|---:|---:|---|
| Li–Chan DMRG, D = 4,000 | −327.2396369 | −64.6 | Described as unconverged |
| TrimCI+COO, 5.12×10⁹ determinants | −327.242156 | −67.2 | BS1 basin, optimized orbitals |
| GPU SU(2)-DMRG, D = 12,288 | −327.24466 | −69.7 | |
| EMO-DMRG, D = 20,000 | −327.247036 | −72.0 | BS3 basin; best finite value found |
| EMO-DMRG extrapolation | −327.248858 | −73.9 | Extrapolated, not variational |

Published quantum and hybrid results on this Hamiltonian (checked 13 November 2026; full list in
[QUANTUM_COMPETITION.md](../QUANTUM_COMPETITION.md)):

| Calculation | Energy (Eh) | − QAT TrimCI (mEh) | − our M = 3000 (mEh) | Note |
|---|---:|---:|---:|---|
| HI-VQE, Qunova press release, 12 Nov 2026 | −327.2482 ± 0.0007 | −73.2 | −8.6 | Extrapolated; not in the arXiv paper; method, spin and data unaudited |
| HI-VQE var + PT2, arXiv:2601.06935v2 Table 6 | −327.192762 | −17.8 | +46.8 | PT2 estimate |
| **HI-VQE variational, iteration 32, Table 7** | **−327.1757326** | **−0.7** | **+63.8** | Best variational hybrid; 225 M determinants, LUCJ on ibm_kobe (72 + 8 connector qubits), 66,249 Fugaku node-h |
| SQD, 10¹⁰ determinants, extrapolated (Shirakawa et al., arXiv:2511.00224) | −327.118 ± 0.02 | +57.0 | +121.6 | Extrapolated |
| SQD closed loop, QAT issue 8 (IBM + RIKEN) | −326.913 | +262.0 | +326.6 | Variational; 77 qubits |

The press release's "DMRG −327.2471" matches EMO-DMRG at D = 20,000 above, not the Li–Chan
D = 4,000 reference the paper uses.

These use the nominal CAS(54e,36o), but their integral files, core conventions and electronic
states are not audited against the tracker FCIDUMP, so they are context rather than references.
The TrimCI+COO series ([Zhang & Otten, arXiv:2605.22977](https://arxiv.org/abs/2605.22977),
Table S8) is shown below; an older TrimCI extrapolation near −327.263 Eh disagrees with newer
large-D work and should not be quoted as a settled energy.

![TrimCI plus Core-Optimized Orbitals convergence](figures/readme_coo_convergence.svg)

## D. What methods did we try?

| Method | Best project energy (Eh) | Outcome |
|---|---:|---|
| **SU(2) DMRG, ER-localized orbitals, server P1 lane A** | **−327.2395754** | M = 3000, replayed (M = 2000: −327.2369974; gate G1 passed) |
| SU(2) DMRG, ER-localized orbitals, laptop | −327.21534 | M = 400, not replayed |
| SU(2) DMRG, canonical RHF orbitals, laptop | −326.82443 | Trapped at M = 400; dropped |
| Broken-symmetry UHF | −327.08987 | One determinant; diagnostic and source of initial states |
| TrimCI, K = 10,000, canonical orbitals | −327.04270 | Strict selected-space replay; superseded |
| EN-PT2 on K = 10,000 | −327.07248 | Non-variational diagnostic |
| Ligand-frozen CAS(22e,20o) and CAS(30e,24o) | −326.84779 (best) | 0.37–0.81 Eh above the full space; not faithful |

The ranking with reasons is in [METHODS.md](METHODS.md); the phases and gates are in
[PLAN.md](PLAN.md).

## E. What did we learn?

- **Orbitals decide whether DMRG works.** Localized orbitals beat canonical ones by 0.39–1.0 Eh
  at equal M, and at M = 3000 they reach within 7.5 mEh of the best published finite value.
- **Canonical-orbital selected CI is the wrong starting point.** 10,000 determinants lose to one
  broken-symmetry determinant.
- **The singlet is spread out and the ligands matter,** so sampling methods and small-qubit
  models need a measured size budget (plan phase P4) before any quantum design.
- **Spin basins are close, so every energy needs its basin.** The three Fe-pair couplings lie
  within 5.1 mEh at M = 1000, less than the 7.4 mEh spread between two runs of the same coupling;
  two P1 starts landed 10 mEh apart, and broken-symmetry UHF prefers a different pairing (Fe1–Fe3)
  from the lowest correlated state.

The foundational Fe–S work emphasized dense low-lying states and metal-centred d→d excitations
([Sharma et al., 2014](https://doi.org/10.1038/nchem.2041)). For future AFQMC or SQD work the
trial state needs the right configurations, phases and spin structure; a low stochastic energy
alone is not evidence ([Danilov et al., arXiv:2605.03981](https://arxiv.org/abs/2605.03981)).

**Status, 3 November 2026.** Lane A's extension to M = 3000 finished on 9 October, after the
[8 October checkpoint](../CHECKPOINT_20261008.md), and supplies the fourth extrapolation point.
Gate G2 (two orbital sets within 2 mEh after extrapolation) now needs P2b at M = 2000 and 3000. Quantum work stays behind gate G4.

## F. Evidence

- [Server campaign records](../../results/server_campaigns_20261006/README.md): P1 progress, replays, logs and 1-RDMs · [P2 and P3 records](../../results/server_campaigns_20261007/README.md) · [P2b records](../../results/server_campaigns_20261008/README.md)
- [Pre-run experiments](prerun/README.md): scripts E1–E6, results and figures
- [Canonical ledger](../../results/project_state/CANONICAL_STATUS.json) · [Status](STATUS.md) · [Results and claim boundaries](RESULTS.md)
- [Plan](PLAN.md) · [Methods](METHODS.md) · [History](HISTORY.md) · [Reproduce](REPRODUCE.md)
- [Hamiltonian manifest](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json) · [Strict selected-space certification (K = 10,000)](../../docs/full_trimci_coo/STRICT_SELECTED_SPACE_CERTIFICATION.md)
- Tracker entries: [TrimCI, issue 58](https://github.com/Quantinuum/quantinuum-challenge/issues/58) · [SQD, issue 8](https://github.com/Quantinuum/quantinuum-challenge/issues/8)
- Literature: [Li & Chan 2017](https://doi.org/10.1021/acs.jctc.7b00270) · [Zhai et al., arXiv:2601.04621](https://arxiv.org/abs/2601.04621) · [Legeza et al., arXiv:2603.28648](https://arxiv.org/abs/2603.28648) · [Zhang & Otten, arXiv:2605.22977](https://arxiv.org/abs/2605.22977)
- Figures: `python scripts/reporting/build_programme_figures.py` (`figures/current/`), `python research/4fe4s/prerun/make_figures.py` (pre-run), `python scripts/reporting/build_4fe4s_readme_figures.py` (literature SVGs)
