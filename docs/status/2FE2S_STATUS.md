# 2Fe–2S Status

**Benchmark:** [QAT issue 187](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/187) — 2Fe–2S (30e, 20o) HCI
**Status:** `STRONG_RESULT_PENDING_CERTIFICATION`
**Last updated:** 2026-08-29

---

## Headline

The best classical calculation is **0.184 mEh below the published QAT HCI reference**.
The result is real and the margin has grown across every run. What is missing is the
**audit trail**, not the science: the CI vector needed for independent verification was
never written to disk.

```
E_exact(Ms=0)  ≤  −116.60560902657 Eh  <  −116.605425 Eh   (QAT HCI reference)
```

Fix cost: one launch flag and a ~8 hour rerun.

---

## Target

| Item | Value |
|---|---|
| QAT classical reference | −116.605425 Eh (HCI) |
| Record threshold | < −116.605426 Eh |
| QAT quantum best | −116.6046821 Eh (HI-VQE) |
| Live FCIDUMP SHA-256 | `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414` |
| Header | `NORB=20`, `NELEC=30`, `MS2=0`, `ISYM=1` |
| ECORE | −8.95570250938335 Eh |
| Determinants | C(20,15)² = 240,374,016 |

Hamiltonian identity **verified twice** — the hash recorded in `result.json` and an
independent HPC `sha256sum` agree, and both match the live QAT snapshot.

---

## Results

| Calculation | Energy (Eh) | vs QAT ref | Status |
|---|---:|---:|---|
| PySCF FCI, archived | −116.6054788854 | −0.054 mEh | superseded |
| PySCF FCI `spin0`, 200 cyc (historical hash) | −116.60560149015 | −0.176 mEh | corroboration only |
| PySCF FCI `spin1`, 200 cyc | −116.60553498068 | −0.110 mEh | superseded |
| PySCF FCI `spin1`, 500 cyc | −116.60560296000 | −0.178 mEh | superseded |
| **PySCF FCI `spin1`, 1000 cyc** | **−116.60560902657** | **−0.184 mEh** | **best; unconverged, vector lost** |
| Block2 DMRG M=2000 sweep 15 | −116.6055614792 | −0.136 mEh | best DMRG; memory-crashed |
| OrbOpt selected CI (53,158 dets) | −116.57890503642 | +26.520 mEh | certified, superseded |
| Best quantum recovery (K=50,000) | −116.42884505016 | +176.58 mHa | closed, negative |

FCI sits **0.048 mEh below** DMRG — the correct ordering, since finite-M DMRG is variationally
above full-space FCI. Two independent method families agreeing to 0.048 mEh constitutes the
cross-validation the earlier plan listed as outstanding.

---

## Why this benchmark is exactly solvable

```
per-spin strings   C(20,15)          =      15,504
full space         C(20,15)²         = 240,374,016
one CI vector      240,374,016 × 8 B =        1.92 GB
max_space = 14     ≈ 28 vectors      ≈       53.8 GB
```

That fits inside the ~90 GB allocation. **CAS(30e,20o) is tractable by conventional FCI.**
2Fe–2S at this active space is not a quantum-advantage target — it is a classically closed
problem. The QAT HCI number is an approximation to a quantity that can be computed exactly.

---

## Blockers

| # | Blocker | Assessment |
|---|---|---|
| 1 | **CI vector absent** (`ci_checkpoints_written: 0`) | **Real.** Blocks independent recomputation of ρ and the residual. |
| 2 | ⟨S²⟩ = 1.288e-4 exceeds the planned 1e-4 gate | **Over-weighted.** See below. |
| 3 | Unconverged at the 1000-cycle limit | **Energetically negligible.** See below. |

### Blocker 1 — root cause identified

At [`run_2fe2s_fci.py:524`](../../chemistry/validate/run_2fe2s_fci.py):

```python
checkpoint_callback = (
    davidson_checkpoint_callback if args.save_ci_vector else None
)
```

Both the periodic checkpoint and the final save (line 617) are gated on `--save-ci-vector`.
**The run was launched without that flag.** The vector existed in memory at the end —
`spin_square(civec, ...)` was computed from it — it simply was never persisted.

**Code defect:** `result["ci_checkpoint_path"]` is set unconditionally at line 487, *before*
the flag is consulted. So `result.json` advertises a checkpoint path that was never written.
That is exactly what sent the audit looking for an absent file. Fix: gate the field on the
flag, or record `null` when checkpointing is off.

### Blocker 2 — the spin gate is over-weighted

⟨S²⟩ = 1.288e-4 means a triplet admixture of ⟨S²⟩/2 = 6.44e-5, i.e. **0.0064% of the
probability**.

**The variational bound does not depend on spin purity.** `E_exact(Ms=0) ≤ ρ` holds for any
normalized trial vector in the sector. The Ms=0 sector contains the whole spin ladder; the
Rayleigh–Ritz bound is on the sector's ground state and is indifferent to the trial vector's
S. Spin purity matters for *interpretation*, not for *validity of the inequality*.

