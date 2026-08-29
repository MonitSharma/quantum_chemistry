# QAT Chemistry Benchmark Campaign

Classical and quantum attacks on the [Quantum Advantage Tracker](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io)
variational chemistry benchmarks: **2Fe–2S**, **4Fe–4S**, and the **N2 / cc-pVDZ**
dissociation curve.

**Last updated:** 2026-08-29 · **Branch:** `development` · **QAT snapshot:** `e4a922f4`

---

## Headline

**2Fe–2S is below the published QAT HCI reference by 0.184 mEh.**

```
E_exact(Ms=0)  ≤  −116.60560902657 Eh   <   −116.605425 Eh   (QAT HCI reference)
```

A PySCF Davidson iterate is a Ritz value and therefore a rigorous variational upper bound —
converged or not, gap-independent. The inequality holds. What is missing is the **audit
trail**: the CI vector needed for independent verification was never written to disk
(`--save-ci-vector` was omitted at launch). Fix cost: one flag, ~8 hours.

**The key structural finding:** CAS(30e,20o) is 240,374,016 determinants and 1.92 GB per CI
vector. **It is exactly solvable by conventional FCI.** 2Fe–2S at this active space is not a
quantum-advantage target — it is a classically closed problem, and the QAT HCI number is an
approximation to a quantity that can be computed exactly.

## Status by system

| System | Best energy (Eh) | QAT reference | Margin | Status |
|---|---:|---:|---:|---|
| **2Fe–2S** (30e, 20o) | **−116.60560902657** | −116.605425 | **−0.184 mEh** | `STRONG_RESULT_PENDING_CERTIFICATION` |
| **N2 3.00 Å** (14e, 28o) | −108.9614556595 | −108.9614962 | +0.0405 mEh | `BLOCKED_ON_PROVENANCE` |
| **N2 2.00 Å** | −108.98513296419 | *no submission* | — | Unconverged bound |
| **N2 curve** | 2 of 9 points | — | — | Incomplete |
| **4Fe–4S** (54e, 36o) | −327.04270232116 | −327.175 | +132.30 mHa | `HOLD` |
| **Quantum sampling** | −116.42884505016 | −116.605425 | +176.58 mHa | `CLOSED_NEGATIVE` |

**Resource ledger:** 113.77 HQC lifetime (all historical Quantinuum H2-1).
**Zero HQC, zero provider calls, zero emulator HQC in the current classical campaign.**

---

## Documentation map

### Start here

| Document | Purpose |
|---|---|
| [`docs/status/CAMPAIGN_LEDGER.md`](docs/status/CAMPAIGN_LEDGER.md) | **Master ledger** — every approach tried, every result, what succeeded, what failed, ranked next steps |
| [`FINDINGS.md`](FINDINGS.md) / [`FINDINGS.json`](FINDINGS.json) | 2Fe–2S certificate and machine-readable disposition |

### Per-system status

| Document | System |
|---|---|
| [`docs/status/2FE2S_STATUS.md`](docs/status/2FE2S_STATUS.md) | 2Fe–2S — results, blockers, rerun configuration, claim discipline |
| [`docs/status/N2_STATUS.md`](docs/status/N2_STATUS.md) | N2 — provenance conflict, memory wall, nine-point schedule |
| [`docs/status/4FE4S_STATUS.md`](docs/status/4FE4S_STATUS.md) | 4Fe–4S — why it is on hold, what a credible attack needs |
| [`docs/status/QUANTUM_SAMPLING_CLOSEOUT.md`](docs/status/QUANTUM_SAMPLING_CLOSEOUT.md) | The ~30 falsified sampler families, hardware ledger, negative ablations |

### Plans and reviews

| Document | Purpose |
|---|---|
| [`2Fe2S_quantum_plan.md`](2Fe2S_quantum_plan.md) | 2Fe–2S narrative plan |
| [`N2_quantum_approach.md`](N2_quantum_approach.md) | N2 narrative approach, incl. quantum-assisted DMRG proposal |
| [`docs/reviews/TECHNICAL_REVIEW_2026-08-29.md`](docs/reviews/TECHNICAL_REVIEW_2026-08-29.md) | Independent technical review of both plans |
| [`results/classical_record_campaign/EXPERT_WRITEUP.md`](results/classical_record_campaign/EXPERT_WRITEUP.md) | Campaign postmortem and questions for an expert |

### HPC handoff prompts

Self-contained prompts for a session with SSH access to `LHC-104-070`:

| Document | Task |
|---|---|
| [`docs/handoff/HPC_2FE2S_RERUN.md`](docs/handoff/HPC_2FE2S_RERUN.md) | Rerun FCI with the vector preserved, then certify |
| [`docs/handoff/HPC_N2_PROVENANCE.md`](docs/handoff/HPC_N2_PROVENANCE.md) | Resolve the FCIDUMP identity, scope the memory work |

