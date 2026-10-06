# 2Fe–2S: closing the benchmark — plan

Sep 23, 2026 · @Monit

## Goal: what "finished" means

2Fe–2S is finished when we can say: the exact ground-state energy of the tracker's CAS(30e,20o) Hamiltonian lies between two certified numbers, and the gap between them is at the µHa level or smaller. Today we have only the upper half of that statement.

- **Upper bound (variational).** Any normalized trial state gives E₀ ≤ ⟨ψ|H|ψ⟩. We already have one: −116.60560899122787 Ha.
- **Lower bound (a new requirement).** Variational methods can never give one. It needs the residual ‖Hψ − ρψ‖ plus a lower bound on the energy gap to the next state (Temple's inequality, Phase B).
- **Enclosure.** Upper and lower bound together. That is what "exact" can honestly mean for a 240-million-determinant problem, and no 2Fe–2S entry on the tracker has one yet.

Two tracker entries follow from this:

1. **Classical reference entry.** A converged full-CAS energy with a certified two-sided enclosure. This closes the benchmark as a ground-truth problem.
2. **Quantum-hybrid entry.** A Helios-sampled, classically diagonalized energy that beats the accepted hybrid reference (HI-VQE, −116.6046821 Ha) using a subspace far smaller than the full CAS, reported next to budget-matched classical controls. This entry is conditional on the zero-HQC gates in Phase C.

We will not claim quantum advantage for 2Fe–2S. The classical problem is solved; the quantum entry is a calibrated demonstration and a rehearsal for 4Fe–4S.

## Where we stand

The best certified upper bound is −116.60560899 Ha. Every number below is now on one Hamiltonian: on 2026-09-23 we showed the FCI file (`e95634…`) is the tracker's `bd6ef…` file with CRLF line endings, with every integral exactly equal.

| Result | Energy (Ha) | vs certified FCI (µHa) | Residual / quality | Status |
| --- | --- | --- | --- | --- |
| QAT issue #239, Davidson (external) | −116.60560912042631 | −0.13 | not recorded here | Open issue, same Hamiltonian |
| **Our full-CAS FCI, Rayleigh replay** | **−116.60560899122787** | 0 | ‖r‖ = 9.52×10⁻⁵ Ha | Certified upper bound; residual not converged |
| DMRG M=4000 | −116.60560651330825 | +2.48 | discarded weight 2.76×10⁻⁷ | 10 sweeps, two-cycle converged; fresh-process replay pending |
| DMRG M=2000 | −116.60554090347244 | +68.1 | discarded weight 1.21×10⁻⁵ | Replay-certified |
| DMRG M=1000 | −116.6050357755166 | +573.2 | discarded weight 7.62×10⁻⁵ | Replay-certified |
| HCI, issue #187 (accepted classical) | −116.605425 | +184.0 | — | Tracker reference |
| HI-VQE, issue #114 (accepted hybrid) | −116.6046821 | +926.9 | — | Tracker reference |

What's missing is a lower bound. The #239 value sits 0.13 µHa below ours, so the true answer is somewhere near −116.6056091 Ha, but nothing certifies how far below.

## Phase A — when DMRG finishes (about 1 week)

DMRG's job from here is to give an independent estimate of the exact energy, the energy gap Phase B needs, and data Phase C needs. It is not a record attempt; FCI already holds the record.

1. **Certify M=4000.** Replay `KET_BEST` in a fresh process and require the direct energy to match to 1×10⁻⁸ Ha, as for M=1000 and M=2000. Record the final cycle-convergence evidence and peak RSS.
2. **Extrapolate to zero discarded weight.** *(Update 2026-09-23: with the final M=4000 value, straight-line fits disagree by more than 10 µHa between fit windows; see §8 of the [Helios core plan](hybrid/HELIOS_CORE_EMBEDDING_PLAN.md#8-note-on-dmrg-extrapolation-closing-plan-phase-a-step-2).)* Fit E against discarded weight using M=1000, 2000 and 4000. Report the extrapolated energy with an error bar of about one fifth of the extrapolation distance (the usual convention). At the sweep-6 snapshot that distance is only 1–2 µHa, so this gives a second, independent estimate of the exact energy to compare with FCI. It is an estimate, not a bound.
3. **Measure the low-lying spectrum.** Using the spin-adapted (SU(2)) solver at M=1000–2000, compute:
   - the second singlet (S=0, root 2);
   - the lowest quintet (S=2);
   - the lowest triplet (S=1), for completeness.

   These give the gap Phase B needs. For an antiferromagnetically coupled Fe(III) pair the spin-ladder gaps are expected in the low-mHa range; measure them rather than assume.
4. **Export data for Phase C** (small files, copy to the Mac):
   - 10⁵–10⁶ determinants sampled from the M=1000 MPS, with counts: this is the MPS-sampling control proposer;
   - single-orbital entropies and mutual information, to choose the 10–12-orbital Fe-3d/μ-S core;
   - α- and β-string marginal weights from the M=4000 state.
5. **Release the server.** Once M=4000 is archived, NUMA nodes 0–1 and about 180 GB of RAM come free for Phase B.

## Phase B — the lower bound (2–3 weeks)

A certified lower bound needs two things we can compute: the residual of our state, and a lower bound on the next eigenvalue. Temple's inequality then gives, for a normalized state ψ with Rayleigh quotient ρ:

```latex
E_0 \;\ge\; \rho - \frac{\sigma^2}{\beta - \rho},
\qquad \sigma^2 = \langle\psi|H^2|\psi\rangle - \rho^2 = \lVert H\psi - \rho\,\psi \rVert^2,
\qquad \rho < \beta \le E_1
```

Here E₁ is the next eigenvalue in the same symmetry sector as ψ, and β is any certified lower bound on it. The correction shrinks with the square of the residual, which is why converging the residual matters so much.

| Residual ‖r‖ (Ha) | Gap β − ρ = 2 mHa | Gap β − ρ = 10 mHa |
| --- | --- | --- |
| 9.5×10⁻⁵ (today's vector) | lower bound 4.5 µHa below ρ | 0.9 µHa below ρ |
| 1×10⁻⁶ (target) | 0.5 nHa below ρ | 0.1 nHa below ρ |

So even today's certified vector would give a µHa-wide enclosure once the gap is known. Converging the residual turns it into a nHa-wide one, which is "exact" for any practical purpose.

### Steps

1. **Fix the symmetry sector.** PySCF `direct_spin0` works in the α↔β-symmetric part of the M\_S=0 space. H preserves that subspace, so Temple's inequality applies inside it. It should hold the even-spin states (S=0, 2, 4) and exclude the odd ones. Check that by computing ⟨S²⟩ of the second root.
2. **Converge the FCI residual to ≤ 1×10⁻⁶ Ha.** Warm-start from the certified vector, solving for 2 roots at once so the second eigenvalue and its residual come out of the same run. Things to try, in order:
   - diagnose the stall first: log the residual per iteration and the Ritz values at each restart;
   - raise `max_space` from 16 to 24–30 (a vector is about 1.9 GB, so 30 vectors fit easily once DMRG releases memory);
   - add a small level shift to the diagonal preconditioner;
   - if PySCF still stalls, switch to block-Davidson/LOBPCG built on the same matrix-free H·c.
3. **Certify the gap.** Use the Weinstein bound on the second root: some eigenvalue lies within σ₁ of ρ₁, so β = ρ₁ − σ₁. Cross-check ρ₁ against the DMRG second-singlet and quintet energies from Phase A.
4. **Compute and replay the bound.** Use an independent replay process, as for the existing certificate: H·c from scratch, ρ and σ² accumulated in chunks with compensated (Kahan or `math.fsum`) summation, and the Hamiltonian hash pinned. Rounding error over 240M terms is around 10⁻¹² Ha; record it anyway.
5. **Write the claim precisely.** Temple's and Weinstein's inequalities are rigorous. The one premise they rest on is that the iterative solver found the lowest two eigenvalues of the sector and missed none below. In 240M dimensions that cannot be proven directly (an eigenvalue count by matrix factorization is out of reach). Make it convincing with independent evidence:
   - Davidson from several different starting vectors;
   - an independent DMRG solve (SU(2), different algorithm, different orbital ordering) landing on the same energies.

   The certificate then reads: "two-sided enclosure, rigorous given ground-state identification, corroborated by two independent solvers".

One alternative is not worth pursuing: 2-RDM semidefinite programming gives unconditional lower bounds, but for strongly correlated systems like this one they are typically tens of mHa too low.

## Phase C — the quantum pathway (runs alongside B; 4–6 weeks to a hardware decision)

The detailed architecture for this phase (a 20–24-qubit Fe-3d core on Helios, with the rest of the active space treated classically, gated by a zero-HQC oracle-core ceiling test) is in [`hybrid/HELIOS_CORE_EMBEDDING_PLAN.md`](hybrid/HELIOS_CORE_EMBEDDING_PLAN.md).

The quantum device's job is narrow: propose determinants (as bitstrings) from a few hundred shots. Classical code does everything else: filtering, expansion and diagonalization. Every step up to the hardware run costs zero HQC, and each has a stop rule.

```mermaid
flowchart LR
    O["C1 Compactness curve<br/>(FCI vector)"] --> H["C2 Matched harness<br/>(classical controls)"]
    H --> Q["C3 Time-evolution sampler<br/>(emulator)"]
    Q --> G{"C4 Gate:<br/>beats classical?"}
    G -- yes --> R["C5 Helios tranche<br/>+ replication"]
    G -- no --> W["Write up negative result;<br/>keep HQC for 4Fe–4S"]
```

The diagram is the order of work; each arrow is a pass/fail decision.

### C1 — Is a small-subspace entry even possible? (FCI vector, a few days)

Before designing any circuit, measure the best any proposer could possibly do. Using the certified FCI vector:

- **Top-K curve.** Keep the K largest |c|² determinants and diagonalize H in that space, for K = 10³ to 10⁷.
- **Product-space curve.** SQD builds its subspace as (sampled α strings) × (sampled β strings). Keep the n heaviest α and β strings (there are 15,504 of each) and diagonalize in the n×n product space.

Read off the smallest subspace that lands below HI-VQE (927 µHa above FCI) and below 100 µHa. If the product space needs most of the 15,504 strings, a hybrid entry would just be FCI with extra steps, so stop the entry and keep only the scientific comparison. If the canonical-orbital curve is too steep, repeat it in the natural-orbital basis.

### C2 — Matched proposal harness (Mac, zero HQC)

The harness is the one described in chat on 2026-09-23. It freezes a K=100 core C and gives every proposer the same budget B = 100, 250, 500 and 1000. It applies the same sector filter, deduplication and diagonalization to every proposer. Controls:

- EN-PT2 (known: 26–49 mHa gain);
- the residual proposer;
- MPS sampling from Phase A (the fair classical stand-in for sampling a quantum state);
- sector-valid random.

Scores:

- X\_Q(B), the quantum gain minus the best classical gain;
- the complement test: E(C ∪ classical B ∪ quantum B) against E(C ∪ classical 2B).

FCI-vector diagnostics are used only after samples are frozen.

### C3 — The sampler: short-time evolution under H (emulator)

The previous circuits failed for a known reason. Givens/Jastrow and single-layer LUCJ are near-Gaussian or classically simulable, and on H2-1 they collapsed to Hartree–Fock (60% of shots). The replacement:

1. **Start from a spin-coupled reference.** A few determinants describing the antiferromagnetic Fe–Fe coupling, prepared by a short circuit, instead of bare Hartree–Fock.
2. **Evolve and sample.** Apply e^{−iHt} at 2–3 short times (sample-based Krylov style), using a low-rank double-factorized Trotter step to control depth. Sample each time.
3. **Post-process classically:**
   - discard shots with the wrong N or M\_S;
   - run configuration recovery;
   - form the α×β product of unique strings;
   - complete spin partners (`expand_su2_csf_determinants.py`);
   - add a PT2-screened single/double expansion;
   - diagonalize and replay.
4. **Emulate in two sizes.** First the 10–12-orbital core (20–24 qubits, exact statevector on the Mac). Then the full 40 qubits with MPS emulation at short times. Any 40-qubit circuit we can emulate cheaply is classically easy by definition, so the hardware run is the step past what we can check.

### C4 — Gate to hardware

Go to Helios only if, on the emulator, X\_Q > 0 **and** the complement test is positive at 2 or more budgets, stable across 3 seeds, and C1 shows a small-subspace entry is possible. Otherwise stop and write up the matched negative result; that is still publishable.

### C5 — Helios run

1. Freeze the circuit, decoder and scoring script, and record their hashes.
2. Price the exact compiled program with `cost_confidence` on Helios-1SC.
3. Run a 10-shot smoke test, then one pre-registered primary tranche, then an independent replication job only if the primary shows X\_Q > 0.
4. Feed the combined samples through C3 step 3 to a final energy with independent Rayleigh replay, particle-number and ⟨S²⟩ checks, and the residual.
5. That energy is the quantum-hybrid entry if it is below −116.6046821 Ha.

## Tracker entries and certification package

The classical entry is near-certain once Phase B converges. The hybrid entry depends on the C1 and C4 gates.

|  | Classical reference entry | Quantum-hybrid entry |
| --- | --- | --- |
| Energy reported | Converged FCI Rayleigh quotient (upper bound) | Rayleigh quotient of the final hybrid subspace state |
| Extra claim | Two-sided Temple enclosure \[lower, upper\], width ≤ 1 µHa | Beats HI-VQE (−116.6046821 Ha) with subspace size and HQC stated |
| Must beat or match | Our own −116.60560899 and issue #239 (−116.60560912) | HI-VQE |
| Key evidence | Residual ≤ 1×10⁻⁶, gap certificate, DMRG extrapolation agreement | Frozen circuit and decoder hashes, raw shot files, matched classical controls, HQC ledger |
| Ready | About 4 weeks after DMRG finishes | 6–10 weeks, only if gates pass |

Every entry passes the project's seven gates:

- Hamiltonian hash (cite `bd6ef…` as served by the tracker, plus the CRLF-equivalence certificate);
- retained state;
- independent replay to within 1×10⁻⁸ Ha;
- N, M\_S and ⟨S²⟩;
- residual;
- resource ledger;
- claim wording.

Reuse the existing submission template in `results/2fe2s_classical_closeout/submission/`.

Before submitting:

- [ ] Re-read the live tracker for new 2Fe–2S entries since the `e4a922f` snapshot.
- [ ] Confirm how the tracker wants a lower bound presented (its schema records one energy per entry; the enclosure may belong in the method description plus a linked note).
- [ ] Decide whether to comment on issue #239, since both results are now shown to be on the same Hamiltonian.
- [ ] Commit all certificates on the `2fe2s` branch and record the commit hash in the submission.

## Timeline, HQC budget, kill rules

Week 0 is the day M=4000 finishes. The classical entry needs about 4 weeks from then; a hardware decision comes around week 6.

| Week | Classical track (server) | Quantum track (Mac, then Helios) |
| --- | --- | --- |
| Now | M=4000 running; nothing else on nodes 0–1 | Build harness (C2) on a toy Hamiltonian |
| 0–1 | Phase A: replay, extrapolation, excited roots, exports | Run C2 with classical controls on the real Hamiltonian |
| 1–3 | Phase B: 2-root Davidson to ‖r‖ ≤ 10⁻⁶, gap certificate | C1 compactness curves; C3 sampler on the 20–24-qubit core |
| 3–4 | Enclosure replay, certificate, classical entry drafted | C3 at 40 qubits (MPS emulation); C4 gate decision |
| 5–6 | Submit classical entry | If the gate passes: pricing, smoke test, primary tranche |
| 7–10 | — | Replication, final energy, hybrid entry or negative write-up |

### HQC budget (1,000 HQC available)

A shallow 40-qubit circuit cost about 0.8–0.9 HQC per shot (10 shots: 9 predicted, 7.98 actual on H2-1). Time-evolution circuits are deeper and will cost several times that per shot, so the exact number comes from pricing.

| Tranche | HQC cap | Condition |
| --- | --- | --- |
| Smoke test (about 10 shots) | 20 | C4 passed |
| Primary (2–3 times × 50–100 shots) | 300 | Smoke test decodes cleanly |
| Replication | 300 | Primary shows X\_Q > 0 |
| Reserve (4Fe–4S / N₂) | ≥ 380 | Not spent on 2Fe–2S |

### Kill rules

- C1 shows no small-subspace advantage → drop the hybrid entry and keep only the scientific comparison.
- Emulator X\_Q ≤ 0 or a negative complement test → no HQC spent; write up the matched negative result.
- Primary tranche X\_Q ≤ 0 → no replication; ledger the spend and report it.
- FCI residual stalls above 10⁻⁵ after all remedies → submit the enclosure from the best vector (µHa width) and state why.

## Risks and open questions

The biggest risk to the classical entry is time: issue #239's author could publish a converged result first, so Phase B should start the day the server frees up.

| Risk | Effect | Mitigation |
| --- | --- | --- |
| Small gap in the even-spin sector | Wider enclosure | The correction scales with σ², so push the residual further |
| A root missed by the iterative solver | Enclosure premise fails | Several starting vectors plus an independent DMRG SU(2) solve |
| 2-root Davidson is slow at large `max_space` | Phase B slips | Time one H·c first; plan iterations from that |
| Time-evolution circuit costs several HQC per shot | Tranche under 100 shots | Core-only circuit or fewer time points; decide from pricing |
| "SQD is just FCI" criticism of the hybrid entry | Entry not credible | Report subspace size against C1's curves and all matched controls |
| Another group submits first | Entry less novel | Prioritize the enclosure, which no entry has |

Housekeeping to clear before any submission:

- [ ] Ledger the 7.98 HQC H2-1 smoke job (canonical status still says 0 HQC).
- [ ] Fix the 8 promotion-manifest hashes recorded from CRLF copies.
- [ ] Restore the missing "D. What methods did we try?" section in `research/2fe2s/README.md`.
- [ ] Commit the reconciliation work on `2fe2s`.

Open questions:

- How does the tracker want a certified lower bound presented?
- What is the wall time of one full-CAS H·c on the server? Phase B's schedule depends on it.
