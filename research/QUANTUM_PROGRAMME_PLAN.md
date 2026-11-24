# Quantum programme plan, from 4 November 2026

Status: **RESUMED 6 November 2026.** The accepted execution order and updated budget are in
[HYBRID_CAMPAIGN_20261106.md](HYBRID_CAMPAIGN_20261106.md), which supersedes conflicting sequencing,
training objectives and hardware envelopes below. Preserve historical Phase 0 measurements.

The primary optimization target is final reconstructed energy versus total resources, including
classical preparation and reconstruction. Prepared-state energy is a diagnostic. Compare ordinary
DMRG and strong selected-CI controls as well as same-space ablations. Teacher sampling is a useful
control, not an information-theoretic lower bound on every proposal distribution.

## 1. What the proposal gets right, checked against the code

| Proposal claim | Check | Consequence |
|---|---|---|
| LUCJ "optimization" does not optimize energy | `chemistry/sqd/lucj.py` passes `optimize=` to ffsim `UCJOpSpinBalanced.from_t_amplitudes`, which fits the t2 factorization | No energy-trained circuit exists yet; this is the first quantum work item |
| Candidate C adds no expressivity | `prepare_helios_joint_sampler.py` repeats the same `V · D · V†` block with the same parameters; the diagonal phases commute, so two layers equal `V · D² · V†` | C is A with doubled phase angles. Its quote (86 HQC per 100 shots) priced nothing new. Retire C |
| The ML negative result is narrow | `docs/ml_proposal/ML_PROPOSAL_DECISION.md` rejects a linear occupation ranker on reduced N₂ transfer | Joint generative models remain untested |
| Spin is the blocking issue | No retained product-space state passes the Stage 1 gate; S × S is not closed under spin flips | Spin-safe reconstruction comes before any sampler comparison |

The literature numbers in the proposal (QiankunNet-QSCI, Q-WAVE, PIGen-SQD, the polynomial UCJ-energy
algorithm and others) were not re-verified here. Several of those preprints are recent; read the
primary source before citing a number.

## 2. Two additions to the proposal

**2Fe–2S is the only target where the circuit can be simulated exactly.** In the (15α, 15β) sector the
state has C(20,15)² = 15,504² ≈ 2.4 × 10⁸ amplitudes (3.8 GB complex). ffsim works natively in that
sector, so any number-conserving 40-qubit circuit (UCJ, spin-coupled correlators, compiled MPS) can be
applied, its energy and ⟨S²⟩ computed exactly, and its ideal samples drawn, on one server NUMA node.
N₂ (C(28,7)² ≈ 1.4 × 10¹²) and 4Fe–4S cannot be handled this way. This lets you:

- train circuits on the exact energy without hardware, before any polynomial-cost shortcut is needed;
- separate circuit error, sampling error and reconstruction error exactly;
- run Arms A–D of §4 completely in ideal simulation and spend HQC only on confirmation.

**Keep two lanes, as the closeout requires.** The October plan excluded exact full-CAS amplitudes from the
transferable training objective, while the new proposal trains on retained vectors. Both are useful if
labelled:

- **Oracle-informed lane (2Fe only):** teacher = Phase-B full-space vector. It measures how good a
  preparation *can* be and what each loss costs. It cannot support a claim about 2Fe energies.
- **Deployable lane:** teacher = information available without the answer (CCSD, small SCI, low-M DMRG,
  blind Stage B ladder). It supports energy claims and is the lane that transfers to 4Fe–4S, where the
  M = 3000 DMRG is itself a legitimate deployable teacher.

Every result file records its lane.

## 3. Work packages and gates

Phases 0 and 1 are classical and cost 0 HQC. Each gate is a stop point: if it fails, stop and record it.

### Phase 0: foundations (start here)

**WP0.1 Teacher package.** Add one loader with one on-disk schema for retained states:

- 2Fe Phase-B full vector, 2Fe Stage A product-space vectors (`U`, `S`, `c` in the existing `.npz` files);
- N₂ and 4Fe–4S SU(2) DMRG states, through `chemistry/reduced/expand_su2_csf_determinants.py`, which already
  expands CSFs into determinants with coherent summation.

Required metadata: FCIDUMP SHA-256, orbital transformation matrix, bit order (α 0..n−1, β n..2n−1),
(Nα, Nβ), normalization, sign convention, physical energy, ⟨S²⟩, projected residual, lane.
*Gate:* re-evaluating each package in a fresh process reproduces the recorded energy to 10⁻⁸ Eh and ⟨S²⟩
to 10⁻⁸, using `scripts/server/fe2s_replay_vector.py` for 2Fe.

**WP0.2 Spin-complete selected spaces.** Replace the same-set α × β product space with
configuration-complete spaces: group determinants by spatial occupation (doubly occupied set D, singly
occupied set O) and include all C(|O|, |O|/2) Sz = 0 spin distributions of each kept pattern. Then
diagonalize the physical Hamiltonian with no penalty (SBD or the fixed-subspace solver; `psci` assumes a
product space). Measure the cost first:

1. Take the support of `natural_10000`, count its spatial patterns, report the completed dimension.
2. Re-solve at a matched dimension cap and at full completion.

*Gate:* the Stage 1 tolerances together, |⟨S²⟩| < 10⁻⁵ and projected residual < 10⁻⁷ Eh, with the
energy compared at equal **completed** dimension. Everything downstream (every arm, every sampler) uses
this reconstruction. A CSF-basis solver is the alternative if completion inflates the space too much.