### Operations

| Document | Purpose |
|---|---|
| [`docs/02_REQUIREMENTS_AND_SETUP.md`](docs/02_REQUIREMENTS_AND_SETUP.md) | Environment setup |
| [`docs/server/LHC-104-070_SERVER_RUNBOOK.md`](docs/server/LHC-104-070_SERVER_RUNBOOK.md) | HPC runbook |
| [`docs/repository/HPC_STATE.md`](docs/repository/HPC_STATE.md) | Live server state, checkouts, node locks |
| [`docs/RESULTS_INDEX.md`](docs/RESULTS_INDEX.md) | Evidence, claims, ledgers, result locations |
| [`docs/REPOSITORY_MAP.md`](docs/REPOSITORY_MAP.md) | Active vs historical directories |
| [`docs/README.md`](docs/README.md) | Full documentation index |

### Historical

| Document | Purpose |
|---|---|
| [`STATUS.md`](STATUS.md) | Historical BUDGET-SQD campaign ledger (quantum sampling, now closed) |
| [`docs/HARDWARE_COMPARISON_RESULTS.md`](docs/HARDWARE_COMPARISON_RESULTS.md) | IBM heavy-hex topology study |
| [`docs/archive/`](docs/archive/) | Superseded roadmaps, runbooks, and plans, retained for provenance |

---

## Targets

| System | Active space | Determinants | QAT classical ref | Record threshold | QAT quantum best |
|---|---|---:|---:|---:|---:|
| 2Fe–2S | 30e, 20o | 240,374,016 | −116.605425 (HCI) | < −116.605426 | −116.6046821 (HI-VQE) |
| 4Fe–4S | 54e, 36o | ~1e17 | −327.175 (TrimCI) | < −327.175001 | −326.913 (SQD) |
| N2 3.00 Å | 14e, 28o | ~1e13 | −108.9614962 (HCI) | < −108.9614972 | −108.9612287 (HI-VQE) |

N2 requires a nine-point curve at R = 0.80, 0.90, 1.00, 1.10, 1.20, 1.50, 2.00, 2.50, 3.00 Å.
Only 3.00 Å has a published submission.

### Hamiltonian provenance

Every instance has a live/historical hash split. **Verify which file you are solving.**

| Instance | Live QAT SHA-256 | Historical frozen | Match |
|---|---|---|---|
| `2fe_2s_30e_20o` | `e95634a8…` | `bd6ef317…` | false — campaign correctly uses **live** |
| `4fe_4s_54e_36o` | `6ab501c8…` | `4ef1d575…` | false |
| `n2_3-00_14e_28o` | `ec6ce6ef…` | `5c80d819…` | false — **campaign docs cite historical; unresolved** |

---

## What succeeded

| # | Achievement |
|---|---|
| 1 | **2Fe–2S energy 0.184 mEh below the QAT HCI reference**, via four independent calculations |
| 2 | FCI ↔ DMRG cross-validation agreeing to **0.048 mEh** in the correct variational ordering |
| 3 | 2Fe–2S Hamiltonian identity verified twice against the live QAT snapshot |
| 4 | N2 c1/d2h parser audit: exact **0.0** difference in `h1e`, `g2e`, `ecore` |
| 5 | Certification pipeline: SHA pinning, basis hashes, Hermiticity and monotonicity gates, independent determinant replay at **1e-13** residual |
| 6 | Streaming residual engine: 6,917,503 candidates from 30,192,750 raw excitations at **2.2 GiB peak RSS** |
| 7 | Incremental CSR recovery: exact basis reproduction with a **4.4× speedup** (4,935.5 s → 1,122.4 s) |
| 8 | ~30 quantum sampler families rigorously falsified with preserved artifacts — a publishable negative result |
| 9 | Zero-HQC discipline maintained across the entire classical campaign |

## What failed

| # | Failure | Root cause | Recoverable |
|---|---|---|---|
| 1 | **2Fe–2S CI vector not persisted** | `--save-ci-vector` omitted at launch | **yes — ~8 h** |
| 2 | 2Fe–2S DMRG Block2 memory error at sweep 16 | 12 GB stack arena insufficient | yes |
| 3 | Nested selected-CI expansion SIGTERM'd | dense 23.1 GiB matrix, O(K³) | axis superseded |
| 4 | N2 M≥2500 unreachable | ~90 GiB RSS at M=2000 on a 128 GiB node | needs implementation work |
| 5 | N2 discarded weight stuck at 1e-6…4e-6 vs a 1e-7 gate | truncation error, not sweep count | needs higher M |
| 6 | N2 nine-point curve at 2/9, both unconverged | per-geometry cost | yes, at cost |
| 7 | 4Fe–4S 132 mHa above target | K=10,000 full-COO far too small | needs redesign |
| 8 | ~30 sampler families support-short at K=500 | fundamental support deficit | closed |
| 9 | IBM heavy-hex transfer: total thermalization | 6.8× SWAP depth overhead | closed |

