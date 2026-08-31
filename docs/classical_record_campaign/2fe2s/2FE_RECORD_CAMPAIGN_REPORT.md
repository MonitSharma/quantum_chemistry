# 2Fe₂S classical record campaign

Status: **RUNNING**

The exact live-QAT Hamiltonian is `2fe_2s_30e_20o`, with FCIDUMP SHA-256
`e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`.
The current QAT classical reference is `-116.605425 Eh`; the precision-aware
record threshold is `-116.605426 Eh`; the HI-VQE milestone is `-116.6046821 Eh`.

The strongest fully certified state is Phase-0 + OrbOpt at
`-116.57890503641825 Eh`, 53,158 determinants, residual
`1.3786327997095e-13`, orbital epoch 1. The best numerical aggregate is
`-116.57910389491774 Eh` from K=44,798, B=1000, multireference EN/PT2, but its
deep selected space remains pending determinant-level replay. The campaign is
therefore approximately 26.321 mHa above the QAT HCI reference.

The bounded determinant-persistence rerun validated the new persistence and
replay machinery on 36 smaller cases; it did not supersede the deep aggregate.
The next scientific step is full-parent streaming residual accumulation from
the complete 53,158-determinant state, followed by a true nested B=2500
variational expansion. No PT2 correction or extrapolation will be counted.

Provider, emulator-HQC, and physical-QPU usage remain zero.
