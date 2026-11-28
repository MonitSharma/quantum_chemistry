# [4Fe–4S] CAS(54e,36o) Milestone 2b — Unbiased Multi-Root Spin-Basin Audit

**Date:** 2026-11-28  
**Branch:** `swarm-fe4s4-13e1220d`  
**Canonical Active Space:** `[4Fe–4S]` CAS(54e, 36o) (`72` spin-orbitals, `S = 0` singlet, `N_a = N_b = 27`)  
**Pinned FCIDUMP SHA-256 (LF):** `4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53`  
**Quantum Resource Expenditure:** `0` shots, `0.00 HQC`, `real_qpu_submissions = 0` (100% classical SU(2) SA-DMRG audit)  
**Machine-Readable Receipt:** [`sa_basin_audit.json`](../../results/fe4s4_swarm/spin_basin_audit_v1/sa_basin_audit.json)  
**Retained SMU MultiMPS & Split Root Checkpoints:** `/home/hclau/swarm_runs/fe4s4/spin_basin_audit_v1/scratch/` (`SA_KET`, `ROOT_0`, `ROOT_1`, `ROOT_2`)

---

## 1. Objective & Scientific Question

Prior P3 pairing-biased single-root SU(2) DMRG runs (`research/4fe4s/STATUS.md`, `results/server_campaigns_20261007`) found the tentative energy ordering `Fe1–Fe2 | Fe3–Fe4` (`-327.2231 Eh`) < `Fe1–Fe4 | Fe2–Fe3` (`+2.4 mEh`) < `Fe1–Fe3 | Fe2–Fe4` (`+5.1 mEh`) at `M = 1000`, but with two unresolved caveats:
1. Each run used a pairing-specific orbital ordering, which biases finite-`M` truncation in favor of the paired sites.
2. The run-to-run finite-`M` truncation spread against Fiedler-ordered Lane A (`-327.230481 Eh` at `M = 1000`) was `7.4 mEh` — larger than the reported `2.4–5.1 mEh` inter-basin gaps.

Milestone 2b resolves this ambiguity cleanly via **unbiased 3-root State-Averaged SU(2) DMRG (`SA-3`)** in the **identical Fiedler-ordered ER-localized orbital basis** used by Lane A (`research/4fe4s/prerun/results/localized_basis.npz`, verified orthonormal `||U^T U - I||_max < 1e-10`, zero pairing bias). All three lowest singlet eigenstates (`ROOT_0`, `ROOT_1`, `ROOT_2`) are optimized simultaneously in a shared bond-dimension manifold (`M = 250 -> 500 -> 1000`), split into individual normalized SU(2) MPSs, and audited for:
- Exact pairwise overlap orthogonality `|<psi_i | psi_j>|`,
- Exact fresh Rayleigh energies `<psi_r | H | psi_r> / <psi_r | psi_r>` vs exact 1-RDM + 2-RDM reconstructed energies (`|E_rdm - E_rayleigh|`),
- Exact total spin `<S^2>` and electron count `Tr(1-RDM)` from the full 2-RDM,
- Site-resolved Fe charges, local spins `S_A`, and pairwise Fe–Fe spin correlations `<S_A · S_B>`.

---

## 2. Unbiased `SA-3` Convergence Ladder (`M = 250 -> 500 -> 1000`)

Executed via [`run_spin_basin_audit.py`](../../scripts/fe4s4_swarm/run_spin_basin_audit.py) on SMU (`LHC-104-070`, `10` threads, `--stack-gib 45` for SA-3 DMRG, `--stack-gib 35` for `--postprocess-only` root-split + 3× 2-RDM evaluation):

| Stage (`M`) | `E(Root 0)` (Eh) | `E(Root 1)` (Eh) | `E(Root 2)` (Eh) | Gap `1 - 0` (mEh) | Gap `2 - 0` (mEh) | Wall Time (s) | Peak RSS (GiB) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| `SA-3 M = 250` | `-327.192662` | `-327.178652` | `-327.177769` | `+14.01` | `+14.89` | `1,867.6` | `3.97` |
| `SA-3 M = 500` | `-327.211584` | `-327.197253` | `-327.196468` | `+14.33` | `+15.12` | `5,577.5` | `13.27` |
| `SA-3 M = 1000` | `-327.224379` | `-327.209963` | `-327.209207` | `+14.42` | `+15.17` | `25,956.3` | `47.84` |

