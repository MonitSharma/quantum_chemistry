# Weekend SQD discovery: live QAT target audit

Audit date: 2026-08-21. The source snapshot is the QAT repository at commit `e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1`.

The exact JSON snapshot is retained under `results/weekend_budget_sqd/qat_snapshot/`; its hashes and every live FCIDUMP hash are recorded in `QAT_BASELINES.json` and `HAMILTONIAN_MANIFEST.json`. The live target set is:

| family | target | sector | current live FCIDUMP | tracker baselines |
|---|---|---:|---|---|
| 2Fe2S | 30e/20o | NELEC=30, MS2=0 | SHA-256 `e95634a8…ce3414` | HI-VQE −116.6046821; HCI −116.605425 Eh |
| 4Fe4S | 54e/36o | NELEC=54, MS2=0 | SHA-256 `6ab501c8…a3af` | TrimCI 1e4 −326.913; TrimCI 6e7 −327.175 Eh |
| N2 | 14e/28o | NELEC=14, MS2=0 | 0.80–3.00 Å, nine files | live tracker entry at 3.00 Å: HI-VQE −108.9612287; HCI −108.9614962 Eh |

All singlet pilots must use `Nalpha=Nbeta=NELEC/2`. The campaign must not compare a result made from an older FCIDUMP against a live-QAT result: both the 2Fe2S and 4Fe4S live hashes differ from the historical frozen B7 inputs. Historical B8/B9 values remain frozen reference data only.

The official tracker data contains 17 submissions at this snapshot. Its 4Fe4S SQD entry is retained as a tracker-reported reference, but its status is not silently converted into a variational baseline. AFQMC-SQD is likewise diagnostic/nonvariational only.

Source: [Quantum Advantage Tracker repository](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io), commit `e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1`.
