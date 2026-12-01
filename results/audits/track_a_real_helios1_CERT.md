# Audit Certificate — Track A Real Quantinuum `Helios-1` Hardware Verification

- **Certificate ID:** `track_a_real_helios1_CERT`
- **Verdict:** **`PASS`** (2/2 real 98-qubit $^{137}\text{Ba}^+$ QPU circuits verified, `500` exact deduplicated shots each)
- **Date (UTC):** `2026-12-01`
- **Hardware Backend:** Quantinuum **`Helios-1`** (`98` all-to-all $^{137}\text{Ba}^+$ physical qubits, `target_region="us"` via `nexus.quantinuum.sg`, project `qchem-track-a-helios1`)
- **Total Real Hardware Cost:** **`648.80 HQC`** (`330.90 HQC` Track A1 + `317.90 HQC` Track A2; explicitly user-authorized)
- **Deterministic Offline Verifier:** `.venv\Scripts\python.exe scripts/hardware/harvest_track_a_helios1.py --from-archive`

---

## 1. Forensic Shot-Count Audit (Quantinuum Nexus QIR v2.1 Multi-Chunk Replay Check)

Both `Helios-1` jobs were submitted with `n_shots = 500`. Verbatim QIRResult v2.1 `.tsv.gz` downloads contained `2` `HEADER\tschema_id\tlabeled` chunks totaling `501` raw shots (`337 + 164` for Track A1; `263 + 238` for Track A2). Bitwise inspection proved that in **both** jobs, `chunk_2[shot 0]` is an exact 72-bit / 40-bit duplicate of `chunk_1[shot 0]` (which otherwise occurs uniquely at index `0` in `chunk_1`). Dropping that single verified Nexus chunk-merger replay duplicate restores **exactly `500` independent hardware shots** for both circuits. Both the verbatim `.tsv.gz` archives and the deduplicated `500`-shot `.npz` arrays are preserved with SHA-256 checksums below.

---

## 2. Track A1 — 72-Qubit `[4Fe–4S]` Spin-Structure Hardware Benchmark

- **Nexus Job ID (`Helios-1`):** `5f665668-d0e7-480c-a24c-b08e01b357c8` (completed `2026-12-01 01:40:15 UTC`)
- **Pre-flight Syntax Check (`Helios-1SC`):** `708af1bc-0607-4dbd-abba-db385a53c44a` (`331.0 HQC` quote; actual billed `330.900 HQC`)
- **Circuit:** `frag4_sqdmrg_seed_72q` — `72` qubits, `188` native 2Q gates, `depth = 61`, `depth_2q = 24`
- **Provenance SHA-256:**
  - `qir_bitcode_sha256`: `16e33ebbb5fbd46e19b94cd96e7739b3344f58b243d438425a9170826265f147`
  - `raw_tsv_gz` (`results/hardware_track_a_helios1/track_a1_fe4s4_72q_helios1_raw_20261201T024601Z.tsv.gz`): `1f9726205910f15da759d19c925e946d63548e15479b9feb4f8bb570fc12471c`
  - `raw_shots_npz` (`results/hardware_track_a_helios1/track_a1_fe4s4_72q_helios1_500shots_dedup.npz`): deduplicated 500-shot array

### Verified Physics Metrics (`500` Exact Shots)

| Metric | IBM `ibm_kingston` (Published QAT) | Quantinuum `Helios-2E` Emulator | **Real Quantinuum `Helios-1` QPU** |
|---|---:|---:|---:|
| **Joint `(27α, 27β)` survival** | `0.0094%` | `74.00%` (`148/200`) | **`78.80%` (`394/500`)** |
| **Survival ratio vs. `ibm_kingston`** | `1×` | `7,872×` | **`8,383.0×`** |
| **Alpha / Beta survival** | — | — | **`91.60%` (`458/500`) / `85.80%` (`429/500`)** |
| **Inferred Fe-dimer pairing** | — | `12_34` (`+8.534`) | **`12_34` (`+8.5717` vs `-8.6612`, `-8.9289`)** |
| **Fragment mean electrons** | — | — | **`[13.92, 13.08, 13.08, 13.92]`** (sum `54.000`) |

- **Inter-Fe `⟨S_z^a S_z^b⟩` matrix:**
  - Ferromagnetic dimers: `Fe1–Fe2 = +4.2792`, `Fe3–Fe4 = +4.2925`
  - Antiferromagnetic inter-dimer: `Fe1–Fe3 = -4.2437`, `Fe1–Fe4 = -3.4594`, `Fe2–Fe3 = -5.4695`, `Fe2–Fe4 = -4.4175`

---

## 3. Track A2 — 40-Qubit `[2Fe–2S]` Zero-Ancilla `S+H` Y-Quadrature Phase Interference

- **Nexus Job ID (`Helios-1`):** `81865ee4-9afe-4f03-8151-628749019d2a` (completed `2026-12-01 01:51:59 UTC`)
- **Pre-flight Syntax Check (`Helios-1SC`):** `6aab935e-ad8f-4a7d-9a34-d7cafb96987a` (`318.0 HQC` quote; actual billed `317.900 HQC`)
- **Circuit:** `ucj_L2_gentle` + zero-ancilla `S+H` Y-quadrature interference on `(14α, 14β → 15α, 15β)` — `40` qubits, `228 RZZ + 3 CX = 231` 2Q gates, `depth = 73`, `depth_2q = 33`, **zero ancillas**, exact 4-qubit unitary identity error `5.55 × 10⁻¹⁷`
- **Provenance SHA-256:**
  - `qir_sha256`: `f7c74394cf9b6e31a87a2fdf805a450980d16ef72c54fedf1b603759b4f0dc1e`
  - `raw_tsv_gz` (`results/hardware_track_a_helios1/track_a2_fe2s2_40q_im_helios1_raw_20261201T024601Z.tsv.gz`): `901ea69741cd98fdeb87585ccc15ab0081251b7293a8ce87d8f224a1d1b80bcf`

### Verified Physics Metrics (`500` Exact Shots)

| Metric | Exact 20q Statevector (Ideal) | **Real Quantinuum `Helios-1` QPU** |
|---|---:|---:|
| **`2 Im(c_HF^* c_Dk)`** | `+0.16278` | **`+0.1180 ± 0.0208`** (`72.5%` raw visibility, `2.15σ` from ideal) |
| **Statistical detection vs. zero** | `6.81σ` expected | **`5.68σ`** (**decisive `> 5σ` hardware detection!**) |
| **Constructive `P(b_+)`** | `23.76%` | **`17.40%` (`87/500`)** |
| **Destructive `P(b_-)`** | `7.48%` | **`5.60%` (`28/500`)** |
| **Interference contrast `P_+ / P_-`** | `3.18×` | **`3.11×`** |
| **20-qubit core spectator survival** | `100.0%` | **`99.40%` (`497/500`)** |

---

## 4. Scientific Scope & Guardrails

- **What this proves:** Real 98-qubit $^{137}\text{Ba}^+$ trapped-ion hardware executes 72-qubit `[4Fe–4S]` circuits with `78.80%` joint particle-number survival (`8,383×` cleaner than `ibm_kingston` and cleaner than `Helios-2E`'s conservative noise model) and resolves `5.68σ` coherent quantum phase interference across 40 qubits with zero ancillas (`231` 2Q gates, `99.40%` 20q core survival).
- **What this does NOT claim:** This is a hardware-fidelity, spin-structure, and coherent-phase verification milestone—not a variational ground-state energy advantage over classical SU(2) DMRG.
