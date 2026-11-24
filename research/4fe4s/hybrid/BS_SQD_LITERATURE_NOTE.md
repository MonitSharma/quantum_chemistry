# BS-SQD literature note: broken-symmetry SQD on 2Fe–2S and 4Fe–4S (IBM + RIKEN)

**Status: literature note, 24 November 2026; follow-ups F0–F3 run the same day on a 2-core VM at 0 HQC
(see [results](bs_sqd_zenodo/README.md) and the [extrapolation comment](EXTRAPOLATION_COMMENT.md)).**
Energies in Eh; "ours" means retained project results.

## Source

K. Kumar, T. Shirakawa, …, M. Motta, H. Horii, Y. Kobayashi, *Broken-Symmetry Reference States for
Sample-Based Quantum Diagonalization with Near-DMRG Accuracy*, arXiv:2611.04496v1 (3 Nov 2026).
IBM Japan, RIKEN R-CCS, NVIDIA. Read in full from the v1 PDF. Code: github.com/kunalroy332/qcsc-prefect.
Data (open, Apache-2.0/CC-BY inconsistently stated): Zenodo 10.5281/zenodo.23064186, 75 MB —
`fe2s2.fcidump`, `fe2s2_bsuhf.uhf.fcidump`, `fe2s2_ibmfez_uhf_pool_{100k,500k}.npz`,
`fe4s4_zhendongli.fcidump`, `fe4s4_bsuhf.uhf.fcidump`, `fe4s4_kingston_uhf_pool.npz` (~1.8 M shots).

## What the paper does

- Replaces the RHF reference in IBM's qcsc-prefect SQD workflow with a Noodleman broken-symmetry UHF
  (atom-localized AF seed + internal and external stability following). LUCJ circuit from BS-UCCSD
  amplitudes (ffsim `UCJOpSpinUnbalanced`), outer differential evolution, inner configuration
  recovery, Davidson in a fixed-Sz determinant product space (sbd).
- 4Fe–4S: 72 data qubits (88 total) on ibm_kingston, 3,944 CZ, 5 M shots (~25 min QPU), 2.0 M kept.
  Recovery on ROQUO (GB200) and Miyabi-G up to d = 3×10¹⁰.
- 2Fe–2S: 40 qubits on ibm_fez, 100k / 500k shots; recovery up to d = 2.1×10⁸ (87.4 % of full space).

## Numbers against ours

| 4Fe–4S | Energy | − our M=3000 DMRG (mEh) |
|---|---:|---:|
| BS-SQD deepest, d=3×10¹⁰, step 73 (variational) | −327.235076 | +4.50 |
| Their SU(2) DMRG D=4000 (RHF FCIDUMP) | −327.2393952 | +0.18 |
| **Our SU(2) DMRG M=3000, ER-localized, replayed** | **−327.2395754** | 0 |
| Their HCI ε=7×10⁻⁶ from BS-UHF (no PT2, 22.7 M dets) | −327.2275124 | +12.06 |
| Previous best quantum variational (HI-VQE) | −327.1757326 | +63.84 |
| BS-SQD d→∞ fit / DMRG DW extrapolation | −327.244468 / −327.244797 | −4.9 / −5.2 (estimates) |

| 2Fe–2S (exact −116.6056091) | Energy | − exact (mEh) |
|---|---:|---:|
| BS-SQD deepest, d=2.1×10⁸ (87 % of space) | −116.603964 | +1.645 |
| HI-VQE best (2601.06935v2 Table 3) | −116.604779 | +0.830 |
| **Our Arm A singlet, 7.85 M dets (3.3 % of space)** | **−116.6053717** | **+0.237** |
| Their fit evaluated at d = d_max | −116.604150 | +1.459 |
| Their fit d→∞ | −116.606298 | **−0.689** |
| Their DMRG DW extrapolation | −116.606205 | **−0.596** |

Shared Hamiltonians, **confirmed (F0)**: explicit orthogonal rotations from the tracker FCIDUMPs
reproduce every integral in the two deposit files to within 4×10⁻¹² Eh. [Rotation check](../../../benchmarks/external/zenodo_23064186/PROVENANCE.md).
Their BS-UHF references reproduce exactly with our own code (−327.08091697 / ⟨S²⟩ 8.877004;
−116.51269170 / 4.893150).

## Claim boundary

1. **New quantum/hybrid frontier on 4Fe–4S.** If the Hamiltonian matches, −327.235076 is the best
   variational quantum-assisted energy, 59 mEh below HI-VQE. Our DMRG is still 4.5 mEh lower.
   A hybrid entry from us must now land below −327.235, not −327.176.
