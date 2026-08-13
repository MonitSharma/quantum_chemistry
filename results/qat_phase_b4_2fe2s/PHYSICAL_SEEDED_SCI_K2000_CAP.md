# Historical physical-stream seeded SCI audit

This is a zero-HQC reanalysis of the five frozen physical H2 streams. The
quantum determinants were ordered by measurement frequency and first-seen
position only; no Hamiltonian reranking was applied. Each stream was compared
with pure HF and the same five-determinant classical ASCI seed under the
deterministic `HCI_TOP_B` selector.

The run used a hard selected-space cap of `K=2000`, a batch size of 50, and ten
SCI iterations. The iteration limit was reached first, so the achieved space
was approximately K=501 (K=506 for seeded cases). This is therefore a
K=2000-cap audit, not a converged K=2000 result.

A follow-up single-stream attempt with 40 iterations was stopped after about
93 minutes and approximately 3.23 GB peak resident memory without producing a
completed output. That resource-boundary event is recorded in
`physical_seeded_sci_h2_v2_25_k2000_abort.json`; it does not change the
completed five-stream conclusions below.

| stream | quantum r=5 energy (Eh) | quantum gap to HCI (mHa) | pure HF (Eh) | classical ASCI r=5 (Eh) |
|---|---:|---:|---:|---:|
| H2_v2_25 | -116.3585710100 | 246.8540 | -116.3372320329 | -116.3373638198 |
| H2_v2_50 | -116.3580585609 | 247.3664 | -116.3372320329 | -116.3373638198 |
| H2_v3_confirm_01 | -116.3372335559 | 268.1914 | -116.3372320329 | -116.3373638198 |
| H2_v3_confirm_02 | -116.3373453146 | 268.0797 | -116.3372320329 | -116.3373638198 |
| H2_v3_confirm_03 | -116.3571643954 | 248.2606 | -116.3372320329 | -116.3373638198 |

No stream crossed the live HCI reference (`-116.605425 Eh`). The best result,
H2_v2_25, improved over pure HF by about 21.34 mHa and over the matched
classical ASCI seed by about 21.21 mHa, but it remained far from the QAT target.
This is evidence of a reproducible finite-budget seed effect, not a QAT record.

Machine-readable output:
`physical_seeded_sci_k2000.json`. The generating script is
`scripts/qat_phase_b4/run_physical_seeded_sci.py`.

The separate sampler redesign screens remain diagnostic only. The best diverse
mixed-spin screen used 80 local excitation rotations and reached 617 unique
ideal determinants, but its projected K=100 energy was only `-116.2882523003`
Eh. With the measured 25-CX structured exact four-qubit synthesis estimate,
that variant would require roughly 2,000 CX gates and is not hardware-realistic.

An exploratory cross-spin exchange implementation was also terminated before
completion: its intermediate-sector state dictionary reached approximately 1
GB without producing a result. This is recorded in
`cross_spin_exchange_sampler_abort.json` and is not evidence for a sampler
candidate.
