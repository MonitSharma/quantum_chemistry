# 2Fe–2S CAS(30e,20o): classical reference and quantum research

## What is the Problem and Why is it Important?

The [Fe₂S₂(SCH₃)₄]²⁻ cluster is a synthetic model of the **[2Fe–2S] ferredoxin** active site, a widespread motif in biological electron transfer.

Understanding its electronic structure from first principles is a premier benchmark for modern computational chemistry:
* **Strong multireference correlation:** The two high-spin Fe(III) ions are bridged by sulfide ligands and couple antiferromagnetically. This exchange coupling ($J$) creates an extraordinarily dense manifold of low-lying spin states with extensive multiconfigurational character.
* **Failure of single-reference methods:** Standard single-reference methods such as Density Functional Theory (DFT) and Coupled Cluster (CCSD) struggle to predict the correct spin-state ordering and magnetic couplings due to severe static correlation and spin contamination.
* **A demanding but tractable benchmark:** In a complete active space of 30 electrons in 20 spatial orbitals (40 spin orbitals), the fixed-spin configuration interaction space contains **240,374,016 determinants**. The project uses this large space to test classical and hybrid methods against independently checked references.

This repository establishes strong, independently checked classical variational references for the 2Fe–2S CAS(30e,20o) benchmark and evaluates whether quantum-generated configurations improve classical selected-space calculations. The best explicit CI vector is a variational upper bound; it is not presented as a rigorously enclosed exact ground-state energy.

### Key Findings at a Glance

* **A high-accuracy classical reference is established:** Matrix-free full-space Davidson gives the lowest independently rechecked explicit Rayleigh value, **−116.60560912042881 Eh** (residual `9.86×10⁻⁸ Eh`). Block2 DMRG at $M=4000$ is within **2.6 µEh**. Both are lower than the accepted external HCI and HI-VQE entries.
* **The benchmark is now a calibration problem:** The remaining numerical caveats are documented, and the strong classical references make 2Fe–2S useful for measuring future algorithm quality before moving to larger systems such as [4Fe–4S].
* **No tested quantum proposal has shown an advantage:** The tested sampling and core-embedding routes are recorded with their controls and negative results. Future work should target correlated proposals that improve selected-CI efficiency over matched classical methods.

---

## Problem Definition

| Property | Value | Notes |
|---|---|---|
| Active space | CAS(30 electrons, 20 spatial orbitals) | 10 Fe-3d and 10 bridging/ligand S-3p/hybrid orbitals |
| Spin sector | Singlet: $N_\alpha = N_\beta = 15$, $M_S = 0$ | Exact electron and spin projection conservation |
| Spin orbitals | 40 | Qubit requirement under standard fermion-to-qubit mappings |
| Determinant dimension | $\binom{20}{15}^2 = 240,374,016$ | Full configuration interaction (FCI) space |
| Hamiltonian identity | Canonical FCIDUMP | LF and CRLF serializations reconciled at zero tolerance ([details](results/2fe2s_hamiltonian_reconciliation/README.md)) |
| Orbital basis | Verified Tracker Hamiltonian | Unitary equivalence between branches confirmed ([details](results/qat_phase_b1_2fe2s2/reports/ORBITAL_UNITARY_EQUIVALENCE_REPORT.md)) |

---

# Part I: Classical Benchmark Results

Dense diagonalization of a 240-million determinant space is impractical, but matrix-free Davidson and matrix product state (MPS) DMRG methods produce highly accurate variational states with available classical compute resources.

![Classical energy offsets relative to the best verified full-space CI state](research/2fe2s/figures/energy_ladder.png)

## Master Classical Results Ledger

All energy differences are reported relative to the best independently verified explicit Phase B vector (**−116.60560912042881 Eh**). Negative values indicate lower variational energies.