2. **The 2Fe–2S extrapolation is miscalibrated, and we can prove it.** At d = d_max the subspace is the
   full space, so the energy must equal FCI. Their fit gives +1.46 mEh there and puts E∞ 0.69 mEh
   *below* FCI. Their DMRG extrapolation is also 0.60 mEh below FCI. The two estimates agree with each
   other (0.09 mEh) but not with the exact answer. This weakens the 4Fe–4S "0.33 mEh agreement" claim.
3. **Selection is inefficient.** Occupancy-frequency recovery needs 87 % of the 2Fe–2S space for
   1.6 mEh. Our Hamiltonian-driven Arm A needs 3.3 % for 0.24 mEh. Their own Table VI shows SQD
   carries 15–28 % Q+ weight vs 3–4 % in HCI; whether that weight is useful is unresolved.
4. **Cost.** The d = 3×10¹⁰ trajectory is ~73 steps × 5–7 h on 36 GB200 nodes, roughly
   13,000–19,000 node-hours, for an energy 4.5 mEh above a CPU-node DMRG.
5. **Spin not reported** for any SQD state (fixed Sz only; reference ⟨S²⟩ = 8.88). The authors say so.
6. **Mechanism already seen here.** "Reference decides accuracy" matches our 5 Nov 2Fe–2S finding
   (orbitals decide everything) and the 6 Oct 4Fe–4S prerun (BS-UHF beats 10k TrimCI by 47 mEh).

## Follow-up results (24 November 2026, 0 HQC, 2-core VM)

- **F0 done.** Dataset verified against its checksums; Hamiltonians equivalent; BS-UHF reproduced.
- **F1 done.** [Extrapolation comment](EXTRAPOLATION_COMMENT.md): on one selected five-point window of our
  2Fe–2S ladder, E∞ lands 1.29 mEh below FCI with a bootstrap σ of 0.16 mEh.
- **F2 done (VM-sized).** 2Fe–2S at d = 65,536: samples +74.3 mEh, random +92.7, Hamiltonian selection
  without samples **+12.2**, Hamiltonian selection seeded with samples +14.0 (all vs FCI).
- **F3 done (VM-sized).** 4Fe–4S: in-sector hardware strings have near-uniform occupations and a shift
  toward lower ranks compared with a uniform draw. The 166 jointly in-sector configurations have similar
  diagonal energies to rank-matched random configurations. At d = 65,536, samples lower the energy 0.08 mEh below the BS-UHF determinant,
  rank-matched random strings 0.02 mEh, and Hamiltonian selection **80.3 mEh**.
- Raw deposit now in [`benchmarks/external/zenodo_23064186/`](../../../benchmarks/external/zenodo_23064186/PROVENANCE.md).
- Queued: an overnight laptop run on the full pools to K = 2048 (d ≈ 4×10⁶), adding SQD-style configuration
  recovery and a bit-shuffled noise control ([plan](bs_sqd_zenodo/README.md#overnight-run-full-pools-k-up-to-2048)).
- Not done: SMU-scale runs (d ≥ 10⁷), spin completion in the UHF basis.

## Original proposals (kept for the record)

- **F0. Download and audit.** Fetch the Zenodo record into `benchmarks/external/zenodo_23064186/`,
  verify `checksums.sha256`, compare FCIDUMPs with the live tracker files (hash, core constant,
  spectra) and with the BS-UHF rotations. Hours.
- **F1. Extrapolation-bias study on 2Fe–2S.** Refit their Gaussian-in-log-d ansatz to their reported
  points and to our own exact-known ladders (Arm A, product-space truth curve). Quantify bias vs FCI.
  Feeds the refinement-exponent workstream. Short comment-paper candidate.
- **F2. Same samples, better classical half (2Fe–2S).** Run spin completion + Arm A Hamiltonian
  expansion on their ibm_fez 500k pool; compare with their recovery at matched d, with our
  no-sample Arm A control. Needs α/β separate-orbital (UHF integral) support in the detlist solver,
  or a back-rotation check.
- **F3. Same samples, 4Fe–4S.** Arm A from the ibm_kingston pool on the 540 GB node, target below
  −327.235 at ≤ 10⁸ determinants, with ⟨S²⟩ and replay. Controls: BS-UHF determinant alone; BS-UCCSD
  S+D seed alone. Only the gap between pool-seeded and classical-seeded runs is a quantum
  contribution, and it belongs to IBM hardware, not Helios.
- **Not proposed:** reproducing their 72-qubit, 5 M-shot hardware run on Helios. At the recorded
  ~1.84 HQC/shot (16 q), the 15,000-HQC allocation cannot pay for it.
