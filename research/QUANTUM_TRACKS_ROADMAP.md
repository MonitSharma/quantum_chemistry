# Quantum Computing Research Roadmap — Tracks A, B, and C

**Created:** 30 November 2026  
**Target Hardware:** Quantinuum `Helios-1` (98 all-to-all $^{137}\text{Ba}^+$ physical qubits; visible in Nexus alongside `Helios-1SC`, `Helios-1E`, `Helios-2E`, `Helios-2SC`)  
**Policy:** Every circuit is pre-verified on `Helios-1SC` (`0 HQC`) and `Helios-2E` emulator before any explicitly user-authorized `Helios-1` hardware submission with hard `max_cost` caps.

---

## Track A — Surgical Real Quantinuum `Helios-1` Hardware Verification *(COMPLETED — 1 Dec 2026, 2/2 `PASS`, `648.80 HQC`)*

Both circuits passed `Helios-1SC` and completed on **real 98-qubit $^{137}\text{Ba}^+$ `Helios-1` hardware** (`nexus.quantinuum.sg`, `target_region="us"`, Nexus project `qchem-track-a-helios1`, **`500` exact deduplicated shots each**; verified audit certificate: [`results/audits/track_a_real_helios1_CERT.md`](../results/audits/track_a_real_helios1_CERT.md)):

- **Saved Harvest & Verbatim Raw Archives:** `results/hardware_track_a_helios1/track_a_helios1_HARVESTED_FINAL.json` (`.tsv.gz` + deduplicated 500-shot `.npz` with SHA-256 hashes)
- **Offline Deterministic Re-Verifier:** `.venv\Scripts\python.exe scripts/hardware/harvest_track_a_helios1.py --from-archive`
- **Publication Figure:** `research/figures/track_a_real_helios1_hardware.{png,svg}`

| Track | Circuit / Qubits | Real **`Helios-1`** Job ID (Actual Cost) | Key Real-Hardware Result (`500` Exact Shots) | Status |
|---|---|---|---|---|
| **A1** | 72q `[4Fe–4S]` `frag4_sqdmrg_seed_72q` (`188` 2Q, `depth2q=24`) | **`5f665668-d0e7-480c-a24c-b08e01b357c8`** (**`330.90 HQC`**) | **`78.80%` (`394/500`)** `(27,27)` survival = **`8,383×` `ibm_kingston`** (beating even `Helios-2E`'s `74.0%`!); exact **`Fe1–Fe2 \| Fe3–Fe4`** pairing (`+8.57` vs `-8.66`, `-8.93`) | **`COMPLETED & PASS`** |
| **A2** | 40q `[2Fe–2S]` Zero-Ancilla `S+H` Y-quadrature (`228 RZZ + 3 CX`, `0` ancillas) | **`81865ee4-9afe-4f03-8151-628749019d2a`** (**`317.90 HQC`**) | **`2 Im(c_HF^* c_Dk) = +0.1180 ± 0.0208` (`5.68σ` detection vs zero!)**, `3.11×` contrast (`87/500` vs `28/500`, `72.5%` visibility), **`99.40%`** 20q core survival | **`COMPLETED & PASS`** |

### Forensic Parsing Note (Nexus Multi-Chunk Replay Audit)
Verbatim QIRResult v2.1 downloads for both `500`-shot real `Helios-1` jobs split across `2` `HEADER\tschema_id\tlabeled` chunks (`337 + 164` and `263 + 238`), with `chunk_2[0]` bitwise identical to `chunk_1[0]` (`501` raw shots). Our deterministic parser verifies bitwise equality and drops that single chunk-boundary replay duplicate to recover the exact `500` independent hardware shots.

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
