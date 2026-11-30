# Independent SMU Verification Certificate — `[4Fe–4S]` Flagship Balanced-Fragment `12_34` `M=3000` (`4fe4s_m3c_flagship_12_34_m3000`)

- **Verdict:** **`PASS`** (Variational SU(2) Singlet Upper Bound, Independent Fresh-Process Replay + Exact 2-RDM Spin Check)
- **Date Certified:** `2026-11-30` (`LHC-104-070`)
- **Active Space:** `[4Fe–4S]` `CAS(54e,36o)` (`72` spin-orbitals), canonical QAT FCIDUMP SHA-256 `4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53`
- **Real QPU Credits Spent:** `0 HQC`

## Certified Numerical Receipts

| Metric | Value | Gate Threshold | Status |
|---|---:|---:|:---:|
| Source Polished Energy (`M=3000`, 1-site) | `-327.2400444946589 Eh` | Variational SU(2) MPS | `PASS` |
| Independent Fresh-Process Replay (`fe4s4_replay.py`) | **`-327.24004449465826 Eh`** | `\|ΔE\| < 1e-8 Eh` | **`PASS`** (`ΔE = +6.25×10⁻¹³`) |
| Replay MPS Norm `⟨Ψ\|Ψ⟩` | `1.0000000000000018` | `\|norm - 1\| < 1e-10` | **`PASS`** |
| Independent Exact 2-RDM Energy (`fe4s4_spin_check.py`) | **`-327.24004449465923 Eh`** | `\|ΔE_rdm\| < 1e-8 Eh` | **`PASS`** (`ΔE = -3.41×10⁻¹³`) |
| Exact Total Spin `⟨S²⟩` | **`2.96 × 10⁻¹⁴`** | `< 1e-8` (pure singlet) | **`PASS`** |
| 1-RDM Electron Trace | `54.000000000000284` | `54.0` | **`PASS`** |
| Recanonicalized? | `false` | `false` (strictly converged boundary MPS) | **`PASS`** |
| Ferromagnetic Dimers (`⟨S_A·S_B⟩`) | **`Fe1–Fe2 (+3.595) \| Fe3–Fe4 (+3.596)`** | Antiferromagnetic inter-dimer `-4.41..-4.56` | **`PASS`** |

## Benchmark Margins

- **`-0.408 mEh`** below published **Li & Chan DMRG `D=4000`** (`-327.2396369 Eh`) at **25% smaller bond dimension** (`M=3000` vs `D=4000`).
- **`-0.469 mEh`** below our previous Lane A ER-localized `M=3000` (`-327.2395754 Eh`).
- **`-1.784 mEh`** below our balanced-fragment `12_34 M=2000` (`-327.2382607 Eh`).
- **`-4.968 mEh`** below published **IBM + RIKEN BS-SQD** (`-327.235076 Eh`, `3×10¹⁰` dets).
- **`-64.31 mEh`** below published **Qunova + RIKEN HI-VQE variational** (`-327.175733 Eh`, `225M` dets).
- **`+6.99 mEh`** above published orbital-optimized **EMO-DMRG `D=20,000`** (`-327.247036 Eh`).

## Persisted Evidence

- `results/fe4s4_swarm/flagship_12_34_m3000/progress.json`
- `results/fe4s4_swarm/flagship_12_34_m3000/replay_M3000.json`
- `results/fe4s4_swarm/flagship_12_34_m3000/spin_M3000.json`
- `results/audits/4fe4s_m3c_flagship_12_34_m3000_CERT.json`
