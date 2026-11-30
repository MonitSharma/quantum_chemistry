# Quantum Computing Research Roadmap — Tracks A, B, and C

**Created:** 30 November 2026  
**Target Hardware:** Quantinuum `Helios-1` (98 all-to-all $^{137}\text{Ba}^+$ physical qubits; visible in Nexus alongside `Helios-1SC`, `Helios-1E`, `Helios-2E`, `Helios-2SC`)  
**Policy:** Every circuit is pre-verified on `Helios-1SC` (`0 HQC`) and `Helios-2E` emulator before any explicitly user-authorized `Helios-1` hardware submission with hard `max_cost` caps.

---

## Track A — Immediate Surgical `Helios-1` Hardware Validation *(Submitted & Queued — 30 Nov 2026)*

Two hardware experiments submitted via `nexus.quantinuum.sg` (`target_region="us"`, Nexus project `qchem-track-a-helios1`), both verified `COMPLETED` on `Helios-1SC` prior to queuing on real **`Helios-1`** (`98` $^{137}\text{Ba}^+$ qubits):

- **Saved Job Ledger:** `results/hardware_track_a_helios1/latest_submitted_jobs.json`
- **Harvester Command:** `.venv\Scripts\python.exe scripts/hardware/harvest_track_a_helios1.py`

| Track | Circuit / Qubits | `Helios-1SC` Job ID & Quote | Real **`Helios-1`** Job ID (`max_cost`) | Status |
|---|---|---|---|---|
| **A1** | 72q `[4Fe–4S]` `frag4_sqdmrg_seed_72q` (`188` 2Q, `qir_sha=16e33ebbb5fb`) | `708af1bc-0607-4dbd-abba-db385a53c44a` (**`331.0 HQC`**, `500` sh) | **`5f665668-d0e7-480c-a24c-b08e01b357c8`** (`420 HQC`) | `QUEUED` |
| **A2** | 40q `[2Fe–2S]` Zero-Ancilla `S+H` Y-quadrature (`228 RZZ + 3 CX`, `qir_sha=f7c74394cf9b`) | `6aab935e-ad8f-4a7d-9a34-d7cafb96987a` (**`318.0 HQC`**, `500` sh) | **`81865ee4-9afe-4f03-8151-628749019d2a`** (`400 HQC`) | `QUEUED` |

### Track A1: 72-Qubit `[4Fe–4S]` Spin-Structure Hardware Benchmark (`frag4_sqdmrg_seed_72q`)
- **System:** `[4Fe–4S]` `CAS(54e,36o)` (72 qubits, P2b split-localized NOs, 4 balanced 18-qubit Fe+S fragments).
- **Emulator baseline (`4fe4s_m3a_helios2e_72q_CERT.md`):** `74.0%` `(27,27)` particle-number survival (`7,872×` cleaner than `ibm_kingston`'s `0.0094%`), clean `Fe1–Fe2 | Fe3–Fe4` recovery (`+8.534`), `-853.6 mEh` below bit-shuffled noise at `K=512`.
- **Measured HQC rate:** `70.18 HQC` per `100` shots (~`210 HQC` for `300` shots; ~`350 HQC` for `500` shots).
- **Scientific deliverable:** Direct trapped-ion vs. superconducting 72-qubit hardware fidelity & antiferromagnetic spin-basin readout on the canonical `[4Fe–4S]` cubane.

### Track A2: 40-Qubit `[2Fe–2S]` Zero-Ancilla Phase-Interference Estimator (`m4_part_b1`)
- **System:** `[2Fe–2S]` `CAS(30e,20o)` (40 qubits, `228 RZZ + 3 CX + 1 H`, **zero ancillas**, exact unitary identity error `5.55 × 10⁻¹⁷`).
- **Pre-hardware upgrade:** Select the dominant double excitation $D_k$ in `ucj_L2_gentle` with **maximum `|2 Re(c_HF^* c_Dk)|`** (verified classically + on `Helios-2E` first) so `300–500` real `Helios-1` shots resolve a **`> 5σ` statistically significant quantum phase sign** (rather than a near-zero cross term).
- **Measured HQC rate:** `98.87 HQC` per `150` shots (~`198 HQC` for `300` shots; ~`330 HQC` for `500` shots).
- **Scientific deliverable:** First 40-qubit zero-ancilla coherent phase-interference cross-term measurement on `Helios-1`, demonstrating genuine amplitude/phase access beyond `|c_i|²` bitstring histograms.

---

## Track B — Real-Time Spin Dynamics & Dynamical Correlation Functions *(Stage 1 & 2 Completed — 4/4 `Helios-2E`, 0 Real QPU)*

- **Exact 20q ab-initio `[4Fe–4S]` quench (`scripts/track_b/exact_20q_fe4s4_spin_quench.py`):** Bipartite entropy across `Fe1–Fe2 | Fe3–Fe4` explodes `S_cut: 0.00 → 4.337 nats` (`> 4.057` static ground state), driving `M_req(ε=10⁻⁴)` from `1 → 744`.
- **4/4 Noisy `Helios-2E` (`QSystemErrorModel`, `chi=256`, `200` shots/pt, `418.40` emulator HQC, `0` real QPU):** Exact 3-`ZZPhase` Heisenberg compilation (`0 CX, 0 SWAP`, unitary err `5.58 × 10⁻¹⁶`):
  - `t = 0.8` (`72 RZZ`): `96.0%` `S_z=0` survival, `MAE = 0.0181` (`49.88 HQC`)
  - `t = 1.6` (`144 RZZ`): `94.5%` `S_z=0` survival, `MAE = 0.0592` (`86.36 HQC`)
  - `t = 2.5` (`216 RZZ`): `93.5%` `S_z=0` survival, `MAE = 0.0382` (`122.84 HQC`)
  - `t = 4.0` (`288 RZZ`): `88.6%` `S_z=0` survival, `MAE = 0.0481` (`159.32 HQC`)
- **Artifacts:** `results/track_b_spin_dynamics/track_b_helios2e_harvested_summary.json`, `research/figures/track_b_fe4s4_spin_quench_dynamics.png`.

---

## Track C — Early-FTQC Logical vs. Physical Qubit Chemistry on `Helios-1` *(Stage 1 Completed — Exact Kraus, 0 HQC)*

- **Pinned QAT stretched `N₂` (`R = 2.00 Å`, `946fa3c8aff8`):** 4-orbital strongly correlated core `[5,7|6,8]` (`-252.79 mEh` static correlation, `|⟨HF|FCI⟩|² = 0.4444`); exact `[[4,2,2]] × 2` logical Hamiltonian verified to `5.68 × 10⁻¹⁴ Eh`.
- **Exact Kraus QKSD (`K=5, dt=0.75`) crossover:** Break-even at `p₂* ≈ 6 × 10⁻³`; at `Helios-1`'s `p₂ = 7.9 × 10⁻⁴`, `[[4,2,2]]` error detection achieves **`3.47×`** error reduction (`58.34 → 16.80 mEh`, `53.2%` survival), growing to **`6.63×`** (`28.98 → 4.37 mEh`, `85.0%` survival) at `p₂ = 2 × 10⁻⁴`.
- **Artifacts:** `results/track_c_logical_n2/track_c_n2_422_stage1_summary.json`, `research/figures/track_c_n2_logical_422_crossover.png`.
