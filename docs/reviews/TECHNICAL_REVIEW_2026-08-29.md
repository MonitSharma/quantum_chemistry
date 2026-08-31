# Technical Review: 2Fe–2S Quantum Plan and N2 Quantum Approach

**Review date:** 2026-08-29
**Reviewed branch:** `origin/development` @ `c340df3`

> **Note added on relocation.** This review was written against `15b8050`, before the FCI
> 1000-cycle run completed and before the CI-vector loss was discovered. Its analysis of the
> Ritz-value argument, the N2 hash conflict, and the dense-matrix defect all still stand.
> Its 2Fe–2S numbers are superseded by [`../status/2FE2S_STATUS.md`](../status/2FE2S_STATUS.md)
> and [`../../results/2fe2s_classical_closeout/`](../../results/2fe2s_classical_closeout/). The Kato–Temple gap caveat in section 2.3 is
> the corrected version.
**Reviewed artifacts:** `2Fe2S_quantum_plan.md`, `N2_quantum_approach.md`,
`results/classical_record_campaign/**`, `STATUS.md`, `docs/repository/HPC_STATE.md`,
`chemistry/`, `scripts/residual_phase2/`, `results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json`

---

## 0. Executive summary

Every arithmetic claim in both plan documents was independently recomputed and **all of them
check out**. The problems found are not arithmetic errors — they are errors of *framing*,
*provenance*, and *scaling strategy*.

Three findings dominate everything else:

| # | Finding | System | Severity |
|---|---|---|---|
| **1** | The 2Fe–2S result is **already rigorous and already below the QAT reference**. The plan's `residual < 1e-10` gate is unnecessary and is the main thing costing time. | 2Fe–2S | **High value** |
| **2** | The N2 campaign documents disagree about which FCIDUMP is in use, and one of the two hashes is explicitly flagged in your own manifest as *not* the live QAT Hamiltonian. | N2 | **Blocking** |
| **3** | The 2Fe–2S nested-expansion production driver builds a **dense 23 GiB matrix** and bypasses the matrix-free solver that already exists in the codebase. | 2Fe–2S | **High** |

The overall picture: **2Fe–2S is winnable now and needs verification, not compute. N2 is
blocked on a provenance question and a structural memory wall, and is not close.**

---

## 1. What was pulled

```
git fetch origin development
git merge --ff-only origin/development     # 78758b3 -> 15b8050, fast-forward
```

`HEAD` was a strict ancestor of `origin/development`, so this was a clean fast-forward with no
merge commit and no conflicts. 20 commits were applied, ending with the two plan documents
(`06434b4` N2, `15b8050` 2Fe–2S).

Note: no scientific Python environment exists in this checkout (`numpy`, `scipy`, `pytest`
all absent), so the test suite could **not** be executed locally. All code findings below are
from reading the source, not from running it. Verifying the 24 test files still pass is an
open item.

---

## 2. 2Fe–2S: the claim is stronger than the document states

### 2.1 Verified arithmetic

All values recomputed against the QAT reference `-116.605425 Eh`:

| Calculation | Energy (Eh) | vs QAT reference |
|---|---:|---:|
| Archived FCI (`results/2fe2s_fci_results.json`) | -116.6054788854 | **-0.0539 mEh** |
| FCI, 200-cycle (plan) | -116.6055349807 | **-0.1100 mEh** |
| DMRG M=2000, sweep 9 | -116.6055613213 | **-0.1363 mEh** |
| FCI, cycle 500 (live) | -116.6056029600 | **-0.1780 mEh** |

Also confirmed: `C(20,15)² = 240,374,016` determinants exactly as stated, and
`-116.60560296 < -116.605426` (the record threshold).

Two observations the plan does not draw out:

1. **Four calculations, monotonically descending, all below the reference.** Three
   independent FCI runs plus a methodologically independent Block2 DMRG run. The FCI and
   DMRG values agree to 0.042 mEh. That *is* the cross-validation the plan lists as
   outstanding — it is substantially already done.
2. **The descent is monotone, which is exactly what a variational Davidson does.** This is
   internally consistent evidence that nothing is numerically wrong.

### 2.2 The central point: a Ritz value is already a rigorous bound