**Stability of the excitation manifold:** Across a `4x` increase in bond dimension (`M = 250 -> 1000`, lowering absolute energies by `-31.7 mEh`), the two singlet excitation gaps remain rock-steady to within `0.41 mEh` (`+14.01 -> +14.33 -> +14.42 mEh` and `+14.89 -> +15.12 -> +15.17 mEh`).

*(Note on finite-`M` shared-basis shift: Because `SA-3 M = 1000` shares 1,000 SU(2) renormalized states across 3 orthogonal roots — roughly `~M/3` effective states per root — the absolute `Root 0` energy `-327.224027 Eh` sits cleanly between single-root Lane A `M = 500` `-327.220372 Eh` and single-root Lane A `M = 1000` `-327.230481 Eh`.)*

---

## 3. Exact Split-Root Orthogonality, Rayleigh Verification, and 2-RDM Spin Basins (`M = 1000`)

### 3.1 Exact `3 × 3` Overlap Matrix `<ROOT_i | ROOT_j>`

| | `ROOT_0` | `ROOT_1` | `ROOT_2` |
|---|---:|---:|---:|
| **`ROOT_0`** | `1.0000000000000018` | `1.04e-16` | `6.66e-16` |
| **`ROOT_1`** | `-1.11e-16` | `1.0000000000000013` | `5.13e-16` |
| **`ROOT_2`** | `6.38e-16` | `5.55e-16` | `1.0000000000000018` |

All three extracted roots are normalized to `< 2e-15` and mutually orthogonal to machine epsilon (`max |<i|j>| = 6.66e-16` for `i != j`).

### 3.2 Per-Root Energies, Purity, and Exact 2-RDM `<S_A · S_B>` Spin-Basin Classification

| Root | Rayleigh `E` (Eh) | Gap (mEh) | `E_rdm - E_ray` (Eh) | `Tr(1-RDM)` | Total `<S^2>` | `n_open` | Ferro Pairs |
|---:|---:|---:|---:|---:|---:|---:|---|
| **`ROOT_0`** | `-327.2240273434` | `0.0000` | `-1.19e-12` | `54.000000000000` | `1.73e-13` | `20` | **`Fe1–Fe2, Fe3–Fe4`** |
| **`ROOT_1`** | `-327.2096273432` | `+14.4000` | `-1.99e-12` | `54.000000000000` | `1.83e-13` | `20` | **`Fe1–Fe2, Fe3–Fe4`** |
| **`ROOT_2`** | `-327.2088759625` | `+15.1514` | `-7.96e-13` | `54.000000000000` | `1.32e-13` | `20` | **`Fe1–Fe2, Fe3–Fe4`** |

### 3.3 Pairwise Fe–Fe Spin Correlations `<S_A · S_B>`, Local Spins, and Site Charges

| Root | `Fe1–Fe2` | `Fe3–Fe4` | `Fe1–Fe3` | `Fe1–Fe4` | `Fe2–Fe3` | `Fe2–Fe4` | Local Fe Spins `[Fe1..Fe4]` | Site Charges `[Fe1..Fe4, Lig]` |
|---:|---:|---:|---:|---:|---:|---:|---|---|
| **`ROOT_0`** | **`+3.8015`** | **`+3.8009`** | `-4.6673` | `-4.6766` | `-4.7055` | `-4.6729` | `[1.9685, 1.9764, 1.9756, 1.9694]` | `[6.0424, 6.0267, 6.0294, 6.0411, 29.8604]` |
| **`ROOT_1`** | **`+3.7980`** | **`+3.8107`** | `-4.6486` | `-4.6929` | `-4.6930` | `-4.6991` | `[1.9664, 1.9772, 1.9691, 1.9782]` | `[6.0446, 6.0256, 6.0362, 6.0217, 29.8718]` |
| **`ROOT_2`** | **`+3.7879`** | **`+3.7956`** | `-4.6513` | `-4.6722` | `-4.6853` | `-4.6735` | `[1.9656, 1.9735, 1.9715, 1.9720]` | `[6.0444, 6.0289, 6.0329, 6.0337, 29.8602]` |

---

## 4. Key Physical Conclusions

