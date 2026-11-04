# Classical closeout, 4 November 2026

Classical work on N₂, 2Fe–2S and 4Fe–4S stops here, and the programme turns to quantum and
hybrid methods. This page records what each classical reference is, how far to trust it, which
audit items were closed, and which were left open on purpose. It supersedes the reading guide in
the [8 October checkpoint](CHECKPOINT_20261008.md) where they differ. Energies are in hartree
(Eh); the authoritative values are in the [canonical ledger](../results/project_state/CANONICAL_STATUS.json).

**Nothing classical is running.** The 4Fe–4S M = 3000 run finished on 9 October; the 2Fe–2S
vector-retention reruns of 4 November finished or were stopped (below).

## Roles in the quantum programme

| System | Role | Classical reference handed over |
|---|---|---|
| **2Fe–2S**, CAS(30e,20o), 40 qubits | Calibration: develop and validate samplers against an exact answer | Full-space vector −116.60560912042881 Eh (residual 9.9×10⁻⁸), plus retained product-space vectors |
| **N₂**, CAS(14e,28o), 56 qubits | Transfer across a potential-energy curve | Nine replayed DMRG energies, all below QAT HCI |
| **4Fe–4S**, CAS(54e,36o), 72 qubits | Flagship hardware target | Replayed DMRG −327.2395754 Eh at M = 3000 |

## N₂

- **Reference.** Spin-adapted DMRG in D2h natural orbitals, M = 4000 (5000 at 1.50 Å), replayed:
  0.6–15.9 µEh below QAT HCI and 64–276 µEh below QAT HI-VQE at all nine bond lengths.
  [Records](../results/server_campaigns_20261006/README.md).
- **Trust.** High for "below HCI" as variational, replayed finite-M states. Not converged: the last
  M step still lowered energies by 1.7–21 µEh, which at 2.00 Å exceeds the 0.6 µEh margin.
- **Left open.** (1) Hamiltonian provenance: the rebuilt PySCF integrals match the tracker files in
  core constant and in the one- and two-electron spectra, but the single orbital transformation that
  maps both tensors was not retained, so tensor-level equivalence is consistency evidence, not a
  proof. (2) A per-geometry convergence error bar. Neither blocks using the curve as a reference
  for quantum transfer tests; both block a convergence or exact-equivalence claim.

## 2Fe–2S

- **Reference.** Full-space Davidson vector −116.60560912042881 Eh, residual 9.9×10⁻⁸ Eh,
  ⟨S²⟩ 6×10⁻¹¹: 0.93 mEh below QAT HI-VQE. It agrees with the independent public result
  (QAT issue 239) to 2.5×10⁻¹² Eh; the improvement is the smaller residual, not a new energy.
- **Product-space truth curve, now with retained vectors** (4 November,
  [records](../results/server_campaigns_20261104/README.md)). The top-N strings per spin of the exact
  vector, in its natural orbitals, were re-solved with and without the spin penalty, every final
  vector was kept, and each was replayed in a fresh process and in the full space with PySCF.
  - The penalized run reproduces the 6 October energies (to 7×10⁻¹⁰ Eh at 7,000 strings), but those
    vectors are **not eigenvectors of the physical Hamiltonian**: physical projected residuals are
    3.7×10⁻³ Eh (7,000) and 1.3×10⁻³ Eh (10,000).
  - The unpenalized solve converges physically (residual about 9×10⁻⁹ Eh) and is slightly lower,
    but is more spin-contaminated: ⟨S²⟩ 0.030 at 7,000 and 7.8×10⁻⁴ at 10,000 strings.
  - **No retained product-space state meets the Helios Stage 1 gate** (residual < 10⁻⁷ Eh and
    |S²| < 10⁻⁵ together). A same-set α×β product space is not closed under spin flips, so the
    crossing of HI-VQE at 7,000 strings is an energy statement for that oracle ranking, not a
    singlet result. Spin completion or a spin-adapted space comes before any singlet claim.
- **Coverage.** The ideal-sampling shot model now draws each shot from the joint |c(α,β)|². For
  this vector the change is below 0.1%; collecting a whole top-k set with 95% confidence needs
  2.5–2.8 times the single-string shot count.
- **Left open.** A two-sided enclosure of the full-space energy (residual to 10⁻⁸); deliberately
  not pursued, since the remaining error is far below what matters for sampler evaluation.

## 4Fe–4S

- **Reference.** SU(2) DMRG in ER-localized orbitals, M = 3000, polished and replayed
  (Δ 1×10⁻¹³), ⟨S²⟩ 1.5×10⁻¹³: **−327.2395754 Eh**, 64.6 mEh below QAT TrimCI. It matches
  Li–Chan DMRG at D = 4,000 to 0.06 mEh and is 7.5 mEh above the best published finite value
  found (EMO-DMRG, D = 20,000, −327.247036; integrals not audited against the tracker FCIDUMP).
  [Records](../results/server_campaigns_20261008/README.md).
- **Trust.** High for the replayed energy as a variational bound. The extrapolation in discarded
  weight still drifts (−327.2442 to −327.2454 Eh with the points chosen) and is not quoted.
- **Spin coupling is provisional.** The three Fe-pair couplings lie within 5.1 mEh at M = 1000, but
  two runs in the same coupling differ by 7.4 mEh, so the gaps are not excitation energies.
- **Left open.** Gate G2 (P2b split-localized natural orbitals at M = 2000 and 3000, about
  155–380 GiB) and the P4 selected-space truth curve. Larger published calculations (GPU DMRG at
  D = 12,288; EMO-DMRG at D = 20,000) are the comparators to use instead of chasing them on CPU.

## Audit items from the 3 November review

| Item | Status |
|---|---|
| A. N₂ tensor-level Hamiltonian equivalence | **Open**, recorded above; invariant checks only |
| B. 2Fe–2S product-space crossing: spin, physical residual, retained vectors | **Closed**: vectors retained and replayed; physical residuals and ⟨S²⟩ recorded; no state passes the singlet gate |
| C. Sampling-coverage model | **Fixed**: joint shot model and set coverage |
| D. 4Fe–4S spin-basin ordering | **Qualified** as provisional in the ledger, docs and figure |
| E. Pending 4Fe–4S M = 3000 | **Recovered**: finished 9 October, harvested and in the ledger |

## What the quantum programme inherits

- **Targets.** 2Fe–2S: beat QAT HI-VQE (−116.6046821) while also beating matched classical
  proposals; the full-space vector is the evaluation oracle. 4Fe–4S milestones: below QAT SQD
  (−326.913), below QAT TrimCI (−327.175), below the project DMRG (−327.2395754), and, ambitiously,
  below a verified comparable −327.247036.
- **Controls.** The blind Stage B natural-orbital ladder (still +0.110 mEh above HI-VQE at 9,000
  strings) and the retained Stage A vectors are the matched classical baselines; any sampler is
  judged at equal selected-space size and equal post-processing.
- **Tools.** `scripts/server/fe2s_replay_vector.py` (fresh-process and PySCF replay with the Stage 1
  tolerances), the joint-shot `coverage()`, the SBD eigensolver for large selected spaces, and the
  product-space solver for spaces up to 10⁸ determinants on one NUMA node.
- **Rules carried forward.** Report ⟨S²⟩ and the physical projected residual with every
  selected-space energy; never use a penalty eigenvalue or penalized residual as the chemistry
  result; keep oracle-informed and deployable experiments separate.
