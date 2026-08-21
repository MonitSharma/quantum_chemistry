# Weekend Budget-SQD discovery report (interim closeout)

This report is deliberately marked interim while the 2Fe2S COO K50k optimizer is still running. Frozen B7/B8/B9 history is unchanged; all new numerical pilots use current-QAT FCIDUMP hashes recorded in `HAMILTONIAN_MANIFEST.json`.

## Current evidence

| system | method | reported energy (Eh) | determinants | wall time | status |
|---|---|---:|---:|---:|---|
| 4Fe4S | TrimCI K10k | −325.859310 | 10,512 | 41.2 s | rejected for promotion |
| 4Fe4S | TrimCI K50k | −326.375488 | 53,158 | 307.0 s | rejected for promotion |
| 4Fe4S | COO K10k | −326.703908 | 10,512 | 225.0 s | HOLD |
| 4Fe4S | COO K50k | −326.786024 | 53,158 | 904.9 s | HOLD; best current 4Fe4S pilot |
| 2Fe2S | TrimCI K10k | −116.352550 | 10,512 | 37.0 s | HOLD |
| 2Fe2S | COO K10k | −116.511617 | 10,512 | 92.3 s | HOLD |
| 2Fe2S | COO K50k | −116.527668 | 53,158 | 1,338.5 s | HOLD; best current 2Fe2S pilot |
| N2 1.10 Å | TrimCI K10k | −108.534957 | 10,512 | 474.3 s | HOLD |
| N2 1.50 Å | TrimCI K10k | −108.856480 | 10,512 | 81.2 s | HOLD |
| N2 3.00 Å | TrimCI K10k | −108.918727 | 10,512 | 20.6 s | HOLD; K50k failed closed |

The energies above are reported by the upstream TrimCI result object and are not silently relabelled as QAT results; each result carries the exact live-QAT hash. The N2 K50k attempt was stopped after intermediate energies became less negative than the completed K10k result, violating the expected nested-space monotonicity check.

## Decisions so far

- TrimCI without orbital optimization: **REJECT** for the current 4Fe4S promotion path after the K10k/K50k ladder.
- COO: **HOLD**. It materially improves compactness/energy over the same-budget TrimCI controls, but does not reach the live HCI baseline in the tested budgets.
- AFQMC-SQD: **HOLD / diagnostic only**, not run and never a final variational result.
- ML/generative proposals: **HOLD**, no reproducible checkpoint or deterministic pilot yet.
- RA-BSQD and all quantum circuits: **design only**; QPU, emulator, provider, and HQC usage remain zero.

## Remaining closeout gates

1. Collect the running 2Fe2S COO K50k result or archive it as a runtime-limited HOLD if its checkpoint cannot complete safely.
2. Update the cross-system decision matrix with the final 2Fe2S outcome and server archive SHA-256 values.
3. Run the complete focused test set, verify the final branch/HPC commit alignment, and publish the final resource ledger.
