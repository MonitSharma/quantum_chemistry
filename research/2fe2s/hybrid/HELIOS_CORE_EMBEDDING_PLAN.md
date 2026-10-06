# 2Fe–2S on Helios: quantum core, classical environment

> **Historical architecture proposal.** This document does not govern the
> current mechanism experiment. The authoritative study is
> [Dynamical SCI v1](DYNAMICAL_SCI_V1_PROTOCOL.md); hardware/provider use is
> forbidden during its Stages 1–3. Revisit this architecture only through a
> separately reviewed future protocol.

Status: `STAGE 0 COMPLETE; STAGE 1 RUNNING; ZERO-HQC; NO PROVIDER OR HARDWARE EXECUTION AUTHORIZED`

This historical proposal was written to fill in Phase C of the
[closing plan](../CLOSING_PLAN.md). Its sentinel-based controls and gates do
not govern the current experiment; use the [Dynamical SCI v1
protocol](DYNAMICAL_SCI_V1_PROTOCOL.md). The architecture proposed here was
that **the quantum computer handles only the strongly correlated Fe–Fe core,
and classical code handles everything else.**

## 1. What "better than classical" can mean for 2Fe–2S

The classical problem is solved to the µHa level:

| Classical result | Energy above certified full CAS |
|---|---:|
| Full-CAS FCI (certified Rayleigh quotient) | 0 |
| QAT issue #239 Davidson | −0.13 µHa |
| DMRG M=4000 | +2.48 µHa |
| HCI (tracker reference) | +184 µHa |

No quantum or hybrid method can give a lower variational energy than a
converged full-CAS eigenvector, so **"a better energy than classical" is not a
possible outcome on this molecule.** Aiming for it would spend HQC on a question
whose answer is already known. Three outcomes are possible and worth reporting:

| Claim | Metric | Classical comparison |
|---|---|---|
| **Hybrid tracker entry** | Variational energy below HI-VQE (−116.6046821 Ha, 927 µHa above full CAS) | HI-VQE, HCI |
| **Compactness** | Subspace size needed to reach 927 µHa and 100 µHa | Oracle top-K curve from the FCI vector (C1) |
| **Incremental quantum utility** | `X_Q(B)`: the gain from quantum samples minus the gain from the best matched classical proposer at the same budget | EN-PT2, residual proposer, MPS sampling, random |

The honest headline, if every gate passes, would read: *a Helios-sampled,
classically diagonalized subspace of size K reaches E, below the accepted hybrid
reference; matched classical proposers at the same budget reach E′.* The
purpose is to calibrate the pipeline on a system with exact answers before
4Fe–4S, where the classical answer is not known.

## 2. Why split the problem

About 30 earlier sampler families ran on all 40 qubits, and all of them
stayed 140–320 mHa above full CAS
([closeout](../../../docs/status/QUANTUM_SAMPLING_CLOSEOUT.md), figure below).
The shallow Givens/Jastrow/LUCJ circuits were close to Gaussian, collapsed onto
Hartree–Fock, and never reached the determinants that carry the
antiferromagnetic Fe–Fe coupling.

![Historical sampler closeout](../figures/sampler_closeout.png)

The chemistry says where the hard part is. Formally both irons are Fe(III),
each d⁵ high spin. Ten unpaired d electrons in ten Fe-3d orbitals couple
antiferromagnetically to an overall singlet, and that spin coupling is the
strongly multi-configurational part of the wavefunction. The other
orbitals, bridging-S and ligand orbitals, are mostly doubly occupied. Their
correlation (ligand-to-metal charge transfer, dynamic correlation) is
weaker and suits low-order excitations and perturbation theory, which
classical code does well.

That gives a natural split, to be confirmed with data rather than assumed:

| Part | Orbitals (estimate) | Electrons | Qubits | Treated by |
|---|---|---|---|---|
| **Core**: Fe-3d (± µ-S 3p) | 10–12 | 10–14 | 20–24 | Helios: sample configurations |
| **Environment**: remaining S/ligand | 8–10 | 16–20 | none | Classical: singles/doubles out of the environment, PT2 screening |