A PySCF Davidson iterate is a **Ritz value** — the Rayleigh quotient `ρ = ⟨ψ|H|ψ⟩/⟨ψ|ψ⟩` of
the current subspace. By the Rayleigh–Ritz variational principle this is a **rigorous upper
bound** on the lowest eigenvalue in the sector, *converged or not, gap-independent, with no
further assumptions*:

```
E_exact  ≤  ρ = -116.60560296 Eh  <  -116.605425 Eh  =  QAT HCI reference
```

**This inequality holds today.** It does not require residual `1e-10`. It does not require
the Davidson loop to finish. It does not require knowledge of the spectral gap.

The plan's stated acceptance target — residual `< 1e-10` — asks for ~6.7 orders of magnitude
of additional Davidson iteration. The energy that could possibly buy is bounded, and it is
small compared to the margin already held. **This is over-engineering and it is the single
largest avoidable cost in the campaign.**

### 2.3 How much energy is actually left (and the gap caveat)

For a Rayleigh quotient, the residual norm `r = ‖Hψ − ρψ‖` bounds the remaining error via
**Kato–Temple**:

```
ρ − r²/(E₂ − ρ)  ≤  E_exact  ≤  ρ
```

With `r = 4.59e-4` and the current margin of `0.178 mEh`, the break-even gap is:

```
gap_breakeven = r² / margin = (4.59e-4)² / 1.78e-4 = 1.184e-3 Eh = 1.18 mEh
```

| Assumed Ms=0 gap `E₂ − E₁` | Kato–Temple correction | Verdict |
|---:|---:|---|
| 1.0e-4 Eh | 2.107 mEh | exceeds margin |
| 5.0e-4 Eh | 0.421 mEh | exceeds margin |
| 1.0e-3 Eh | 0.211 mEh | exceeds margin |
| **1.18e-3 Eh** | **0.178 mEh** | **break-even** |
| 5.0e-3 Eh | 0.042 mEh | comfortably OK |
| 1.0e-2 Eh | 0.021 mEh | comfortably OK |
| 1.0e-1 Eh | 0.002 mEh | comfortably OK |

**This is a genuine caveat and it must not be glossed over.** 2Fe–2S is an
antiferromagnetically coupled dimer with a low-lying spin ladder (S = 0,1,2,…,5), and every
member of that ladder has an Ms=0 component living in the *same* sector the solver is
searching. The exchange coupling J for [2Fe–2S] is small, so the Ms=0 gap could plausibly be
of order `1e-3 Eh` or below — right at or under the break-even point.

**Consequence — two claims of different strength must be kept distinct:**

- **Claim A (safe, gap-independent, already established):**
  *"The exact ground-state energy of this Hamiltonian in the Ms=0 sector is at most
  −116.60560296 Eh, which is below the published HCI reference of −116.605425 Eh."*
  This needs only the Ritz value. **Submit this one.**

- **Claim B (stronger, gap-dependent, not yet established):**
  *"The exact FCI energy is −116.6056… ± X."*
  This needs a measured `E₂` (run `nroots=2`) and only holds if the gap exceeds ~1.2 mEh.
  Do not assert it until the gap is measured.

One further caution on Claim A: it compares against the HCI reference *as published*. If the
QAT HCI number is itself PT2-extrapolated rather than strictly variational, then it is not an
upper bound and the two numbers are not directly comparable as bounds. Worth checking, though
it does not affect the "we are lower" statement at published precision.

### 2.4 Why this benchmark is winnable at all

The full determinant space is exactly enumerable:

```
per-spin strings   C(20,15)          =      15,504
full space         C(20,15)²         = 240,374,016
one CI vector      240,374,016 × 8 B =        1.92 GB
max_space = 8      ≈ 18 vectors      ≈       34.6 GB
```

That fits comfortably inside the ~90 GB allocation. **CAS(30e,20o) is exactly solvable by
conventional FCI.** That is the real headline: 2Fe–2S at this active space is not a
quantum-advantage target — it is a classically closed problem, and this campaign is the one
closing it. The QAT HCI number is an *approximation* to a quantity you can compute exactly.

### 2.5 The two things that could still sink it

**(a) Spin sector — highest priority, cheapest check.**
`direct_spin1` in the Ms=0 sector returns the lowest state of *any* total spin: singlet,
triplet, quintet, etc. If the converged state is not a singlet while the HCI reference is,
the two numbers describe different physical states and the comparison is void.

