"""Write substantive methods/results/discussion/limitations LaTeX sections."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/"results"/"budget_sqd_2fe2s"
FILES={
"PAPER_METHODS_DRAFT.tex":r'''\section{Methods}
\subsection{Active space and determinant representation}
We study the canonical [2Fe--2S] instance with 30 electrons in 20 spatial orbitals, represented in the fixed $(N_\alpha,N_\beta)=(15,15)$ sector. A joint determinant is the pair of integer occupation bit strings $(\alpha,\beta)$. All projected Hamiltonians are built directly in this joint basis using the Slater--Condon matrix elements and the frozen canonical NPZ integrals.

\subsection{Fixed-budget BUDGET-SQD}
For a determinant set $\mathcal S$, the reported energy is $E(\mathcal S)=\lambda_{\min}[H|_{\mathrm{span}(\mathcal S)}]$. For every target budget $K\in\{100,250,500,1000\}$ and replacement size $r\in\{1,2,5,10\}$, the anchor contains exactly $K-r$ unique determinants. The proposal stream is scanned without padding; determinants already in the anchor are excluded and proposals are stably deduplicated. A primary row is valid only when the returned support is exactly $r$, the final set has exactly $K$ unique determinants, fallback is false, and the support source is explicit.

\subsection{Quantum ordering and classical comparators}
Valid sampled determinants are ordered by observed frequency descending, first-seen shot index ascending, alpha integer ascending, and beta integer ascending. No Hamiltonian score or final gain is used to rerank the primary quantum support. Uniform, HF-coupling, MP2-proxy, denominator, diagonal-connected, HF singles/doubles diagonal, and ASCI proposals are evaluated from common declared anchor families. ASCI convergence is assessed with $|E_t-E_{t-1}|<10^{-6}E_h$ and top-support Jaccard at least 0.99.

\subsection{Circuit generation and emulator protocol}
Chemistry-informed candidates use number-preserving Givens/XX+YY rotations on 40 qubits initialized from the Hartree--Fock determinant. Phase-three jobs were restricted to Helios-1E, with physical execution disabled, 95\% minimum cost confidence, a 100-HQC per-job cap, and a 1,250-HQC campaign cap. Every submitted job has source, parameter, HUGR, raw-result, and sample hashes.

\subsection{Statistics and controls}
Independent Nexus jobs, not shots or prefixes, are the replication unit. For each job we calculate particle validity, support, duplicate rate, entropy, projected gain, strongest-classical excess gain, bootstrap intervals, and leave-one-job-out sensitivity. Local ablations use 1,000 ideal shots and five validation seeds. The ablation set includes uniform, shuffled, reversed weight-angle, random-tree, random angle-multiset, near-zero, and graph-only controls. Validity controls include HF-only, one Givens layer, matched-depth near-zero, and matched-depth random-angle circuits. Sector deviations are retained as $(\Delta N_\alpha,\Delta N_\beta)$ records.
''',
"PAPER_RESULTS_DRAFT.tex":r'''\section{Results}
\subsection{Corrected fixed-budget reanalysis}
The preserved pilot and phase-two samples were reanalysed in 576 quantum rows across three anchor families and the full $(K,r)$ grid. 480 rows satisfy the fixed-budget invariants and 96 are explicit support shortfalls. The earlier fixed-$A_{99}$ gains remain archived as enlarged-space diagnostics and are superseded for primary comparison.

Generation 2 has five successful independent 100-shot jobs after one phase-three replication. At $K=100,r=10$, all five have positive fixed-budget gains and the mean excess over the strongest matched classical continuation is approximately $0.0074184\,E_h$; the independent-job bootstrap interval is recorded in `candidate_fixed_budget_summary.json`. The phase-two-only result is positive at $K=100,250,500,1000$ for $r=10$.

\subsection{Ablations and validity}
All seven required ablations passed local structural/screening checks or were rejected by explicit promotion gates. Four were promoted to Helios-1E 25-shot discovery. Three validity controls completed 100-shot jobs; the random-angle control failed at the provider with a parsing error. Shuffled-angle and random-tree controls each produced one successful 100-shot replication, while several other attempts failed with the same provider parser error. Consequently, the result supports candidate-specific determinant discovery but does not establish chemistry-informed design attribution.

\subsection{Scaling, support stability, and accounting}
Shot-prefix scaling is reported as a within-job diagnostic and never as independent replication. Support overlap, weighted overlap, shared novel determinants, invalid-sector distributions, and gain-per-HQC are reported in the v2 machine-readable artifacts and figures. The phase-three ledger records 15 submitted Helios-1E jobs, 10 successful sample-producing jobs, five provider failures, predicted spend 396 HQC, actual charged spend 217.72 HQC, and zero physical jobs.
''',
"PAPER_DISCUSSION_DRAFT.tex":r'''\section{Discussion}
The corrected result separates four questions that are often conflated: whether a circuit discovers valid determinants, whether those determinants improve a fixed-$K$ variational subspace, whether the improvement exceeds matched classical continuations, and whether chemistry-informed design caused the improvement. The first three are supported with candidate-specific emulator qualification for generation 2. The fourth is not supported because provider failures prevented uniform replicated ablation comparisons.

The result is not a quantum advantage claim and is not evidence about a physical Helios device. It is a reproducible emulator study of a frozen circuit candidate under an exact joint determinant budget. The positive excess gain persists across four K values in the phase-two family, but the scientific conclusion should be extended only after provider/parser stability permits complete matched ablation replication.
''',
"PAPER_LIMITATIONS_DRAFT.tex":r'''\section{Limitations}
Dice/SHCI was unavailable, the canonical CCSD diagnostic did not converge, direct block2 MPS sampling was not exposed, and mutual-information source data were absent. The original external FCIDUMP source was not present; artifacts are generated deterministically from the frozen NPZ and are not exact FCI. Invalid-sector observations and provider failures are retained rather than imputed. No physical job was authorized or submitted. We make no claim of chemical accuracy, hardware performance, or quantum advantage. Several 100-shot ablation attempts returned the provider parsing error `Unexpected end of stream`, limiting design-attribution inference.
'''
}
def main():
    for name,text in FILES.items(): (OUT/name).write_text(text+"\n",encoding="utf-8")
    print({"sections":len(FILES)})
if __name__=="__main__": main()
