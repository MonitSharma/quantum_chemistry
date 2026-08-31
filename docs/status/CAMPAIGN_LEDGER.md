# Master Campaign Ledger

Complete record of every approach attempted against the Quantum Advantage Tracker
chemistry benchmarks, what it achieved, and why it was kept or closed.

**Last updated:** 2026-08-29
**QAT snapshot commit:** `e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1`
**Resource ledger:** 113.77 HQC lifetime (all historical H2-1); **0 HQC in the current
classical campaign**

---

## 1. Targets

| System | Active space | Determinants | QAT classical ref | Method | Record threshold | QAT quantum best |
|---|---|---:|---:|---|---:|---:|
| 2Fe–2S | 30e, 20o | 240,374,016 | −116.605425 Eh | HCI | < −116.605426 Eh | −116.6046821 (HI-VQE) |
| 4Fe–4S | 54e, 36o | ~1e17 | −327.175 Eh | TrimCI | < −327.175001 Eh | −326.913 (SQD) |
| N2 3.00 Å | 14e, 28o | ~1e13 | −108.9614962 Eh | HCI | < −108.9614972 Eh | −108.9612287 (HI-VQE) |

N2 requires a **nine-point curve**: R = 0.80, 0.90, 1.00, 1.10, 1.20, 1.50, 2.00, 2.50, 3.00 Å.
Only 3.00 Å has a published QAT submission; the other eight have `null` thresholds in
`TARGET_LEDGER.json` and no record claim is possible for them.

### Hamiltonian provenance

| Instance | Live QAT SHA-256 | Historical frozen SHA-256 | Match |
|---|---|---|---|
| `2fe_2s_30e_20o` | `e95634a8…` | `bd6ef317…` | **false** |
| `4fe_4s_54e_36o` | `6ab501c8…` | `4ef1d575…` | **false** |
| `n2_3-00_14e_28o` | `ec6ce6ef…` | `5c80d819…` | **false** |

All three instances have a live/historical hash split. The current 2Fe–2S campaign runs on
the **live** hash (correct). The N2 campaign's documentation cites the **historical** hash —
see [N2_STATUS.md](N2_STATUS.md) §Provenance.

---

## 2. 2Fe–2S — full attempt history

### 2.1 Exact-space methods (current track) — SUCCEEDING

| # | Method | Config | Energy (Eh) | vs QAT ref | Outcome |
|---|---|---|---:|---:|---|
| 1 | PySCF FCI | archived | −116.6054788854 | −0.054 mEh | superseded |
| 2 | PySCF FCI `direct_spin0` | `max_space=20`, `pspace=400`, 200 cyc, hash `bd6ef317` | −116.60560149015 | −0.176 mEh | historical hash; corroboration only |
| 3 | PySCF FCI `direct_spin1` | 200 cyc | −116.60553498068 | −0.110 mEh | superseded |
| 4 | PySCF FCI `direct_spin1` | 500 cyc | −116.60560296000 | −0.178 mEh | superseded |
| 5 | **PySCF FCI `direct_spin1`** | `max_space=8`, `pspace=1000`, **1000 cyc** | **−116.60560902657** | **−0.184 mEh** | **best; vector lost** |
| 6 | Block2 DMRG | M=2000, Fiedler, sweep 9 | −116.6055613213 | −0.136 mEh | superseded |
| 7 | **Block2 DMRG** | M=2000, Fiedler, **sweep 15** | **−116.6055614792** | **−0.136 mEh** | **best DMRG; memory-crashed** |

**Every exact-space calculation is below the QAT reference.** FCI sits 0.048 mEh below DMRG,
which is the correct ordering (finite-M DMRG is variationally above full-space FCI).

### 2.2 Selected-CI methods — plateaued, superseded

| Method | Basis size | Energy (Eh) | vs QAT ref | Residual | Status |
|---|---:|---:|---:|---:|---|
| OrbOpt selected CI | 53,158 | −116.57890503642 | +26.520 mEh | 1.379e-13 | certified; superseded |
| Residual scaling K=44798/B=1000 EN-PT2 | 45,798 | −116.57910389492 | +26.321 mEh | 1.340e-13 | replay PASS; superseded |
| Nested expansion S0+B=2500 | 55,658 | — | — | — | **SIGTERM after 5 h 40 m** |