The runner **already records this** — `spin_square` and `multiplicity` are computed at
[`run_2fe2s_fci.py:574`](../../chemistry/validate/run_2fe2s_fci.py) via
`solver.spin_square(civec, norb, nelec)`, and `one_rdm_trace` and natural occupations are
written alongside. This is a minutes-long check against an existing checkpoint. **It gates
the entire claim and should be done before anything else.**

**(b) Hamiltonian identity — already clean.**
`e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414` matches the live QAT
snapshot hash in
[`HAMILTONIAN_MANIFEST.json`](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json). ✓
No action needed.

### 2.6 You have already written the certification script

[`chemistry/validate/certify_fci.sh`](../../chemistry/validate/certify_fci.sh) already implements
precisely the protocol this review recommends:

- **Stage 1** — `direct_spin1`, warm-started from the newest available CI checkpoint.
- **Gate 1** — asserts `converged`, `|one_rdm_trace − 30| < 1e-8`, `|‖ψ‖² − 1| < 1e-10`, and
  **`spin_square < 1e-4`**.
- **Stage 2** — `direct_spin0` warm-started from the Stage 1 vector (with singlet projection
  `ci = ½(ci + ciᵀ)` at [`run_2fe2s_fci.py:419`](../../chemistry/validate/run_2fe2s_fci.py)).
- **Gate 2** — asserts matching FCIDUMP SHA, distinct config hashes, and cross-solver
  agreement `|E_spin1 − E_spin0| < 1e-8`.

**The only reason it has not produced the certificate is that its paths are hardcoded to the
old WSL box** (`/mnt/c/Users/monitsharma/...`, `MAX_MEM_MB` default 7000 for a 15 GB machine).
Porting it to the HPC node is a configuration change, not new science. Two caveats when
porting: Gate 1 asserts `converged is True`, which will fail on a Ritz-value-only run —
that gate needs to become bound-based; and the `1e-8` cross-solver tolerance is stricter than
a warm-started pair will deliver quickly.

### 2.7 Code defect: the production driver bypasses the sparse solver

[`scripts/residual_phase2/run_nested_2fe_expansion.py:104`](../../scripts/residual_phase2/run_nested_2fe_expansion.py)
calls:

```python
matrix = build_hamiltonian_matrix(basis, norb, h1, eri, ecore, nelec=(15, 15))
...
values, vectors = eigh(matrix, subset_by_index=[0, 0], driver="evr", ...)
```

`build_hamiltonian_matrix` returns a **dense K×K array**
([`slater_condon.py:239`](../../chemistry/budget_sqd/slater_condon.py)). At the nested size
`K = 53,158 + 2,500 = 55,658`:

| K | Dense H | ~O(K³) |
|---:|---:|---:|
| 10,000 | 0.7 GiB | 1.0e12 |
| 53,158 | 21.1 GiB | 1.5e14 |
| **55,658** | **23.1 GiB** | **1.7e14** |
| 100,000 | 74.5 GiB | 1.0e15 |
| 1,573,366 (Dice) | 18,444 GiB | 3.9e18 |

Meanwhile [`fixed_subspace_solver.py:196`](../../chemistry/budget_sqd/fixed_subspace_solver.py)
already contains the correct path — a `LinearOperator` + `eigsh` matrix-free Lanczos with
`dense_limit = 500`, whose own inline comment reads:

> *"the dense matrix is retained only for small-space oracle validation; production callers
> must not allocate K x K or scan all determinant pairs on every Davidson matvec."*

The production driver is exactly the caller that comment warns about. **This is why the
nested B=2500 job ran 5 h 40 min without a certificate and had to be SIGTERM'd** (recorded as
PID 2268188, `STOPPED_BY_USER`, in
[`2FE_CAMPAIGN_STATE.json`](../../results/classical_record_campaign/2fe2s/2FE_CAMPAIGN_STATE.json)).

Given §2.2, the nested expansion axis is arguably moot for 2Fe–2S — the FCI track has already
overtaken it by 26 mEh. Route it through the sparse path *if* it is kept at all, but the
higher-value decision is to retire it.

---

## 3. N2: a blocking provenance question and a structural wall

### 3.1 The FCIDUMP hash mismatch — resolve before spending another node-hour

[`../archive/root_legacy/N2_quantum_approach.md:25`](../archive/root_legacy/N2_quantum_approach.md) states the frozen 3.00 Å FCIDUMP is:

```
5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb
```

