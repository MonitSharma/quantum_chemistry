# Classical RA-BSQD residual dry-run

The frozen core was the coefficient-ranked K=100 subset of the certified
2Fe2S K10k full-COO state. The retrospective candidate pool contained the
next 1,000 determinants from that same certified state. This is a classical
control and does not represent quantum samples or a realizable prospective
sampler.

At B=100/250/500/1000, the residual-utility proposer lowered the exact
projected core energy by approximately 26.16/36.45/43.48/50.95 mHa. The
strong-coefficient control lowered it by approximately 18.98/33.05/42.06/
50.95 mHa; the fixed random control gave approximately 3.18/9.77/21.55/
50.95 mHa. The full K10k replay energy is `-116.43161861936579 Eh`.

This retrospective oracle-like control passes the falsification question and
is classified as a **RETROSPECTIVE RESIDUAL UPPER-BOUND TEST PASSED**:
hundreds of good residual determinants can materially improve the frozen
core. It motivates, but does not itself pass, a prospective residual-sampler
gate, and makes no claim about quantum incremental utility. The exact
machine-readable results are in
`results/ra_bsqd/qat_2fe2s_k10k/RA_BSQD_CLASSICAL_DRY_RUN.json`.