**WP0.3 Teacher-sampling control.** Draw shots directly from the teacher's |C(α,β)|² (the joint shot model
already exists in `coverage()`), push them through WP0.2, and record energy versus shot count.
This is the bar every circuit must beat: a circuit that only reproduces its teacher's distribution
adds nothing that classical sampling of the teacher does not.

### Phase 1: trained circuits in exact 2Fe simulation (0 HQC)

**WP1.1 Energy-trained UCJ (Family A).** One layer, CCSD-seeded, optimized on the exact ffsim energy,
with an independently parameterized final orbital rotation. A second layer only with independent
parameters, and only if it improves the downstream WP0.2 energy at matched compiled cost.

**WP1.2 Spin-preserving alternative (Family B).** Spin-free orbital rotations plus the spin-scalar
Jastrow J = Σ u_p n_pα n_pβ + Σ v_pq n_p n_q on a singlet or spin-coupled reference. Measure ⟨S²⟩
of the prepared state exactly, not just of the reconstructed space.

**WP1.3 Compiled teacher (Family C).** Compress the teacher through a small bond-dimension ladder and
compile each at several native two-qubit budgets. Report overlap, energy, ⟨S²⟩ and downstream energy
against gate count. Account for the SU(2)-to-qubit MPS bond-dimension expansion explicitly.

**WP1.4 Orbital choice.** Localized, natural and one preparation-oriented basis, all from the same FCIDUMP
with stored transformation matrices. Choose on downstream energy per compiled two-qubit gate.

For every candidate record: native 2-qubit count, free Helios-1SC quote, sector yield, unique
configurations per shot that survive selection, final WP0.2 energy, ⟨S²⟩, residual.
*Gate:* at least one family beats the WP0.3 teacher-sampling control and the blind Stage B ladder at
equal completed dimension in ≥ 4 of 5 independent sampling seeds.

### Phase 2: learned proposals (0 HQC)

In increasing cost: (a) cluster-aware recovery on existing sample sets; (b) a small joint autoregressive
proposer p(α) p(β | α) or RBM, trained on teacher configurations plus residual-scored candidates;
(c) a Transformer only if (b) shows a reproducible gain limited by model capacity. The existing residual
ranker is the baseline. Count training and label-generation compute.
*Gate:* improvement over the residual baseline on held-out seeds and, for N₂, held-out geometries.

### Phase 3: four-arm campaign (emulator, then hardware)

| Arm | Seed | Proposal / refinement |
|---|---|---|
| A | Best deployable classical seed | Residual / selected CI |
| B | Same | Learned proposer |
| C | Seed + circuit samples | Residual / selected CI |
| D | Same as C | Learned proposer |

AI benefit: B − A and D − C. Quantum benefit: C − A and D − B. Same Hamiltonian, WP0.2 reconstruction,
dimension cap, stopping rule and classical budget. Run the whole table first in exact ideal
simulation, then on the emulator with the finalist only, then hardware only if the
pre-registered ideal gate passes. Freeze the acceptance thresholds before seeing hardware data.
Fit inside the existing envelopes: one 100 HQC pilot, three 200 HQC batches, 150 HQC reserve.
Paid execution needs your explicit authorization.

### Phase 4: phase-sensitive pilots (later)

Two-to-four-state generalized eigenproblem (one compact anchor plus orthogonalized corrections) and the
mixed estimator, both on 2Fe first, where the known answer separates statistical error from estimator
bias. Proceed only when the WP1 circuits are cheap enough that cross terms fit the budget and the
predicted |g|²/(e_q − E_C) exceeds measurement error.

### Deferred

Transformer-scale neural refinement, shadow-AFQMC, hardware VQE loops, TNQE sweeps, QPE. Reopen each
only when an earlier pilot identifies the specific bottleneck it addresses.

Note (2026-11-09): [arXiv:2611.08151](https://arxiv.org/abs/2611.08151) runs ML-accelerated shadow-AFQMC
on 2Fe–2S CAS(30e,20o) at 40 qubits on Willow with ~3×10⁸ snapshots. That shot count is far outside the
Helios HQC allocation, so hardware shadow-AFQMC stays deferred. Its classical part (trial teaching to a known
state) is captured as the proposed Q2d in [the Q2d literature note](2fe2s/sqd_afqmc/Q2D_LITERATURE_NOTE.md).

## 4. Order of molecules

1. **2Fe–2S:** all of Phases 0–3; the only exactly simulable target.
2. **N₂:** transfer of WP1/WP2 recipes at 1.10, 1.50, 2.00 Å, then the full curve. Teacher packages from the
   replayed DMRG states; the open Hamiltonian-provenance item (tensor-level equivalence) stays recorded.
3. **4Fe–4S:** compact spin-coupled references and compiled M = 3000 teacher; the question is useful
   correction beyond a strong classical state at matched cost.

## 5. Result categories

Report these separately, never as one number:

- **Best hybrid energy:** physical Rayleigh energy on the exact Hamiltonian with ⟨S²⟩ and projected residual;
  PT2, extrapolated or mixed-estimator values reported separately.
- **Best prepared state:** what actually ran on the device (energy, overlap, ⟨S²⟩).
- **Demonstrated quantum contribution:** C − A or D − B at matched total resources.
