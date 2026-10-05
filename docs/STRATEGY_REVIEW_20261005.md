# Strategy review: 2Fe–2S quantum lane and N₂ production — 5 October 2026

Question asked: (1) is there any realistic route for 2Fe–2S to a quantum(-assisted) energy below
the Quantum Advantage Tracker (QAT) quantum entry? (2) should the N₂ campaign be done
differently? This review is based on both branches (`2fe2s`, `n2`), the pinned QAT data, a
literature scan, and **new small calculations run for this review** in a 4-vCPU container.
No provider calls were made. Nothing here revises a canonical record.

## Bottom line

| | Verdict | Most valuable next step |
|---|---|---|
| **2Fe–2S** | A *number* below HI-VQE from a sampled-subspace pipeline is realistic. It needs ~5×10⁷ product-space determinants in natural orbitals. The quantum samples cannot be what gets it there: within budget they can only cover the head of the string distribution, which a classical ranking also covers. | Use the Phase-B FCI vector to measure the exact top-N half-string curve and ideal-sampling coverage in the NO basis (one server day). Then choose between an honestly labelled hybrid tracker entry and a negative-result paper. |
| **N₂** | Yes, change the production setup. The runs use C1 symmetry and canonical RHF orbitals on a Hamiltonian that is the **full cc-pVDZ basis**, so D2h symmetry and any orbital rotation are free. On 4 cores, D2h plus natural orbitals matches the production C1 M=1000–2000 energies at roughly 20–130× less CPU time. | Stop scaling C1 canonical M. Rerun the 9 geometries with D2h, natural or optimized orbitals and warm starts, targeting M≈4000–6000 SU(2) below HCI. |

---

## 1. 2Fe–2S

### 1.1 What the target really is

