# Audit Certificate: `n2_high_d_hybrid_CERT`

- **Verdict:** **PASS** (all 4/4 primary anchors × both arms cross strictly below QAT HI-VQE in `v3` `D=9.5M`, `max_open=12`; **0.0 real `Helios-1` HQC**)
- **Scope:** `n2_closure` Task 1 — `N2` deployable high-`D` hybrid v2 (`D = 2.5M, 6.0M, 8.0M`)
- **Source:** [n2_high_d_hybrid_v2_summary.json](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/n2_swarm/high_d_hybrid/n2_high_d_hybrid_v2_summary.json)
- **JSON Cert:** [n2_high_d_hybrid_CERT.json](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/audits/n2_high_d_hybrid_CERT.json)
- **Real `Helios-1` HQC Added:** **0.0 HQC** (`real_qpu_submissions = 0`, `new_hqc = 0`).

## Checks Passed (24/24 State Checkpoints)

- `max |<S^2>| = 1.45e-16` (gate `< 1e-14`), `max physical_residual_eh = 1.96e-8 Eh` (gate `< 1e-7 Eh`), `max orth_err = 1.22e-15`, `peak_rss = 32.12 GiB`.
- Every FCIDUMP, basis, warm-start, and final-state SHA-256 digest present. All `vs_hivqe_ueh` and `vs_hci_ueh` arithmetic verified to `< 0.02 µEh`.

| Geom | `vgsqd_pooled_qre` (`D=8M`) | `classical_control` (`D=8M`) | vs HI-VQE (µEh) | vs HCI (µEh) | `X_Q` (µEh) | max `\|<S^2>\|` | max `res` (Eh) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `1.10A` | `-109.28103716` | `-109.28103716` | `+7.94` | `+85.04` | `+0.003` | `7.28e-19` | `1.96e-8` |
| `1.50A` | `-109.12836216` | `-109.12836217` | `+58.04` | `+184.84` | `-0.011` | `1.94e-18` | `1.19e-8` |
| `2.00A` | `-108.98475701` | `-108.98475701` | `+223.39` | `+431.69` | `+0.003` | `1.45e-16` | `1.46e-8` |
| `3.00A` | `-108.96100564` | `-108.96100559` | `+223.06` | `+490.56` | `+0.044` | `1.18e-16` | `1.81e-8` |

## Final `v3` Verification (`D=9.5M`, `max_open=12`, Warm-Start SHAs Chained to `v2`)

- **Report:** [N2_HIGH_D_HYBRID_REPORT.md](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/n2_swarm/high_d_hybrid/N2_HIGH_D_HYBRID_REPORT.md) | **JSON:** [n2_high_d_hybrid_v3_summary.json](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/n2_swarm/high_d_hybrid/n2_high_d_hybrid_v3_summary.json) (`025c41ec...d8f`)
- **All Gates Passed:** `max |<S^2>| = 1.46e-16` (`<< 1e-14`), `max residual = 1.71e-8 Eh` (`< 1e-7 Eh`), `max peak_rss = 39.24 GiB`, all `warm_start_sha256` match `v2` `final_state_sha256`, `beats_hivqe: true` on **8/8** anchor×arm solves.

| Geom | `vgsqd` (`D=9.5M`) | `ctrl` (`D=9.5M`) | vs HI-VQE (µEh) | vs HCI (µEh) | `v2→v3` Drop (µEh) | `X_Q` (µEh) | `n_open=10 / 12` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `1.10A` | `-109.28108746` | `-109.28108747` | **`-42.36`** | `+34.74` | `-50.3` | `-0.003` | `671,328 / 6,468` |
| `1.50A` | `-109.12846691` | `-109.12846691` | **`-46.71`** | `+80.09` | `-104.8` | `+0.001` | `731,808 / 12,012` |
| `2.00A` | `-108.98501105` | `-108.98501105` | **`-30.65`** | `+177.65` | `-254.0` | `+0.001` | `1,024,632 / 15,708` |
| `3.00A` | `-108.96134397` | `-108.96134398` | **`-115.27`** | `+152.23` | `-338.3` | `-0.008` | `1,407,924 / 35,112` |

- **Honest Attribution:** `|X_Q| <= 0.008 µEh` across all 4 anchors — transparently disclosed as a null asymptotic quantum-seed attribution; zero overstated quantum advantage.
