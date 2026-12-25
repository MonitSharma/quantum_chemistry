# Audit Certificate: `4fe4s_emo_dmrg_CERT`

- **Verdict:** **PASS** (complete `M = 250, 500, 1000` ladder independently verified; **0.0 real `Helios-1` HQC**)
- **Scope:** `fe4s4_classical_emo` — `[4Fe-4S]` SU(2) bipartite-cut 2-site Givens EMO-DMRG (`0.0 HQC`, purely classical)
- **Report:** [EMO_DMRG_DIAGNOSTIC.md](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/fe4s4_swarm/emo_dmrg/EMO_DMRG_DIAGNOSTIC.md)
- **JSON Cert:** [4fe4s_emo_dmrg_CERT.json](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/audits/4fe4s_emo_dmrg_CERT.json)

## Checks Passed (`M=250` Matched-Sweep Branch)

1. **Provenance & Unitary Equivalence (`< 1e-12 Eh`):**
   - Starting `fe4s4_p2b.fcidump` SHA-256 verified locally (`ba283801...9d6f`); raw canonical SHA-256 (`4ef1d575...0e53`) and rotated FCIDUMP/basis SHAs recorded.
   - Cut-window exact unitary spot-check: `|dE| = 4.26e-14 Eh`.
   - Full-matrix invariants across all arms (vs both `p2b` and `raw`): `|dTr(h1)| <= 1.14e-13`, `|d||h1||_F| <= 2.84e-14`, `|d||g2||_F| <= 3.55e-15`, `max|deig(h1)| <= 4.62e-14`, `||U^T U - I||_inf <= 4.44e-15`.
   - Exact SU(2) singlet `<S^2> = 0.0` and `||Psi|| = 1.0` (within `1e-12`) across all arms/macros.
2. **Matched-Sweep Variational Energies & Entanglement (All Branched from Shared `base_M250`):**
   - `fixed m1`: `E_ray = -327.21689869 Eh`, `S_red_max = 1.8352`, `S_phys_max = 3.9730`, `dw = 2.10e-4`.
   - `fixed m2`: `E_ray = -327.21712221 Eh`, `S_red_max = 1.8460`, `S_phys_max = 3.9805`, `dw = 2.17e-4`.
   - **`bipartite_local m1`**: `E_ray = -327.21891060 Eh` (**`-2.012 mEh` vs `fixed m1`**, `-1.788 mEh` vs `fixed m2`), `S_red_max = 1.7603` (**`-0.0749`**), `dw = 1.85e-4` (`-11.8%`), `Fe_IPR = 0.9481`, `dimer_purity = 0.9966`, `K_cross = 0.6652` (`-5.0%`).
   - `bipartite_unconstrained m1 / m2`: `-1.926 mEh` / `-2.013 mEh`, `S_red_max` `-0.0794` / `-0.0778`, `Fe_IPR = 0.9020 / 0.8841`.
3. **Honest Trade-Off Disclosure:** Integral fill-in (`nnz(|g2|>1e-3): 1.325×` local / `1.423×` unconstrained), `3.17×` wall time, `4.32×` peak RSS (`19.82 GiB` vs `4.59 GiB`), and slight `S_phys_max` increase (`+0.0494`) are all transparently reported.
4. **Matched-Ladder `M=500` Pair Verified (`250:4, 500:6`, `seed=1`, `threads=12`, Node 3, `<S^2>=0.0`):**
   - `bipartite_local` (`d06ce497...2530`, chain-ordered): `E_sw = -327.2277272555 Eh`, `E_ray = -327.2276291502 Eh`, `S_red_max = 2.0064`, `S_phys_sum = 96.12`, `dw = 1.22e-4`, `1905.1s`, **`13.01 GiB` peak RSS**, fresh-process replay **`dE = 5.68e-14 Eh`** (`PASS`).
   - `fixed_12_34` (`ba283801...9d6f`, `order_12_34`): `E_sw = -327.2265023202 Eh`, `E_ray = -327.2263950218 Eh`, `S_red_max = 2.0673`, `S_phys_sum = 104.64`, `dw = 1.23e-4`, `1627.6s`, **`13.68 GiB` peak RSS**, fresh-process replay **`dE = 0.00e+00 Eh`** (`PASS`).
   - **Matched Deltas (`EMO - Fixed`):** **`E_ray = -1.234 mEh`**, **`E_sw = -1.225 mEh`** (`-1.097 mEh` below flagship `M=500`), **`S_red_max = -0.0609`**, **`S_phys_sum = -8.52 nats`**, **`peak RSS = -4.94%`**, wall `1.170×`.
5. **`M=1000 v2` Final Run Verified (`summary_m1000_v2.json` `578da366...0911`, `replay_verify_m1000_v2.json` `126311ca...4425`):**
   - `5/5` sweeps (`noise=0.0, thrd=1e-9`, `threads=12`, Node 3, `d06ce497...2530`): **`E_sw = -327.2341990761 Eh`**, **`E_ray = -327.2341273725 Eh`**, fresh-process replay **`dE = 5.68e-14 Eh`** (`PASS`), `<S^2> = 0.0`, `norm = 0.9999999999999998`.
   - Deltas: **`-0.802 mEh`** vs flagship `sw 5/6`, **`-0.704 mEh`** vs flagship `sw 6/6`, **`-0.631 mEh`** vs flagship `1-site`, **`-3.735 mEh`** vs historical `S1-EMO`.
   - `dw = 9.09e-5` (`-5.6%` vs flagship), `wall = 7596.7s` (`-18.9%` vs flagship), `S_red_max = 2.2671` (`S_red_mid = 2.2394`), `S_phys_max = 4.5134`, `total_fe_weight_per_center = [5.0, 5.0, 5.0, 5.0]`, `Fe_IPR = 0.9481`, `dimer_purity = 0.9966`.
   - Honest caveats: transient `peak_rss = 53.02 GiB` (`VmRSS = 49.67 GiB` vs `52.0` cap; flagship `49.05 GiB`); variational win tapers smoothly (`-2.01 -> -1.23 -> -0.80 mEh`). No unapproved `M=2000-3000` run launched.
