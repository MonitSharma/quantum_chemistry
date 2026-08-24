# Weekend Budget-SQD discovery report (final)

The approved bounded pilots are complete. This report preserves their numeric
results while correcting method and provenance language.

## Current evidence

| system | method classification | reported energy (Eh) | determinants | status |
|---|---|---:|---:|---|
| 4Fe4S | TrimCI Phase-0 K10k | -325.859310 | 10,512 | rejected for promotion |
| 4Fe4S | TrimCI Phase-0 K50k | -326.375488 | 53,158 | rejected for promotion |
| 4Fe4S | bounded Phase-0 + OrbOpt K10k | -326.703908 | 10,512 | HOLD |
| 4Fe4S | bounded Phase-0 + OrbOpt K50k | -326.786024 | 53,158 | HOLD; best exploratory 4Fe4S pilot |
| 2Fe2S | TrimCI Phase-0 K10k | -116.352550 | 10,512 | HOLD |
| 2Fe2S | bounded Phase-0 + OrbOpt K10k | -116.511617 | 10,512 | HOLD |
| 2Fe2S | bounded Phase-0 + OrbOpt K50k | -116.527668 | 53,158 | HOLD; best exploratory 2Fe2S pilot |
| N2 3.00 Å | TrimCI Phase-0 K10k | -108.918727 | 10,512 | HOLD |

The bounded Phase-0 + OrbOpt labels are intentional: `enable_phase1=False`
and `enable_phase2=False` in the runner. These are **not full three-phase COO
reproductions**.

The energies are upstream-reported variational energies. The committed
weekend JSON did not persist determinant/coefficient wavefunctions, so no
independent project-side Rayleigh replay was performed or certified.

## Corrections and decisions

- The supplied bounded TrimCI reproduction missed by about 404.6 mHa and is
  `REPRODUCTION_FAILED / NOT VALIDATED_AGAINST_SUPPLIED_REFERENCE`.
- The N2 K50 attempt is retained as raw partial evidence but classified
  `ABORTED_BY_INVALID_NON_NESTED_GATE`. K10 and K50 spaces were generated
  independently, so nested-space monotonicity was not required.
- Promotion is conservative: K10 improvement below 5 mHa stops; 5--10 mHa
  requires an explicit one-off question; 10--30 mHa permits K50; and K200
  requires incremental improvement, healthy late-stage slope, no numerical
  issues, and a documented scientific question.
- COO/TrimCI, AFQMC-SQD, ML, RA-BSQD, Helios preparation, and physical QPU use
  remain HOLD/design-only. Provider calls, emulator HQCs, and physical QPU
  calls are zero.

The final decision matrix is `results/weekend_budget_sqd/WEEKEND_FINAL_DECISION.json`.
The immutable weekend archive is
`~/quantum_chem/weekend_budget_sqd/archive/weekend_1bf0b4d_results.tar.gz`,
SHA-256 `8ab0651896a2848c70c4a35ce566d16d53a1f42c90ac0ce99679be250f27f222`.