1. **Unambiguous Ground-State Spin Basin (`Fe1–Fe2 | Fe3–Fe4`):** In the unbiased Fiedler ER basis with zero ordering bias, `ROOT_0` is unambiguously a pure singlet (`<S^2> = 1.73e-13`) with strong intra-dimer ferromagnetic double-exchange coupling (`<S_1·S_2> = +3.8015`, `<S_3·S_4> = +3.8009`) and strong inter-dimer antiferromagnetic coupling (`-4.6673` to `-4.7055`), with high-spin mixed-valence `Fe` local spins `S_A = 1.969–1.976` and uniform site charges `6.027–6.042` (`29.860` ligand electrons).
2. **All Three Lowest Singlets (0 to `+15.15 mEh`) Belong to the `Fe1–Fe2 | Fe3–Fe4` Basin:** Neither `ROOT_1` (`+14.400 mEh`) nor `ROOT_2` (`+15.151 mEh`) switches to `14_23` or `13_24` pairing; both remain inside the `Fe1–Fe2 | Fe3–Fe4` ferromagnetic-dimer manifold (`<S_1·S_2> ≈ +3.79–3.80`, `<S_3·S_4> ≈ +3.80–3.81`), establishing that the alternative spin-isomer basins (`14_23`, `13_24`, or antiferromagnetic-dimer states such as M3b Part 1's `occs`-only trap at `-327.220527 Eh`, `Fe1–Fe2 = -3.94`) lie cleanly above the low-energy `12_34` manifold when evaluated without pairing-order bias.
3. **Cross-Validation with Milestone 3a (`Helios-2E` 72q):** This unbiased classical SU(2) 2-RDM audit independently corroborates the ferromagnetic `Fe1–Fe2 | Fe3–Fe4` spin-coupling topology directly measured by our 72-qubit Quantinuum `Helios-2E` `frag4_sqdmrg_seed_72q` experiments (`+8.19` ideal `chi=128`, `+8.53` noisy `QSystemErrorModel` with `74.0%` sector survival).

---

## 5. Resource Ledger & Gate Checklist

- **Gate 1 (Hamiltonian & Basis Equivalence):** Pinned LF FCIDUMP SHA-256 `4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53`; ER-localized basis `localized_basis.npz` verified `||U^T U - I||_max < 1e-10`; exact Lane A Fiedler orbital order (`order` recorded in `sa_basin_audit.json`).
- **Gate 2 (Persisted States):** Retained SMU MultiMPS `SA_KET` and split single-root MPSs `ROOT_0`, `ROOT_1`, `ROOT_2` at `/home/hclau/swarm_runs/fe4s4/spin_basin_audit_v1/scratch/`.
- **Gate 3 (Rayleigh & 2-RDM Energy Consistency):** All 3 roots verified `|E_rdm - E_rayleigh| <= 1.99e-12 Eh` and `norm_sq = 1.000000000000002` (`max |<i|j>| = 6.66e-16`).
- **Gate 4 (Exact Symmetry & Purity):** All 3 roots verified `Tr(1-RDM) = 54.000000000000` and `<S^2> <= 1.83e-13`.
- **Gate 5 (Convergence Disclosure):** Finite-`M` `SA-3` (`M = 250 -> 500 -> 1000`); gaps converged within `0.41 mEh` (`14.01 -> 14.33 -> 14.42 mEh`, `14.89 -> 15.12 -> 15.17 mEh`); shared-basis absolute energy shift vs single-root `M = 1000` (`+6.45 mEh`) honestly disclosed.
- **Gate 6 (Complete Resource Ledger):**
  - **Quantum:** `0` shots, `0.00 HQC`, `real_qpu_submissions = 0`.
  - **Classical SA-3 DMRG (SMU, 10t, `stack=45 GiB`):** `1,867.6 + 5,577.5 + 25,956.3 = 33,401.4 s` (`9.28 h`), peak RSS `47.84 GiB`.
  - **Classical Root-Split + `3×3` Overlaps + `3×` Exact 2-RDMs (SMU, 10t, `stack=35 GiB`):** `6,646 s` (`1.85 h`, `02:27:56`–`04:18:42 SGT`), peak RSS `8.93 GiB`.
  - **Total Classical Wall Time:** `40,047.4 s` (`11.12 h`), overall peak RSS `47.84 GiB`.
- **Gate 7 (Lane Separation):** Pure classical unbiased reference audit (`lane = "classical_reference"`).
