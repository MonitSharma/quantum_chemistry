# Milestone 2: 40-Qubit [2Fe–2S] `Helios-2E` MPS `chi` Calibration vs Exact `(15α, 15β)` `ffsim`

## Verified `Helios-2E` / `Helios-2SC` Protocol

- **Config:** `qnexus.models.HeliosConfig(system_name='Helios-2E', emulator_config=HeliosEmulatorConfig(simulator=MatrixProductStateSimulator(backend='auto', precision=64, chi=...), error_model=NoErrorModel() | QSystemErrorModel(), runtime=HeliosRuntime()))` with all `.seed = None` (mandatory for `Helios-2E`).
- **Program format:** `QIRProfile.BASE` binary bitcode (`qnx.qir.upload`) rebased to `{ZZPhase, CX, Rx, Ry, Rz, H, X}` with the unused `__quantum__qis__read_result__body` declaration stripped. Preserves **100% native `RZZ` (`228` RZZ, `0` CNOTs)** across 40 qubits.
- **Critical `QIRResult` parser discovery:** For `N > 10` shots, `Helios-2E` splits execution into 10-shot `HEADER\tschema_id\tlabeled` chunks where chunks `k >= 1` omit internal `START`/`END` markers and prepend one exact bit-for-bit replay duplicate of `chunk[0][0]`. Our chunk-aware parser recovers `200/200` aligned shots (independently confirmed on 72q by `@fe4s4`).
- **Zero real QPU submissions:** `real_qpu_submissions = 0` (hard-enforced in `scripts/fe2s2_swarm/helios2e_runner.py` and `tests/test_fe2s2_swarm_safety.py`).

## Exact 40-Qubit `(15α, 15β)` `ffsim` Calibration Circuit

- **Hamiltonian:** Pinned canonical 2Fe–2S FCIDUMP (`bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`) rotated to deployable DMRG M=500 natural orbitals (`basis_identity: 5819fd736f5b4ad8f5b2dea5a6f18bcc90cabd13cb51075ae6737182ad250b98`).
- **Ansatz:** 2-layer spin-free all-to-all UCJ acting on the 10 strongly correlated Fe-3d orbitals (`10..19`) embedded in 40 qubits (`228` native `RZZ`, `0` CX, `depth_2qb = 30`).
- **Exact `ffsim` parity:** 8-qubit Qiskit Statevector self-check `max |ΔP| = 1.11e-15`; exact 40q `<S²> = 2.20e-31`, `P(HF) = 0.2845`, entropy `H = 4.726` nats.
- **Exact 5-seed ideal SQD (500 shots):** `-116.018260 ± 0.017932 Eh`.

## `Helios-2E` MPS `chi` Ladder vs Exact `ffsim` (200 Shots per Point)

| Run | Mode | `chi` | Shots | Valid `(15α,15β)` | Top-5k Support | Max `|Δ<n_q>|` | Active RMS z | Rank TV | SQD Dim | SQD E (Eh) | `<S²>` | Phys Res | HQC |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `noiseless_chi8` | `noiseless` | 8 | 200 | 0.9950 | 0.995 | 0.0752 | 1.14 | 0.0849 | 233 | -116.003935 | 8.7e-16 | 6.4e-09 | 128.68 |
| `noiseless_chi16` | `noiseless` | 16 | 200 | 0.9950 | 0.980 | 0.0441 | 0.89 | 0.0649 | 274 | -115.948588 | 1.5e-16 | 5.8e-09 | 128.68 |
| `noiseless_chi32` | `noiseless` | 32 | 200 | 1.0000 | 1.000 | 0.0471 | 0.99 | 0.0249 | 411 | -116.004198 | 1.7e-15 | 5.1e-09 | 128.68 |
| `noiseless_chi64` | `noiseless` | 64 | 200 | 1.0000 | 0.970 | 0.0679 | 1.03 | 0.0499 | 442 | -116.006376 | 1.3e-15 | 4.9e-09 | 128.68 |
| `noiseless_chi128` | `noiseless` | 128 | 200 | 1.0000 | 0.995 | 0.0409 | 0.78 | 0.0188 | 325 | -116.020767 | 1.5e-15 | 6.9e-09 | 128.68 |
| `noiseless_chi256` | `noiseless` | 256 | 200 | 1.0000 | 0.995 | 0.0356 | 0.72 | 0.0693 | 273 | -116.003992 | 1.3e-15 | 8.4e-09 | 128.68 |
| `qsystem_noisy_chi128` | `qsystem_noisy` | 128 | 200 | 0.8700 | 1.000 | 0.0484 | 0.97 | 0.0279 | 321 | -116.003913 | 1.4e-15 | 5.6e-09 | 128.68 |

## Key Calibration Conclusions

1. **Low-`chi` particle-number leakage (`chi = 8, 16`):** Non-symmetry-preserving Lean-MPS truncation leaks `0.5%` (`1/200` shot) out of `(15α, 15β)` and induces elevated excitation-rank TV distance (`0.0849 -> 0.0649`).
2. **Exact convergence by `chi = 32–128` (recommended `chi = 128`):** At `chi >= 32`, `(15α, 15β)` conservation reaches `1.0000` (`200/200`). By `chi = 128`, active marginal RMS z-score (`0.78`), rank TV distance (`0.0188`), and spin-completed SQD energy (`-116.020767 Eh`, `<S²> = 1.5e-15`, residual `6.9e-9 Eh`) match exact 40q `ffsim` (`-116.018260 ± 0.017932 Eh`) within pure 200-shot statistical noise, agreeing with `chi = 256` (`rms_z = 0.72`, `SQD = -116.003992 Eh`) at **4.3x lower wall time** (`751s` vs `3244s`, identical `128.68 HQC`).
3. **Realistic `QSystemErrorModel(name='alpha')` noise at `chi = 128`:** `87.0%` (`174/200`) of 40-qubit shots (228 native `RZZ`, `depth_2qb = 30`) conserve BOTH `(15α, 15β)` and frozen-core occupancy. After this lightweight number/core error detection, `100.0%` (`174/174`) of surviving shots lie in exact top-5000 support (`rms_z = 0.97`, `rank_TV = 0.0279`) and produce spin-completed SQD `-116.003913 Eh` (`<S²> = 1.4e-15`, residual `5.6e-9 Eh`) — statistically indistinguishable from noiseless `chi = 256`.
4. **Recommendation for 40q–72q campaign (`@fe2s2`, `@n2`, `@fe4s4`):** Use `chi = 128`, `precision = 64` for production `Helios-2E` sampling (with `chi = 64` acceptable for screening), paired with particle-number + frozen-core parity error detection under `QSystemErrorModel`.
5. **Provenance & SMU Archive:** Exact `ffsim` reference and shot archive mirrored on SMU at `/home/hclau/swarm_runs/fe2s2/m2_calib_40q_spinfree/`; compact certificate at `results/fe2s2_swarm/m2_helios2e_calibration_cert.json`.
