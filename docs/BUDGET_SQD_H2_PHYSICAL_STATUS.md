# BUDGET-SQD H2-1 Physical Status

Current physical stage: `HF_CONTROL_INVESTIGATE`
Hardware stratum: `H2-1 physical-transfer`
Jobs completed: 2 (one smoke job and one HF control)
Actual HQC spent: 21.58
Remaining new-campaign guard: 228.42 HQC of 250
Next scientific gate: zero-HQC investigation; no discovery job is authorized
Reason for stopping: the 100-shot HF control returned 90% particle-sector validity and 90% exact-HF recovery, with Wilson 95% lower bound 0.826. The result is intermediate under the frozen gate and requires investigation of mapping, compilation, measurement, and provider metadata before any discovery spending.

The smoke job was not a primary scientific replication. It produced 7/10 sector-valid shots, 2 unique valid determinants, and 6 exact-HF outcomes. The HF control's 10 invalid shots were each one bit away from the HF occupation and had a one-particle sector deviation. Helios jobs remain a separate stratum and are not pooled with H2-1.

See `results/budget_sqd_2fe2s/physical_h2/hf_investigation_report.md` for the evidence and the zero-HQC checks required before any continuation.
