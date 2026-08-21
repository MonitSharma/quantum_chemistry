# Weekend Budget-SQD discovery report (final decision)

The approved bounded pilots are complete. Frozen B7/B8/B9 history is unchanged; all new numerical pilots use current-QAT FCIDUMP hashes recorded in `HAMILTONIAN_MANIFEST.json`.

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

## Final recommendation

Use COO as the best classical representation candidate, but freeze it as **HOLD**, not as a QAT-winning result. The first future hardware demonstration should target N2 at 3.00 Å because it has the smallest observed campaign gap and a 56-qubit direct mapping. Before any hardware preparation, run a matched fixed-budget classical residual control and diagnose the N2 K50 monotonicity failure. Keep Helios preparation, emulator use, and physical QPU execution on HOLD.

The machine-readable decision matrix is `results/weekend_budget_sqd/WEEKEND_FINAL_DECISION.json`; the archive hash is recorded in `HPC_ARCHIVE_MANIFEST.json`.

The current HPC archive is `/home/hclau/quantum_chem/weekend_budget_sqd/archive/weekend_1bf0b4d_results.tar.gz`, SHA-256 `8ab0651896a2848c70c4a35ce566d16d53a1f42c90ac0ce99679be250f27f222`, recorded in `HPC_ARCHIVE_MANIFEST.json`.