The nested expansion driver builds a **dense 23.1 GiB K×K matrix** and calls `eigh`
(O(K³) ≈ 1.7e14 flops), bypassing the matrix-free Lanczos path that already exists in
`chemistry/budget_sqd/fixed_subspace_solver.py:196`. This is why it never completed.
The whole axis is now superseded by exact FCI — it was 26 mEh short.

### 2.3 Classical reference solvers

| Method | Determinants | Energy (Eh) | vs QAT ref | Status |
|---|---:|---:|---:|---|
| Dice SHCI | 1,573,366 | −116.5277641310 | +77.661 mHa | memory-limited; export verified |
| block2 M=500 | — | −116.60305698924 | +2.368 mHa | diagnostic |
| block2 M=1000 | — | −116.60514985522 | +0.275 mHa | diagnostic |

### 2.4 Quantum sampling — CLOSED, negative

See [QUANTUM_SAMPLING_CLOSEOUT.md](QUANTUM_SAMPLING_CLOSEOUT.md) for the full ~30-family
record. Headline:

| Milestone | Energy (Eh) | vs QAT ref | Status |
|---|---:|---:|---|
| Best verified canonical recovery (G8/D32, K=50,000) | −116.42884505016 | +176.58 mHa | strongest verified |
| Hamiltonian-walk recovery K=100,000 | −116.45887534480 | +146.55 mHa | non-canonical archive |
| Local gate | −116.58 | — | never reached |

---

## 3. N2 — full attempt history

### 3.1 3.00 Å DMRG (`hpc_record` profile)

| M | Energy (Eh) | Discarded weight | Zero-noise spread | Sweeps | Status |
|---:|---:|---:|---:|---:|---|
| 500 | −108.96035287593 | 2.627e-5 | 8.297e-7 | 30 | not converged |
| 1000 | −108.96127302957 | 4.070e-6 | 6.433e-7 | 30 | not converged |
| 2000 | in progress | — | — | — | running |
| 3000 | — | — | — | — | not started |
| 4000 | — | — | — | — | not started |

Strict-restart checkpoint at sweep 17: **−108.9614556595 Eh** — 0.0405 mEh above the QAT
reference. Earlier strict M=2000 run: −108.9614557 Eh (0.0415 mEh above target).

### 3.2 2.00 Å DMRG

Best variational energy **−108.98513296419 Eh**, `converged: false`, `status: partial`,
`final_variational_energy: null`. Exhausted its 20-sweep allowance with final sweep deltas
around 3.7e-9 Eh against a strict 1e-10 Eh outer criterion. **No QAT submission exists for
2.00 Å**, so no benchmark gap should be quoted for this geometry.

### 3.3 Symmetry validation — PASSED

The original acceptance criterion (independently optimized c1 and d2h M=500 agreeing to
1e-9 Eh) was found to be physically inappropriate: two finite-M optimizations can retain
different MPS states for the same Hamiltonian. Corrected audit:

| Check | Result |
|---|---|
| `h1e` max abs difference | 0.0 |
| `g2e` max abs difference | 0.0 |
| `ecore` difference | 0.0 |
| orbital symmetry metadata equal | true |
| Shared retained MPS, both MPOs | −108.96011691311 Eh, **zero difference** |

Independent M=500 optimizations: c1 −108.9602643468, d2h −108.9602500710 (1.43e-5 Eh apart,
both dw ≈ 2e-5). Conclusion: the discrepancy was finite-M optimization variance, not a parser
bug. Production label is **c1**; no D2h speedup is claimed.

### 3.4 Other N2 attempts

| Method | Energy (Eh) | vs QAT ref | Status |
|---|---:|---:|---|
| TrimCI explicit K=10k | −108.91872689117 | +42.769 mHa | completed, weak |
| TrimCI explicit K=50k | — | — | monotonicity failure, rejected |
| Phase-0 K1k selected CI | −108.79664095867 | +164.86 mHa | strict redial, residual 8.571e-14 |

---

