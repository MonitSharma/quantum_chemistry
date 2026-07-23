# N₂ campaign — state, findings, next actions

Living document. Physics reference is `N2_PROBLEM.md`; harness and machine limits are
`INFRA_STATE.md`. Last updated 2026-07-23.

> **🟢 RUN IN FLIGHT** — `run_n2_overnight.sh` launched 2026-07-23, both phases, 8 threads,
> `--max-sweeps 12`, ~9.6 h estimate. R = 3.0 Å FCIDUMP SHA-256
> `5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb`.
> Do not edit `run_n2_curve.py` or `run_n2_overnight.sh` until it finishes.
> Results land in `results/n2_overnight_<UTC>/`.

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
Same geometry, M = 500 fixed, vary only:
- orbital ordering: `none`, `fiedler`, `gaopt`
- seed: at least three values

If the spread in E across orderings/seeds is comparable to the 2 mHa gap to HCI, hypothesis 2
or 3 is confirmed and the fix is a better ordering or initial state, not a bigger M.
`chemistry/screening/dmrg_mutual_info.py` produces the orbital mutual-information matrix that
motivates a good ordering.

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

| Phase | Work | Estimate (8 threads, measured) |
|---|---|---|
| 1 — ordering diagnostic | R = 3.0 Å, M ≤ 500, orderings `none`/`fiedler`/`gaopt` | **3.3 h** |
| 2 — depth | R = 1.1 and 3.0 Å, M ≤ 1000 | **6.9–8.4 h** |
| | | **10.2–11.7 h** |

The phase-2 range is the M = 1000 stage, still unmeasured; the upper bound assumes the
steeper 3.84× per-doubling ratio seen at R = 0.8 Å.

> **Run the phases on separate nights.** Both together fit 10–12 h with no margin, but the
> real reason is experimental design: phase 2 must use the ordering that phase 1 selects. Run
> in one shot, phase 2 would use `fiedler` regardless of what phase 1 found, throwing the
> diagnostic away.
>
> ```bash
> THREADS=8 bash run_n2_overnight.sh --phase1 --detach     # night 1, 3.3 h
> THREADS=8 bash run_n2_overnight.sh --phase2 --detach     # night 2, with the winner
> ```
>
> **Do not raise `THREADS`.** 16 and 24 threads are measurably *slower* than 8 at M = 500.
> See `INFRA_STATE.md` §7.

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
