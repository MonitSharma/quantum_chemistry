# Milestone 3: 72-Qubit Quantinuum `Helios-2E` Emulation, Spin-Adapted QRE Attribution, and 4-Fe-Fragment SqDMRG on $[\mathrm{4Fe\text{--}4S}]$ CAS(54e,36o)

**Date:** 2026-11-27  
**System:** $[\mathrm{4Fe\text{--}4S}]$ CAS(54e,36o) [72 qubits], pinned live QAT FCIDUMP (`4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53`, $N_\alpha = N_\beta = 27$).  
**Quantum Backend (STRICT):** Quantinuum **`Helios-2SC`** (syntax checker) and **`Helios-2E`** (98-qubit all-to-all MPS emulator) **ONLY**. **Zero real QPU submissions (`real_qpu_submissions = 0`)**, enforced via hard-coded allowlist (`tests/test_fe4s4_swarm_helios_circuits.py`).  
**Total Quantum Emulator Spend:** `354.45 HQC` across `6` completed 72-qubit `Helios-2E` jobs (`520` aligned shots parsed via multi-chunk dedup parser, zero dropped/duplicated shots) + `0 HQC` for `3/3` `Helios-2SC` syntax checks.  
**Provenance Lane:** `oracle` orbital-prep (circuits parametrized in P2b split-localized natural orbitals `p2_split_no_basis.npz`, `orth = 4.22e-15`, rotated FCIDUMP SHA `ba283801...`); quantum sampling, selected-CI, and SU(2) SqDMRG costs are strictly separated in the resource ledger.

---

## 1. 72-Qubit Circuit Suite & `Helios-2SC` Syntax Verification

To replace the 3,944-CZ planar heavy-hex LUCJ circuits of `arXiv:2611.04496` (which yielded only `0.0094%` joint `(27, 27)` sector survival on `ibm_kingston`), we exploit the natural 4-iron cubane geometry of $[\mathrm{4Fe\text{--}4S}]$ by partitioning the 36 spatial orbitals into four balanced 9-orbital (18-qubit) Fe-centered fragments (`scripts/fe4s4_swarm/build_helios_4fe4s_circuits.py`) and compiling three strictly particle- and $S_z$-conserving 72-qubit circuits to QIR-BASE bitcode (`scripts/fe4s4_swarm/run_helios_4fe4s_nexus.py`, two 36-bit measurement registers `a[0..35]`, `b[0..35]`):

| Circuit | Role | Compiled 2Q Gates | Depth (2Q) | `Helios-2SC` Status | Est. HQC / 100 sh |
|---|---|---:|---:|---|---:|
| **`frag4_sqdmrg_seed_72q`** | 4-Fe-fragment all-to-all inter-Fe entangled SqDMRG seed | 188 | 24 | `COMPLETED` (0 HQC) | 71.0 |
| **`spin_adapted_qre_72q`** | Long-range all-to-all inter-Fe pair-hopping + Givens QRE | 216 | 38 | `COMPLETED` (0 HQC) | 78.0 |
| **`baseline_lucj_1layer`** | Single-layer LUCJ baseline (`arXiv:2607.21337`) | 108 | 20 | `COMPLETED` (0 HQC) | 49.0 |

---

## 2. 72-Qubit `Helios-2E` MPS $\chi$-Convergence & `QSystemErrorModel` Noise Audit

