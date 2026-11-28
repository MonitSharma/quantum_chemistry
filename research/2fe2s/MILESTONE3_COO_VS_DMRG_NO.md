# Milestone 3: Core-Optimized Orbitals (COO) vs DMRG M=500 Natural Orbitals on [2Fe–2S]

## Provenance & Deployable Lane Certification

- **Lane:** `deployable` (100% Hamiltonian-only; zero oracle leakage; `real_qpu_submissions = 0`, `emulator_hqc = 0`).
- **Pinned FCIDUMP SHA-256:** `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`.
- **Baseline DMRG M=500 NO file SHA-256:** `6d7e869498d2195ab66d5a7ca9b819504cd5506f5db59fe9bd31d2ff86997b13`.
- **Method:** Spin-complete Core-Optimized Orbitals (`arXiv:2605.22977`) using exact sparse Numba 1-/2-RDM (`|E_RDM - E_CI| < 1e-10 Eh`) and exact Fréchet-pullback L-BFGS-B orbital rotation (`max FD grad err = 2.87e-7–4.89e-7 PASS`, `||U^T U - I||_max < 1e-14`), run for 5 macro-cycles at core dimension `D_core = 3,000`.
- **Stamped deployable bases (SMU `/home/hclau/swarm_runs/fe2s2/m3_coo_vs_dmrg_no/`):** All 4 COO `.npz` files carry explicit `classical-provenance/1` `provenance_json` (`oracle_used = false`).

## Headline Result

- **Winner at `D = 60,000`:** **`coo_from_dmrg_no`** at **`-116.57790281 Eh`** (`+27.706 mEh` above exact FCI `-116.60560912 Eh`), beating `dmrg_no_M500` by **`+9.575 mEh`** at matched spin-complete determinant count (`<S²> < 1e-15`, physical projected residual `< 1e-8 Eh`).

## Stage 1 & Stage 2: COO Macro-Cycle Convergence (`D_core = 3,000`)

| Cycle | Canonical -> COO `E_CI` (Eh) | Gap (mEh) | OrbOpt `ΔE` (mEh) | DMRG-NO -> COO `E_CI` (Eh) | Gap (mEh) | OrbOpt `ΔE` (mEh) |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | -116.39367608 | 211.933 | -3.752 | -116.51784677 | 87.762 | -4.908 |
| 1 | -116.39965882 | 205.950 | -1.692 | -116.52110483 | 84.504 | -1.162 |
| 2 | -116.40255123 | 203.058 | -1.030 | -116.52382714 | 81.782 | -0.353 |
| 3 | -116.40443686 | 201.172 | -0.660 | -116.52669288 | 78.916 | -0.067 |
| 4 | -116.40584417 | 199.765 | -0.556 | -116.52661390 | 78.995 | -0.016 |

## Stage 3: Matched Spin-Complete Compactness Comparison (`<S²> < 1e-15`, `res < 1e-8 Eh`)

| Orbital Basis | D=2,000 gap (mEh) | D=10,000 gap (mEh) | D=30,000 gap (mEh) | D=60,000 gap (mEh) | Final `E` (Eh) | `Δ` vs DMRG-NO (mEh) | `<S²>` | Phys Res | `det(90%)` | `det(99%)` | Orth Err |
|---|---: | ---: | ---: | ---:|---:|---:|---:|---:|---:|---:|---:|
| `coo_from_dmrg_no` | 96.007 | 58.536 | 36.073 | 27.706 | `-116.57790281` | `+9.575` | `1.5e-16` | `8.0e-09` | 924 | 12,536 | `8.9e-16` |
| `coo_from_dmrg_no_nat` | 94.442 | 57.775 | 36.190 | 28.065 | `-116.57754444` | `+9.216` | `1.8e-16` | `8.3e-09` | 892 | 12,430 | `1.1e-15` |
| `dmrg_no_M500` | 107.474 | 68.094 | 47.718 | 37.281 | `-116.56832820` | `+0.000` | `1.8e-16` | `7.8e-09` | 650 | 12,403 | `2.6e-15` |
| `coo_from_canonical` | 205.149 | 187.652 | 176.627 | 170.840 | `-116.43476895` | `-133.559` | `1.1e-17` | `8.8e-09` | 409 | 8,399 | `7.8e-16` |
| `coo_from_canonical_nat` | 199.324 | 180.890 | 169.828 | 160.197 | `-116.44541190` | `-122.916` | `8.6e-18` | `7.7e-09` | 565 | 10,155 | `2.6e-15` |
| `canonical` | 219.391 | 199.246 | 188.378 | 181.900 | `-116.42370934` | `-144.619` | `8.9e-18` | `9.5e-09` | 434 | 8,309 | `0.0e+00` |

## Resource Ledger

- **Stage 1 (`COO from Canonical`, 5 cycles, 4t NUMA 3):** `1156.3 s`
- **Stage 2 (`COO from DMRG M=500 NOs`, 5 cycles, 4t NUMA 3):** `1254.8 s`
- **Stage 3 (`6-basis compactness ladder 2k..60k`, 4t NUMA 3):** `1211.7 s`
- **Peak RSS:** `0.69 GiB` | **Provider calls / HQC:** `0`.

## Key Conclusions & Campaign Broadcast

1. **Warm-starting COO from DMRG M=500 NOs (`coo_from_dmrg_no` / `coo_from_dmrg_no_nat`) dominates every alternative by ~9.5–13.0 mEh across `D = 2,000–60,000`**, achieving >2x determinant compactness (30k COO beats 60k DMRG-NO!) while preserving exact `<S²> < 1e-15` and physical residuals `< 1e-8 Eh`.
2. **COO from Canonical alone** improves canonical orbitals by ~12 mEh at `D = 3k` but remains trapped far above DMRG-NO because 3k-det local rotations cannot escape the canonical Fe-3d delocalization basin in 5 cycles. Initializing COO from cheap deployable DMRG M=500 NOs gives the best of both worlds.
3. **Selected M4 Production Basis:** `coo_from_dmrg_no` (mirrored on SMU at `/home/hclau/swarm_runs/fe2s2/m3_coo_vs_dmrg_no/basis_coo_from_dmrg_no.npz`, stamped with `classical-provenance/1`).
