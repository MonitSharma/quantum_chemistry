# Live-QAT 2Fe2S reproduction decision

Status: **2FE2S_REPRODUCTION_PASS_JUSTIFIED_FOR_REPLAY; K50_PROMOTION_HOLD**

The authorized full-COO 2Fe2S K10k production run completed on HPC using the
refreshed live-QAT FCIDUMP. The result is preserved, and the independent
project-side replay reproduces the reported variational energy to numerical
precision.

## Provenance and production result

- FCIDUMP SHA-256:
  `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`
- Upstream TrimCI commit: `438dafd51c1680a67cdcf85f2dd96497e004540a`
- Validator execution SHA: `600438505f0ae8f4373b2afb9424ea7d60630620`
- Production label: `qat_2fe2s_k10k_public_effort04`
- Workflow: `FULL_COO`
- Actual determinant count: `10000`
- Both expansion phases: enabled
- Production wall time: `1428.184377 s` (about 23.8 minutes)
- Variational energy: `-116.43161861936538 Eh`
- PT2 energy: `-116.44172196726352 Eh`

## Independent replay

- Replay energy: `-116.43161861936579 Eh`
- Replay minus reported energy: `-4.1211479e-13 Eh`
- Coefficient norm: `1.000000000000001`
- Determinant uniqueness: `true`
- Sector: `(15,15)`
- One-body transform error: `2.3876329e-13`
- Two-body transform error: `1.5006927e-13`
- Unitarity error: `1.0826546e-09`
- Replay residual norm: `2.2279963e-03`

The generic replay certificate is raw `FAIL_CLOSED` because the residual is
above `2e-6`. The production log independently shows the final Davidson block
stopped on `energy_tol`, with `|dE|=3.36e-6 Eh` and `|r|=2.23e-3`; the replay
reproduces that same stopping diagnostic. This supports
`PASS_JUSTIFIED_FOR_REPLAY`, but not a strict residual pass.

## Ladder consequence

The K10k result is a valid classical baseline for the authorized ladder. It is
not yet a target-system reproduction claim. Against the previously validated
53,158-determinant Phase-0+OrbOpt baseline (`-116.52766829291882 Eh`), the
K10k variational result is higher by `96.049674 mHa`, so it provides no
positive improvement supporting K50 promotion. Per the ladder rule, K50 is
held; absolute remaining error does not authorize a larger determinant cap.
No provider, emulator, QPU, or HQC call was made.

Compact evidence is mirrored under
`results/full_trimci_coo/qat_2fe2s_k10k/`.