A 20–24-qubit core circuit can be several times deeper than a 40-qubit
circuit at the same total gate error, and every qubit it uses is doing the
hard work.

**An important caveat for any write-up:** a 10-orbital core has only
C(10,5)² = 63,504 determinants, which is trivial for classical FCI. On
2Fe–2S the quantum core is therefore a *rehearsal with an exact answer key*.
It is not a place where classical computing fails. That is its value: every
hardware sample can be scored against the exact core ground state. The same
pipeline becomes interesting on 4Fe–4S, where the Fe-3d core alone is about 20
orbitals.

## 3. Architecture

```mermaid
flowchart LR
    subgraph C0["Classical: before any shot"]
        MI["DMRG orbital entropies<br/>+ mutual information"] --> CORE["Choose core<br/>(10–12 orbitals)"]
        CORE --> HC["Core Hamiltonian<br/>(environment as mean field)"]
    end
    subgraph Q["Helios (20–24 qubits)"]
        REF["Broken-symmetry /<br/>spin-coupled reference"] --> EV["e^{-iH_core t}<br/>2–3 short times"] --> SH["Measure<br/>bitstrings"]
    end
    subgraph C1["Classical: after shots"]
        FIL["Filter N, M_S<br/>+ configuration recovery"] --> EMB["Core strings ⊗<br/>environment reference"]
        EMB --> EXP["Environment singles/doubles<br/>(PT2-screened)"] --> DIAG["Diagonalize, replay,<br/>⟨S²⟩, residual"]
    end
    HC --> REF
    SH --> FIL
```

### Stage 0: find the core (classical, zero HQC)

- Stage 0 is complete from the replay-certified retained M=2000 MPS. Single-orbital entropies and canonical occupations were mapped through the recorded DMRG-to-FCIDUMP orbital ordering. The installed Block2 true two-orbital MI/NPDM binding failed with a pybind conversion error, so the pair diagnostic is explicitly a `number_covariance_proxy`, not mutual information. Frozen candidate orbital lists and hashes are recorded in the dated [core-oracle progress report](../CORE_ORACLE_PROGRESS.md).
- Build the core as the orbitals with the largest entropies plus the
  pairs with the strongest mutual information. Prefer 10 orbitals (20 qubits);
  grow to 12 only if Stage 1 shows the extra orbitals are worth it.
- Build the core Hamiltonian with the environment frozen at its mean-field
  (Fock) contribution. Record its hash next to the parent `bd6ef…` hash.

### Stage 1: oracle ceiling for the split (classical, zero HQC; the decisive gate)

Before anything touches a quantum device, answer: **if the quantum core
sampler were perfect, could this pipeline reach a hybrid entry?**

1. Solve the core exactly with classical FCI (63,504 determinants for 10 orbitals).
2. Take the top-n core configurations for n = 10 … 63,504 and pair each with the
   environment reference.
3. Add environment singles and doubles, screened by EN-PT2 at a few thresholds, and
   diagonalize in the full 20-orbital Hamiltonian.
4. Plot energy above full CAS against total subspace size, next to C1's oracle
   top-K and α×β product-space curves from the FCI vector.

Decision:

- If the curve never goes below 927 µHa (HI-VQE) at a subspace size well below
  the full space, **stop**. The core/environment split loses too much, and no
  quantum sampler can fix that. Either grow the core or fall back to the plan's
  40-qubit C3 route.
- If it goes below 927 µHa, the **smallest n that does so is the target a
  quantum sampler must hit.** Every later stage is measured against that n.

This stage uses no hardware, but selected-space costs grow steeply with the number of determinants; the live run has already shown multi-hour points at K≈40,000–46,000. See the dated [interim report and plots](../CORE_ORACLE_PROGRESS.md) for measured timings and remaining work.

### Stage 2: the core sampler (emulator, zero HQC)

- **Initial state:** a broken-symmetry determinant (Fe₁ spin up, Fe₂ spin
  down) or a short superposition of spin-coupled configurations. Not
  Hartree–Fock: that is where the earlier samplers got stuck.
