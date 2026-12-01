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

## Track B — Real-Time Spin Dynamics & Dynamical Correlation Functions *(COMPLETED — Real `Helios-1` 4/4 `PASS`, `418.40 HQC`)*

- **Exact 20q ab-initio `[4Fe–4S]` quench (`scripts/track_b/exact_20q_fe4s4_spin_quench.py`):** Bipartite entropy across `Fe1–Fe2 | Fe3–Fe4` explodes `S_cut: 0.00 → 4.337 nats` (`> 4.057` static ground state), driving `M_req(ε=10⁻⁴)` from `1 → 744`.
- **Real Quantinuum `Helios-1` (`4/4` completed, `200` exact deduplicated shots/pt, `418.40` real HQC; [`bundle_a_tracks_bc_real_helios1_CERT.md`](../results/audits/bundle_a_tracks_bc_real_helios1_CERT.md)):** Exact 3-`ZZPhase` Heisenberg compilation (`0 CX, 0 SWAP`, unitary err `5.58 × 10⁻¹⁶`):
  - `t = 0.8` (`72 RZZ`): **`97.5%`** `S_z=0` survival, `MAE = 0.0297` (`49.88 HQC`)
  - `t = 1.6` (`144 RZZ`): **`89.5%`** `S_z=0` survival, **`MAE = 0.0271`** (`86.36 HQC`)
  - `t = 2.5` (`216 RZZ`): **`92.0%`** `S_z=0` survival, `MAE = 0.0437` (`122.84 HQC`)
  - `t = 4.0` (`288 RZZ`): **`88.5%`** `S_z=0` survival, `MAE = 0.0502` (`159.32 HQC`)
- **Artifacts:** `results/hardware_bundle_a_helios1/bundle_a_helios1_HARVESTED_FINAL.json`, `research/figures/track_b_real_helios1_spin_quench.png`.

---

## Track C — Early-FTQC Logical vs. Physical Qubit Chemistry on `Helios-1` *(COMPLETED — Stage 1 Kraus + Stage 2 Real `Helios-1` 12/12 `PASS`, `817.40 HQC`)*

- **Stage 1 Exact Kraus QKSD (`0 HQC`, `K=5, dt=0.75`):** Pinned QAT stretched `N₂` (`R = 2.00 Å`, `946fa3c8aff8`) `[5,7|6,8]` frontier (`-252.79 mEh` static correlation) shows break-even at `p₂* ≈ 6 × 10⁻³` and `3.47×` idealized mid-circuit QKSD suppression at `p₂ = 7.9 × 10⁻⁴`.
- **Stage 2 Real Quantinuum `Helios-1` Head-to-Head (`12/12` completed, `500` exact shots/basis, `817.40` real HQC; [`bundle_a_tracks_bc_real_helios1_CERT.md`](../results/audits/bundle_a_tracks_bc_real_helios1_CERT.md)):**
  - `m = 0` Physical `4q` (`4` 2Q gates): **`+0.78 ± 6.69 mEh`** above exact FCI (**inside `< 1.6 mEh` chemical accuracy!** `99.6%` `N=2` survival).
  - `m = 3` Logical `[[4,2,2]] × 2` (`119–120` 2Q gates): Free terminal `ZZZZ`/`XXXX`/`YYYY` stabilizer post-selection (`92.8% / 88.0% / 87.4%` survival) removes **`+58.90 mEh`** (`+92.39 → +33.49 mEh`, **`2.76×` error cut**) and gives **`3.09×` lower error per 2Q gate** (`0.262` vs `0.810 mEh/2Q`), while empirically showing that unflagged `3.53×` gate overhead ties physical `4q` (`+29.60 mEh`) until mid-circuit flag checks are added.
- **Artifacts:** `results/hardware_bundle_a_helios1/bundle_a_physics_audit.json`, `research/figures/track_c_real_helios1_422_n2.png`.
