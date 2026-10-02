# Helios-1 plan: correlated full-active-space sampling

Date: 2026-10-02 (Asia/Singapore). Status: **ZERO-HQC PREPARATION COMPLETE; NOT HARDWARE READY**.
Budgets supplied by the user: 1,000 hardware HQC and 5,500 emulator HQC.
No paid jobs are submitted by this document or its plotting tools.

## Executed preparation

See the [preparation evidence](../../../results/2fe2s_helios_preparation_20261002/README.md)
for exact artifacts. The physical-H/S² fixtures and saved-vector replay passed,
confirming that the earlier penalized residual did not certify a physical
singlet. Published SQD integrals match the canonical Hamiltonian byte-for-byte.
A bounded public-sample projection replay passed; its decoder and the full
published large-space result are not independently reproduced.

Three unfitted joint 40-qubit probes compile and have free Helios-1SC quotes:
100 shots cost at most 71/104/86 predicted HQC for A/B/C at 95% confidence.
These price the exact initialized programs, not a future fitted finalist.
All initial 256-shot ideal tests were HF-only. A subsequent 27-point scale scan
found a small sampled-space singlet at −116.22176028197556 Eh, reproduced at
three new seeds with projected residual 5.86e-14 Eh. It is still 382.922 mEh
above the provisional HI-VQE target. The lowest raw point failed the spin gate.

All bounded server preparation jobs completed under nohup. Paid jobs=0,
HQC spent=0. No circuit training, matched classical-control panel or hardware
promotion is claimed. The next substantive task is fitting a richer sampler;
the current initialized probes do not justify a paid run.

## Decision and purpose

The recommended candidate is a shallow, **joint 40-qubit LUCJ/UCJ-derived
sampler with explicit opposite-spin correlation**, followed by spin-validated
classical selected-space diagonalization of the full CAS(30e,20o) Hamiltonian.
This is my proposed best chance for a transferable pilot, not a demonstrated
winner or a prediction that 1,000 HQC buys a quantum energy record.

The QPU prepares and samples the correlated state. Classical machines construct
the Hamiltonian, choose a bounded support, restore symmetries where justified,
diagonalize, and verify the result. The full active-space Hamiltonian remains
in the energy solve; no frozen core10/core12 replacement is used. Classical
processing remains a substantial cost, particularly for 4Fe–4S.

Primary scientific ambition: a reproducible physical singlet Rayleigh energy
below the strongest independently verified, comparable published quantum/hybrid
result. The existing recorded HI-VQE comparison is −116.6046821 Eh, with a
planned 0.2 mEh margin at −116.6048821 Eh. Beating the classical Phase-B energy
is not required. That HI-VQE value is **not yet a verified global quantum record**.
Secondary outcome: characterize a transferable hardware sampler and its noise
response, explicitly without claiming the primary energy ambition was met.

## Why change direction

The completed October follow-up passed MPS conversion and occupation checks,
but all nine sampled cases failed the combined acceptance gates. The only
solver-converged stage was the one-determinant HF control. Best raw energy
−116.42539164869234 Eh is 179.290 mEh above HI-VQE and is not an accepted singlet.
The proposed next experiment does not reuse independent 20-qubit spin samplers
or require a classically solved full-CAS/MPS wavefunction as circuit input.

