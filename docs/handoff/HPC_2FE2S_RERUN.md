# Handoff prompt — 2Fe–2S certified rerun (HPC session)

**Supersedes:** the pre-2026-08-29 version of this prompt, which assumed a CI checkpoint
existed. It does not.

> Paste everything below the line into a chat window that has SSH access to `LHC-104-070`.

---

## Context

You have SSH access to HPC host `LHC-104-070`, account `hclau`. You are working on the
Quantum Advantage Tracker [2Fe–2S (30e, 20o) HCI benchmark](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/187).

Repository `MonitSharma/quantinuum-challenge`, branch `development`. Server checkouts:

- development mirror: `/home/hclau/quantum_chem/quantinuum-challenge-dev`
- exact-SHA execution clone: `/home/hclau/quantum_chem/quantinuum-challenge-exec`
- isolated 2Fe run worktree: `/home/hclau/quantum_chem/quantinuum-challenge-runs/2fe2s-20260828-225117`
- verified Python: `/home/hclau/quantum_chem/weekend_budget_sqd/.venv/bin/python` (PySCF + pyblock2)

**Target Hamiltonian** — already verified twice as the live QAT instance, do not substitute:

```
file    : 2fe_2s_30e_20o.fcidump
SHA-256 : e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414
header  : NORB=20, NELEC=30, MS2=0, ISYM=1
ECORE   : -8.95570250938335 Eh
space   : C(20,15)^2 = 240,374,016 determinants
```

**Targets:**

```
QAT HCI classical reference : -116.605425  Eh
record threshold            : -116.605426  Eh
QAT best quantum (HI-VQE)   : -116.6046821 Eh
```

## What happened, and what you are fixing

The previous FCI run completed its 1000-cycle limit at **−116.60560902656542 Eh** — 0.184 mEh
below the QAT reference. **But the CI vector was never written**, so nothing can be
independently recomputed from preserved artifacts.

Root cause, at `chemistry/validate/run_2fe2s_fci.py:524`:

```python
checkpoint_callback = (
    davidson_checkpoint_callback if args.save_ci_vector else None
)
```

Both the periodic checkpoint and the final save (line 617) are gated on `--save-ci-vector`.
**The run was launched without that flag.** There is no vector to warm-start from, so this is
a full rerun.

Prior results for context:

| Calculation | Energy (Eh) | vs QAT ref |
|---|---:|---:|
| FCI `spin1`, 200 cyc | −116.60553498068 | −0.110 mEh |
| FCI `spin1`, 500 cyc | −116.60560296000 | −0.178 mEh |
| FCI `spin1`, 1000 cyc | **−116.60560902657** | **−0.184 mEh** |
| DMRG M=2000, sweep 15 | −116.6055614792 | −0.136 mEh |

DMRG stopped with a Block2 memory-allocation error at sweep 16; its best point is preserved.

## The principle you are certifying

A PySCF Davidson iterate is a **Ritz value** — the Rayleigh quotient of the current subspace —
and is therefore a **rigorous variational upper bound** on the lowest eigenvalue in the
sector, converged or not, gap-independent:

```
E_exact(Ms=0)  <=  rho  <  -116.605425 Eh   (QAT HCI reference)
```

**You do not need residual 1e-10.** You need a preserved vector from which `rho` and the
residual can be independently recomputed. Do not chase convergence.

## Task 1 — Rerun FCI with the vector preserved (the whole job)

Use this configuration. It is chosen deliberately; do not substitute `direct_spin1` or
`max_space=8`.

| Flag | Value | Why |
|---|---|---|
| `--solver` | `spin0` | works in the singlet-symmetric CI space; removes the ⟨S²⟩ question by construction |
| `--max-space` | `14` | ~53.8 GB resident; `max_space=8` throttled the previous run |
| `--pspace-size` | `1000` | matches `certify_fci.sh` |
| `--max-cycle` | `500` | energy plateaus well before this |
| `--save-ci-vector` | **required** | the entire point |
| `--checkpoint-min-interval-s` | `1800` | default 120 s writes 1.92 GB + fsync every other cycle |
| `--wavefunction-statistics` | on | records norm² |
| `--max-memory-mb` | `~90000` | node allocation |
| `PYSCF_TMPDIR` | node-local scratch | **not NFS** — the vector is 1.92 GB |