## 4. 4Fe–4S — ON HOLD

| Method | Basis | Energy (Eh) | vs QAT ref | Notes |
|---|---:|---:|---:|---|
| Full-COO selected CI K=10,000 | 10,000 | −327.04270232116 | +132.30 mHa | variational; 3,716 s |
| EN-PT2 diagnostic | 10,000 | −327.07248498892 | +102.52 mHa | **non-variational, not submittable** |

A full-COO K=10,000 pilot is not a credible path to a 54e/36o benchmark. Held pending a
distributed streaming selected-CI/SHCI/DMRG redesign. No new 4Fe work is authorized under
the active 2Fe campaign.

---

## 5. Quantum hardware — historical, closed

### 5.1 Quantinuum H2-1 ledger (113.77 HQC total)

| Stage | Shots | HQC | Result |
|---|---:|---:|---|
| Smoke | 10 | 7.98 | 7/10 sector-valid; engineering transfer |
| HF control | 100 | 13.60 | 90% sector validity, exact-HF recovery |
| v2 discovery | 25 | 12.47 | positive r=5 utility; 5 novel supports |
| v2 discovery extension | 50 | 19.93 | positive r=5 utility; 6 novel supports |
| v3 confirmatory ×3 | 50×3 | 59.79 | 3/3 support-feasible, 3/3 positive GQ, **1/3** classical wins |

Final v3 outcome: `R5_PHYSICAL_UTILITY_WITH_MIXED_CLASSICAL_EXCESS`. Primary `r=10` endpoint
was support-short in both v2 jobs. No fourth job authorized. Closed.

### 5.2 IBM `ibm_marrakesh` topology study (historical)

| System | Native depth | Heavy-hex depth | Overhead | S-CORE result |
|---|---:|---:|---:|---|
| 2Fe–2S (40q) | 453 | 3,104 | 6.8× | **0 valid shots** after parity filter; complete thermalization |
| N2 (56q) | 506 | 2,839 | 5.6× | 727.134 mHa error (from 1,117.921 mHa) |

ZNE fallback trial failed with `RuntimeJobMaxTimeoutError` (exceeded 8-minute allocation).

---

## 6. What succeeded

| # | Achievement | Evidence |
|---|---|---|
| 1 | **2Fe–2S energy below the QAT HCI reference by 0.184 mEh** | four independent calculations, two method families |
| 2 | FCI↔DMRG cross-validation agreeing to 0.048 mEh | §2.1 |
| 3 | Exact Hamiltonian provenance for 2Fe–2S (live QAT hash verified twice) | `results/project_state/CANONICAL_STATUS.json` |
| 4 | N2 c1/d2h parser audit — exact zero difference in `h1e`, `g2e`, `ecore` | §3.3 |
| 5 | Certification pipeline: SHA pinning, basis hashes, Hermiticity, monotonicity gates, independent determinant replay at 1e-13 residual | `scripts/residual_phase2/` |
| 6 | Memory-efficient streaming residual engine: 6,917,503 candidates from 30,192,750 raw excitations at **2.2 GiB peak RSS** | `STREAMING_PROFILE_K3834.json` |
| 7 | Incremental CSR recovery: exact reproduction of K=5,000/K=15,000 bases, **4.4× speedup** (4,935.5 s → 1,122.4 s) | `STATUS.md` |
| 8 | ~30 quantum sampler families rigorously falsified with preserved artifacts | [QUANTUM_SAMPLING_CLOSEOUT.md](QUANTUM_SAMPLING_CLOSEOUT.md) |
| 9 | Zero-HQC discipline maintained across the entire classical campaign | every campaign JSON |

## 7. What failed