The published SQD work used LUCJ orbital rotations and same-/opposite-spin
density interactions, with quantum sampling and classical energy evaluation,
including both iron–sulfur clusters. Its 4Fe–4S computation also used a large
distributed classical solve. It supports the architecture, not our budget or
an advantage claim. [SQD paper](https://arxiv.org/html/2405.05068v3)

DF-SQD is a relevant alternative: its Hamiltonian-derived orbital proposals
and correlated pair seeds do not require an exact ground-state vector. However,
its initial reported hardware ensemble and large retained spaces do not establish
that adaptive feedback or our much smaller budget succeeds. Treat it as a
comparison candidate after the baseline reproduction, rather than another
unbounded method search. [DF-SQD preprint](https://arxiv.org/html/2609.01264v1)

Helios has 98 physical qubits and all-to-all connectivity. That accommodates
40 data qubits, and potentially 72 data qubits for a CAS(54e,36o) 4Fe–4S model;
capacity alone establishes neither circuit fidelity nor affordability. Fermionic
encoding costs still apply despite physical connectivity.
[Quantinuum Helios](https://www.quantinuum.com/products-solutions/quantinuum-systems/helios)

## Stage 0 — comparable benchmark, before further chemistry campaigns

1. Pin the canonical LF FCIDUMP SHA-256
   `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`, ECORE,
   20 orbitals, 30 electrons, (15α,15β), determinant encoding and orbital order.
2. Audit HI-VQE provenance and the published SQD/DF-SQD definitions: geometry,
   basis, effective potentials, orbital transformations, active Hamiltonian,
   energy offsets, spin sector and variational versus perturbative energies.
   Equal CAS size alone is insufficient. No direct comparison of incompatible
   total-energy numbers is allowed.
3. Reproduce a small released hardware-data subset with its own matching
   integrals and decoder. It validates post-processing; it cannot be relabeled
   as a result on our Hamiltonian. Record a commit/hash for every external input.
   The authors release integrals, raw samples, circuit templates, hardware
   energetics and uniform-sampling controls.
   [SQD data repository](https://github.com/jrm874/sqd_data_repository)
4. Freeze `benchmark_comparison.json` with accepted target, evidence and any
   unresolved comparison. Until this exists use the wording “recorded HI-VQE
   comparison”, not “best-ever quantum result”.

Exit: decoder and matrix-element parity reproduced; benchmark identity resolved
or the record ambition explicitly left unverified. Paid HQC: zero.

## Stage 1 — correct the energy/spin backend once

The October penalty residuals were small while physical residuals were large.
That can occur for a penalized operator in an incomplete spin space; it is not
proof that the physical eigensolver converged. Diagnose this with a standalone
saved-vector replay, not another production parameter sweep.

- Independently reconstruct projected physical H and the spin operator on a
  small nontrivial open-shell fixture and a frozen 2Fe–2S support. Check their
  ordering, hermiticity, spin-operator action and spin-completion requirements.
- Compare an unpenalized physical solve with the penalized solve on identical
  supports. Do not use the penalty eigenvalue as the chemistry energy.
- Use a genuinely singlet-adapted basis if available and independently validated,
  or complete the determinant support under the required spin exchanges before
  checking S². Merely including swapped alpha/beta partners or equal half-string
  sets does **not** establish singlet closure. If closure exceeds the declared
  space cap, report that cost and stop or revise the cap before running.
- Acceptance: normalized physical Rayleigh replay agrees within 1e−8 Eh;
  physical **projected** residual <1e−7 Eh; |S²|<1e−5; solver convergence.
  A projected residual does not certify the omitted full-space residual or an
  exact ground-state enclosure. Optional penalty diagnostics remain separate.

Fulqrum's existing Q1 matrix-element/eigenpair parity is useful backend evidence.
Its `FULQRUM_STRONG_GO` is an implementation decision, not a quantum-sampler GO.
Do not extrapolate its K≤10,000 measurements to million-dimensional supports.

## Stage 2 — freeze three affordable circuit candidates

Use one joint occupation register, alpha orbitals 0–19 and beta 20–39, with
an explicit bit-order manifest. Start from an affordable HF or compact
multireference seed; compare both only if their preparation is costed. Derive
parameters from the Hamiltonian, stable approximate CC amplitudes where available,
or compact selected CI. Exact full-CAS amplitudes, full MPS fitting and reference
energies are excluded from the transferable training objective.

The LUCJ-derived layer is orbital rotation → density correlations → inverse
orbital rotation. Include selected opposite-spin terms linking the Fe-centered
correlation network as well as same-spin terms. Diagonal density phases alone
do not change measurement probabilities; the surrounding noncommuting rotations
are essential. Spatial labels require orbital-analysis provenance, not guesses
from canonical indices. Preserve Nα and Nβ ideally; validate total spin separately.

| Candidate | Purpose | Limit |
|---|---|---|
| A: sparse one-layer coupled-spin circuit | Maximize shots for a shallow correlated proposal | Hamiltonian/approximate-state ranked sparse rotations and J terms |
| B: one-layer circuit with richer opposite-spin terms | Test whether extra correlation is worth fewer shots | Same training and selection budget as A |
| C: two-layer version of A | Test expressiveness versus cost | Retain only if its cost-matched ideal result improves |

Freeze candidate count at three and one training protocol. Use the same
post-processing caps and five independent local sampling seeds. Pilot shot
counts come from each candidate's **own free Helios-1SC quote**, not the old
20-qubit scaffold table. Local ideal simulation must fit available resources;
a 40-qubit statevector is not assumed. Record approximation errors and checkpoint
convergence for any tensor-network simulator.

Compare same-shot HF/Gaussian proposals, the current affordable classical
residual/two-hop proposer, and an opposite-spin-phase ablation. These controls
measure attribution and help select circuits. Beating the best classical energy
is not a promotion requirement. Any orbital optimization must transform all
integrals consistently and remain within the frozen training budget.

## Stage 3 — free exact-circuit costing and ideal decision

Upload only syntax-checker programs, then request Helios-1SC cost estimates for
the **actual fitted/compiled** circuits and measurement/postselection logic.
Save source and compiled hashes, target, native gate counts, shots, quote
confidence and maximum predicted HQC. Check an exact target allow-list; a device
name containing Helios is insufficient. No paid execute call is part of costing.

The October quotes (590/330/228 shots per spin per replicate at a total 750 HQC)
were for unfitted separate 20-qubit scaffolds. They do not price this 40-qubit
proposal. There is no defensible new shot promise until the new quotes exist.

At quoted shot counts, use fixed support/expansion limits and compare identical
processing across candidates. The record-oriented promotion gate is a valid
energy below the verified target by ≥0.2 mEh in at least four of five independent
ideal panels, with all replay/convergence/spin checks passing. This is a proposed
decision rule, not an established robustness guarantee. If none passes, close
the record-oriented campaign under the present budget; do not silently turn a
failed gate into a hardware demonstration.

## Stage 4 — emulator and hardware budget envelopes

These are spending **ceilings**, not quotes or present balance confirmations.
No credits have been spent by this update. Paid execution needs a concrete
passing finalist, exact quotes and the user's execution authorization.

| Emulator allocation | Maximum HQC | Release condition |
|---|---:|---|
| Noise/decoder pilot on finalist | 1,000 | Stages 0–3 pass |
| Independent noise-aware replicas | 3,000 | Pilot passes sector, replay and support gates |
| Reserve | 1,500 | Specific documented failure/uncertainty warrants it |
| Total | **5,500** | Unused allocations remain unused |

Verify the available emulator's qubit, noise-model and simulation restrictions
before use. If it cannot simulate the finalist, do not assume an unrestricted
40-qubit noisy emulator; revise the design or leave its allocation unused.

| Helios-1 allocation | Maximum HQC | Purpose |
|---|---:|---|
| First pilot | 100 | Verify decode, symmetry yield and support discovery |
| Opposite-spin ablation/reference | 150 | A predeclared attribution check if affordable |
| Three independent main batches | 600 (200 each) | Reproducibility, one frozen finalist |
| Reserve | 150 | One justified continuation, no unbounded optimization |
| Total | **1,000** | Actual program quotes must fit each envelope |

The syntax checker determines shots in each envelope. If 100 HQC cannot buy an
informative pilot, consolidate or revise allocations **before** submission and
rerun cost-matched ideal panels. If the emulator finalist fails the primary gate,
keep hardware credits; no hardware “GO” is manufactured from the desire to run.
Hardware pilot acceptance thresholds must be frozen from emulator distributions
for valid-sector fraction, unique support and energy, not chosen after seeing
the hardware data. Save raw shots before recovery; report discarded/recovered
fractions, classical support added, time and memory separately.

## Transfer to 4Fe–4S

Transfer the Hamiltonian-driven parameter recipe, paired-spin circuit structure,
decoder, symmetry/replay checks and resource-aware support selection. Do not
transfer exact 2Fe–2S amplitudes or assert its numerical performance scales.
First verify the actual 4Fe–4S Hamiltonian/sector; CAS(54e,36o) is a prospective
72-qubit model, not an assumption about every 4Fe–4S problem.

A shallow local-correlation pilot is plausible on qubit capacity, but inter-Fe
correlation, sampling needs, spin completion and selected-space diagonalization
can grow sharply. DMRG/selected CI may still provide approximate classical
references even when exact diagonalization is inaccessible. Cost the scaled
circuit and measure classical memory/time before promising a ground-state solve.

## Deliverables and stop rule

Completed deliverables: pinned benchmark comparison, physical-H/spin replay
certificate, three unfitted circuit manifests with exact-program free SC quotes,
bounded public-sample replay, and ideal initialization screening. Remaining:
three fitted circuit manifests, fitted-program SC quotes, matched controls,
the five-seed cost-matched ideal panel and noise-aware finalist report. One
finalist or a documented no-go follows that bounded comparison. Initialization
screening does not replace these remaining gates.

Stop repeating the independent-spin MPS recovery campaign. Do not launch new
overnight chemistry work, submit paid jobs, or claim record readiness from this
planning update. A small transferable demonstration is a separate user decision
if the record-oriented budget gate fails.
