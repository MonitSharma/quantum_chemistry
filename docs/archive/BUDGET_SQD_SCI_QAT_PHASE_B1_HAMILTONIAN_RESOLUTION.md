# BUDGET-SQD-SCI Phase B.1 Hamiltonian resolution

Phase B.1 resolved the earlier strict array mismatch as a complete active-space
orbital representation change. The original mismatch closeout remains at
`docs/BUDGET_SQD_SCI_QAT_PHASE_B_FINAL_REPORT.md` and is not rewritten.

The result is `B1_UNITARILY_EQUIVALENT`. See the Phase B.1 report at
`results/qat_phase_b1_2fe2s2/reports/PHASE_B1_FINAL_REPORT.md` and the detailed
unitary report at `results/qat_phase_b1_2fe2s2/reports/ORBITAL_UNITARY_EQUIVALENCE_REPORT.md`.

No HQC or hardware job was used. The next stage is a zero-HQC SCI restart in
the RHF representation, with the canonical Tracker FCIDUMP as its source of
truth and a separate physical-seed basis certificate.
