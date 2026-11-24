# Q2d literature note: ML-accelerated QC-QMC on the same 2Fe–2S problem

**Status: literature note and design-only proposal (2026-11-09). No Q2d calculation, code change,
provider contact or HQC use is authorized by this note.** The Q2/Q2b/Q2c records are unchanged.

## Source

T. Jiang, A. Zhao, S. Kumar, J. Nigam, E. Rosenberg, R. Babbush, A. D. Baczewski, W. J. Huggins,
J. Lee, *Machine learning quantum data to accelerate quantum Monte Carlo*,
[arXiv:2611.08151v1](https://arxiv.org/abs/2611.08151v1) (5 Nov 2026). Harvard, Sandia, Google Quantum AI.
Read from the v1 PDF; no result below was reproduced here.

## What the paper does

- QC-QMC: a quantum circuit prepares an AFQMC trial; matchgate classical shadows give trial–walker
  overlaps. A differentiable surrogate (NQS for hydrogen chains, NOCI for Fe–S) is trained once on
  shadow-estimated overlaps and then replaces shadow post-processing during propagation.
  Reported end-to-end classical speedups: 190× (8 qubits) and 4,100× (16 qubits).
- Systems on Google Willow: H₄–H₂₀ (8–40 qubits, UHF trial) and [Fe₂S₂(SCH₃)₄]²⁻ in (18e,14o)
  (28 qubits) and **(30e,20o) (40 qubits, run as two independent 21-qubit circuits)**.
- (30e,20o) singlet: QC-QMC error 0.91(8) kcal/mol vs FCI, from 3.0×10⁸ postselected snapshots.
- (18e,14o) singlet: −0.86(6) and −0.85(11) kcal/mol for spin-coupled and spin-uncoupled LUCJ.
  Same-spin-only Jastrow was sufficient, so the α and β registers need no coupling gates.

## Claim boundary (important)

- The LUCJ parameters are **taught classically to reproduce FCI overlaps** with BS-UHF-guided AFQMC
  walkers after an energy-minimization stage. The quantum trial is therefore distilled from the exact
  answer; the paper demonstrates removal of the post-processing bottleneck, not a quantum advantage on
  2Fe–2S. The authors state that they assume access to an accurate wavefunction.
- Direct energy minimization of LUCJ did **not** give accurate QC-QMC; teaching raised the variational
  energy by 14–26 mEh but brought the AFQMC error from about −11 mEh to within 1 mEh.
- The (30e,20o) S = 5 data are classically emulated, not hardware data.
- The 40-qubit Hamiltonian is "reconstructed" following Li and Chan; equivalence with the project
  FCIDUMP (`fe2s2_40q_rhf_basis.npz`, SHA256 `60910788…`) is **not established**. Code and raw data are
  "available on request".

## Relevance to the project

1. **Same calibration system.** (30e,20o) [Fe₂S₂(SCH₃)₄]²⁻ is the project 2Fe–2S benchmark.
2. **Direct bearing on the Q2 no-go.** Q2a/Q2b/Q2c used RHF-basis selected-CI trials (K = 100, 1,000)
   in ipie and failed reference-blind stationarity. The paper reaches chemical accuracy with QC-QMC on
   the same active-space problem using NOCI surrogates trained on hardware overlap data from FCI-taught
   circuits. Its energy-optimized spin-projected NOCI controls miss chemical accuracy. Trial construction
   is a candidate to test as a contributor to the Q2 failure.
3. **Variational energy is a poor guide for singlet trials.** In (18e,14o), classical VAP-NOCI with
   2–8 determinants had lower variational energy than the taught quantum trials yet missed chemical
   accuracy (about 5 kcal/mol below exact at K = 4). Q2 ranked trials by parent-state weight; this warning applies.
4. **Teacher infrastructure already exists.** The certified full-space vector and `chemistry/teacher/`
   packages are exactly the input that the paper's "teach" step needs.

## Not transferable to Helios

The hardware protocol needs ~10⁸ snapshots at 40 qubits (Willow: ~6×10⁴ shots/s). At HQC pricing, a
rough estimate for circuits of this size is several orders of magnitude above the 15,000-HQC
allocation. Shadow-AFQMC on hardware stays **deferred** (see the programme plan).

## Proposed Q2d (design only): classical NOCI-VAP trial rescue

Question: does a compact spin-projected NOCI trial, taught to overlaps of the certified full-space
vector, make conventional ipie ph-AFQMC stationary on the frozen Q2 Hamiltonian?

1. **Hamiltonian audit first.** Compare the paper's reconstruction (if obtained from the authors) with
   the frozen FCIDUMP by invariants before quoting any cross-paper energy.
2. **Trials.** BS-UHF (K = 1) and VAP-NOCI at K = 2, 4, 8, both (a) energy-optimized and (b) taught to
   overlaps of the retained full-space vector on BS-UHF-guided walkers. Select by validation-walker
   overlap loss only, never by reference or AFQMC energy.
3. **Propagation.** Reuse the Q2b settings (dt = 0.005, 1,024 total walkers, eight ranks, three fresh
   seeds, τ = 20) and the frozen Q2b stationarity diagnostics unchanged.
4. **Gate.** Unseal the reference only after a trial passes stationarity. Success = stationary and
   within 1.6 mEh of the full-space energy for taught trials; energy-optimized trials are the control.
5. **Budget.** A hard cap in physical-core-hours, set before launch (suggested: same order as the
   100 core-hour Q2b cap).
6. **Interpretation.** Taught trials use the exact answer and are calibration only. A pass would
   re-admit AFQMC as a diagnostic evaluator and motivate a DMRG-taught trial for 4Fe–4S (MPS overlaps
   with non-orthogonal walkers must be costed first). A fail is retained as a negative result.
