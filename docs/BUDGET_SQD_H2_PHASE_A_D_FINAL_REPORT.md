# BUDGET-SQD H2-1 Phase A–D final report — historical checkpoint

> **Historical document.** Phase A–D led to the v2 discovery campaign. The current result and final stop gate are documented in [`BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md`](BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md).

## Decision

**V2_READY_FOR_FRESH_COSTING**

The local forensic audit is clean enough to rule out a global decoder/endian/register bug. Provider/job-time calibration remains unavailable and is explicitly accepted as a limitation in prospective protocol v2. No v2 physical execution has yet been authorized.

## Requirement-by-requirement answers

1. **Classical-bit ordering:** verified. The captured provider result enumerates bits `c39..c0`; reversing each formatted provider bitstring reproduces the downloaded `get_shots()` sample multiset in canonical `c0..c39` columns. Canonical decoding gives 90/100 HF strings; full reversal and within-block reversal give zero exact-HF strings.
2. **Alpha/beta mapping:** verified from the frozen active-space protocol and source labels: `c0..c19` are alpha and `c20..c39` are beta. A half swap is indistinguishable from the symmetric HF state alone, so the source/protocol—not HF symmetry—resolves it.
3. **Qubit-to-classical-bit map:** verified as `q_i → c_i → result column i`, with provider payload position `39-i` from left to right. See `forensics_v1/measurement_map.csv`.
4. **HF control circuit:** verified locally: 40 qubits; X on exactly q0–q14 and q20–q34; no entangling or rotation gates; 40 measurements in q00–q39 order; captured provider configuration has postprocess disabled and matches the frozen record.
5. **Raw-result reproducibility:** verified. HF and smoke reanalysis match committed counts and support summaries, provider payloads cross-check exactly, and immutable raw-file SHA-256 records are stored.
6. **Exact failed bits:** q31/c31 beta orbital 11 at shots 5 and 7; q30/c30 beta orbital 10 at shot 6; q16/c16 alpha orbital 16 at shot 46; q0/c0 alpha orbital 0 at shot 47; q27/c27 beta orbital 7 at shot 48; q32/c32 beta orbital 12 at shot 67; q29/c29 beta orbital 9 at shot 71; q9/c9 alpha orbital 9 at shot 77; q6/c6 alpha orbital 6 at shot 96.
7. **Dispersion:** 9 distinct failing bits across 10 events; q31 is the only repeated bit. Classification: `DISPERSED_SINGLE_BIT_ERRORS`, not bit-localized.
8. **Flip directions:** 9 `1→0` and 1 `0→1`. Rates are 9/3000 = 0.003000 for prepared-one opportunities and 1/1000 = 0.001000 for prepared-zero opportunities. Wilson intervals are recorded in `hf_errors/flip_direction_summary.json`.
9. **SPAM comparison:** the captured representative H2 snapshot gives `p_meas_0=0.0006` and `p_meas_1=0.00139`, consistent with Quantinuum’s published H2-1 performance-validation values. The independent model predicts 95.34 zero-error shots, 4.55 one-error shots, and 0.11 multi-error shots per 100. The observed 90/10/0 pattern is somewhat worse than this representative reference; it is not a job-time calibration result.
10. **Compatibility with ordinary readout error:** plausible but not established. A deterministic 10,000-replicate reference simulation placed the observed 90-or-fewer perfect shots at approximately the 2.02% lower tail. This warrants provider clarification, not a decoding-bug claim.
11. **Global decoder/mapping bug:** no evidence found. The alternative-order comparison, source map, provider bit list, formatted-result reversal, and downloaded samples agree.
12. **Smoke/HF overlap:** exploratory Jaccard overlap is 2 shared bits out of 13 in the nearest-valid-smoke comparison, `J=0.153846`. Shared bits are q27 and q30. The smoke sample is too small and chemistry-bearing to be treated as an independent SPAM calibration.
13. **Quantinuum clarification:** yes. Job-time calibration, affected-qubit behavior, measurement-zone effects, and provider-side result ordering remain material.
14. **Protocol v1:** preserved unchanged. The v1 protocol SHA and frozen closeout commit are recorded in `protocol_v1_closeout.json`; the conservative Wilson gate remains intact.
15. **Protocol v2:** prospectively cleared for fresh costing only. It retains the frozen science, accepts unavailable job-time calibration as a limitation, sets the discovery envelope to 50 HQC, and keeps `submission_permitted=false` until explicit authorization.
16. **Allowed next step:** fresh H2-1SC costing is complete and the 25-shot gate passes at 12.47 HQC (≤20 HQC). Create authorization for exactly one 25-shot H2-1 discovery job; do not authorize 50/100-shot jobs simultaneously.
17. **Additional real HQC spent:** **0 HQC**.

## Evidence map

- Phase A artifacts: `results/budget_sqd_2fe2s/physical_h2/forensics_v1/`
- Provider package: `results/budget_sqd_2fe2s/physical_h2/provider_support_package/`
- v1 closeout: `docs/BUDGET_SQD_H2_PROTOCOL_V1_CLOSEOUT.md`
- Blocked v2: `docs/BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V2_BLOCKED.md`
- Claim audit: `results/budget_sqd_2fe2s/physical_h2/claim_audit.json`

This report makes no physical fixed-budget chemistry claim and draws no chemistry-negative conclusion from the HF-control result.