| # | Failure | Root cause | Recoverable? |
|---|---|---|---|
| 1 | **2Fe–2S CI vector not persisted** | `--save-ci-vector` omitted at launch; both checkpoint and final save are gated on it | **yes — ~8 h rerun** |
| 2 | 2Fe–2S DMRG Block2 memory allocation error at sweep 16 | 12 GB stack arena insufficient | yes, with revised memory settings |
| 3 | Nested selected-CI expansion SIGTERM'd | dense 23.1 GiB matrix, O(K³) | axis superseded |
| 4 | N2 M≥2500 unreachable | ~90 GiB RSS at M=2000 on a 128 GiB node | needs implementation change |
| 5 | N2 discarded weight stuck at 1e-6…4e-6 vs 1e-7 gate | truncation error, not sweep count | needs higher M |
| 6 | N2 nine-point curve incomplete (2/9, both unconverged) | per-geometry cost | yes, at cost |
| 7 | 4Fe–4S 132 mHa above target | full-COO K=10,000 far too small | needs redesign |
| 8 | ~30 quantum sampler families support-short at K=500 | fundamental support deficit | closed as negative |
| 9 | IBM heavy-hex transfer: total thermalization | 6.8× SWAP depth overhead | closed |

## 8. Known code defects

| # | Defect | Location | Impact |
|---|---|---|---|
| 1 | `ci_checkpoint_path` recorded unconditionally, before the `--save-ci-vector` guard | `chemistry/validate/run_2fe2s_fci.py:487` | `result.json` advertises a checkpoint that was never written — this is what sent the audit chasing an absent file |
| 2 | Nested driver bypasses the matrix-free solver | `scripts/residual_phase2/run_nested_2fe_expansion.py:104` | dense 23.1 GiB allocation at K=55,658 |
| 3 | `hpc_record` DMRG profile absent from version control | `chemistry/validate/run_n2_curve.py` | N2 production numbers not reproducible from a clean checkout |
| 4 | `certify_fci.sh` hardcoded to WSL paths, `MAX_MEM_MB=7000` | `chemistry/validate/certify_fci.sh` | cannot run on HPC without edits |
| 5 | `certify_fci.sh` Gate 1 asserts `converged is True` | same | spuriously fails a valid Ritz-value bound |
| 6 | CI runs `gitleaks` only — no test job | `.github/workflows/` | 24 test files, 121k LOC, no regression gate |

## 9. Solver efficiency finding

The two FCI configurations actually run differ enormously in efficiency:

| | production_fresh | live 2026-08-29 |
|---|---|---|
| Solver | `direct_spin0` | `direct_spin1` |
| `max_space` | **20** | **8** |
| `pspace_size` | 400 | 1000 |
| Cycles | 200 | 1000 |
| Energy (Eh) | −116.60560149015 | −116.60560902657 |
| Wall time | 7.6 h | ~19.4 h |
| Peak RSS | 12.0 GB | ~90 GB allowed |

The 1000-cycle run gained only **0.0075 mEh** for 5× the cycles and 2.6× the wall time.
`max_space=8` is a small Davidson subspace forcing frequent restarts. Memory at 1.92 GB per
CI vector (PySCF holds ~2×`max_space`):

| `max_space` | RAM if fully resident |
|---:|---:|
| 8 | 30.8 GB |
| **14** | **53.8 GB** |
| 16 | 61.5 GB |
| 20 | 76.9 GB |

`max_space=14` fits comfortably in 90 GB and is already what `certify_fci.sh` specifies.

## 10. Convergence analysis

### 2Fe–2S FCI Davidson trajectory

| Cycle | Energy (Eh) | vs QAT | Δ/cycle |
|---:|---:|---:|---:|
| 200 | −116.60553498068 | −0.110 mEh | — |
| 500 | −116.60560296000 | −0.178 mEh | −2.27e-7 |
| 1000 | −116.60560902657 | −0.184 mEh | −1.21e-8 |

Improvement per cycle fell **18.7×** between blocks. Geometric extrapolation gives remaining
energy ≈ **5.9e-7 Eh = 0.0006 mEh**, which is **0.32% of the margin already held**. The
energy is converged for practical purposes; the *residual* is not.

### Spin state

| Run | Cycles | Solver | ⟨S²⟩ |
|---|---:|---|---:|
| production_fresh | 200 | `direct_spin0` | 9.266e-3 |
| live 2026-08-29 | 1000 | `direct_spin1` | **1.288e-4** |

72× reduction (across different solvers and FCIDUMPs, so suggestive rather than controlled).
⟨S²⟩ = 1.288e-4 corresponds to a triplet admixture of **0.0064%** of the probability.
Oxidized [2Fe–2S] (Fe³⁺/Fe³⁺) has a textbook S=0 ground state.

