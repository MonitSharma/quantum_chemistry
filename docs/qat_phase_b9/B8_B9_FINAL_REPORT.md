# B8/B9 final report

## Provenance and status

- Final branch: `research/b8-performance`, pushed at `140a3633bc78b6e06ac1b85d699b17df474e467b`.
- B7 tag target: `b7-final-closed-not-supported` resolves exactly to `57cb13b8f36a60fdd93a31c7a4db52c5b297acfa`.
- B8 lineage execution commit: `d0febdeaa84aa3da9011aa9641bd2e6fc7ebc39a`.
- B8 coefficient reconstruction commit: `ded5a2eefa41344ada00bc6dc57f1d09a37ba2bb`.
- B8 result commits: `47adf687ec9657e0e8124701010541d48d9c9567` and coefficient archive commit `27d04bf6cd4ce776bd579864714abf7d220e9ece`.
- B9 execution commit: `47adf687ec9657e0e8124701010541d48d9c9567`.
- Final packaging/result commit: `140a3633bc78b6e06ac1b85d699b17df474e467b`.
- HPC archive: `~/quantum_chem/qat_b8_b9_20260821.tar.gz`, SHA256 `0b20451961d2be8fd14ad19c3ef2bc13dfc5fad855a3901673d94f16d63f4cd5`; `tar -tzf` readback passed.

Canonical FCIDUMP SHA256 is `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`; canonical integral NPZ SHA256 is `60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba`.

## B8 mechanism

C5/G128 source overlap is 57/500, Jaccard 0.0604453871. Their final K10 spaces overlap by 8,390 determinants; their top-1000 absolute-coefficient supports overlap by 927 determinants (Jaccard 0.8639329). G128 K25 contains 9,933 of the C5 K10 determinants. Top PT-like parent identity overlap for C5 versus G128 is 5/10, 14/25, 18/50, and 26/100. Thus the sources differ substantially at K500 but converge to a common productive descendant basin.

Productivity is heavy-tailed. For C5, the top 10 and top 100 non-HF parents account for 51.9557% and 84.7483% of non-HF PT-like utility. C5’s rank/productivity Spearman rho is −0.291875 (p=2.95×10⁻¹¹); G128’s is −0.400246 after excluding HF; C4’s is −0.358661 after excluding HF. Higher rank is associated with productivity in these frozen source analyses, but is not sufficient as a selection rule.

Mixed-spin character is source-dependent. C5 has 483/500 mixed-spin parents and mean non-HF productivity 0.000747978 for mixed versus 0.000232560 for non-mixed. G128 has 490/500 mixed-spin parents, with mixed mean 0.000706659 versus non-mixed 0.003170672 after HF exclusion. C4 has only 382/500 mixed-spin parents and mixed mean 0.000086783 versus non-mixed 0.000165148. The result supports mixed-spin bridges as an important C5 family signal, not a universal monotonic rule.

Top productive families are: C4 HF and low-rank/rank-1 parents; C5 non-HF mixed-spin rank-2 parents; G128 mixed-spin rank-2 parents plus the HF hub. C4’s source energy is better but its K10 energy is −116.41294421006539 Eh, versus −116.442601571925 Eh for C5; its C5-K10 overlap is only 338 and its top-100 coefficient support has zero intersection. The defensible C4 mechanism is weak long-range/productive descendant access, not weak source variational quality.

Final candidate-score histories were not stored in the frozen artifacts, so final PT-contribution overlap is intentionally not claimed. B8 instead uses exact source connectivity, descendant counts, PT-like source utility, and reconstructed final coefficient support.

## B9 method and result

The one primary method was C5 productivity-aware protected-parent MR-CIPSI. It uses the exact multireference numerator

`g_a = sum_i H_ai c_i`

over the union of the 1,000 largest current coefficients and 100 fixed non-HF C5 source parents selected by

`U_i = sum_a |H_ai c_i|^2 / max(|E_source-H_aa|, 1e-12)`.

External determinants use deterministic EN_TOP_B connected singles/doubles selection. The final K10 energy is variationally diagonalized, not a PT2 estimate.

Server configuration was LHC-104-070, NUMA node 0, physical CPUs 0–17, one worker, and OMP/MKL/OPENBLAS thread counts of 1. Wall time was 2,438.5891828592867 s. B9 K10 energy is **−116.442601571925 Eh**, residual **1.409115323070065×10⁻¹³**, basis size 10,000, ordered basis hash `4e081649a6702d6328ea3231e5614c54bb5ad3fd38cd55a72d11e9d60a8a5258`.

The C5→B9 gain is **0.0 mHa**. The strict `<10 mHa` gate therefore stops the primary. K25 is not authorized; K50 is forbidden. There is no B9 K25 result. The remaining gap to the accepted QAT hybrid reference −116.6046821 Eh is approximately **162.080528 mHa**.

## Validation, cost, and resources

Focused B8/B9 tests: **7 passed**. Python compilation of all B8/B9 scripts and the shared recovery module passed. The broader local suite was not fully green because the Windows environment lacks PySCF, CUDA-Q, and qiskit-addon-sqd; after excluding those dependency tests, 134 passed and 4 unrelated pre-existing/environment failures remained (including a B7 launcher fixture). No B8/B9 focused test failed.

Resource ledger throughout B8/B9: provider calls **0**, emulator HQCs **0**, physical HQCs **0**. No QPU or emulator was used.

The B9 source result JSON SHA256 is `887c4d1efb1b9b93114433b22246550954ab7a83047708711888e231e9ace83`, and the determinant manifest SHA256 is `b89f725526d9afc8aaa5ea5e2146144be748219eac175112b8b23b0116a92f623`; the canonical compact result and execution manifest are in `results/qat_phase_b9_2fe2s/`.

## Scientific weakness and next phase

The protected-parent rule was a faithful test of the B8 mechanism but returned the exact C5 K10 basis and energy. B8 productivity is therefore useful explanatory structure, not yet a demonstrated performance lever. The appropriate next phase is a separately reviewed algorithm redesign—possibly a true dynamic multireference numerator/core policy or a quantum residual-discovery experiment—rather than blind K25/K50 scaling.

QPU status is **HOLD**. Future GO conditions are: a new method must be frozen and tested; a concrete quantum residual-discovery interface must define valid novel determinants and incremental variational gain against C5/B9; circuit syntax and HQC estimates must be reviewed; and a human must authorize the staged emulator/physical sequence. No such authorization exists in this goal.
