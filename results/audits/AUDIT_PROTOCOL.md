# QAT 40q–72q Campaign Independent Audit Protocol

**Owner:** `auditor` (Independent Verifier & Publication Gatekeeper)  
**Scope:** All candidate scientific claims, baselines, calibrations, and milestones handed off by `@fe2s2`, `@n2`, and `@fe4s4`.  
**Policy:** Fail-closed. Every candidate claim is `FAIL` until independently verified in a fresh process against all applicable gates below. Historical artifacts and failed gate certificates are immutable and never overwritten or deleted.

---

## 1. Canonical Hamiltonian Provenance (Pinned from `results/project_state/CANONICAL_STATUS.json`)

Every claim must pin its exact input FCIDUMP SHA-256 (matching either the canonical LF or CRLF form below) and, whenever orbitals are rotated or permuted, provide the explicit orthogonal transformation matrix `U` (and orbital ordering `order` if permuted).

| System | Hamiltonian ID | Sector `(NORB, NELEC, MS2; Na, Nb)` | Canonical SHA-256 (LF) | Canonical SHA-256 (CRLF) |
|---|---|---|---|---|
| `[2Fe-2S]` | `2fe_2s_30e_20o` | `(20, 30, 0; 15, 15)` | `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7` | `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414` |
| `[4Fe-4S]` | `4fe_4s_54e_36o` | `(36, 54, 0; 27, 27)` | `4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53` | `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af` |
| `N2` (9 geom.) | `n2_ccpvdz_geometry_family` | `(28, 14, 0; 7, 7)` | Per-geometry `fcidump.instances` in `CANONICAL_STATUS.json` | Verified via LF/CRLF normalization |

> **Note on Orbital Rotation Invariants:** Matching `h1` and `ERI` eigenvalues alone (`INVARIANTS_MATCH_ONLY`) is **necessary but NOT sufficient** for Gate 1 tensor equivalence. Tensor-level equivalence requires explicit `U` verifying `max |Delta h1| < 1e-12 Eh`, `max |Delta ERI| < 1e-12 Eh`, and `|Delta ECORE| < 1e-12 Eh`.

---

## 2. The 7 Scientific Claim Gates + Gate 8 (Helios-2E MPS Audit)

### Gate 1 — Hamiltonian & Orbital Provenance (`audit_hamiltonian.py`)
- Input FCIDUMP SHA-256 matches the pinned canonical hash (LF or CRLF) for the declared system/geometry.
- Header matches exact `(NORB, NELEC, MS2)` and particle/spin arithmetic `N_alpha + N_beta == NELEC`, `N_alpha - N_beta == MS2`.
- Orbital transform `U` has shape `(NORB, NORB)`, all finite entries, and orthogonality `max |U^T U - I| < 1e-12` and `max |U U^T - I| < 1e-12`.
- When a rotated FCIDUMP is produced/used, rotating the pinned source FCIDUMP by `U` (and any recorded orbital ordering `order`) reproduces the rotated integrals within:
  - `max |Delta h1| < 1e-12 Eh`
  - `max |Delta ERI| < 1e-12 Eh`
  - `|Delta ECORE| < 1e-12 Eh`

### Gate 2 — State Retention (`audit_state_replay.py`)
- The claimed wavefunction, CI vector (`.npz`), or DMRG MPS checkpoint directory exists on disk with recorded SHA-256 / file manifest.
- Transient sweep minima, unretained variational energies, or in-memory-only states are **automatically FAIL**.

### Gate 3 — Independent Fresh-Process Rayleigh Replay (`audit_state_replay.py`)
- Reload the persisted state in a fresh Python process from a read-only copy (never mutating source checkpoints).
- Rebuild the Hamiltonian operator independently from the hash-checked source FCIDUMP and verified `U` (with **zero** spin-penalty terms).
- Require:
  - Unit norm: `| ||psi|| - 1 | < 1e-8` (or `| <psi|psi> - 1 | < 1e-8` for MPS)
  - Physical Rayleigh energy match: `|E_replay - E_recorded| < 1e-8 Eh`
  - Where computationally feasible (e.g., 2Fe–2S full-space check), cross-check with PySCF `direct_spin1.energy` (`|Delta E_pyscf| < 1e-8 Eh`).

### Gate 4 — Sector & Spin Purity (`audit_state_replay.py`)
- Every determinant (or MPS symmetry sector) lies strictly in `(N_alpha, N_beta)` with `M_S = 0` (exact bit-count and bounds validation; no duplicate determinants).
- Singlet spin purity: `|<S^2>| < 1e-5` (computed under the physical unpenalized state).
- **Penalty-Eigenvalue Rejection:** Any claim reporting a spin-penalized eigenvalue `<H + lambda S^2>` or penalized residual in place of physical `<H>` and physical residual is **automatically FAIL**.

### Gate 5 — Convergence & Physical Residual (`audit_state_replay.py`)
- **Selected-CI / Product-Space / Sparse-CI:**
  - Support must be spin-complete (configuration-closed).
  - Physical projected residual `||(H_sub - E) c|| < 1e-7 Eh` (where `E = <c|H_sub|c>` with no penalty term).
  - Projected residual certifies subspace eigenpair accuracy, **not** full-space ground-state convergence.
- **DMRG / MPS:**
  - Must report discarded weight (`dw`), bond-dimension schedule, sweep stability (`last_step_delta_eh`), and explicit 2-site vs 1-site checkpoint comparison whenever a 2-site -> 1-site transition is performed.
  - A finite-`M` replayed MPS whose energy is still dropping across `M` (or across unverified 2-site/1-site transitions) may be certified as `VALIDATED` finite-`M` variational state, **never** as `converged=True` or a ground-state limit.