## Known code defects

| # | Defect | Location |
|---|---|---|
| 1 | `ci_checkpoint_path` recorded unconditionally, before the `--save-ci-vector` guard — `result.json` advertises a checkpoint that was never written | `chemistry/validate/run_2fe2s_fci.py:487` |
| 2 | Nested driver bypasses the matrix-free solver; allocates dense 23.1 GiB at K=55,658 | `scripts/residual_phase2/run_nested_2fe_expansion.py:104` |
| 3 | `hpc_record` DMRG profile absent from version control | `chemistry/validate/run_n2_curve.py` |
| 4 | `certify_fci.sh` hardcoded to WSL paths, `MAX_MEM_MB=7000` | `chemistry/validate/certify_fci.sh` |
| 5 | `certify_fci.sh` Gate 1 asserts `converged is True` — fails spuriously on a valid Ritz bound | same |
| 6 | CI runs `gitleaks` only; no test job for 24 test files / 121k LOC | `.github/workflows/` |

---

## Next steps

| # | Action | System | Cost | Blocking |
|---|---|---|---|---|
| 1 | Rerun FCI with `--save-ci-vector`, `direct_spin0`, `max_space=14` | 2Fe–2S | ~8 h | **yes** |
| 2 | Recompute ρ, residual, ⟨S²⟩, norm, 1-RDM trace from the vector | 2Fe–2S | minutes | **yes** |
| 3 | Fix the `ci_checkpoint_path` defect | code | minutes | no |
| 4 | Write the certified findings with Claim A | 2Fe–2S | hours | no |
| 5 | Integral-diff `5c80d819…` vs `ec6ce6ef…` | N2 | hours | **yes for N2** |
| 6 | Commit the `hpc_record` profile | N2 | minutes | no |
| 7 | Optional `nroots=2` gap measurement for Claim B | 2Fe–2S | hours | no |
| 8 | Port `certify_fci.sh` to HPC with bound-aware gates | 2Fe–2S | hours | no |
| 9 | Scope N2 M≥2500 memory strategy | N2 | days | no |
| 10 | Add a pytest job to CI | infra | hours | no |
| 11 | 4Fe–4S distributed selected-CI redesign | 4Fe–4S | weeks | no |

---

## Claim discipline

Two claims of different strength must be kept distinct:

**Claim A** — gap-independent, rigorous, already true (pending only the audit trail):

> The exact ground-state energy of the QAT 2Fe–2S Hamiltonian `e95634a8…` in the Ms=0 sector
> is at most −116.6056090 Eh, established as a Rayleigh–Ritz variational upper bound. This is
> 0.184 mEh below the published HCI reference of −116.605425 Eh.

**Claim B** — gap-dependent, **not** established:

> The exact FCI energy is −116.60561 ± X.

Claim B requires a measured `E₂` via `nroots=2`. The Kato–Temple break-even gap is
**1.184e-3 Eh**, and [2Fe–2S] has a low-lying spin ladder whose Ms=0 gap may fall below that.

**Never claim "exact" or "converged" unless Claim B is proven. PT2 / EN-PT2 energies are
non-variational and can never be reported as a record energy.**

---

## Repository layout

| Path | Contents |
|---|---|
| `chemistry/validate/` | FCI and DMRG runners, certification scripts |
| `chemistry/budget_sqd/` | Determinant representation, Slater–Condon, selected-CI solvers |
| `scripts/residual_phase2/` | Streaming residual engine, nested expansion, replay drivers |
| `results/classical_record_campaign/` | Live campaign ledgers, target ledger, expert writeup |
| `results/qat_phase_b*/` | Historical quantum-sampling evidence (B1–B9) |
| `results/weekend_budget_sqd/` | Hamiltonian manifest, cross-system scorecard |
| `docs/status/` | Current per-system status and the master ledger |
| `docs/handoff/` | HPC session prompts |
| `docs/reviews/` | Independent technical reviews |
| `docs/archive/` | Superseded plans, retained for provenance |
| `tests/` | 24 regression and provenance test files |

## Conventions

- Every result artifact carries `{provider_calls, emulator_hqc, physical_hqc}`.
- Every Hamiltonian is pinned by SHA-256; every run records its git execution SHA.
- Partial evidence is **archived, never deleted**. Failures are documented before recovery.
- Unconverged results are labelled `converged: false` and are never promoted.
- Non-reproducing archives are demoted to "diagnostic only" rather than quietly retained.