- QAT HI-VQE ([#114](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/114)): −116.6046821 Eh, IBM Heron r2 plus 10,240 cores for 11.6 h.
- QAT HCI ([#187](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/187)): −116.605425 Eh.
- Project Phase-B Rayleigh value: −116.60560912 Eh.

HI-VQE sits only **0.927 mEh** above the near-exact value. Beating it means a subspace energy
within ~0.2% of the correlation energy. That is near-FCI quality, not "chemical accuracy".

Every sampled-subspace result in the repository is 180–380 mEh away: BUDGET-SQD −116.4214,
MPS-sampling recovery −116.4254, Fulqrum product −116.3743, Helios preparation −116.2218. So
does IBM's published SQD at 56M determinants (−116.4537). All of them work in the **canonical
RHF orbital basis**.

### 1.2 New evidence: the basis and string ranking were the bottleneck, not the diagonalizer

[`results/product_space_sci_2fe2s_20261005/`](../results/product_space_sci_2fe2s_20261005/README.md),
exact product-space diagonalization, no quantum data:

| Subspace (half-strings, determinants) | Orbitals | Energy (Eh) | Above Phase B (mEh) |
|---|---|---:|---:|
| ≤1 ligand hole (2,352, 5.5M) | ER-localized Fe-3d / S-3p | −116.47793 | 127.7 |
| NO-likelihood top 2,352 (5.5M) | natural orbitals | −116.58263 | 23.0 |
| NO-likelihood top 3,500 (12.25M) | natural orbitals | **−116.59514** | **10.5** |

At a fifth of IBM's dimension, the NO basis is ~140 mEh below every canonical-basis SQD number.
A two-point exponential extrapolation puts the HI-VQE crossing near **7,000 of the 15,504
half-strings (~5×10⁷ determinants)**. That is well within the 540 GB / 72-core node and within
Fulqrum's design range. Refreshed NOs should reduce it.

### 1.3 Why a quantum sampler cannot be the reason it works

From the α-marginal of the 3,500-string solution, perfect ground-state sampling gives:

- ~577 distinct half-strings at 1,500 shots;
- ~2,555 at 10⁵ shots.

Strings past rank ~1,000 each have probability below 5×10⁻⁵. Existing free Helios-1SC quotes are
71/333 HQC per 100/500 shots for the cheapest 40-qubit probe. Hardware can therefore supply at
most the first few hundred strings. These are the ones any classical ranking finds immediately.
This is the "rare but necessary determinants" limitation reported by
[Reinholdt et al., JCTC 2025](https://pubmed.ncbi.nlm.nih.gov/40586729/), quantified for this
Hamiltonian.

### 1.4 What is realistically left

1. **Decisive, cheap, publishable (do first).** On the server, rotate the Phase-B FCI vector to the
   NO basis with PySCF `fci.addons.transform_ci`. Then measure:
   - the exact energy of the top-N half-string product space, N = 2k…12k;
   - the exact shot-coverage curve for ideal sampling.

   This gives the true N needed to beat HI-VQE, and a hard upper bound on what any sampler (Heron,
   Helios, any ansatz) can contribute at a given shot budget. It is the matched-K harness question
   (workstream D1) answered with ground truth, and a clean paper on its own.
2. **Tracker-legal hybrid entry, only if clearly labelled.** Sample a NO-basis circuit, take the
   observed half-strings as the head and add classical NO-likelihood or closure strings up to N≈7k.
   Diagonalize with Fulqrum or the provided kernel. 100–500 shots are enough for the head.
   - This would very likely land below −116.6047.
   - The submission must carry the matched control (same pipeline, zero sampled strings). That
     control will almost certainly match, so the entry demonstrates a workflow, not a quantum
     contribution.
   - This is structurally the same as HI-VQE. Whether to submit it is a project-integrity
     decision, and the CLAIM discipline in `PROJECT_CONTEXT.md` would require stating it.
3. **Not recommended.**
   - More shallow joint circuits or VQE-style training.
   - More MPS-sampling recovery or AFQMC retries.
   - Krylov or time-evolution sampling on 40 qubits at the precision needed: thousands of
     two-qubit gates per Trotter step, far beyond the HQC budget.
   - Neural backflow ([Ma et al. 2025](https://arxiv.org/abs/2509.25720)) and
     cluster-adaptive SQD ([arXiv:2603.09346](https://arxiv.org/abs/2603.09346)) are relevant
     literature, but they are classical or do not close a 0.9 mEh gap.

---

## 2. N₂

### 2.1 Facts that change the strategy

- The QAT `submissions.json` (main) lists N₂ only at **3.00 Å**: HCI −108.9614962 (Dice, 4,480
  cores, 81 min, variational per the issue) and HI-VQE −108.9612287. The other eight geometries
  exist as tracker issues.
- **CAS(14e,28o) is the entire cc-pVDZ basis** (2 × 14 functions). `ECORE` in the live FCIDUMP is
  exactly the nuclear repulsion (8.64322777836 Eh at 3.00 Å, reproduced by PySCF). There is no
  frozen core and no inactive space. Consequences:
  - the FCI energy is invariant under *any* orthogonal orbital transformation;
  - D2h symmetry is available. The live FCIDUMP has `ORBSYM` all zero, so production DMRG ran in C1.
- Classical DMRG already beats HI-VQE by 254 µHa at 3.00 Å. The only meaningful target is HCI.

### 2.2 New evidence (3.00 Å, SU(2) block2, 4 threads, this container)

Evidence and logs: [`results/n2_d2h_no_feasibility_20261005/`](../results/n2_d2h_no_feasibility_20261005/README.md).

Same 8-sweep-per-M schedule, random start:

| Setup | M=250 | M=500 | Wall time M=250 / M=500 |
|---|---:|---:|---:|
| C1, canonical (= production setup) | −108.954832 | −108.959466 | 360 s / 651 s |
| D2h, canonical | −108.916280 | −108.958931 | 72 s / 79 s |
| D2h, natural orbitals | −108.950648 | −108.959959 | 74 s / 78 s |

Warm ladder, D2h with NOs taken from an M=500 run (6 sweeps per M):

| M | This container: E (Eh), time | Production C1 (n2 branch), E (Eh), time |
|---:|---|---|
| 1000 | −108.961271, 163 s on 4 threads | −108.961174 (3,463 s), GAOPT −108.961270 (2,118 s); 18–36 threads |
| 1500 | −108.961401, 334 s on 4 threads | −108.961398, 9,303 s |
| 2000 | −108.961456, 584 s on 4 threads | −108.961457, 10,792 s |
| 2500 / 3000 | M3000 OOM-killed at this container's 15 GiB limit | M2500 −108.961483 (127 GiB RSS); M3000 at 0.90 Å used 157 GiB |

The QAT HCI target is −108.9614962. Stage for stage, the energies match at roughly 20–130× less CPU time (production used 18
threads) and a fraction of the memory. The 157 GiB RSS ceiling that blocks M>3000 is a consequence of C1, not of the problem.

### 2.3 Recommended N₂ protocol

1. **Hamiltonian:** regenerate each geometry in D2h with PySCF (cc-pVDZ, spherical, all
   electrons). Prove equivalence with the live FCIDUMP by orbital-rotation invariants:
   - `ECORE`;
   - eigenvalues of `h1`;
   - eigenvalues of the `(pq|rs)` supermatrix;
   - E_RHF (−107.99407877 Eh at 3.00 Å).

   Store the rotation and record the rotated FCIDUMP hash alongside the live hash.
2. **Orbitals:** irrep-blocked natural orbitals from an M≈1000 run. Optionally go one step further
   with orbital optimization (DMRG-SCF-style rotations of the full space). Order with Fiedler
   inside the NO basis.
3. **Warm starts:** carry the MPS up the M ladder. Across geometries, use the neighbouring
   geometry's NOs and MPS as the initial guess. This avoids the random-start transients seen in
   the n2 logs, where M=250 sweeps start near −100 Eh.
4. **Target:** an M≈4000–6000 SU(2) variational energy below HCI at all nine geometries. Record a
   reverse-schedule discarded-weight extrapolation as an *estimate* only. Keep the existing
   retained-state replay gates, which are unaffected.
5. **Quantum lane:** not worth HQCs for N₂. The α-string space is C(28,7)=1.18M, so product-space
   SQD cannot be near-complete. Classical DMRG already beats HI-VQE.

---

## 3. Sources

- QAT data: `data/variational-problems/submissions.json` (main, fetched 2026-10-05); issues
  [#114](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/114),
  [#187](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/187),
  [#188](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/188).
- HI-VQE N₂/Fe–S: [Yoo et al., arXiv:2601.06935](https://arxiv.org/abs/2601.06935).
- SQD [2Fe–2S]: [Robledo-Moreno et al., Sci. Adv. 2025](https://www.science.org/doi/10.1126/sciadv.adu9991);
  closed loop with Fugaku: [arXiv:2511.00224](https://arxiv.org/abs/2511.00224).
- QSCI sampling limits: [Reinholdt et al., JCTC 2025](https://pubmed.ncbi.nlm.nih.gov/40586729/).
- Cluster-adaptive SQD: [arXiv:2603.09346](https://arxiv.org/abs/2603.09346).
- SQD + ph-AFQMC: [arXiv:2503.05967](https://arxiv.org/abs/2503.05967).
- Fulqrum: [qiskit-community/fulqrum](https://github.com/qiskit-community/fulqrum).
- N₂ DMRG history: Chan, Kállay, Gauss, *JCP* 121, 6110 (2004) (D2h, all-electron cc-pVDZ).