But [`TARGET_LEDGER.json`](../../results/classical_record_campaign/TARGET_LEDGER.json) — which
defines the `-108.9614972 Eh` target being chased — pins the 3.00 Å instance to a
**different** file, and
[`HAMILTONIAN_MANIFEST.json`](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json) states the
relationship explicitly:

```
n2_3-00_14e_28o   live = ec6ce6eff33f...   historical_frozen = 5c80d819ebed...
                  matches_historical_frozen_hash: FALSE
```

Both hashes are present throughout the repository and both are labelled as the N2 3.00 Å
FCIDUMP. Worse, the two most recent documents contradict each other:

| Document | Claims the campaign uses |
|---|---|
| `N2_quantum_approach.md:25` | `5c80d819…` (the historical frozen file) |
| `EXPERT_WRITEUP.md` §7 | "our `ec6ce6...` FCIDUMP" |

**You are chasing a 0.04 mEh margin against a target defined on `ec6ce6ef…`, using a campaign
that one of your own documents says is running on `5c80d819…`.** A regenerated or reformatted
integral file can easily shift a total energy by more than 0.04 mEh. This may well be benign —
two FCIDUMPs can encode the same physics with different formatting or precision — but at this
margin, "probably benign" is not an acceptable basis for a record claim.

Corroborating signal: the plan documents the header as `ORBSYM=1,1,1,...` (all ones). N2 is
D2h-symmetric; an all-ones ORBSYM line is atypical and is consistent with a regenerated or
reformatted file. The plan handles this correctly by refusing to claim a D2h speedup, but it
treats the anomaly as a symmetry-labelling quirk rather than as a *provenance* signal. It is
both.

**Action: byte-diff and integral-diff the two files before any further production run.** The
symmetry-audit machinery already described in the plan (compare `h1e`, `g2e`, `ecore`,
electron/site counts) is exactly the right tool — point it at the two FCIDUMPs instead of at
two point-group labels.

### 3.2 The memory wall is structural, not a budget problem

Verified from the postmortem and confirmed against the code:

- M=2000 already reaches **~90 GiB RSS** on a 128–129 GiB NUMA node.
- A naive M=2500 is plausibly above the 120 GiB safety ceiling. It cannot simply be launched.
- Discarded weight is stuck around **1e-6 to 4e-6**; the revised gate demands **≤ 1e-7**.
- The 2.00 Å run exhausted its 20-sweep allowance with sweep-to-sweep deltas around 3.7e-9 Eh,
  against a strict outer criterion of 1e-10 Eh.

**The residual error at 3.00 Å is truncation error, not sweep-count error.** More sweeps at
M=2000 cannot close a 0.0405 mEh gap that originates in finite bond dimension. The postmortem
states this correctly in §5.3 and §6; it deserves to be the headline rather than item 4 of a
list.

One memory lever is **already pulled**: `dmrg.py` defaults to `symm="SU2"`
([`dmrg.py:620`](../../chemistry/validate/dmrg.py)), the spin-adapted representation, which is the
big win over SZ. What remains is genuinely an implementation project — MPO compression,
disk-backed tensor storage, DBSS, or distributed tensors — not a parameter change.

### 3.3 The production profile is not under version control

`N2_quantum_approach.md` specifies a profile named **`hpc_record`** (M = 500/1000/2000/3000/4000,
reverse 4000→1000, gaopt, 12 GB stack, 18 threads, seed 1234, Davidson 1e-10, 8 zero-noise
sweeps, max 30 sweeps/stage).

A repository-wide search finds `hpc_record` **only in the prose of that markdown file**. It
does not exist in `chemistry/validate/run_n2_curve.py`, which defines `smoke`, `laptop`,
`high_accuracy`, `overnight`, `overnight_deep`, and `hpc_forward` — and `hpc_forward` stops at
M=2000 with no reverse schedule.

**The profile that generated the authoritative N2 numbers exists only on the HPC exec clone.**
That is a reproducibility hole in a campaign whose entire value proposition is auditability.
It should be committed to `development`.

### 3.4 Scope reality

The deliverable is a **nine-point curve**. Current state: two points (2.00 Å, 3.00 Å) received
deep treatment; both are unconverged; seven geometries have had no production treatment at
all. Even if 3.00 Å converged tomorrow, the curve is far away. The postmortem says this
plainly in §6 item 7 — it is worth restating because the plan documents' forward-looking tone
can obscure it.

