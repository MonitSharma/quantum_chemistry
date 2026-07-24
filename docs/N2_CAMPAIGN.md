# N₂ campaign — state, findings, next actions

Living document. Physics reference is `N2_PROBLEM.md`; harness and machine limits are
`INFRA_STATE.md`. Last updated 2026-07-23.

> **Ready to launch.** `run_n2_overnight.sh` is bundled into one ~13.6 h unattended job with
> automatic ordering selection and a budget guard — see §5. R = 3.0 Å FCIDUMP SHA-256
> `5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb` (still to be checked
> against the tracker's HCI submission — action A in §4).
>
> While a run is in flight, do not edit `run_n2_curve.py` or `run_n2_overnight.sh`: each stage
> spawns a fresh Python process, so a mid-run edit makes later stages execute different code
> than earlier ones, and bash reads the runner incrementally.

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

## 3. ⚠ Open question that must be settled before spending compute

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