- **Evolution:** e^{−iH_core t} at 2–3 short times, as in sample-based Krylov
  diagonalization, with a low-rank double-factorized Trotter step. Choose the
  times from the core spectrum. Stage 1's exact core solution gives the spin-ladder
  gaps, so t can be matched to the Heisenberg exchange time scale.
- **Emulation:** exact statevector at 20–24 qubits, then a noisy emulator
  with the published Helios error model.
- **Scoring against the answer key:** the fraction of the exact core
  ground-state weight recovered after n unique configurations (oracle-only,
  after samples are frozen), and the Stage 1 pipeline energy using the
  sampled core configurations in place of the exact top-n.

### Stage 3: matched controls (emulator, zero HQC)

Give every proposer the same core budget B = 100, 250, 500, 1000 configurations and
the same Stage 1 environment expansion and diagonalizer:

- the quantum core sampler (noiseless and noisy emulation);
- MPS sampling of the core, from the M=1000/2000 state;
- EN-PT2 / HCI-style selection inside the core;
- sector-valid random core configurations.

The primary score is `X_Q(B)` from the sentinel plan, plus the complement
test `E(C ∪ classical B ∪ quantum B)` against `E(C ∪ classical 2B)`.

**Expect the classical controls to be strong.** In a 63,504-determinant core,
HCI-style selection is close to exact, so `X_Q > 0` on 2Fe–2S is unlikely.
The plan treats that as a publishable result, not a failure. The hardware
run is still worth doing when noisy-emulator samples beat random and MPS sampling
and reach Stage 1's target n. It then shows that the hardware pipeline works
end to end, but it must be reported as a demonstration, not as quantum utility.

### Stage 4: Helios

Follow C5 of the closing plan and the sentinel plan's approval gates:

1. Freeze the core, circuit, times, decoder and scoring script. Record their hashes.
2. Compile to Helios native gates with Guppy/HUGR and price the exact program
   with the syntax checker (`Helios-1SC`) using the existing cost tooling
   ([`docs/04_RUNNING_HELIOS_HARDWARE.md`](../../../docs/04_RUNNING_HELIOS_HARDWARE.md)).
3. 10-shot smoke test → one pre-registered primary tranche → replication only if
   the primary passes.
4. Run the classical post-processing (configuration recovery, core ⊗ environment
   embedding, environment expansion, diagonalization) and certify the final
   energy with independent Rayleigh replay, particle number, ⟨S²⟩ and residual.

## 4. Helios resource sketch

These are planning estimates to be replaced by the compiled, priced numbers
from Stage 4 step 2.

| Quantity | 20-qubit core (10 orbitals) | 24-qubit core (12 orbitals) | 40 qubits, full CAS |
|---|---|---|---|
| Two-qubit gates per double-factorized Trotter step (rough) | 10³ | 1.5–2×10³ | 5–10×10³ |
| Trotter steps per time point | 1–2 | 1–2 | 1 |
| Can the exact answer be checked classically? | Yes, core FCI | Yes, core FCI | Only through the retained FCI vector |

Helios has 98 all-to-all-connected qubits, so qubit count is never the
constraint here. The constraints are two-qubit gate count (noise) and HQC.
Pick depth so that the expected number of two-qubit errors per shot,
roughly n₂q × ε₂q, stays near or below 1, using the current published
Helios ε₂q.

**Packing:** with 98 qubits, a 20-qubit core circuit could run as three or four
independent copies (different times or seeds) in one program. Check with the pricing
tool whether this lowers HQC per useful sample before relying on it.

HQC tranches follow the closing plan: smoke ≤ 20, primary ≤ 300, replication ≤
300, with at least 380 held back for 4Fe–4S and N₂. The earlier shallow
40-qubit circuit cost 0.8–0.9 HQC per shot on H2-1. A deeper core circuit may
cost more per shot. Decide shot counts from pricing, not from this table.

## 5. Code to write (zero-HQC stages)

