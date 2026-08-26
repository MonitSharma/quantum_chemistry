# Geometry-transfer ML determinant proposal decision

Status: **ML_PROPOSAL_REJECTED_FOR_FINAL_ALGORITHM**

A leakage-controlled linear occupation-feature model was trained on the
certified N2 1.10 Å K=1,000 state and evaluated on the separate certified N2
2.00 Å state. The model predicted determinant rankings only; all reported
energies were exact projected variational solves on the held-out test
Hamiltonian.

| candidate budget | ML transfer energy (Eh) | strong-coefficient control (Eh) | ML minus control (mHa) |
|---:|---:|---:|---:|
| 100 | -108.84622197396386 | -108.87013732531608 | +23.915 |
| 250 | -108.86226269365625 | -108.89318216799325 | +30.919 |
| 500 | -108.88762229845630 | -108.91125103042117 | +23.629 |

Against the fixed random control, ML was slightly worse at B=100 but better by
approximately 3.21 mHa at B=250 and 4.42 mHa at B=500. It nevertheless lost
to the strong-coefficient control by approximately 23.9, 30.9, and 23.6 mHa.
The correct conclusion is **LINEAR OCCUPATION-TRANSFER MODEL REJECTED** as the
final proposer, not a rejection of ML methods in general. It is therefore
archived as a measured negative result and not promoted. No ML prediction is
treated as an energy, and no model checkpoint or test coefficient was used
for training.

Machine-readable evidence is in
`results/ml_proposal/n2_transfer_20260826/ML_PROPOSAL_DRY_RUN.json`.