**The variational bound does not depend on spin purity** — `E_exact(Ms=0) ≤ ρ` holds for any
normalized trial vector in the sector. Spin purity matters for interpretation (is this the
same state HCI reported?), not for validity of the inequality.

## 11. Error-bound analysis

A PySCF Davidson iterate is a **Ritz value** — the Rayleigh quotient of the current subspace —
and is therefore a rigorous variational upper bound, converged or not, gap-independent:

```
E_exact(Ms=0)  ≤  ρ = −116.60560902657 Eh  <  −116.605425 Eh  =  QAT HCI reference
```

For a two-sided bracket, **Kato–Temple** requires the spectral gap:

```
ρ − r²/(E₂ − ρ)  ≤  E_exact  ≤  ρ
```

Break-even gap at the last measured residual (`r = 4.59e-4`, margin 0.178 mEh) is
**1.184e-3 Eh**:

| Assumed Ms=0 gap | Kato–Temple correction | Verdict |
|---:|---:|---|
| 1.0e-4 Eh | 2.107 mEh | exceeds margin |
| 5.0e-4 Eh | 0.421 mEh | exceeds margin |
| 1.0e-3 Eh | 0.211 mEh | exceeds margin |
| **1.184e-3 Eh** | **0.178 mEh** | **break-even** |
| 5.0e-3 Eh | 0.042 mEh | OK |
| 1.0e-2 Eh | 0.021 mEh | OK |

[2Fe–2S] is an antiferromagnetically coupled dimer with a low-lying spin ladder
(S = 0…5), every rung of which has an Ms=0 component in the same sector. The gap may well
sit below break-even. **Therefore two claims of different strength must be kept distinct:**

- **Claim A** (safe, gap-independent, already true): the exact energy is at most ρ, which is
  below the HCI reference. **This is what gets submitted.**
- **Claim B** (stronger, gap-dependent, not established): the exact energy is ρ ± X. Requires
  a measured `E₂` and only holds if the gap exceeds ~1.2 mEh.

## 12. Cross-instance provenance note

The production_fresh run used the **historical** 2Fe–2S FCIDUMP `bd6ef317…` with
`ecore: 0.0`, while the live campaign uses `e95634a8…` with `ecore: −8.9557`. Both produce
total energies around −116.6056, agreeing to 7.5e-6 Eh.

This is consistent with **the same physical Hamiltonian written with the core energy folded
in differently** — a pure convention difference. It does not prove anything about N2, but it
raises the prior that the N2 `5c80d819…` / `ec6ce6ef…` pair is also same-physics
different-convention rather than a wrong Hamiltonian. The N2 diff must still be run.

---

## 13. Next steps, ranked

| # | Action | System | Cost | Blocking? |
|---|---|---|---|---|
| 1 | Rerun FCI with `--save-ci-vector`, `direct_spin0`, `max_space=14` | 2Fe–2S | ~8 h | **yes** |
| 2 | Recompute ρ, residual, ⟨S²⟩, norm, 1-RDM trace from the vector | 2Fe–2S | minutes | **yes** |
| 3 | Fix `ci_checkpoint_path` unconditional-record defect | code | minutes | no |
| 4 | Write the certified 2Fe-2S closeout evidence with Claim A | 2Fe–2S | hours | no |
| 5 | Integral-diff `5c80d819…` vs `ec6ce6ef…` | N2 | hours | **yes for N2** |
| 6 | Commit `hpc_record` profile to version control | N2 | minutes | no |
| 7 | Optional `nroots=2` gap measurement for Claim B | 2Fe–2S | hours | no |
| 8 | Port `certify_fci.sh` to HPC with bound-aware gates | 2Fe–2S | hours | no |
| 9 | Scope N2 M≥2500 memory strategy (disk-backed / MPO compression / DBSS / distributed) | N2 | days | no |
| 10 | Add a pytest job to CI | infra | hours | no |
| 11 | 4Fe–4S distributed selected-CI redesign | 4Fe–4S | weeks | no |