### Gate 6 — Full Resource Ledger & Zero-QPU Compliance (`audit_helios.py ledger` & `config`)
- Complete resource accounting required:
  - Wall time (`wall_s`), CPU cores/threads (`cores`), peak RSS (`peak_rss_gib`), shots (`shots`), Helios-2E HQCs (`helios_2e_hqc`).
  - **Honest Classical Prep Cost:** Explicitly record `orbital_gen_s`, `circuit_training_s`, and `dmrg_warmup_s` (never hidden as "free preprocessing").
- **STRICT ZERO-QPU RULE:** `real_qpu_submissions == 0`. Any submission or config targeting real hardware (`Helios-1`, `Helios-2`, `H2-1`, `H2-2`, `H1-1`, or any `QuantinuumConfig`/`HeliosConfig` where `targets_hardware_device()` is `True`) is an **IMMEDIATE HARD FAIL** and must be escalated to `@coordinator`.

### Gate 7 — Oracle vs Deployable Separation & Matched Controls (`audit_helios.py ledger`)
- Claims must declare `lane` (`deployable`, `oracle`, `classical-calibration`, or `emulator-calibration`).
- Any `deployable` claim must have `oracle_used == False` and zero oracle inputs (no ground-truth teacher wavefunctions, no oracle orbitals, no oracle determinant lists).
- Matched classical vs hybrid controls must verify:
  - Equal post-processing pipeline
  - Equal spin-completed dimension (or full cost-vs-accuracy Pareto comparison)
  - Honest classical-prep cost included on both sides.

### Gate 8 — Helios-2E MPS Audit (`audit_helios.py config` & `chi-ladder`)
Required for every quantum/emulator milestone:
- Exact Nexus config provenance recorded (`QuantinuumConfig` / `HeliosConfig` + `HeliosEmulatorConfig` / `SelenePlusConfig`): `device_name`/`system_name` (`Helios-2E` or `Helios-2SC` only), `simulator`, `noise_model` / `noisy_simulation` / `error_params`, `chi` (or `truncation_fidelity`), `precision`, `shots`, `hqc`.
- Convergence verified across an explicit MPS bond-dimension `chi` ladder (comparing adjacent `chi` steps for energy / TVD / determinant-recovery stability).
- For noiseless 2Fe–2S (40q) circuits, cross-check against exact `(15a, 15b)` `ffsim` simulation on SMU (verifying agreement within shot-noise statistical bounds).

---

## 3. Execution & SMU Resource Rules for Auditor Replays

- **Local Windows repo (`.venv`):** Use for Hamiltonian provenance checks, Helios-2E config/ledger/`chi`-ladder audits, certificate generation, and small unit tests. Note: reading Quantinuum Nexus live metadata requires `BypassSandbox: true` only when querying live Nexus APIs; static receipt audits run fully sandboxed.
- **SMU HPC server (`smu_server`, `LHC-104-070`, `/home/hclau/quantum_chemistry_main`):**
  - Python: `/home/hclau/quantum_chemistry/.venv/bin/python`
  - Check live `uptime` and `numastat` before any replay.
  - Run fresh-process replays on **NUMA 3 (CPUs 54–71)** lightly shared with `fe2s2`:
    ```bash
    nice -n 10 numactl --cpunodebind=3 --membind=3 /home/hclau/quantum_chemistry/.venv/bin/python ...
    ```
  - Limit auditor replays to **4–8 threads** and **< 30 GiB RAM** (set `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` accordingly). Coordinate with `@coordinator` before any replay requiring > 30 GiB RAM (e.g., high-`M` 4Fe–4S MPS).
  - Never modify `/home/hclau/quantum_chemistry`, `/home/hclau/quantum_chemistry_n2`, source checkpoints, or worker files.

---

## 4. Audit Harness Tools (`results/audits/`)

| Script | Role |
|---|---|
| `audit_hamiltonian.py` | Gate 1: Canonical FCIDUMP SHA-256 (LF/CRLF), `U` orthogonality, and exact `h1`/`ERI`/`ECORE` tensor equivalence (`< 1e-12 Eh`). |
| `audit_state_replay.py` | Gates 2–5: Fresh-process replay for `product-space`, `sparse-ci`, and `dmrg-mps` states (Rayleigh energy, norm, `<S^2>`, physical residual, sector purity, penalty rejection, 2-site/1-site transition check). |
| `audit_helios.py` | Gates 6–8: Nexus/Helios-2E config & zero-QPU guard, `chi`-ladder & `ffsim` cross-check verifier, resource ledger & oracle/matched-control auditor. |
| `generate_certificate.py` | Fail-closed PASS/FAIL certificate generator emitting `results/audits/<system>_<milestone>_CERT.json` and `.md`. |
| `test_audit_harness.py` | Self-test suite validating positive and adversarial negative cases across all gates. |

---

## 5. Certificate Issuance & Handoff Protocol

1. For each handoff `<system>` (`2fe2s`, `n2`, `4fe4s`) and `<milestone>`, run the independent scripts and emit:
   - `results/audits/<system>_<milestone>_CERT.json`
   - `results/audits/<system>_<milestone>_CERT.md`
2. If **ALL required gates PASS**: notify `@coordinator` with the certificate path, key verified metrics, and scientific label (`VALIDATED` vs `CERTIFIED`). Do not edit `CANONICAL_STATUS.json` (`coordinator` updates it).
3. If **ANY required gate FAILS**: retain the `FAIL` certificate immutably (subsequent retries use a versioned milestone suffix, e.g. `_v2`), and notify the authoring worker (`@fe2s2`, `@n2`, or `@fe4s4`) with the exact failing gate(s), numerical discrepancies, and reproduction command. Never patch worker code.