---

## 4. Assessment of the quantum proposals

### 4.1 2Fe–2S quantum sampling (plan §5) — recommend retiring

Two independent reasons:

**It has been thoroughly falsified already.** `STATUS.md` documents roughly thirty distinct
sampler architectures screened to negative results, with preserved artifacts for each:
G–J–G variants, canonical LUCJ, Dice-guided path and transition-edge screens, three-body
Jastrow, spin-exchange, interleaved Givens/double schedules, low-rank factorized pairs,
randomized double ensembles, spin-adapted double groups, multireference seeding, deterministic
Hamiltonian excitation walks, natural-orbital screens, covariance-driven adaptive Jastrow.
Essentially all were `K=500` support-short. The strongest *verified* zero-HQC recovery is
`-116.42884505 Eh` — **151 mHa above the local gate** and 176 mHa above the QAT reference.
For calibration, Dice reached 1,573,366 determinants and remained 77.7 mHa above the
reference. The physical hardware campaign spent 113.77 HQC on H2-1 and closed at
`R5_PHYSICAL_UTILITY_WITH_MIXED_CLASSICAL_EXCESS` (1/3 registered-classical wins).

**And §2.4 removes the target.** If FCI closes the 240M-determinant space exactly, quantum
sampling has nothing left to improve on this Hamiltonian. There is still a legitimate *methods*
contribution — an exactly-known ground state is an unusually good calibration reference for
SQD-style determinant selection — but it must be framed as methodology, not advantage. The
plan's §5 framing ("this is where a genuine contribution could arise") overstates the
remaining headroom.

Supporting evidence from [`HARDWARE_COMPARISON_RESULTS.md`](../HARDWARE_COMPARISON_RESULTS.md):
at 3,104 transpiled depth the 2Fe-2S circuit thermalized completely — **0 valid shots survived
parity filtering** — and S-CORE recovered nothing.

### 4.2 N2 quantum-assisted DMRG initialization — well designed, wrong bottleneck

This is the better of the two proposals and is worth saying so. Specifically good:

- Correctly refuses to let a noisy hardware energy substitute for a variational bound.
- Prefers dominant bitstrings + measured 1-RDM over reconstructed amplitudes — the robust
  choice given that hardware samples do not give exact amplitudes.
- The four-tier quantum→HPC interface (natural-orbital init → configuration-informed MPS →
  amplitude-informed seed → ordering/schedule guidance) is a sensible escalation ladder.
- The evaluation table is properly controlled, with matched measurements and four explicit
  falsifiable success criteria.

**But it does not address the actual blocker.** Of the four success criteria listed —
fewer sweeps, faster to a given discarded weight, lower energy at fixed M/sweeps, or reduced
required M — only the fourth would matter, and it is the one a better initialization is
*least* able to deliver. A superior starting MPS changes the optimization trajectory; it does
not change the truncation error achievable at a given bond dimension. The bottleneck is
memory at M ≥ 2500 (§3.2). This proposal optimizes the cheap axis.

Recommendation: keep it as a genuinely interesting methods pilot at CAS(6,6), and be explicit
that it is not the path to the record. Do not let it compete for resources with the memory
work, and do not start it until §3.1 is resolved — a pilot built on the wrong FCIDUMP inherits
the same defect.

---

## 5. What has actually been achieved

The postmortem's tone undersells this considerably. In roughly 5.5 weeks and 576 commits:

- **A certification pipeline that genuinely works.** SHA-pinned Hamiltonians, basis hashes,
  Hermiticity assertions, monotonicity gates, independent determinant replay, residual norms
  at 1e-13, and provider/HQC ledgers on every artifact. `run_nested_2fe_expansion.py` is
  well-written code: it validates the sector, rejects duplicates, rejects S0/batch overlap,
  checks Hermiticity, records the git SHA, and hashes every input and output. The scaling
  choice is wrong (§2.7); the engineering discipline is not.
- **A memory-efficient streaming residual engine.** 6,917,503 unique external candidates from
  30,192,750 raw connected excitations at **2.2 GiB peak RSS**, validated element-by-element
  against the reference implementation at K = 50/100/250 (candidate keys, `g_a`, `H_aa`/EN
  inputs, HCI scores). This is a real result and it is reusable.