The contamination is also shrinking:

| Run | Cycles | Solver | ⟨S²⟩ |
|---|---:|---|---:|
| production_fresh | 200 | `direct_spin0` | 9.266e-3 |
| live 2026-08-29 | 1000 | `direct_spin1` | 1.288e-4 |

A 72× reduction. Different solvers and FCIDUMPs, so suggestive rather than controlled — but
the direction is unambiguous. A state converging *to* a triplet would show ⟨S²⟩ heading
toward 2, not sitting at 1.3e-4. Oxidized [2Fe–2S] (Fe³⁺/Fe³⁺) has a textbook S=0 ground
state.

The 1e-4 threshold originates in `certify_fci.sh`, which was written for a **converged singlet
certification** — a strictly stronger claim than a one-sided bound.

### Blocker 3 — energy is effectively converged

| Cycle | Energy (Eh) | vs QAT | Δ/cycle |
|---:|---:|---:|---:|
| 200 | −116.60553498068 | −0.110 mEh | — |
| 500 | −116.60560296000 | −0.178 mEh | −2.27e-7 |
| 1000 | −116.60560902657 | −0.184 mEh | −1.21e-8 |

Improvement per cycle fell **18.7×** between blocks. Geometric extrapolation gives remaining
energy ≈ **5.9e-7 Eh = 0.0006 mEh** — **0.32% of the margin already held**. The *energy* is
converged for practical purposes; the *residual* is not, and it is the residual that the
1e-10 gate was measuring.

---

## Recommended rerun

| Parameter | Value | Rationale |
|---|---|---|
| `--solver` | `spin0` | works in the singlet-symmetric space; removes the ⟨S²⟩ question by construction |
| `--max-space` | `14` | 53.8 GB resident; `max_space=8` was throttling convergence |
| `--pspace-size` | `1000` | as in `certify_fci.sh` |
| `--max-cycle` | `500` | energy already plateaus well before this |
| `--save-ci-vector` | **required** | the entire point |
| `--checkpoint-min-interval-s` | `1800` | default 120 s writes 1.92 GB + fsync every other cycle |
| `PYSCF_TMPDIR` | node-local scratch | not NFS |

Expected: **~8 hours**, a certified vector, no spin ambiguity, ~0.176 mEh margin retained.

### Efficiency evidence

| | production_fresh | live 2026-08-29 |
|---|---|---|
| Solver | `direct_spin0` | `direct_spin1` |
| `max_space` | 20 | 8 |
| Cycles | 200 | 1000 |
| Energy (Eh) | −116.60560149015 | −116.60560902657 |
| Wall | 7.6 h | ~19.4 h |

The 1000-cycle run gained **0.0075 mEh** for 5× the cycles and 2.6× the wall time.

---

## Claim discipline

- **Claim A** — gap-independent, rigorous, already true:
  > The exact ground-state energy of the QAT 2Fe–2S Hamiltonian `e95634a8…` in the Ms=0
  > sector is at most −116.6056090 Eh, established as a Rayleigh–Ritz variational upper
  > bound. This is 0.184 mEh below the published HCI reference of −116.605425 Eh.

  **This is what gets submitted.**

- **Claim B** — gap-dependent, not established:
  > The exact FCI energy is −116.60561 ± X.

  Requires a measured `E₂` (`nroots=2`) and only holds if the Ms=0 gap exceeds
  **1.184e-3 Eh**. [2Fe–2S] has a low-lying spin ladder; the gap may sit below break-even.
  See [CAMPAIGN_LEDGER.md](CAMPAIGN_LEDGER.md) §11.

**Never claim "exact" or "converged" unless Claim B is proven.**

---

## Quantum work decision

No new 2Fe–2S quantum-sampling run will be started as a record-seeking effort. Roughly thirty
sampler families have been falsified — see [QUANTUM_SAMPLING_CLOSEOUT.md](QUANTUM_SAMPLING_CLOSEOUT.md).
Prior physical and emulator campaigns (113.77 HQC) are documented and closed; they are not
being treated as absent.

If FCI closes the 240M-determinant space exactly, quantum sampling has nothing left to improve
on this Hamiltonian. A bounded **methods** study against the validated classical reference
remains legitimate — an exactly-known ground state is an unusually good calibration target
for SQD-style determinant selection — but it must be framed as methodology, not advantage.

---

## Next steps

1. Rerun FCI with `--save-ci-vector` per the table above (~8 h). **Blocking.**
2. Recompute ρ, residual, ⟨S²⟩, norm, 1-RDM trace directly from the vector. **Blocking.**
3. Fix the `ci_checkpoint_path` defect.
4. Write the certified `FINDINGS.md` with Claim A and full provenance.
5. Optional: `nroots=2` gap measurement for Claim B.
6. Port `certify_fci.sh` to HPC with bound-aware gates.

**Handoff prompt:** [`docs/handoff/HPC_2FE2S_RERUN.md`](../handoff/HPC_2FE2S_RERUN.md)
