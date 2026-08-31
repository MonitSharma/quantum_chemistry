# Live-QAT full-COO validation protocol

This protocol is downstream of the passing official reproduction certificate.
All live-QAT chemistry runs use the refreshed input files copied to HPC under
`/home/hclau/quantum_chem/qat_live_inputs_20260824/`; historical B7/B8/B9
Hamiltonians are excluded.

| system | refreshed FCIDUMP | SHA-256 | planned gate |
|---|---|---|---|
| 4Fe4S | `4fe4s/FCIDUMP` | `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af` | first target-system reproduction at requested 10k scale |
| 2Fe2S | `2fe2s/FCIDUMP` | `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414` | bounded 10k/50k/200k/1M ladder, promoted only by incremental gain |
| N2 1.10 A | `n2/FCIDUMP_1-10` | `af0a4908868e1f69bcb552a42065282b014ba51cf28a3a404c94cc06bd8280c0` | representative pilot after target-system validation |

Every run is labelled `FULL_COO`, uses upstream commit
`438dafd51c1680a67cdcf85f2dd96497e004540a`, persists the complete explicit
state, and is independently replayed with project-side Slater--Condon code.
The requested determinant count is recorded separately from actual returned
count because upstream may clamp or reinterpret the cap.

No provider, emulator, QPU, or HQC operation is part of this protocol.