| Component | Purpose | Builds on |
|---|---|---|
| `chemistry/embedding/core_hamiltonian.py` | Core selection, core FCIDUMP with frozen-environment Fock term, hash record | [`dmrg_mutual_info.py`](../../../chemistry/screening/dmrg_mutual_info.py), FCIDUMP tooling in `chemistry/validate/` |
| `chemistry/embedding/core_env_expand.py` | Core configurations ⊗ environment reference, PT2-screened environment singles/doubles, variational diagonalization | [`chemistry/budget_sqd/`](../../../chemistry/budget_sqd/) selected-space diagonalizer and [`external_residual.py`](../../../chemistry/budget_sqd/external_residual.py) |
| `scripts/analysis/oracle_core_ceiling.py` | Stage 1 curve and decision | the two modules above |
| `chemistry/sqd/core_time_evolution.py` | Broken-symmetry preparation + double-factorized Trotter, Guppy export | [`chemistry/sqd/lucj_to_guppy.py`](../../../chemistry/sqd/lucj_to_guppy.py), [`compile_helios_metrics.py`](../../../chemistry/budget_sqd/compile_helios_metrics.py) |
| `scripts/analysis/core_matched_controls.py` | Stage 3 `X_Q(B)` and complement test | sentinel-plan scoring definitions |

Each component needs a unit test on a small fixture, for example a toy
4-orbital core inside an 8-orbital Hamiltonian where exact FCI is instant.
Every result it produces must pin the parent Hamiltonian hash.

## 6. Kill rules

| Condition | Action |
|---|---|
| Stage 0 entropies show no clear 10–12-orbital core | Use the 40-qubit route (closing plan C3) instead |
| Stage 1 exact-core ceiling cannot reach 927 µHa at a subspace much smaller than 240M | Stop the core route; no HQC spent |
| Noisy emulator core samples do no better than random or MPS sampling | No HQC; write up the matched negative result |
| Pricing puts the primary tranche above 300 HQC | Shorten the circuit (fewer leaves or times) or stop |
| Primary tranche fails the emulator-predicted target | No replication; ledger and report |

## 7. Timeline

This runs alongside Phase B of the closing plan. Weeks count from Phase A
completion.

| Week | Work | HQC |
|---|---|---|
| 0–1 | Stage 0: entropies, core choice, core Hamiltonian | 0 |
| 1–2 | Stage 1: oracle-core ceiling; **go/no-go** | 0 |
| 2–4 | Stage 2: sampler on statevector and noisy emulator | 0 |
| 4–5 | Stage 3: matched controls; **hardware gate** | 0 |
| 5–6 | Stage 4: compile, price, smoke test, primary tranche | ≤ 320 |
| 7–8 | Replication (if earned), final energy, hybrid entry or negative write-up | ≤ 300 |

## 8. Note on DMRG extrapolation (closing plan, Phase A step 2)

The three replay-certified bond dimensions do not support a straight-line
extrapolation of energy against discarded weight. A linear fit through M =
1000, 2000 and 4000 puts the extrapolated energy 10.8 µHa *below* the full-CAS
value, much further below than the #239 Davidson result (0.13 µHa). A fit
through M = 2000 and 4000 alone lands 0.9 µHa *above* the full-CAS value,
which cannot be the exact energy because full CAS is a variational upper
bound. The M=1000 state came from a different run protocol (18 threads,
separate refinement), and at M=4000 the discarded weight stops being a clean
proxy for the energy error. Report the extrapolation, if at all, as
"inconsistent between fit windows". Do not use it as the independent
estimate Phase B leans on; the independent DMRG SU(2) second-root solve is
the better cross-check.

![DMRG error against discarded weight](../figures/dmrg_discarded_weight.png)


## Zero-HQC Stage-1 final result (2026-09-27)

Stage 0 and Stage 1 are complete. The complete 70-point Stage-1 grid returned `NO_GO_CORE_SPLIT`. Best core10/core12 energies are −116.44404603183413/−116.44567042095295 Eh, both above the HI-VQE threshold. These are classical oracle-ceiling results, not sampler or hardware results. See the [final report](../CORE_ORACLE_PROGRESS.md).
