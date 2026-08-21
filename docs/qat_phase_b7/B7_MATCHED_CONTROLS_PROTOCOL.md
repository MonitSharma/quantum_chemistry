# B7 matched-controls protocol

B7 tests whether the corrected G128/Dice support identifies chemically useful determinants that matched classical proposal mechanisms do not identify at the same K=10,000 selected-space budget. B7 is a falsification-capable control study; it does not claim quantum advantage from an energy comparison alone.

## Frozen reference

C0_G128 is reference-only and is never rerun automatically. Its immutable values are in [B6_REFERENCE.json](../../results/qat_phase_b7_2fe2s/b6_reference/B6_REFERENCE.json): K10 energy `-116.44030825255558` Eh, basis hash `ee7136f51379df1f90d63800ead9e8ee145102a3e9d435584da8fc1a44e48610`, Hamiltonian SHA256 `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`, and zero provider/emulator/physical usage.

## Controls

### C1_G8_D32

The audited historical artifact is `results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g8_d32_10k.npz`, candidate `canonical_g8_d32_s0.3`, SHA256 `98535891b5c3ecb98acdb5cc59c7a90fd969122a4cbd694f998f79f1eefe5ec8`. Its sidecar is the adjacent JSON, whose declared FCIDUMP SHA matches the canonical Hamiltonian and whose Givens source is `results/budget_sqd_2fe2s/circuit_generations.json` with the recorded source SHA. The audit is frozen in `results/qat_phase_b7_2fe2s/pre_server/C1_G8_D32.json`.

C1 uses the B6 recovery policy where applicable: anchor 500, target 10,000, batch 1,000, coefficient core 1,000, EN_TOP_B, deterministic measured-support ordering, and server-controlled workers.

### C2_RANK_SPIN_MATCHED_RANDOM

Seeds 0-9 are materialized and were executed in the completed matched-random campaign; only one seed may be built or executed per invocation. This supersedes stale historical wording in earlier handoff text.

C2 samples determinant identities from exact particle-sector spin pools using deterministic `numpy.default_rng(seed)` draws without replacement. The strata are `(total excitation rank, alpha excitation rank, beta excitation rank, mixed-spin status, n_alpha, n_beta)` relative to the 15/15 Hartree–Fock determinant. The generated 500-anchor histogram exactly matches the frozen G128 anchor histogram. Seeds 0–9 are reserved in `C2_SEEDS.json`; only one seed may be built or executed per invocation, and only seed 0 is currently materialized.

### C3_HAMILTONIAN_PERTURBATIVE

C3 is a cheap single-reference Hamiltonian/perturbative control, not a strong ASCI/HCI/CIPSI baseline. Starting from Hartree–Fock, it enumerates exact Hamiltonian-connected candidates and ranks them by

`abs(H_ai * c_i) / max(abs(E - H_aa), 1e-12)`

with `c_i = 1` for the HF source, then breaks ties by determinant alpha/beta bitstrings. The proposal cost, candidate count, coupling evaluations, and diagonal evaluations are recorded in its manifest. C3 does not read the G128 archive or frozen K25 coefficients.

### C_CHEAP

`C_CHEAP` is prepared-only infrastructure. It unions bounded inexpensive families—strong Hamiltonian coupling, perturbative importance, and a low-cost connected pool—while retaining family membership and hashes. It is not a server control yet; later `S_G128 \\ C_CHEAP` analysis must use this frozen union without post-hoc adaptation.

## Fairness and gates

All executed controls use the same Hamiltonian, 15/15 sector, 500 anchors, K=10,000 target, 1,000 batch, 1,000 coefficient core, EN_TOP_B policy, and deterministic merge/order policy. The B7 numerical gate requires returned basis size 10,000, terminal `target_reached`, residual below `1e-9`, exact Hamiltonian SHA, source/proposal hash, and zero provider/emulator/physical usage.

There is no B7 K25 extension and no automatic K25 promotion. The launcher executes one control per invocation, defaults to dry-run, refuses unknown controls or missing artifacts, and uses `numactl --physcpubind=0-17 --membind=0` with BLAS/OpenMP threads set to one.

A future C4 strong classical SCI baseline is mandatory before any quantum-discovery or quantum-advantage claim. B7 numerical completion is not scientific GO; K50 and provider/QPU execution remain HOLD.

Completed matched-control status: C1, all ten C2 seeds, and C3 have frozen K=10,000 numerical results; C4 source generation is code-ready but its production 500-anchor artifact has not yet been generated, so C4 K=10,000 remains HOLD.

C4 has two distinct gates. The future Linux source-generation gate uses `scripts/qat_phase_b7/run_c4_source_generation.sh` with `C4_EXPECTED_EXECUTION_SHA` pinned to the hardened execution commit, `C4_WORKERS=18`, and an explicit checkpoint. It runs only the exact source generator, then `validate_c4_source.py`; it never chains into K=10,000 recovery. Only after manual review of the source gate may `run_server_controls.sh` be used for C4 K=10,000.

Dry-run examples:

```bash
DRY_RUN=1 CONTROL=C1_G8_D32 TARGET=10000 MODE=independent bash scripts/qat_phase_b7/run_server_controls.sh
DRY_RUN=1 CONTROL=C2_RANK_SPIN_MATCHED_RANDOM SEED=0 TARGET=10000 MODE=independent bash scripts/qat_phase_b7/run_server_controls.sh
DRY_RUN=1 CONTROL=C3_HAMILTONIAN_PERTURBATIVE TARGET=10000 MODE=independent bash scripts/qat_phase_b7/run_server_controls.sh
```

No B7 server execution, provider call, emulator HQC, or physical HQC execution is performed by the pre-server package.

## C4 strong-classical control

`C4_ASCI_CIPSI` is a strong classical falsification control. It is a deterministic iterative ASCI/CIPSI-style proposal built only from the canonical Hamiltonian, the exact restricted Hartree–Fock determinant, and coefficients generated by its own selected-space diagonalizations. It receives no G128, Dice, quantum-sample, C1, C2, or C3 information.

For selected space `S_t`, energy `E_t`, and normalized coefficients `c_i`, every Hamiltonian-connected external determinant `a` receives

`abs(sum_i H_ai*c_i) / max(abs(E_t - H_aa), 1e-12)`.

Current-space determinants receive `abs(c_i)`. The union is ranked by descending score and then `(alpha integer, beta integer)`, with HF always retained; exactly 500 determinants are retained, for at most 12 iterations or identical ordered-basis convergence. Proposal-generation cost is recorded separately from the matched downstream K=10,000 recovery contract.

The exact all-parent local feasibility attempt exceeded 42 minutes of CPU and approximately 2.5 GB private memory before producing an artifact. It was stopped without a C4 source archive or scientific result. The implementation and tests are prepared for a later Linux server generation job using the same frozen policy; no candidate cap or outcome-based tuning is permitted. Therefore C4 is currently `NO-GO` for a K=10,000 run until its source archive, manifest, and independent variational replay are frozen and validated.

## Portability audit

Execution snapshot `964ab1b205abbfc63ba9529be53a8c5c9d195ed9` passed the local Windows validation, but Linux preflight exposed OS-dependent backslashes in persisted JSON provenance paths. No recovery or control execution occurred and no provider/QPU resource was used. The scientific C1/C2/C3 proposal artifacts and NPZ bytes were unchanged; the path serialization and validator checks were corrected before the first B7 server experiment.
