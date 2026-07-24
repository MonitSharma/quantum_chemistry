# N₂ campaign — state, findings, next actions

Living document. Physics reference is `N2_PROBLEM.md`; harness and machine limits are
`INFRA_STATE.md`. Last updated 2026-07-23.

> **★ 2026-07-24 — gaopt M=1000 at R=3.0 beats the IBM HI-VQE entry variationally.**
> **−108.9612697070 Ha**, 0.041 mHa below HI-VQE. Natural orbitals produced and ready for the
> quantum ansatz. See §0.1. **The classical DMRG track has now hit its hardware ceiling** —
> beating HCI variationally needs M≈3000 (~200 GB); see §0.2. Remaining upside is Track 2.
>
> **Overnight run 2026-07-23 complete (12.7 h, all 6 stages). Open question §3 answered.**
> Results in `results/n2_overnight_20260723T113441Z/`. Summary below in §0.
>
> **Provenance settled:** we read the tracker's own canonical FCIDUMP
> (`data/variational-problems/hamiltonians/n2_ccpvdz/`, SHA-256 `5c80d81…e4fb`); its README
> confirms HF / cc-pVDZ / (14e,28o) and the HI-VQE submission energy matches. Active-space
> mismatch (§3 hypothesis 4) is retired. The tracker's `submissions.json` contains both the
> HI-VQE entry −108.9612287 (issue #115) and the HCI entry −108.9614962 (issue #188).
> **The bar to top the quantum submissions is HI-VQE; the bar to top the tracker overall is
> HCI.**

---

## 0. Overnight run results (2026-07-23)

**The open question in §3 is answered: the R=3.0 gap was orbital ordering + bond dimension,
not a local-minimum trap.**

Ordering diagnostic, R=3.0, M=500:

| Ordering | E (Ha) | vs HI-VQE |
|---|---|---|
| none | −108.9572681 | +3.96 mHa |
| fiedler | −108.9595194 | +1.71 mHa |
| **gaopt** | **−108.9601989** | +1.03 mHa |

Spread across orderings **2.93 mHa**; gaopt beats fiedler by 0.68 mHa. Seed robustness
(fiedler, M=500, three seeds): full spread **0.012 mHa** — negligible next to the ordering
effect and strong evidence against a general seed-driven local-minimum problem. R=1.1 improved
monotonically (DW 3.5e−5 → 3.7e−6), confirming physically sensible behaviour where correlation
is weak, but it did **not** pass the strict stable-sweep convergence gate.

Depth, R=3.0, fiedler:

| M | E (Ha) | vs HI-VQE | vs HCI ref |
|---|---|---|---|
| 500 | −108.9595168 | +1.71 mHa | +1.98 mHa |
| **1000** | **−108.9611597** | **+0.069 mHa** | +0.337 mHa |
| DW→0 (diagnostic 2-pt forward fit) | −108.9615547 | −0.326 mHa | −0.059 mHa |

At M=1000 fiedler we are 0.069 mHa short of HI-VQE variationally. The diagnostic forward fit
clears it, but all three stages are marked `converged: false`; this is encouraging evidence,
not a certified extrapolated reference.

**⚠ The best ordering was never taken to depth.** A bug in `select_ordering.py` (reading a JSON
key that lives only in the per-run file, not the curve summary) made it fall back to `fiedler`
instead of the lower `gaopt`. Fixed in commit `cc938c9`. Consequence: **gaopt at M=1000 is
unrun, and if it holds even half its 0.68 mHa edge it lands at or below HI-VQE variationally**
— the headline number. This is the top next action.

**Memory ceiling hit:** R=3.0 M=1000 peaked at 23.12 GB against the 25 GB cap. M=1500 at R=3.0
needs a reduced block2 stack or it will OOM.

---

## 0.1 gaopt depth result (2026-07-24) — beats the quantum entry

`results/n2_3p0_gaopt_20260724T035150Z/`, R = 3.0 Å, gaopt ordering, seed 1234, 12 sweeps.

| M | E (Ha) | DW | vs HI-VQE | vs HCI |
|---|---|---|---|---|
| 250 | −108.9568096082 | 6.63e−05 | +4.419 mHa | +4.687 mHa |
| 500 | −108.9602220460 | 2.11e−05 | +1.007 mHa | +1.274 mHa |
| **1000** | **−108.9612697070** | **3.98e−06** | **−0.041 mHa** | +0.226 mHa |
| DW→0 (diagnostic 2-pt fit) | −108.9615136828 | — | −0.285 mHa | −0.017 mHa |

**The M=1000 number is a genuine variational upper bound below the IBM HI-VQE entry.** A DMRG
variational energy is always ≥ the true ground state, so being lower than HI-VQE's
−108.9612287 means we hold a strictly better bound than the 56-qubit Heron r2 result. gaopt
confirms the ordering diagnostic: it beat fiedler by 0.68 mHa at M=500 and by 0.11 mHa at
M=1000.

**Two caveats that constrain how this may be reported.**

1. All three stages are `converged: false` / `status: partial` — they hit the 12-sweep cap
   without passing the strict stable-sweep gate. The energy remains a valid variational bound,
   but a submission should be made from a run that passes the gate.
2. The DW→0 value is **not** a variational bound and is fitted from two non-converged points.
   It is 17 µHa below HCI, which is *encouraging evidence that the exact answer lies just below
   HCI* — it is not a submittable number. Report −108.9612697070 as the energy.

### Natural orbitals — the broken triple bond, and where to spend quantum gates

`--compute-observables` now emits them (the `analysis_ready` fix). Occupations sum to 14.0:

| Orbitals | Occupation | Character |
|---|---|---|
| 0–1 | 1.99993 | doubly occupied core |
| 2–3 | 1.971 | nearly doubly occupied |
| **4–9** | **1.130 → 0.859** | **six near-singly-occupied — the broken N≡N triple bond** |
| 10–27 | ≤ 0.0102 | effectively empty |

This is textbook dissociation: the three bonding/antibonding pairs of the triple bond collapse
toward six degenerate atomic-p-like orbitals at ~1.0 each. **Eight orbitals carry essentially
all the correlation; eighteen of twenty-eight are below 1.1% occupancy.** A chemistry-informed
ansatz should *weight* its entangling gates toward orbitals 2–9 in the natural-orbital basis
rather than spreading a uniform brick wall over all 28. This is the concrete input Track 2 was
waiting for.

> ⚠ **Do not read this as "only gate orbitals 2–9".** `verify_scaling.py` (see `PROGRESS.md`)
> showed correlation-focused hop graphs that leave some orbitals unreachable score 13–40 mHa,
> because whole determinant classes become unsamplable. Correlation may **weight** a spanning
> hop graph; it must never **prune** it. See §8b P2.

Two analyses failed with a pybind11 cast error and are still missing:
`Orbital-entropy analysis failed` and `Orbital-interaction analysis failed`. The orbital
mutual-information matrix would further inform gate placement;
`chemistry/screening/dmrg_mutual_info.py` is the alternative route.

---

## 0.2 ⛔ The classical track has hit its hardware ceiling

Fitting E = E_inf + a·DW on the two high-M gaopt points gives a = 61.33 Ha per unit DW and
E_inf = −108.9615137. Inverting for the discarded weight needed to drop *below* HCI
variationally:

    DW required  <  2.85e-07      (we are at 3.98e-06 at M=1000 — a 14x reduction)

DW falls ~5.3x per doubling of M, so that is ~1.6 doublings: **M ≈ 3000**.

| M | projected DW | projected E | vs HCI | memory (~M²) |
|---|---|---|---|---|
| 1000 | 3.98e−06 | −108.9612697 (measured) | +0.226 mHa | 23 GB (measured) |
| 1500 | 1.59e−06 | −108.9614161 | +0.080 mHa | ~52 GB |
| 2000 | 7.51e−07 | −108.9614676 | +0.029 mHa | ~92 GB |
| 3000 | 3.76e−07 | −108.9614906 | +0.006 mHa | ~207 GB |

**M=1500 already needs ~52 GB against a 25 GB box.** Beating HCI variationally is out of reach
on this hardware — not by a little, by roughly an order of magnitude in memory. HCI
(−108.9614962, Dice/SHCI, 4,480 cores) sits within 17 µHa of our extrapolated exact answer, so
it is very nearly converged; matching it variationally means reaching near-exactness.

**Consequence:** the DMRG track has delivered what it can on this machine — a strong classical
reference that beats the quantum entry, plus the natural orbitals. Further M is not a good use
of this hardware. The campaign's remaining upside is Track 2.

---

**Current focus: N₂.** The [2Fe-2S] FCI/DMRG certification track is paused (see
`INFRA_STATE.md` §4 for why). The Anderson impurity model is parked as problem three.

---

## 1. Where we are

We have a complete 9-point N₂ curve at low bond dimension, and nothing above M = 500.

`results/n2_dissociation_curve.json` — all nine geometries, M = 250 and 500:

| R (Å) | E(M=250) | E(M=500) | DW(M=500) |
|---|---|---|---|
| 0.8 | −108.6636658422 | −108.6653887934 | 2.28e−06 |
| 0.9 | −109.0603763995 | −109.0622319704 | 5.01e−06 |
| 1.0 | −109.1961587324 | −109.2315256539 | 1.30e−05 |
| 1.1 | −109.2754316904 | **−109.2801599652** | 1.44e−05 |
| 1.2 | −109.2621665621 | −109.2674326858 | 1.86e−05 |
| 1.5 | −109.1144455578 | −109.1268025627 | 2.64e−05 |
| 2.0 | −108.9786303718 | −108.9833551079 | 2.75e−05 |
| 2.5 | −108.9595638143 | −108.9627323416 | 1.54e−05 |
| 3.0 | −108.9550176805 | −108.9594821718 | 2.65e−05 |

The grid minimum is at R = 1.1 Å, as it should be.

A second, newer partial run exists in `results/production_fresh/n2_curve/` which reached
R = 0.8 Å only, giving **−108.6654214887** at M = 500 (`converged: true`, DW 2.23e−06). That
is 32.7 µHa *below* the older R = 0.8 value and is the better variational bound. The run was
killed before the M = 1000 stage, so `status` is `running` and `final_variational_energy` is
null.

> Two different M = 500 numbers exist for R = 0.8. Always cite the production_fresh one
> (−108.6654214887) and record which file a number came from.

---

## 2. The R = 3.0 Å comparison

| Source | Energy (Ha) | vs HCI |
|---|---|---|
| Our DMRG, M = 500 | −108.9594821718 | +2.014 mHa |
| HI-VQE, IBM Heron r2 | −108.9612287 | +0.268 mHa |
| HCI, classical | −108.9614962 | — |

All three are variational upper bounds, so lower is better and we are last.

---

## 3. ✅ ANSWERED (2026-07-23) — see §0. Original analysis retained below.

The overnight run settled the main diagnosis: ordering matters (2.93 mHa spread), while the
full three-seed spread is only 0.012 mHa, so the gap is dominated by ordering + bond dimension
rather than a general seed-driven trap. Hypothesis 4 (active-space mismatch) is retired — we
read the tracker's own FCIDUMP. Hypothesis 1 is also confirmed in the limited sense that the
original low-M two-point extrapolation was unreliable. The newer high-M two-point forward fit
is encouraging, but the stages are not strictly converged and the guarded reverse-schedule
extrapolation has not run. The original reasoning:

## 3-orig. Open question (historical)

Fitting E = E_inf + a·DW through our two available points at R = 3.0 Å extrapolates to

    E(DW -> 0)  =  -108.9598131685

That is still **1.68 mHa above HCI**. Solving for the discarded weight needed to reach HCI
variationally gives a *negative* DW. In other words, the naive reading of our own data says
the M → ∞ limit of this DMRG calculation does not reach the HCI energy — which cannot be
true if both are variational bounds on the same Hamiltonian.

So one of the following holds, and we do not yet know which:

1. **The extrapolation is junk.** Only two points, and DW(M=250) = 3.84e−04 is far outside
   the linear regime. Most likely explanation, but it means we currently have *no* reliable
   estimate of the DMRG limit at 3.0 Å.
2. **The DMRG run is stuck in a local minimum.** Very common at stretched geometries with a
   poor initial guess and low M. Would explain a bound that improves slowly with M and
   extrapolates wrongly.
3. **Orbital ordering is inadequate** at large R, so the MPS is being asked to carry
   long-range entanglement across a bad 1-D ordering.
4. **Active-space mismatch.** If the tracker's HCI entry used a different FCIDUMP than the
   one we read, the comparison is void.

The same two-point extrapolation produces an obviously broken result at R = 1.0 Å
(E_inf = −109.2916, i.e. 60 mHa below the M = 500 energy, and *below* the R = 1.1 minimum),
which independently confirms that two-point DW extrapolation on this dataset is unreliable.

**Do not launch a multi-day high-M run at 3.0 Å until this is resolved.** The cheap
diagnostics come first.

---

## 4. Next actions, cheapest first

**A. Verify we are solving the same problem** (minutes)
Record the SHA-256 of `n2_3-00_14e_28o.fcidump` and confirm the tracker's HCI/HI-VQE entries
refer to that same active space and integrals. If they do not, §3 dissolves and the
comparison must be restated. Every result file already carries `fcidump_sha256`; make sure
that hash is quoted in any submission.

**B. Establish the machinery at R = 1.1 Å** (hours)
Run the equilibrium point to M = 1000–2000 with the reverse schedule and check that DW
extrapolation behaves sanely where correlation is weak and the answer is well known. If
extrapolation misbehaves at 1.1 Å too, the problem is in our pipeline, not in the physics.

**C. Test the local-minimum hypothesis at 3.0 Å** (hours, cheap)
Same geometry, M = 500 fixed, vary only the ordering (`none`/`fiedler`/`gaopt`), then vary
only the seed at the winning ordering. If the spread across orderings is comparable to the
2 mHa gap to HCI, hypothesis 2 or 3 is confirmed and the fix is a better ordering or initial
state, not a bigger M. If the orderings disagree but the seeds do not, it is the ordering; if
the seeds disagree too, it is a local-minimum trap.
`chemistry/screening/dmrg_mutual_info.py` produces the orbital mutual-information matrix that
motivates a good ordering.

> A–C are all covered by the bundled `run_n2_overnight.sh` (§5): the hash is printed at
> preflight, stage 1 is the ordering scan, stage 4 is the seed scan.

**D. Only then, the production curve** (days)
Full nine points, M up to 2000, with reverse schedule and extrapolation.

**E. In parallel, the learning sequence** (`N2_PROBLEM.md` §13)
MO picture of the triple bond → one determinant as occupations and as a 56-qubit bitstring →
why HF works at 1.1 Å and fails at 3.0 Å.

---

## 5. Running it

### The overnight runner

`run_n2_overnight.sh` executes actions A–C above in one unattended pass:

```bash
wsl -e bash -lc 'cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge && bash run_n2_overnight.sh --preflight'
wsl -e bash -lc 'cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge && bash run_n2_overnight.sh --detach'
```

Preflight prints the R = 3.0 Å FCIDUMP SHA-256 (action A), refuses to start unless ≥11 GB of
RAM is free, and states the estimated wall time. `--phase1` / `--phase2` run one phase alone.
Stop with `kill -TERM -<pid>` — the pid is printed at launch. Same `--detach` requirement and
process-group caveat as the main suite; see `INFRA_STATE.md` §2.

One bundled job, ~13.6 h, run most-valuable-first with a hard budget:

| # | Stage | Work | Estimate (8 threads) |
|---|---|---|---|
| 1 | ordering diagnostic | R = 3.0 Å, M ≤ 500, `none`/`fiedler`/`gaopt` | 3 h 18 |
| 2 | depth | R = 3.0 Å, M ≤ 1000, winning ordering | 4 h 12 |
| 3 | depth | R = 1.1 Å, M ≤ 1000, winning ordering | 3 h 54 |
| 4 | seed robustness | R = 3.0 Å, M ≤ 500, winner, seeds 2345/3456 | 2 h 12 |
| | | | **≈ 13 h 36** |

**The ordering is chosen automatically.** `chemistry/validate/select_ordering.py` reads stage
1, picks the lowest-energy ordering, and stages 2–4 use it — which is what lets the phases
share one unattended job instead of needing a human between them. The winner is recorded in
`selected_ordering.txt`. The selector only accepts `none`/`fiedler`/`gaopt` and falls back to
`fiedler` on anything unexpected, so a malformed stage 1 degrades to a defensible default
rather than launching a depth run with garbage.

**Stage 4 separates the two remaining explanations.** Stage 1 varies the ordering; if the
orderings disagree, that could be the ordering itself *or* DMRG landing in different local
minima. Fixed ordering with different seeds distinguishes them.

**Budget guard.** `BUDGET_HOURS` (default 15) is checked before each stage; anything that
would not finish is skipped and logged as `skipped`. Stages run most-valuable-first, so an
overrun costs stage 4, not a truncated run with nothing to show. The M = 1000 stages are the
real uncertainty — they have never been measured.

```bash
wsl -e bash -lc 'cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge && bash run_n2_overnight.sh --preflight'
wsl -e bash -lc 'cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge && bash run_n2_overnight.sh --detach'
```

`--phase1` / `--phase2` still run a single phase. `BUDGET_HOURS=10` tightens the cap.

> **Do not raise `THREADS`.** 16 and 24 threads are measurably *slower* than 8 at M = 500.
> See `INFRA_STATE.md` §7. The runner warns if you try.

`chemistry/validate/summarize_n2.py` runs at the end and states the phase-1 verdict directly:
if the spread across orderings exceeds half the gap to HCI, the limitation is the ordering or
a local minimum, not bond dimension.

R = 1.5 Å is deliberately left for a second night.

### Profiles in `run_n2_curve.py`

| Profile | Forward M | Reverse M | Stack GB | Runnable at 25 GB RAM? |
|---|---|---|---|---|
| `smoke` | 250, 500 | — | 5 | yes |
| `laptop` | 250, 500, 1000 | 1000, 800, 600 | 8 | yes |
| `high_accuracy` | 250, 500, 1000, 1500, 2000 | 2000, 1600, 1200, 800 | 16 | now viable on memory, but the reverse schedule makes it multi-day |
| `overnight` | 250, 500, 1000 | — | 6 | yes — **currently conservative**, see below |
| `overnight_deep` | 250, 500, 1000, 1500 | — | 6 | yes, one geometry per night |

> **The box grew.** `.wslconfig` now allocates 26 GB (25 total, ~23 available) with 8 GB swap,
> up from 15.5 GB. The `overnight` profiles were sized against the old ceiling and are now
> leaving headroom unused: the stack can rise above 6 GB, and `overnight_deep` at M = 1500 is
> comfortably affordable. Deferred until the live run finishes — each stage spawns a fresh
> `run_n2_curve.py`, so editing profiles mid-run would have later stages executing different
> code than earlier ones. See `INFRA_STATE.md` §3.

The `overnight` profiles drop the reverse schedule because `dmrg.py:903` spends a full
`maximum_sweeps` at *each* reverse bond dimension, which alone blows an overnight budget. The
forward stages still give three (M, DW, E) points to extrapolate from, against the two we
have today.

`--bonds` takes a comma-separated subset, so 1.1 / 1.5 / 3.0 can be driven independently
without touching the other six points.

### Measured cost, R = 0.8 Å, 8 threads

| M | s/sweep | 12 sweeps | converged in ≤20 sweeps? |
|---|---|---|---|
| 250 | 53.9 | 11 min | no (capped, DE −3.2e−07) |
| 500 | 207.0 | 41 min | **yes** (DE −6.5e−09 at sweep 18) |
| 1000 | ~793 (projected) | ~2.6 h | untested |

Cost grows 3.83× per doubling of M (~M^1.94). Note that N₂ *does* converge at M = 500 inside
the sweep cap, unlike [2Fe-2S] — so the risk of finishing a long run with no extrapolation is
much lower here.

`--max-sweeps 12` is the overnight default. The M = 250 warm-up level never reaches the 1e−8
tolerance and always burns its full budget, so trimming sweeps costs nothing real. Per-stage
sweep counts would be better still, but `dmrg.py` takes a single scalar `maximum_sweeps` for
all stages — a worthwhile refactor, not yet done.

---

## 6. Decisions on record

- **N₂ is the training problem**, ahead of the iron-sulfur clusters. One parameter spans weak
  to strong correlation, and failures are diagnosable.
- **Study order is 1.1 → 1.5 → 3.0 Å.** Never debug at the dissociated geometry first.
- **The full curve is the deliverable**, not a single point, because it tests consistency
  across regimes. Single-point entries are what the tracker currently shows, so a full
  converged curve is a differentiator.
- **Exact FCI is off the table for N₂** (1.4x10^12 determinants). The reference must be
  extrapolated DMRG or selected CI.
- **[4Fe-4S] is deprioritised** for now — it is opt-in behind `--with-4fe4s` in the runner.
- **Anderson impurity model is problem three**, with the May 2025 *Phys. Rev. Research*
  circuit work as the starting point.

---

## 7. Quantum hardware plan

This section records the hardware configuration we are designing toward. It is
**provisional** until the classical run establishes the orbital ordering and the
reduced-model tests establish that the circuit produces a useful determinant
distribution. Passing Helios-1SC proves syntax and establishes cost; it does not
prove chemical accuracy.

### 7.1 Verified competing submission

The current verified Quantum Advantage Tracker entry for the stretched geometry is
[issue #115](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/115):

| Field | Published value |
|---|---|
| Hamiltonian | `n2_3-00_14e_28o` |
| Method | HI-VQE |
| Hardware | IBM Heron r2 (`ibm_fez` in the paper) |
| Qubits | 56 |
| Two-qubit gates | 440 CX |
| Reported energy | **−108.9612287 Eh** |
| Quantum runtime | 75 s |
| Classical runtime | 23,179 s |
| Classical resource | Intel Xeon 6740E, 192 cores, 1 TiB RAM |

The attached QASM is
`n2_3-00_EPA_linear_reps2_iteration_19.qasm`. Inspection gives 440 CX,
1,722 total unitary gates, 56 measurements and logical depth approximately 575
before hardware-specific scheduling. The authors confirmed Qiskit's
`ExcitationPreserving(mode="iswap", entanglement="linear", reps=2)`.

The associated
[HI-VQE paper](https://arxiv.org/pdf/2601.06935) adds information not present
in the tracker row:

- 4,000 shots for each 56-qubit N₂ sampling calculation;
- configuration recovery;
- iterative sampled-subspace diagonalisation and parameter handover;
- an excitation-preserving linear ansatz with two repetitions;
- calculations for the full nine-point dissociation curve.

The uploaded proof is labelled iteration 19. The paper describes the shot count
per sampling iteration, but does not report an unambiguous aggregate shot count.
If iterations 0–19 all used 4,000 shots, the effective total would be about
80,000 shots for that geometry; treat this as an inference, not a published
resource figure.

The paper's full-curve values are:

| R (Å) | HI-VQE (Eh) | HCI, ε=1e−6 (Eh) | HI-VQE error (mHa) |
|---:|---:|---:|---:|
| 0.8 | −108.6659061 | −108.665961 | 0.0552 |
| 0.9 | −109.0625337 | −109.062600 | 0.0667 |
| 1.0 | −109.2322559 | −109.232376 | 0.1197 |
| 1.1 | −109.2810451 | −109.281122 | 0.0771 |
| 1.2 | −109.2684836 | −109.268575 | 0.0910 |
| 1.5 | −109.1284202 | −109.128547 | 0.1268 |
| 2.0 | −108.9849804 | −108.985189 | 0.2083 |
| 2.5 | −108.9640293 | −108.964199 | 0.1698 |
| 3.0 | −108.9612287 | −108.961496 | 0.2675 |

Only the `R = 3.0 Å` quantum result is currently present in the tracker's
`submissions.json`. A rigorously documented nine-point Helios result would
therefore provide stronger tracker coverage, although it would not be the first
full curve reported in the literature.

### 7.2 Our Helios-1SC preflight

`chemistry/sqd/run_n2_helios.py` prepares the full CAS(14e,28o) sector:

- 56 qubits in alpha-then-beta ordering;
- exactly 7 alpha and 7 beta electrons;
- Hartree–Fock initial determinant;
- number-preserving brick-wall Givens hops;
- Guppy → HUGR → Nexus;
- local sector/invariant checks;
- Helios-1SC syntax checks and native cost estimates.

The deterministic random angles are a structural baseline only. They must be
replaced by chemistry-informed or optimised values before hardware execution.
No Helios-1E or Helios-1 credits were spent during this preflight.

Live Helios-1SC results, 95% cost confidence:

| Brick depth | Hops | Pre-fusion CX | Marginal HQC/shot | Cost at 4,000 shots | Shots/5,000 HQC |
|---:|---:|---:|---:|---:|---:|
| 1 | 54 | 216 | 0.6566 | 2,631.6 | 7,607 |
| **2** | **108** | **432** | **1.1919** | **4,773.5** | **4,190** |
| 4 | 216 | 864 | 2.2727 | 9,096.6 | 2,197 |

Raw results and provenance are in `results/n2_helios_preflight.json`.

### 7.3 Provisional flagship configuration

Design the final hardware campaign around:

| Setting | Choice |
|---|---|
| Device | `Helios-1` |
| Hamiltonian | `n2_3-00_14e_28o` |
| Qubits / sector | 56 qubits, `(Nα,Nβ)=(7,7)` |
| Ansatz | chemistry-informed number-preserving brick wall |
| Depth | **2** |
| Total hardware shots | **4,000** |
| Jobs | two independent 2,000-shot circuits |
| Per-job `max_cost` | **2,450 HQC** |
| Predicted total | about **4,779 HQC** including two fixed overheads |
| Recovery | particle-number filter → S-CORE |
| SQD space | union of recovered determinant pairs from both circuits |
| Comparison | HCI/DMRG reference from the identical FCIDUMP |

Two 2,000-shot parameter sets cost almost the same as one 4,000-shot job and
provide ensemble diversity plus protection against one poor parameter
realisation. The two circuits should use chemistry-informed parameter sets, not
merely two random seeds.

Depth 2 is the current balance point: its 432 pre-fusion CX are comparable to
the competing 440-CX circuit and 4,000 shots fit just below the 5,000-HQC cap.
Depth 4 cannot support the published 4,000-shot scale. Depth 1 buys many more
shots but may not reach sufficiently high excitation rank at `R = 3.0 Å`.
Reduced-model evidence may still overturn the depth-2 choice.

### 7.4 Numerical success thresholds

At `R = 3.0 Å`:

| Target | Required energy |
|---|---:|
| Beat the existing quantum tracker result | **E < −108.9612287 Eh** |
| Be within 0.1 mHa of published HCI | **E ≤ −108.9613962 Eh** |
| Beat the current HCI tracker entry | **E < −108.9614962 Eh** |

The first line is the primary hardware goal. It requires an error below
0.2675 mHa relative to the published HCI value. The variational energy must be
reported together with shots, unique sampled determinant pairs, recovered
determinants, valid-shot rate, HQC, circuit hash and FCIDUMP hash.

The tracker FCIDUMP currently available locally has SHA-256:

    5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb

Confirm that the overnight machine reports this exact value before comparing
or combining results.

### 7.5 Gates before any Helios-1 execution

Do not launch the 4,000-shot hardware run until all of these pass:

1. **Classical diagnosis:** settle the `R = 3.0 Å` ordering/local-minimum question
   and validate the pipeline first at `R = 1.1 Å`.
2. **Chemistry-informed circuit:** replace random angles/order with parameters
   informed by the winning DMRG ordering, natural occupations, orbital
   correlations or an independently optimised reduced model.
3. **Reduced-model comparison:** compare depths 1/2/4 at a matched 4,000-shot
   budget on 12–28 qubits. Record energy error, valid-shot rate, unique
   determinant pairs and S-CORE gain.
4. **Full-size post-processing dry run:** demonstrate that a realistic
   4,000-shot determinant set can be recovered and diagonalised within the
   available classical memory. The competitor used 1 TiB RAM; our current
   selected-CI routine forms a product of unique alpha and beta strings and may
   become the actual bottleneck.
5. **Helios-1E pilot:** run a tightly capped realistic-noise/MPS pilot to verify
   valid-shot and recovery behaviour. Do not infer full-system accuracy from
   Helios-1SC.
6. **Re-cost the final packages:** compile the exact optimised parameter sets on
   Helios-1SC, save their HUGR/circuit hashes and confirm both 2,000-shot jobs
   remain below the 2,450-HQC guards.
7. **Submission integrity:** headline energy must use hardware samples plus
   declared deterministic recovery. Do not mix ideal/emulator samples into the
   submitted determinant set.

### 7.6 How we can outperform HI-VQE

The credible differentiators are:

- exploit Helios all-to-all connectivity to keep the circuit materially
  shallower than the Heron QASM while retaining a comparable two-qubit count;
- use two chemistry-informed shallow samplers whose determinant union is more
  diverse than one repeated circuit;
- report energy convergence versus shots, unique determinants and HQC rather
  than only a final energy;
- provide independent hardware replication and complete provenance;
- submit a consistent nine-point curve rather than only the stretched tracker
  entry;
- demonstrate that quantum samples find a more useful determinant set than
  random valid sampling, DMRG-MPS sampling and a classical selected-CI baseline
  at matched subspace size.

The scientific claim is not “more shots” or “more depth.” It is that a
Helios-native sampler identifies a compact determinant subspace efficiently
enough to produce a lower variational energy per determinant and per HQC.

---

## 8b. Execution plan — REVISED 2026-07-24, post-gaopt

Track 1 is essentially done; §0.2 shows further M is not affordable here. Priorities reorder.

### P1 — Make the classical number submittable (~8 h, unattended)

Rerun gaopt M=1000 at R=3.0 with `MAX_SWEEPS=24` so the stages pass the strict convergence
gate. Two gains: the submission stops carrying `converged: false`, and more sweeps push the
energy slightly lower (it was still descending at the cap). Memory is unchanged at ~23 GB.

```bash
wsl -e bash -lc 'cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge && MAX_SWEEPS=24 bash run_n2_gaopt_depth.sh --detach'
```

Do **not** chase M ≥ 1500 on this box (§0.2).

### P2 — Ansatz — ⚠ READ `PROGRESS.md` FIRST, THIS IS A SOLVED-AND-REOPENED PROBLEM

**The current N₂ preflight ansatz is a random brick wall. Prior work on this repo already
showed that exact choice fails at scale.** From `PROGRESS.md`, `verify_scaling.py`, SQD
noisy+S-CORE at 2,000 shots, error in mHa:

| size | LUCJ-D1 r2 | brick random L6 | brick MI-only L6 | brick NN+corr L6 |
|---|---|---|---|---|
| 16q | 0.78 | 0.09 | 12.92 | 0.00 |
| 24q | 3.61 | 3.07 | 37.74 | **135.31** |
| 28q | 7.57 | 7.99 | 40.12 | — |

Three findings from that work bear directly on N₂, and **N₂ is 56 qubits — double the largest
size ever tested here**:

1. **Random-parameter cheap ansätze are unreliable at scale.** NN+corr swung 0.00 mHa at 16q to
   135.31 mHa at 24q. A single random-seed run cannot be trusted.
2. **Correlation-focused hops break sampling connectivity.** MI-only scored 13–40 mHa because
   some orbitals received no hop, making whole determinant classes unreachable.
   **This directly refutes the naive reading of §0.1**: "concentrate gates on natural orbitals
   2–9" is only safe if the hop graph stays *spanning*. Correlation may **weight** the graph;
   it must never **prune** it. Every orbital needs a path.
3. **LUCJ degrades smoothly and predictably (0.78 → 3.61 → 7.57) because it is CCSD-seeded.**
   Good parameters concentrate amplitude on the physically important determinants. That
   reliability — not its energy — is why the SQD literature uses LUCJ.

A fourth finding is the real risk to the whole N₂ hardware plan: **all ansätze degrade with
system size at fixed shots**, because the determinant space grows while the shot budget does
not. At 56 qubits the Ms=0 space is 1.4 × 10¹², and the plan budgets 4,000 shots.

**Revised P2 order of work:**

1. Do **not** submit the random brick wall to Helios-1. It is the documented failure mode.
2. Candidates, per the corrected takeaway: a **shallow/truncated LUCJ** (keep the CCSD-seeded
   chemistry, cut depth/reps for cost) or a cheap ansatz with **optimised**, not random,
   parameters.
3. Use the natural orbitals as the **basis**, not as a pruning rule — sampling in the natural
   orbital basis makes the wavefunction maximally compact, so each shot is likelier to land on
   a heavy determinant. Keep any correlation weighting on top of a spanning hop graph.
4. Resolve on the reduced models (12–28q) against the classical reference *before* spending
   Helios-1 budget, and extend `verify_scaling.py` toward 56q if at all affordable — the
   28q → 56q extrapolation is currently unmeasured.
5. Then: re-cost on Helios-1SC → depth comparison at matched shots (§7.5 gate 3) →
   post-processing dry run (gate 4) → Helios-1E pilot (gate 5).

### P3 — Recover the missing orbital-correlation data

The orbital-entropy and orbital-interaction analyses failed with a pybind11 cast error. Either
fix that call or run `chemistry/screening/dmrg_mutual_info.py` against the R=3.0 FCIDUMP. The
mutual-information matrix refines *which pairs* among orbitals 2–9 to entangle first.

### What the classical work actually buys the quantum run

Five concrete dependencies, so the DMRG effort is not mistaken for a detour:

1. **A trusted reference number.** An SQD energy is uninterpretable without one. Our
   −108.9612697 (variational) and −108.9615137 (extrapolated) bracket the answer, so any
   hardware result can be scored in mHa rather than asserted.
2. **The natural-orbital basis — the single biggest lever on shot efficiency.** SQD samples
   determinants, and determinants are defined *relative to an orbital basis*. In the HF basis
   at R = 3.0 Å the wavefunction is spread over an enormous number of determinants; in the
   natural-orbital basis it is maximally compact. Same circuit, same shots, more weight per
   shot. Given that fixed-shot degradation is the documented scaling risk, this is the cheapest
   available mitigation.
3. **A structural target and a free diagnostic.** Occupations say eight orbitals (2–9) carry
   the correlation and eighteen sit below 1.1%. So the sampled determinants *must* show
   excitations in the 2–9 window; if hardware shots do not populate it, the circuit is wrong.
   That is a cheap go/no-go on a pilot, before spending the full budget.
4. **A classical sampling baseline to beat.** Determinants can be sampled from the DMRG MPS.
   "Quantum samples beat DMRG-MPS samples and random valid determinants at matched subspace
   size" is a far stronger claim than a bare energy, and it is the §7.6 differentiator.
5. **CCSD amplitudes to seed LUCJ.** The reliability in the scaling table comes from the
   CCSD seeding; that seeding is classical work.

### P4 — Curve consistency (optional, cheap-ish)

A nine-point curve at gaopt/M=1000 would be a differentiator over single-point tracker
entries, but at ~4 h per geometry that is ~36 h. Defer until Track 2 is moving.

---

## 8. Execution plan (drafted 2026-07-23, post-overnight — superseded by §8b)

Three tracks, sequenced because classical output feeds the quantum ansatz. Track 1 first.

### Track 1 — Classical: finish the R=3.0 kill

**1.1 (done) Provenance.** We read the tracker's canonical FCIDUMP; HI-VQE energy matches.
The bar to top the quantum submissions is HI-VQE −108.9612287. The current HCI submission
at −108.9614962 remains the bar to top the tracker overall.

**1.2 gaopt at M=1000, R=3.0 — the headline shot** (~4 h, ~23 GB, fits). The selector bug is
fixed, but rather than re-run the whole 12 h bundle, `run_n2_gaopt_depth.sh` runs just the one
missing cell, reusing the proven detached-launch mechanics (a raw `nohup … &` does *not*
survive `wsl -e`; see `INFRA_STATE.md` §2):

```bash
wsl -e bash -lc 'cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge && bash run_n2_gaopt_depth.sh --preflight'
wsl -e bash -lc 'cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge && bash run_n2_gaopt_depth.sh --detach'
```

Primary success test: does gaopt M=1000 reach E < −108.9612287 (HI-VQE) variationally? If
yes, it tops the current quantum entry. Reaching E < −108.9614962 is the separate overall
tracker target. The script prints the per-M table, strict-convergence state and both gaps on
completion. A nonzero exit commonly means the top-M state completed but missed the strict
stable-sweep gate; inspect `latest_variational_energy` rather than treating it as a crashed run.

**1.3 Certified extrapolation** (after 1.2, especially if close but not below). M=1500 at
R=3.0 needs a reduced block2 stack to stay under 25 GB — add an `overnight_lowmem` profile
(M up to 1500, stack ≤ 6 GB) before running. Merely adding a fourth forward point does not
make the current diagnostic fit citable. The reference needs converged high-M/zero-noise
points, the guarded reverse-schedule fit in `dmrg.py`, and a reported stability uncertainty.

**1.4 Natural orbitals + entanglement from the gaopt run.** `--compute-observables` already
emits the 1-RDM, occupations and natural-orbital coefficient matrix after the completed top-M
stage. If the strict convergence gate is missed, these files are retained with an explicit
warning that they describe the latest variational MPS, not a converged state. Also run
`chemistry/screening/dmrg_mutual_info.py` on R=3.0 to get the orbital correlation matrix.

### Track 2 — Quantum: earn the depth-2 choice (gated on Track 1)

Gate 2 of §7.5 is the real blocker: **the random-angle circuit will not beat HI-VQE.** It is
also genuinely blocked on Track 1 — the chemistry-informed circuit needs the gaopt ordering
and the 1-RDM/natural-orbital coefficients produced in 1.4. Do not spend Helios-1 credits before:

- derive hop connectivity from gaopt and, if using a rotated basis, decompose the
  natural-orbital coefficient matrix into Givens rotations (needs 1.4);
- run the depth 1/2/4 comparison on a reduced model at matched 4,000-shot budget (§7.5 gate 3);
- the full-size post-processing dry run (§7.5 gate 4) — our selected-CI recovery may be the
  actual bottleneck, not the circuit.

Keep two transformations distinct. The gaopt result is primarily a **permutation** that makes
the DMRG chain efficient; it can inform qubit layout and hop connectivity without changing
the Hamiltonian. Natural orbitals are an actual **basis rotation** obtained from the 1-RDM
eigenvectors. If those eigenvectors are decomposed into Givens angles for the quantum circuit,
transform `h1`, `h2`, the reference determinant and SQD bitstring convention into the same
basis. Natural occupations alone are not Givens angles, and a rotated circuit must never be
scored against unrotated FCIDUMP integrals.

The Helios-1SC preflight (§7.2) is done and passing; nothing more is needed there until the
angles are chemistry-informed.

### Track 3 — Learning sequence (parallel, no compute)

`N2_PROBLEM.md` §13, now anchored to real data: the gaopt-vs-fiedler ordering result is a
concrete illustration of why the 1-D DMRG ordering matters at R=3.0 and not at R=1.1.

### Dependency summary

    1.2 gaopt M=1000  ──▶ 1.4 natural orbitals ──▶ Track 2 gate 2 (angles) ──▶ Helios-1 run
         │
         └─▶ 1.3 M=1500 extrapolation (citable reference)