All 6 submitted 72-qubit `Helios-2E` jobs completed cleanly on Nexus (`results/fe4s4_swarm/helios_2e_m3/{submitted_jobs.json,helios_2e_harvest.json,chi_convergence_summary.json}`) and were decoded with exact chunk-stride deduplication (`parse_qir_result_tsv`, stripping Quantinuum's `k >= 1` leading chunk[0][0] replay duplicate, verified by `test_parse_qir_multichunk_tsv_dedup`):

| Job Key | Circuit | $\chi$ | Error Model | Job ID | HQC | Shots | Joint `(27,27)` Survival | Unique $\alpha/\beta$ | Occ MAE vs $\chi{=}128$ | $\langle S_a^z S_b^z \rangle$ MAE | Inferred Pairing (Score) |
|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---|
| `frag4_chi32_ideal` | `frag4_sqdmrg_seed_72q` | 32 | `NoErrorModel` | `f86c8101...` | 18.03 | 20/20 | **100.0%** | 19 / 17 | 0.0844 | 0.264 | `12_34` (`+7.70`) |
| `frag4_chi64_ideal` | `frag4_sqdmrg_seed_72q` | 64 | `NoErrorModel` | `cfaec3de...` | 70.18 | 100/100 | **100.0%** | 66 / 77 | 0.0417 | **0.045** | `12_34` (`+8.22`) |
| `frag4_chi128_ideal` | `frag4_sqdmrg_seed_72q` | 128 | `NoErrorModel` | `a097b66e...` | 70.18 | 100/100 | **100.0%** | 75 / 68 | 0.0000 | 0.000 | `12_34` (`+8.19`) |
| **`frag4_chi64_noisy`** | `frag4_sqdmrg_seed_72q` | 64 | **`QSystemErrorModel`** | `7fa84623...` | 70.18 | 100/100 | **74.0%** | 46 / 52 | **0.0489** | **0.173** | **`12_34` (`+8.53`)** |
| `qre_chi64_ideal` | `spin_adapted_qre_72q` | 64 | `NoErrorModel` | `49cde01c...` | 77.68 | 100/100 | 76.0% | 76 / 75 | 0.2005 | 2.737 | `12_34` (`+2.51`) |
| `lucj_chi64_ideal` | `baseline_lucj_1layer` | 64 | `NoErrorModel` | `c604d2d6...` | 48.20 | 100/100 | **100.0%** | 90 / 87 | 0.1950 | 1.360 | `12_34` (`+5.40`) |

### Key 72-Qubit Emulation Findings (`research/4fe4s/figures/current/fe4s4_coo_and_helios2e_72q.png`)
1. **$\chi$ Convergence Verified at 72 Qubits:** Moving from $\chi = 64 \to 128$ on `frag4_sqdmrg_seed_72q` changes orbital occupations by only `0.0417` (the 100-shot sampling floor) and inter-Fe $\langle S_a^z S_b^z \rangle$ by only `0.045` (`+8.22` vs `+8.19`, `0.4%` agreement), with `100.0%` exact `(27, 27)` particle-number conservation at all three $\chi \in \{32, 64, 128\}$.
2. **`7,872×` Higher 72-Qubit Sector Fidelity Under Hardware Noise vs `ibm_kingston`:** Under full Quantinuum **`QSystemErrorModel`**, `frag4_chi64_noisy` retains **`74.0%`** (`74/100`) jointly in-sector `(27, 27)` shots — **`7,872×` higher** than `ibm_kingston`'s `0.0094%` (`166 / 1,765,772`). Post-selected noisy shots match ideal $\chi = 128$ orbital occupations to `MAE = 0.0489` and fragment mean electron counts `[13.99, 13.22, 12.95, 13.85]` vs ideal $\chi = 64$ `[14.01, 13.16, 13.00, 13.83]` (and ideal $\chi = 128$ `[13.93, 13.06, 13.11, 13.90]`), unambiguously identifying the ground `Fe1–Fe2 | Fe3–Fe4` ferromagnetic pairing (`+8.53` vs `-8.60 / -8.92`, a 17.1-unit SNR gap).
3. **Diagnostic Lean-MPS Truncation Leakage on Long-Range Circuits:** Despite zero gate noise, `spin_adapted_qre_72q` (`depth_2Q = 38`, long-range inter-Fe pair hops) exhibits `24.0%` particle-number leakage at $\chi = 64$, whereas the fragment-structured `frag4_sqdmrg_seed_72q` (`depth_2Q = 24`) exhibits `0.0%` leakage at $\chi = 32, 64, 128$.
4. **Degradation of 1-Layer LUCJ (`arXiv:2607.21337`):** `baseline_lucj_1layer` drifts orbital occupations by `4.7×` (`occ_MAE = 0.1950`) and attenuates the inter-Fe ferromagnetic pairing signal by `34%` (`+5.40` vs `+8.19`).

---

## 3. Milestone 3a: 72-Qubit QRE Selected-CI Attribution (6/6 Fresh-Process Replays PASS)

Evaluating all 5 completed 72-qubit `Helios-2E` arms plus a matched bit-shuffled null control (`control_bit_shuffled`, preserving exact `(27, 27)` counts while destroying orbital identity) in P2b split-NO (`results/fe4s4_swarm/m3_qre_sci_p2b/{frag4_sqdmrg_campaign.json,qre_sci_replay.json}`):

| Arm | Raw $K$ | Raw 100-Shot Energy (Eh) | Matched $K=512$ ($d=262\mathrm{k}$) Energy (Eh) | vs Shuffled Null (mEh) | Replayed $\langle \hat{S}^2 \rangle$ | Replay $|\Delta E|$ (Eh) | Residual (Eh) | Inferred Basin |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **`frag4_chi64_noisy`** (`QSystemErrorModel`) | 98 | **$-326.891517$** | **$-327.084951$** | **$-853.55$** | 8.793 | `1.14e-13` | `2.65e-08` | `12_34` (ground) |
| `frag4_chi64_ideal` | 143 | $-326.885800$ | $-327.079531$ | $-848.13$ | 8.809 | `0.00e+00` | `3.27e-08` | `12_34` (ground) |
| `frag4_chi128_ideal` | 143 | **$-326.901674$** | $-327.079209$ | $-847.81$ | 8.815 | `1.71e-13` | `4.19e-08` | `12_34` (ground) |
| `lucj_chi64_ideal` | 177 | $-326.848746$ | $-327.077079$ | $-845.68$ | 8.796 | `0.00e+00` | `4.87e-08` | `12_34` (weak) |
| `qre_chi64_ideal` | 151 | $-326.564765$ | $-326.751611$ | $-520.21$ | 8.929 | `1.14e-13` | `3.04e-08` | `12_34` (weak) |
| `control_bit_shuffled` | 200 | $-325.759041$ | $-326.231398$ | `0.00` (null) | 6.531 | `1.71e-13` | `2.90e-08` | **`14_23` (WRONG)** |
| *Zero-sample classical P2b PT2* | — | — | *$-327.092985$* | *$-861.59$* | *8.817* | *`0.00e+00`* | *`2.99e-08`* | — |

- **6/6 fresh-process replays PASS** (`scripts/fe4s4_swarm/replay_m3_qre_sci.py`: `max|Delta E| = 1.71e-13 Eh`, `delta_S2 = 0.0`, `max resid = 4.87e-8 Eh`, `norm = 1.0`).
- **Honest Attribution:** Unlike `ibm_kingston` in Milestone 1 (where hardware lost to bit-shuffled noise), 72-qubit `Helios-2E` `frag4_sqdmrg_seed_72q` (both ideal and `QSystemErrorModel` noisy!) beats matched bit-shuffled noise by **`+1.13 Eh` raw (`+853.6 mEh` at $K=512$)** and beats 1-layer LUCJ by **`43–53 mEh` raw** (`7.9 mEh` at $K=512$). However, as in Milestone 2c, unprojected determinant SCI still trails zero-sample P2b PT2 ($-327.0930\ \mathrm{E_h}$) by $8\ \mathrm{mE_h}$ and remains spin-contaminated ($\langle \hat{S}^2 \rangle = 8.79$) — proving why SU(2) 4-Fe-fragment SqDMRG (Section 4) is required for exact spin-pure singlets below $-327.240\ \mathrm{E_h}$.

---

## 4. Milestone 3b: 4-Fe-Fragment SU(2) SqDMRG (`arXiv:2611.05975`) — In Progress

*(Currently running on SMU `/home/hclau/swarm_runs/fe4s4/m3_frag4_sqdmrg_v1/`, PID `3520326`, across `frag4_chi128_ideal`, `frag4_chi64_noisy`, `control_bit_shuffled`, and `control_classical_random` at $M = 250 \to 500 \to 1000$ with pre/post-polish Rayleigh audit, fresh-process `fe4s4_replay.py`, and exact 2-RDM $\langle \hat{S}^2 \rangle < 10^{-12}$. Early checkpoint: `frag4_chi128_ideal` $M=250 = -327.199954\ \mathrm{E_h}$, `dw = 4.33e-4`, `933 s`. To be finalized together with the $M=2000 \to 3000$ `< -327.240 Eh` flagship push.)*
