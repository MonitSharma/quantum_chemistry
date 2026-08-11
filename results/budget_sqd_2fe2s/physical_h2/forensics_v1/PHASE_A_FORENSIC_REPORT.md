# Phase A zero-HQC forensic report

Decision: **A-PROVIDER**; final status: **WAIT_FOR_QUANTINUUM_RESPONSE**.

The canonical increasing-cbit interpretation reproduces the committed 90/100 HF result and the source/protocol measurement map. The alpha/beta swap is algebraically indistinguishable from the symmetric HF state alone, but is resolved by the source labels and frozen active-space mapping. All ten HF deviations are isolated one-bit events. The errors are dispersed rather than localized, with no global endian/register bug found.

Observed flip directions are `9` 1→0 and `1` 0→1. Empirical rates are `0.003000` per prepared-one opportunity and `0.001000` per prepared-zero opportunity. The captured representative H2 snapshot predicts approximately `95.34` zero-error shots, `4.55` one-error shots, and `0.11` multi-error shots in 100 shots. This makes the observed result somewhat worse than representative SPAM, but not a decoder finding; job-time calibration is needed.

The smoke/HF overlap is exploratory because smoke invalid shots are compared with their nearest valid smoke bitstring. The local audit therefore clears the decoder and map but leaves provider interpretation material. Protocol v1 remains the conservative stop; no v2 authorization-ready protocol is created.

No provider execution, costing, or submission API was called during this audit. Additional real HQC spent: **0**.
