# Quantum and hybrid results to beat

Checked **13 November 2026**; updated **24 November 2026** with the IBM + RIKEN broken-symmetry SQD paper
([arXiv:2611.04496](https://arxiv.org/abs/2611.04496), read in full; data Zenodo 10.5281/zenodo.23064186, verified).
This page lists the best published quantum or hybrid energies on the
three tracker Hamiltonians, who reported them, and how they compare with our retained results.
Energies are in hartree (Eh); lower is better. "Variational" means an upper bound from a stored
subspace. Extrapolated and PT2 numbers are estimates, not states, and are listed separately.

Sources checked: the HI-VQE paper [arXiv:2601.06935v2](https://arxiv.org/abs/2601.06935v2)
(read in full; machine-readable copy in
[FES_HIVQE_PAPER_2601_06935V2.json](../benchmarks/reference_results/FES_HIVQE_PAPER_2601_06935V2.json)),
the [12 November Qunova press release](https://thequantuminsider.com/2026/11/12/qunovas-hybrid-computing-method-matches-classical-benchmark-for-iron-sulfur-cluster/),
the live [QAT submissions file](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io)
(unchanged since our 2 October snapshot), the tracker issue list, and arXiv abstracts for the
other papers. Rows marked *abstract only* were not checked against the paper body.

## Summary

| System | Best quantum/hybrid variational | Who | Our best retained | Margin |
|---|---:|---|---:|---:|
| 2Fe–2S (30e,20o), 40 q | −116.604779 | Qunova + RIKEN, HI-VQE, IBM Heron | −116.6053717 (Arm A singlet, classical) | **ours 0.59 mEh lower** |
| N₂ cc-pVDZ (14e,28o), 56 q | HI-VQE at 9 geometries | Qunova + RIKEN, HI-VQE, ibm_fez | DMRG M=4000–5000 | **ours 64–276 µEh lower everywhere** |
| 4Fe–4S (54e,36o), 72 q | −327.235076 | IBM + RIKEN, BS-SQD, ibm_kingston + ROQUO/Miyabi-G (2611.04496) | −327.2395754 (DMRG M=3000) | **ours 4.50 mEh lower** (was 63.8 vs HI-VQE) |
| 4Fe–4S, non-variational | −327.2482 ± 0.0007 (extrapolated) | Qunova press release | — | estimate is 8.6 mEh below our M=3000 state |
| 4Fe–4S, non-variational | −327.244468 ± 0.00105 (extrapolated) | IBM + RIKEN, BS-SQD | — | estimate; the same ansatz fails on exact 2Fe–2S ([comment](4fe4s/hybrid/EXTRAPOLATION_COMMENT.md)) |

So we lead every variational quantum/hybrid entry on all three tracker Hamiltonians, but all of
our leading results are **classical**. No result here involves our own quantum samples (0 HQC
spent on this chemistry). Beating these results with a classical method is not a quantum result.
The thing we still have to show is a hybrid run that uses Helios samples and beats an equally
strong classical workflow.

## 2Fe–2S, CAS(30e,20o), 40 qubits

Exact (CASCI) reference: −116.605609 (paper), equal to our full-space vector
−116.60560912042881 to 6 decimals. **That confirms the paper and we use the same Hamiltonian,
which closes the main Hamiltonian-equivalence item in the HI-VQE audit.** The spin question stays
open: the paper says its ansatz is not spin-adapted and reports no ⟨S²⟩.

| Result | Energy (Eh) | − exact (mEh) | Subspace | Who / where | Kind |
|---|---:|---:|---:|---|---|
| HI-VQE case 1.3 (EPA-L-R2, 50k shots) | −116.604779 | +0.830 | 63.9 M | Qunova + RIKEN, 2601.06935v2 Table 3 | Variational, spin not reported |
| BS-SQD deepest point (ibm_fez 500k pool, BS-UHF reference) | −116.603964 | +1.645 | 210 M (87 % of space) | IBM + RIKEN, 2611.04496 Table III | Variational, spin not reported |
| BS-SQD d → ∞ fit | −116.606298 ± 0.73 | −0.689 | — | same | **Extrapolated, below FCI**; see [comment](4fe4s/hybrid/EXTRAPOLATION_COMMENT.md) |
| HI-VQE case 2.1 (ad hoc circuit) | −116.604742 | +0.867 | 71.4 M | same | Variational |
| HI-VQE case 4 (100k shots, 6 iterations) | −116.604694 | +0.915 | 72.6 M | same | Variational |
| HI-VQE, QAT issue 114 (= case 1.2) | −116.6046821 | +0.927 | 65.5 M | Qunova + RIKEN, tracker | Variational |
| HI-VQE case 3 (25k shots) | −116.601723 | +3.886 | 53.9 M | same | Variational; not within 1.6 mEh |
| SQD | ≈ −116.4537 | +151.9 | 56 M | IBM + RIKEN (Robledo-Moreno 2025), as quoted in 2601.06935v2 | Variational |
| Cluster-adaptive SQD (CSQD) | up to 57.82 mEh below SQD on the same samples | — | matched | Park et al., [2603.09346](https://arxiv.org/abs/2603.09346) | *abstract only* |
| HCI-HSQD (half-qubit SQD) | SQD error reduced by up to 76% | — | smaller | McFarthing, Pellow-Jarman, Petruccione, [2602.01165](https://arxiv.org/abs/2602.01165) | *abstract only* |
| QiankunNet-QSCI (transformer on Zuchongzhi 3.1 samples) | "chemical accuracy" claimed | — | — | Zeng et al. (USTC group), [2605.24617](https://arxiv.org/abs/2605.24617) | *abstract only*; reference and Hamiltonian unverified |
| *Our Arm A singlet (classical, DMRG M=500 natural orbitals)* | *−116.6053717* | *+0.237* | *7.85 M* | *this project, 5 Nov* | *Variational, ⟨S²⟩≈1e−17, replayed* |

Classical context on the same Hamiltonian: QAT HCI −116.605425 (+0.184 mEh, 40 nodes, 12 h);
Arrow-HCI in the paper needs 56.7–196 M determinants to get within 1 mEh.

Note: IBM/RIKEN's closed-loop paper ([2511.00224](https://arxiv.org/abs/2511.00224)) uses a
different [2Fe-2S] Hamiltonian (50e,36o; DMRG −5049.217). It cannot be compared with ours.

## 4Fe–4S, CAS(54e,36o), 72 qubits

The HI-VQE paper uses the tracker Hamiltonian (Sec. 3.4 and Table 7 say 54e; Table 1's "56e" is a
typo). The "80 qubits" in the press release are the 72 ansatz qubits plus 8 connector qubits of
the zigzag layout on ibm_kobe (Fig. 9). It is not a larger active space.

| Result | Energy (Eh) | − our M=3000 (mEh) | Subspace | Who / where | Kind |
|---|---:|---:|---:|---|---|
| HI-VQE, 12 Nov press release | −327.2482 ± 0.0007 | −8.6 | — | Qunova + RIKEN | **Extrapolated**, not in the arXiv paper, no method given |
| HI-VQE var + PT2 | −327.192762 | +46.8 | 225 M | 2601.06935v2 Table 6 | PT2 estimate |
| **BS-SQD deepest point, d = 3×10¹⁰, step 73** | **−327.235076** | **+4.50** | 3×10¹⁰ | IBM + RIKEN + NVIDIA, 2611.04496 Table IV; 5 M shots ibm_kingston, ~13–19 k GB200 node-h recovery | Variational; spin not reported |
| BS-SQD d → ∞ fit | −327.244468 ± 1.05 | −4.89 | — | same | Extrapolated (5 points, 2 dof) |
| BS-SQD HCI comparator, ε = 7×10⁻⁶, from BS-UHF, no PT2 | −327.2275124 | +12.06 | 22.7 M | same, Table IV | Classical, variational |
| HI-VQE variational, iteration 32 | −327.1757326 | +63.8 | 225 M | 2601.06935v2 Table 7; 66,249 node-h on 1,920 Fugaku nodes | Variational; spin not reported |
| SQD, 10¹⁰ dets, extrapolated | −327.118 ± 0.02 | +121.6 | 10¹⁰ | IBM + RIKEN (Shirakawa et al.), [2511.00224](https://arxiv.org/abs/2511.00224) | Extrapolated |
| SQD, closed loop, QAT issue 8 | −326.913 (paper −326.912) | +326.6 | 10¹⁰ | IBM + RIKEN, 77 q on ibm_kobe / ibm_marrakesh | Variational |
| HCI-HSQD | SQD error reduced by up to 26% | — | — | McFarthing et al., 2602.01165 | *abstract only* |
| Earlier SQD | −326.635 | +604.6 | — | IBM + RIKEN (Robledo-Moreno 2025) | Variational |
| *Our DMRG, ER-localized, M=3000* | *−327.2395754* | *0* | *—* | *this project, 9 Oct* | *Variational, replayed; dw 5.5e−5, not converged* |

Classical context: QAT TrimCI −327.175 (6.2×10⁷ dets); Li–Chan DMRG D=4000 −327.2396369 (the
paper's reference); EMO-DMRG D=20,000 −327.247036 and its extrapolation −327.248858. The press
release's "DMRG −327.2471" matches EMO-DMRG D=20,000, not the D=4000 value the paper used. The
claimed −327.2482 lies between that finite value and its extrapolation. Our own discarded-weight
extrapolation drifts from −327.2442 to −327.2454 and is not quoted.

What to check before quoting the press-release number: how it was extrapolated (energy versus
variance or PT2, and over how many points), which spin state was reached, and whether the
samples came from hardware. In v2, Sec. 3.4 says the samples came from Fugaku with 12k/14k shots,
while the Table 7 caption says ibm_kobe with 16k shots.

## N₂ cc-pVDZ (14e,28o), 56 qubits, nine bond lengths

Only Qunova's HI-VQE (ibm_fez, EPA-L-R2, 4,000 shots) uses the tracker Hamiltonian. It is
55–268 µEh above QAT HCI. Our DMRG values (see [n2/RESULTS.md](n2/RESULTS.md)) are 64 µEh
(0.80 Å) to 276 µEh (3.00 Å) below HI-VQE at every geometry. The SQD, HSQD and CSQD N₂ results
use a (10e,26o) frozen-core space and cannot be compared with these.

## What this changes for the programme

1. **2Fe–2S audit:** the Hamiltonian match is now confirmed through the shared exact energy. The
   target is the paper's best case, −116.604779 (0.830 mEh above exact), not the tracker entry.
   Our margin is 0.593 mEh. The spin comparison is still open, because HI-VQE reports no ⟨S²⟩.
2. **The quantum bar on 2Fe–2S:** HI-VQE reaches 0.83 mEh with about 64 M determinants and
   50k shots per iteration. A Helios-assisted run that gets within 0.83 mEh of exact with a
   smaller subspace or fewer shots would beat the best published hybrid on its own terms. Our
   Arm A already reaches 0.24 mEh at 7.85 M determinants classically, so the matched classical
   control is far stronger than the HCI baseline Qunova compares against.
3. **4Fe–4S (updated 24 November):** the variational quantum frontier is now **−327.235076** (BS-SQD),
   59 mEh below HI-VQE and 4.5 mEh above our M=3000 DMRG. A hybrid entry from us must land below
   −327.235 to lead the quantum entries. In our small-subspace check, the raw in-sector ibm_kingston
   strings and rank-matched random controls give similar energies ([note](4fe4s/hybrid/BS_SQD_LITERATURE_NOTE.md)).
   The contribution of the hardware after large-scale recovery remains open. Both extrapolated figures
   (Qunova −327.2482, IBM −327.2445) are estimates that only a converged classical reference can
   judge. Beating our own DMRG still needs a variational energy below about −327.240.