**Evidence this configuration is better:** an archived run using `direct_spin0`,
`max_space=20`, 200 cycles reached −116.60560149015 Eh in **7.6 hours**. The 1000-cycle
`direct_spin1`, `max_space=8` run reached −116.60560902657 Eh in **~19.4 hours** — a gain of
only **0.0075 mEh** for 5× the cycles.

Memory model (1.92 GB per CI vector, PySCF holds ~2×`max_space`):

| `max_space` | Resident |
|---:|---:|
| 8 | 30.8 GB |
| **14** | **53.8 GB** |
| 20 | 76.9 GB |

Expect **~8 hours** and a retained margin of ~0.176 mEh.

Use a unique output directory. Record the exact git SHA that executes.

## Task 2 — Verify from the vector, not the log

Once the vector exists, **recompute everything directly** — do not trust the printed energy:

1. Load `ci_vector.npy`. Confirm shape `(15504, 15504)` and `size == 240374016`.
2. `sigma = solver.contract_2e(h2e, civec, norb, nelec)` (with `absorb_h1e` as PySCF
   requires), then add `ecore * civec`.
3. `rho = <civec|sigma> / <civec|civec>` — **this is the number you report**.
4. `r = ||sigma - rho*civec|| / ||civec||` — the true residual norm.
5. `spin_square, multiplicity = solver.spin_square(civec, 20, (15,15))`.
6. `one_rdm = solver.make_rdm1(civec, 20, (15,15))`; report `trace` (expect 30.0).
7. `norm_squared` (expect 1.0).

**Acceptance:**

| Check | Threshold |
|---|---|
| `rho` | **< −116.605426** (the record threshold) |
| `\|trace − 30\|` | < 1e-8 |
| `\|norm² − 1\|` | < 1e-10 |
| `⟨S²⟩` | report it; see below |

### On ⟨S²⟩ — read this before treating it as a failure

The previous run reported `⟨S²⟩ = 1.288e-4` and this was recorded as a blocker against a
planned `1e-4` gate. **That gate is being over-applied.**

- `⟨S²⟩ = 1.288e-4` means a triplet admixture of `⟨S²⟩/2 = 6.44e-5` — **0.0064% of the
  probability**.
- **The variational bound does not depend on spin purity.** `E_exact(Ms=0) ≤ rho` holds for
  any normalized trial vector in the sector.
- Contamination is shrinking: 9.266e-3 at 200 cycles (`spin0`) → 1.288e-4 at 1000 cycles
  (`spin1`). A state converging *toward* a triplet would show `⟨S²⟩` heading to 2.
- Oxidized [2Fe–2S] (Fe³⁺/Fe³⁺) has a textbook S=0 ground state.
- The `1e-4` threshold comes from `certify_fci.sh`, written for a **converged singlet
  certification** — a strictly stronger claim than a one-sided bound.

Because you are running `direct_spin0`, `⟨S²⟩` should be far smaller anyway. **Report the
value; do not treat a small nonzero result as a failure of Claim A.**

## Task 3 — Optional: measure the gap

Only if Task 2 passes and time allows. Run `nroots=2`, warm-started from the Task 1 vector, to
obtain `E_2` in the Ms=0 sector. Then:

```
E_exact >= rho - r^2 / (E_2 - rho)      (Kato-Temple)
```

**Break-even gap is 1.184e-3 Eh** (computed at the previous residual and margin).

- Gap **above** break-even → you can state a two-sided bracket (Claim B).
- Gap **below** break-even → expected and fine. [2Fe–2S] is an antiferromagnetically coupled
  dimer with a low-lying spin ladder (S = 0…5), all of whose rungs have Ms=0 components in
  this sector. Report the gap honestly and keep the one-sided bound.

This task only upgrades the claim. **It is not required.** Skip it if expensive and say so.

## Task 4 — Port the certification script

`chemistry/validate/certify_fci.sh` already implements the right two-stage protocol
(`direct_spin1` → gate → `direct_spin0` warm-started → cross-solver gate). Port it to HPC:

- Replace WSL paths: `WORKSPACE_DIR`, `HAMILTONIAN_ROOT`, `PYTHON_BIN`.
- Raise `MAX_MEM_MB` from 7000 (sized for a 15 GB box) to ~90000.
- Point `PYSCF_TMPDIR` at node-local scratch.
- **Relax Gate 1's `assert data.get('converged') is True`** — it fails spuriously on a
  Ritz-value bound. Replace with: `rho < -116.605426` and report `⟨S²⟩` rather than hard-gating
  on it.
- Gate 2's `1e-8` cross-solver tolerance may be too strict for a warm-started pair. Report
  `|E_spin1 - E_spin0|` rather than hard-failing.

Commit as a separate HPC variant. **Do not overwrite the WSL original** — it is historical
provenance.

## Task 5 — Fix the code defect

At `chemistry/validate/run_2fe2s_fci.py:487`, `result["ci_checkpoint_path"]` is assigned
**unconditionally**, before the `--save-ci-vector` guard. So `result.json` advertises a
checkpoint path that was never written — which is precisely what sent the last audit chasing
an absent file.

Fix: gate the field on `args.save_ci_vector`, or record `null` when checkpointing is off.
Add a regression test.

## Task 6 — Update the findings artifacts

Update the canonical project-state record and closeout evidence with:

- Recomputed `rho`, `r`, `⟨S²⟩`, multiplicity, 1-RDM trace, norm².
- The gap and Kato–Temple bound **if** Task 3 ran; explicit statement if it did not.
- Full provenance: FCIDUMP SHA-256, ECORE, header, git execution SHA, PySCF version, all
  solver settings, NUMA binding, threads, wall time, peak RSS.
- DMRG corroboration (−116.6055614792 Eh, M=2000, sweep 15, dw 1.17111e-5) and the FCI↔DMRG
  agreement.
- **Claim A**, stated exactly this carefully:

  > The exact ground-state energy of the QAT 2Fe–2S (30e, 20o) Hamiltonian with SHA-256
  > `e95634a8…` in the Ms=0 sector is at most **rho**, established as a Rayleigh–Ritz
  > variational upper bound. This is **X mEh below** the published HCI reference of
  > −116.605425 Eh.

- An explicit statement of what is **not** claimed: this is a variational upper bound, not a
  converged exact energy, unless Task 3 supplied a two-sided bracket.

Also update `docs/status/2FE2S_STATUS.md` and `docs/status/CAMPAIGN_LEDGER.md`.

## Hard constraints

- **Zero provider calls, zero emulator HQC, zero physical HQC.** Classical-only. Every
  artifact carries a `{provider_calls: 0, emulator_hqc: 0, physical_hqc: 0}` ledger.
- **Do not kill, restart, or resource-starve the N2 DMRG jobs** (nodes 1 and 2).
- **Preserve all partial evidence.** Archive partial artifacts and document the exact failure
  before any recovery. Never delete a log or scratch directory.
- **PT2 / EN-PT2 energies are non-variational** and can never be reported as the record energy.
- Do not write "converged" or "exact" anywhere unless Task 3 produced a two-sided bound.
- Do not release reserved node locks until the evidence is preserved and verified.

## Explicit non-goals

- **Do not** run the nested selected-CI expansion
  (`scripts/residual_phase2/run_nested_2fe_expansion.py`). It builds a dense K×K matrix —
  23.1 GiB at K=55,658 — and its best endpoint (−116.5789 Eh) is 26.5 mEh worse than FCI.
  Superseded. (If ever needed, route through the matrix-free `LinearOperator` + `eigsh` path
  in `chemistry/budget_sqd/fixed_subspace_solver.py:196`.)
- **Do not** start quantum sampling. ~30 families are documented as falsified in
  `docs/status/QUANTUM_SAMPLING_CLOSEOUT.md`; best verified recovery is 151 mHa above the
  local gate.
- **Do not** touch 4Fe–4S.

## Report back

1. Recomputed `rho` (10 decimal places) and residual `r`.
2. `⟨S²⟩`, multiplicity, 1-RDM trace, norm².
3. Whether `rho < -116.605426`.
4. Gap and Kato–Temple bound, or explicit statement that Task 3 was skipped.
5. Paths to the preserved CI vector and the canonical closeout evidence.
6. Wall time and peak RSS actually observed vs the ~8 h / 53.8 GB forecast.
7. Anything contradicting the state above.