| Method / Specification | Energy ($E_h$) | $\Delta E$ vs Phase B (mEh) | $\Delta E$ vs HCI (mEh) | Variational? | Convergence / Verification Status |
|---|---:|---:|---:|:---:|---|
| **Phase B full-space Davidson (best vector)** | **−116.60560912042881** | **0.000000** | **−0.184120** | **Yes** | Residual `9.8649e−8 Eh`; direct/RDM, norm and spin checks verified; stopped on linear dependence |
| Phase A reproduction of QAT issue #239 | −116.60560912042631 | 0.0000000025 | −0.184120 | Yes | Exact-hash reproduction; residual `6.9016e−7 Eh` |
| PySCF direct-spin-0 full CAS replay | −116.60560899122787 | 0.000129 | −0.183991 | Yes | Independently certified replay; residual `9.5242e−5 Eh` |
| **Block2 DMRG, $M=4000$** | **−116.60560651330825** | **0.002607** | **−0.181513** | **Yes** | 10 sweeps; 2 stable cycles; discarded weight `2.76e−7`; final fresh-process replay not recorded |
| Block2 DMRG, $M=2000$ | −116.60554090347244 | 0.068217 | −0.115903 | Yes | 24 sweeps; 2 stable cycles; fresh-process replays passed |
| *Accepted external HCI (QAT issue #187)* | −116.60542500000000 | 0.184120 | 0.000000 | Yes | External classical reference (4,480 cores) |
| Block2 DMRG, $M=1000$ | −116.60503577551660 | 0.573345 | +0.389224 | Yes | Certified replay; discarded weight `7.62e−5` |
| *Accepted external HI-VQE (QAT issue #114)* | −116.60468210000000 | 0.927020 | +0.742900 | — | External hybrid reference (40 qubits, 10,240 CPU cores) |
| Orbital-optimized selected CI | −116.57890503641825 | 26.704 mEh | +26.520 mEh | Yes | 53,158 determinants; compact selected subspace |
| Dice / SHCI | −116.52776413100000 | 77.845 mEh | +77.661 mEh | Yes | 1,573,366 determinants; memory-limited exploratory run |
| Canonical CCSD | −116.40570933988958 | 199.900 mEh | +199.716 mEh | No | Standard single-reference coupled cluster |
| Restricted Hartree–Fock (RHF) | −116.20581611847048 | 399.793 mEh | +399.609 mEh | Yes | Mean field reference |

---

## Detailed Classical Insights

### 1. Full-Space Davidson Dynamics (Phase A & Phase B)
* **Starting vector:** Phase A reproduced the QAT issue #239 explicit vector from the canonical FCIDUMP.
* **Phase B continuation:** Phase B continued that explicit state with `max_space=64` across verified NUMA nodes 0–3 (64 physical cores). It completed two 32-update blocks and eight updates in block 3 (72 total updates) before PySCF reported linear dependence in the Krylov trial subspace. A fresh restart produced zero new updates, triggering a clean stop.
* **Numerical convergence:** Phase B reduced the explicit residual by **7.0×** (from `6.90×10⁻⁷ Eh` to `9.86×10⁻⁸ Eh`), while lowering the Rayleigh quotient by only `2.50×10⁻¹² Eh` (`0.0000025`). The target residual of `1.0×10⁻⁸ Eh` was not reached. Independent checks confirmed $\text{norm}^2 = 0.9999999999999993$, direct/RDM energy agreement of `3.98×10⁻¹³ Eh`, and $\langle S^2 \rangle = 5.96×10⁻¹¹$.
* For complete logs, block-by-block metrics, and stop triggers, see the [Phase B report](results/2fe2s_davidson_issue239_reproduction/phase_B/report.md).

![Phase B explicit-vector energy and residual over the recorded Davidson updates](research/2fe2s/figures/davidson_phase_b_progress.png)

![Phase B runtime and peak memory by B64 block](research/2fe2s/figures/davidson_phase_b_block_resources.png)

### 2. Matrix Product State DMRG (Block2 Ladder)
* **Bond dimension convergence:** The Block2 DMRG progression ($M=1000 \to 2000 \to 4000$) demonstrates systematically decreasing discarded weights and monotonic energy reduction.
* **$M=4000$ performance:** Completed 10 sweeps in 3.59 hours on 36 physical cores, reaching a best saved-MPS energy of **−116.6056065133 Eh**, **0.002607 mEh** above Phase B. The final discarded weight was `2.756×10⁻⁷`, with two stable cycles recorded; a fresh-process replay of the final checkpoint is not recorded.
* Detailed sweep histories and convergence criteria are documented in the [Block2 DMRG ladder guide](research/2fe2s/classical/BLOCK2_DMRG_LADDER.md) and [M=4000 production result](results/2fe2s_dmrg_m4000_production/production_result.json).

![DMRG direct energy after each sweep, M=2000 then M=4000](research/2fe2s/figures/convergence_to_final_energy.png)

![DMRG error shrinks with discarded weight](research/2fe2s/figures/dmrg_discarded_weight.png)

### 3. Resource Accounting & Computational Scaling
* **Hardware allocation:** Phase B ran on 64 threads for 2.02 hours with 128.7 GiB peak RSS; Block2 $M=4000$ ran on 36 threads for 3.59 hours with 183.3 GiB peak RSS.
* **Compact subspace limitations:** Truncated selected-CI (53k determinants) and Dice SHCI (1.57M determinants) remain tens of mEh above the full-space limit, confirming that electron correlation in 2Fe–2S is distributed across an extensive multiconfigurational manifold.

![Wall time and peak memory of each classical run](research/2fe2s/figures/resources_vs_error.png)

![Determinants in the diagonalized subspace versus energy error](research/2fe2s/figures/representation_size_vs_error.png)

---

# Part II: Quantum & Hybrid Exploration

A major goal is to test whether quantum or hybrid algorithms can contribute meaningfully to strongly correlated chemistry. Results are compared with classical controls and feasibility gates.

### Summary of Exploratory Investigations

The quantum section uses one plot to show the best local sampled-recovery result alongside the Phase-B reference and external HCI/HI-VQE entries. The local result remains well above the classical reference and does not beat matched classical recovery.

![Best local quantum-sampled recovery compared with the Phase-B reference and external HCI/HI-VQE results](research/2fe2s/figures/quantum_best_result.png)

Several quantum and hybrid directions were investigated:

1. **Static parameterized quantum circuits:** Over 30 static circuit configurations (including Linear Unitary Coupled Cluster with Jastrow, Givens/Jastrow, and Hamiltonian walks) with classical recovery were screened. These ansatz families tended to collapse toward the mean-field Hartree–Fock state and remained >140 mHa above the full CAS limit. See the [sampling closeout report](docs/status/QUANTUM_SAMPLING_CLOSEOUT.md).
2. **Active-space core-embedding:** Feasibility of partitioning the system into an Fe-3d core and a classical ligand environment was evaluated under a zero-HQC oracle. The tested core splits and environment expansions did not capture enough correlation to reach the target hybrid threshold, stopping before spending hardware resources. Full 70-point data and analysis are recorded in the [core oracle report](research/2fe2s/CORE_ORACLE_PROGRESS.md).
3. **Residual-informed hybrid sampling (RC-HSQD):** Offline trials of compressed residual features with isolated Givens mixing layers and independent spin-stream decoding were audited. The tested v1 proposals did not outperform matched classical controls. Full audit and code forensics are detailed in the [review and recommendation](research/2fe2s/hybrid/review_2026-09-27/REVIEW_AND_RECOMMENDATION.md).
4. **Finite-time determinant-proposal dynamics:** The expanded-candidate Stage 2b panel at K_C=1000 found no energy win over residual+two-hop SCI and no fixed-budget A+C hybrid gain. The consolidated disposition is in the [2Fe–2S quantum decision record](docs/status/2FE2S_QUANTUM_DECISION_RECORD.md).

### Strategic Path Forward

Because the current classical references are stronger than the tested proposals, future work should keep 2Fe–2S as a calibration system rather than claim it requires quantum resources to solve.

Instead, the recommended roadmap:
* **Uses 2Fe–2S as a reference benchmark:** Algorithms are calibrated against the best checked classical variational states, with their residual and convergence limits stated.
* **Integrates with classical selected CI:** The quantum device is reserved solely for generating correlated determinant bitstrings when classical selection methods (e.g., ASCI/CIPSI) encounter plateauing growth.
* **Enforces preflight gates:** Requires demonstration of non-trivial classical simulation difficulty and verified advantage over classical residual-ranked proposers before deploying circuits on hardware.

---

## 2Fe–2S Research Map & Artifact Directory

* **Foundational Documentation:**
  * [Scientific overview and claim boundaries](research/2fe2s/README.md)
  * [Comprehensive review and recommendation (2026-09-27)](research/2fe2s/hybrid/review_2026-09-27/REVIEW_AND_RECOMMENDATION.md)
  * [Current status ledger](research/2fe2s/STATUS.md)
  * [Complete numerical results ledger](research/2fe2s/RESULTS.md)
  * [Reproduction guide](research/2fe2s/REPRODUCE.md)
* **Classical Reference Data & Certificates:**
  * [Phase B Davidson continuation report](results/2fe2s_davidson_issue239_reproduction/phase_B/report.md)
  * [Independent Rayleigh quotient certificate](results/2fe2s_classical_closeout/RAYLEIGH_CERTIFICATE.json)
  * [Block2 DMRG ladder guide](research/2fe2s/classical/BLOCK2_DMRG_LADDER.md)
  * [M=4000 production result](results/2fe2s_dmrg_m4000_production/production_result.json)
  * [Hamiltonian line-ending reconciliation](results/2fe2s_hamiltonian_reconciliation/README.md)
* **Quantum & Feasibility Records:**
  * [Zero-HQC core-oracle final report](research/2fe2s/CORE_ORACLE_PROGRESS.md)
  * [Stage-1 oracle summary & completed dataset](research/2fe2s/progress/2026-09-27-final/README.md)
  * [RC-HSQD v1 artifact audit](research/2fe2s/hybrid/review_2026-09-27/artifact_audit.json)
  * [Completed RC-HSQD K=1000 results](results/residual_hsqd/k1000_v1/science/README.md)
  * [Dynamics no-promotion decision record](docs/status/2FE2S_QUANTUM_DECISION_RECORD.md)
  * [Dynamics Stage 2b report](results/dynamical_sci/k1000_stage2b/REPORT.md)
  * [Sampling closeout documentation](docs/status/QUANTUM_SAMPLING_CLOSEOUT.md)
  * [Dynamical selected-CI proposal protocol v1](research/2fe2s/hybrid/DYNAMICAL_SCI_V1_PROTOCOL.md)
  * [Historical quantum sentinel plan](research/2fe2s/hybrid/QUANTUM_SENTINEL_PLAN.md)
* **Figure Generation Scripts:**
  * Curated primary figures: [`scripts/analysis/generate_2fe_primary_figures.py`](scripts/analysis/generate_2fe_primary_figures.py)
  * Core oracle progress and snapshots: [`scripts/analysis/plot_2fe2s_core_oracle_progress.py`](scripts/analysis/plot_2fe2s_core_oracle_progress.py)

---

## Other Benchmark Systems

The repository also tracks [N₂ dissociation](research/n2/) and [4Fe–4S](research/4fe4s/). Their canonical status records are maintained below:

<!-- GENERATED:HEADLINE_RESULTS:BEGIN -->
| System | Our best result (Eh) | Classical reference (Eh) | Difference (mHa) | Scientific label |
|---|---:|---:|---:|---|
| 2Fe-2S | -116.605609120429 | -116.605425000000 | -0.184120 | CERTIFIED |
| N2 3.00 A | -108.961456867634 | -108.961496200000 | 0.039332 | EXPLORATORY |
| 4Fe-4S | -327.042702321164 | -327.175000000000 | 132.297679 | VALIDATED |
<!-- GENERATED:HEADLINE_RESULTS:END -->

Canonical status data is synchronized with [`results/project_state/CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json). Broader project documentation is available in [`PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md) and [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md).