- **An incremental CSR recovery implementation** that reproduced the K=5,000 and K=15,000
  ordered bases exactly while cutting K=15,000 runtime from 4,935.5 s to 1,122.4 s (4.4×).
- **Exceptional negative-result discipline.** ~30 falsified architectures, each with a
  preserved artifact path and an explicit reason for rejection. Most projects delete this.
  It is publishable as-is and is arguably the most transferable output of the whole effort.
- **Correct scientific self-restraint throughout.** `converged: false` written when
  unconverged. PT2 consistently labelled non-variational and never promoted to a record.
  EN-PT2 diagnostics kept separate from variational endpoints. Emulator and physical evidence
  kept in separate strata. Non-reproducing archives demoted to "diagnostic only" rather than
  quietly retained. At no point did the project talk itself into a claim.
- **A 2Fe–2S energy below the published QAT reference**, by four independent routes.

---

## 6. Secondary issues

| Issue | Location | Note |
|---|---|---|
| CI runs `gitleaks` only — no test job | `.github/workflows/` | 24 test files, 121,463 lines of Python, no automated regression gate |
| Test suite unverified | — | No scientific Python env in this checkout; could not be run |
| `hpc_record` profile not in VCS | `run_n2_curve.py` | §3.3 |
| `certify_fci.sh` hardcoded to WSL paths | `chemistry/validate/certify_fci.sh` | §2.6 |
| Ledger drift | `2FE_CAMPAIGN_STATE.json` says `PAUSED` / `active_jobs: []`; `CAMPAIGN_STATE.json` says `RUNNING` with PIDs 2133627, 2164614; the plan cites PIDs 2950648, 2652252 | Three different views of live state; `HPC_STATE.md` already flags that ledgers lag the server |
| Default `conv_tol_residual = 1e-8` | `run_2fe2s_fci.py:55` | Plan's stated target is 1e-10; configurable, minor |

### A factual contradiction in the 2Fe–2S plan

`2Fe2S_quantum_plan.md` states, under *Current interpretation*:

> "no quantum sampling run has started."

This contradicts the project record. `STATUS.md` documents an extensive completed quantum
campaign: seven H2-1 physical jobs totalling **113.77 HQC**, five successful generation-2
emulator jobs, and three v3 confirmatory jobs at 19.93 HQC each.

The sentence is presumably scoped to *this new classical-baseline campaign*, which is a fair
statement — but as written, a reader encountering the plan standalone would be materially
misled about the project's history. It should read something like: "no quantum sampling run
has been started **within this campaign**; the prior H2-1 and emulator campaigns are closed
and documented separately in `STATUS.md`."

---

## 7. Where things stand

| Target | Status | Honest assessment |
|---|---|---|
| **2Fe–2S** | Below reference by 0.178 mEh; needs verification, not compute | **Winnable now** — days, not weeks |
| **N2 3.00 Å** | 0.0405 mEh short; blocked on hash question + memory wall | Blocked; needs an implementation project |
| **N2 nine-point curve** | 2 of 9 points, both unconverged | Not close |
| **4Fe–4S** | 132.3 mHa above target (variational); 102.5 mHa (EN-PT2, non-variational) | Correctly on hold |
| **Quantum sampling (2Fe–2S)** | ~30 families falsified; best verified 151 mHa above local gate | Closed as negative — a real, publishable result |
| **Quantum-assisted DMRG (N2)** | Designed, not started | Good methods pilot; not the path to the record |

### Recommended priority order

1. **Check `⟨S²⟩` on the 2Fe–2S CI vector.** Minutes of work. Gates the entire claim.
2. **Freeze the 2Fe–2S Ritz value as a bounded result** and stop chasing residual `1e-10`.
   Write the 2Fe-2S closeout evidence with Claim A (§2.3), full provenance, and the gap caveat stated
   honestly.
3. **Resolve the N2 FCIDUMP hash question** before another node-hour goes into that campaign.
4. Measure `E₂` (`nroots=2`) if Claim B is wanted; otherwise skip it.
5. Commit `hpc_record` to `development`; port `certify_fci.sh` to HPC paths.
6. Treat N2 M≥2500 as an implementation project, not a queue-time problem.
7. Add a test job to CI.

The one-line version: **stop treating 2Fe–2S as provisional — it is a rigorous bounded
result today — and stop spending N2 node-hours until you know which Hamiltonian you are
solving.**
