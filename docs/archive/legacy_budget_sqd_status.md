# Current project status

**Updated: 2026-08-29**

> **This file is the historical BUDGET-SQD campaign ledger.** For current status start at
> [`README.md`](README.md) or go straight to:
>
> | Document | Purpose |
> |---|---|
> | [`docs/status/CAMPAIGN_LEDGER.md`](docs/status/CAMPAIGN_LEDGER.md) | Master ledger — every approach, result, success, failure |
> | [`docs/status/2FE2S_STATUS.md`](docs/status/2FE2S_STATUS.md) | 2Fe-2S detail |
> | [`docs/status/N2_STATUS.md`](docs/status/N2_STATUS.md) | N2 detail |
> | [`docs/status/4FE4S_STATUS.md`](docs/status/4FE4S_STATUS.md) | 4Fe-4S detail |
> | [`docs/status/QUANTUM_SAMPLING_CLOSEOUT.md`](docs/status/QUANTUM_SAMPLING_CLOSEOUT.md) | The ~30 falsified sampler families |
> | [`FINDINGS.md`](FINDINGS.md) | 2Fe-2S certificate |

## Headline as of 2026-08-29

The programme has pivoted from quantum-sampling determinant discovery to **exact classical
solution** of the QAT Hamiltonians. That pivot has worked for 2Fe-2S.

| System | Best energy (Eh) | vs QAT ref | Status |
|---|---:|---:|---|
| **2Fe-2S** | **-116.60560902657** | **-0.184 mEh** | Below reference; certification blocked on a lost CI vector |
| N2 3.00 A | -108.9614556595 | +0.0405 mEh | Blocked on FCIDUMP provenance + memory wall |
| N2 2.00 A | -108.98513296419 | n/a (no QAT submission) | Unconverged variational bound |
| 4Fe-4S | -327.04270232116 | +132.30 mHa | On hold |

**2Fe-2S CAS(30e,20o) is exactly solvable by conventional FCI** — 240,374,016 determinants,
1.92 GB per CI vector. It is not a quantum-advantage target. The quantum-sampling axis
(everything documented below) is closed as a negative result.

Resource ledger: **113.77 HQC lifetime**, all historical H2-1. **Zero HQC in the current
classical campaign.**

---

## Historical BUDGET-SQD record

Everything below this line documents the quantum-sampling campaign, which is now closed.
It is retained as the provenance record and as a publishable negative result. See
[`docs/status/QUANTUM_SAMPLING_CLOSEOUT.md`](docs/status/QUANTUM_SAMPLING_CLOSEOUT.md) for
the consolidated version.

## Scope

The active branch is `main`, which contains the BUDGET-SQD fixed-budget determinant-discovery study for the `[2Fe-2S]` 30-electron/20-orbital, 40-qubit active space. The separate `autosqd` branch contains AutoSQD work.

## Authoritative disposition

Protocol v2 is closed for the current physical discovery campaign at:

`CLOSED_AFTER_DISCOVERY_50`

The authoritative closeout is [`results/budget_sqd_2fe2s/physical_h2/v2/discovery_closeout.json`](results/budget_sqd_2fe2s/physical_h2/v2/discovery_closeout.json) and the explanatory report is [`docs/BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md`](docs/BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md).

The historical physical-transfer disposition was:

`V3_COMPLETE_MIXED_CLASSICAL_EXCESS`

Protocol v3 was a separate prospective `K=100,r=5`, 50-shot H2-1 replication
study. It does not redefine or rescue the historical v2 `r=10` primary
endpoint. See [`docs/BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V3_R5_CONFIRMATION.md`](docs/BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V3_R5_CONFIRMATION.md) and the v3 ledger at [`results/budget_sqd_2fe2s/physical_h2/v3/hqc_ledger.json`](results/budget_sqd_2fe2s/physical_h2/v3/hqc_ledger.json). It is closed and remains frozen.

The current project disposition is:

`LOCAL_SAMPLER_WEAK`

The zero-HQC B4 audit built and exercised a mature Dice SHCI backend, refreshed
the live Tracker references, reanalysed all five frozen physical streams, and
screened hardware-realistic sampler directions. Dice reached 1,573,366
determinants before the local memory limit stopped the next threshold; its
variational result remained 77.6608861 mHa above the refreshed Tracker HCI
reference. No historical physical stream crossed HCI, and the tested sampler
redesigns were either energetically weak at fixed K or too deep for a credible
hardware transfer. No new emulator or physical job is authorized yet. See
[`docs/BUDGET_SQD_2FE2S_B4_BACKEND_CALIBRATION.md`](docs/BUDGET_SQD_2FE2S_B4_BACKEND_CALIBRATION.md).
The complete requirement-by-requirement closeout is
[`docs/BUDGET_SQD_2FE2S_FINAL_QAT_CAMPAIGN_REPORT.md`](docs/BUDGET_SQD_2FE2S_FINAL_QAT_CAMPAIGN_REPORT.md), and the machine-readable disposition is
[`results/qat_phase_b4_2fe2s/final_programme_disposition.json`](results/qat_phase_b4_2fe2s/final_programme_disposition.json).

The latest zero-HQC diagnostics did not change this disposition. Four explicit
permutations of the partial DMRG mapping produced no credible canonical
support, and a prospective Fiedler G-J-G J8/J16/J24 screen returned only 27-30
unique valid determinants per 1,000-shot candidate with K=100/K=500 support
shortfall. See the [mapping audit](results/qat_phase_b5_2fe2s/dmrg/dmrg_mapping_permutation_audit.json)
and [Fiedler screen](results/qat_phase_b5_2fe2s/local_sampling/fiedler_gjg_screen.json).

The follow-up ASCI recovery reached `-116.42121935181157 Eh` at K=25,000,
slightly below the verified EN endpoint. A Dice-trained/held-out Jastrow-angle
screen produced zero held-out target hits and remained K=500 support-short. A
matched HCI recovery reached `-116.39654435481722 Eh` at K=5,000, weaker than
the matched ASCI and verified EN endpoints. The bounded recovery-policy
comparison is therefore closed as negative; the execution gate remains
closed.

A compact target-activity-selected second Gaussian layer was also screened in
the canonical G-J-G construction. Four J8/J16, G2=8/16 candidates returned
47--74 unique determinants, zero held-out target hits, and K=500 support
shortfall. Reordering the Gaussian layer does not rescue the support deficit.

Optimizing the selected G2=8 angles against the exact fixed-`K=100` proxy
improved that proxy by 8.176 mHa but reduced 5,000-shot support from 95 to 44
unique determinants, with zero held-out hits in both states. The optimization
is therefore a negative downstream-utility diagnostic.

The full frozen generation-2 scaffold was then preflighted with the selected
target-activity Givens edges. The G1=38, G2=8, J8 exact-sparse construction
reached 2,125,290 states against the explicit 2,000,000-state bound before
sampling. It is preserved as a zero-HQC runtime/state-limit diagnostic only;
it provides no support or energy evidence and does not open the gate.

The certified measured-only recovery baseline has since been extended from
K=25,000 to K=50,000 using the same 500 canonical G8/D32 anchors and
EN_TOP_B policy. It reached `-116.42884505015698 Eh` with residual
`2.1642163849531263e-13`, improving the prior endpoint by 7.455 mHa while
remaining 151.155 mHa above the `-116.58 Eh` local gate. The recovery and
50,000-determinant manifest are preserved under
`results/qat_phase_b5_2fe2s/recovery/`.

## What the evidence supports

- **Emulator:** Generation 2 has five successful independent 100-shot jobs with positive fixed-budget `K=100,r=10` gains and positive mean excess over the strongest tested matched classical continuation. Chemistry-design attribution remains unresolved because the control campaign had provider failures.
- **Physical H2-1:** The 25-shot and 50-shot discovery jobs were independently decoded. They produced 5 and 6 anchor-novel determinants, respectively, and positive `K=100,r=5` utility. The primary `r=10` endpoint was support-short in both jobs.
- **Claim boundaries:** No quantum-advantage claim, emulator-predicts-hardware claim, or chemistry-informed causal claim is supported.

## Hardware ledger

The H2-1 ledger is [`results/budget_sqd_2fe2s/physical_h2/hqc_ledger.json`](results/budget_sqd_2fe2s/physical_h2/hqc_ledger.json). It records seven completed H2-1 jobs:

| Stage | Shots | Actual HQC | Result |
|---|---:|---:|---|
| Smoke | 10 | 7.98 | Engineering transfer; 7/10 sector-valid |
| HF control | 100 | 13.60 | 90% sector validity and exact-HF recovery; intermediate gate |
| v2 discovery | 25 | 12.47 | Positive `r=5` utility; 5 novel supports |
| v2 discovery extension | 50 | 19.93 | Positive `r=5` utility; 6 novel supports |
| v3 confirmatory sequence | 50 × 3 | 59.79 | 3/3 support-feasible and positive `GQ`; 1/3 registered-classical wins; mixed excess |

Total H2-1 spend is 113.77 HQC. The later duplicate 50-shot submission was cancelled at 0 HQC and is recorded in the duplicate audit.

### Protocol v3

Fresh H2-1SC costing is 21 HQC at 95% confidence for each 50-shot primary
job. Confirm-01 (`ff8d886e-17a0-432e-8862-833de8ea2214`) completed after the
exact-name Nexus duplicate check at 19.93 HQC. It returned 33/50
particle-sector-valid shots and 9 anchor-novel r=5 determinants. Its positive
fixed-budget utility did not exceed the registered classical continuation
(registered excess `-0.00151075981952431 Eh`), so it is a valid negative
scientific result and is not retried. The v3 primary cap is 70 HQC for at most
three independent jobs. Confirm-02 (`374c9acb-bf59-4b4a-ba9a-9ad07a69e3a2`)
completed at 19.93 HQC with 35/50 particle-sector-valid shots and 7
anchor-novel r=5 determinants. Its positive fixed-budget utility again did not
exceed the registered classical continuation (registered excess
`-0.0014357335185621878 Eh`). The two earlier v3 jobs had 2/2 support
feasibility, 2/2 positive GQ, and 0/2 registered-classical wins; v3 finalized
spend is 59.79 HQC. Confirm-03 (`33844313-1560-463d-bb51-5d2730aca448`)
completed at 19.93 HQC with 39/50 particle-sector-valid shots, 8 anchor-novel
r=5 determinants, positive `GQ`, and positive registered excess
`0.008708177098299075 Eh`. Across all three v3 jobs, support feasibility is
3/3, positive GQ is 3/3, and registered-classical wins are 1/3. The final
outcome is `R5_PHYSICAL_UTILITY_WITH_MIXED_CLASSICAL_EXCESS`; no fourth job is
authorized.

The separate Helios-1 physical smoke submission remains pending with no returned
result as of 2026-08-14. It is not pooled with H2-1 or
B4 evidence and is not being pursued in the current gate.

## Historical v3 decision

Close v3 without submitting another job. Do
not submit a 100-shot H2-1 rescue, shuffled/random-tree controls, or any new
Helios job. The optional near-zero control is not automatic and remains outside
the closed v3 package.

## Next active decision

The B4 zero-HQC integration and validation are complete. B5 now includes an
explicit canonical-LUCJ ordering in addition to the preserved exploratory
G-J-G baseline. The focused canonical `J8/L2/scale=4` screen produced 99 unique
valid determinants, 40 mixed-spin shots, and rank-2/rank-3 support at 1,000
shots, but remained support-short at `K=100/K=500`; its bounded 10,000-shot
follow-up timed out locally. Zero-HQC structured recovery from the same frozen
archive reached `-116.35719210197172 Eh` at `K=500` with HCI and
`-116.35698473913462 Eh` with ASCI. The recovery-axis best is
`-116.36082921935247 Eh` using EN core 99/batch 100. A bounded 2,000-shot
continuation reached `-116.35861771083624 Eh` and did not improve it. The next
scientific step remains zero-HQC sampler or recovery improvement toward the
`-116.58 Eh` gate. Emulator and
physical execution remain disabled until that gate is met.
Follow-up J8/L2 scale-6, J8/L2 scale-8, and J16/L2 scale-4 screens produced
finite direct K=100 endpoints, but all remained support-short at K=500. Further
work should change the correlation graph or sampler family rather than simply
increasing these parameters.
The completed combined-spin and same-spin J16/L2 scale-4 controls also remained
support-short at K=500, with direct K=100 endpoints of `-116.22127130537257 Eh`
and `-116.22662653815055 Eh`, respectively.
Under the same fixed EN core/batch recovery policy, they reached
`-116.35630077469874 Eh` and `-116.35870802999936 Eh`, respectively; neither
improves the `-116.36082921935247 Eh` recovery-axis best.
The public guided Davidson 512 support is now imported and hash-linked as a
partial target-state reference. Its projected energy is `-116.37046267584526 Eh`;
the best 10,000-shot correlated archive overlaps 163 guided-support determinants
and captures `0.9216281990078959` of its re-diagonalized coefficient weight.
This remains a zero-HQC support diagnostic, not a full Davidson reconstruction
or a QAT-target crossing.
The subsequent determinant-hash held-out graph screens did not open the local
gate: the best J8/L2/scale=4 1,000-shot run produced 63 unique determinants
and 0.7434220002325532 guided-support weight, and all tested variants remained
support-short at K=100. A larger measured-support recovery attempt was stopped
after 276 seconds before producing a result because the first selected-CI
expansion was CPU-bound. This is preserved as a runtime diagnostic, not an
energy result. A measured-only K=500 ordering diagnostic found the original
frequency ordering best at `-116.30948786955302 Eh`; excitation-rank and
spin-sector round-robin orderings were weaker. A bounded one-iteration,
reduced-core selected-CI expansion reached `-116.35539948697607 Eh`, below
the recovery-axis best, so recovery ordering is not the missing QAT ingredient.
A denser geometry-defined 20-edge cross-spin architecture exceeded a 300-second
local runtime before returning samples and is recorded only as a simulator-cost
diagnostic. Corrected EN recovery from the 99-determinant measured anchor
reached `-116.398650660827 Eh` at a 4,099-determinant returned basis, with
residual `1.3167212429163494e-13 Eh`. The same one-iteration policy from all
1,709 measured determinants reached `-116.37245741215915 Eh`, so more raw
measured support did not improve the endpoint. MP2-initialized LUCJ and
MP2-derived fixed-Givens Jastrow screens were also support-short at K=100.

The public Davidson repository was rechecked at commit
`22c3ff682752f49159d8c1a9bc305507857ec20c`. Its full CI vector is still not
available locally, but the natural-orbital FCIDUMP, rounded orbital rotation,
natural top-512 support, and hash-linked projected-energy report are archived
under `results/qat_phase_b5_2fe2s/reference/`. The public natural top-512
support projects to `-116.48626027879892 Eh`; it is a classical reference and
is never appended to a quantum proposal or recovery space. A natural-basis
LUCJ screen produced only 9--12 determinants. A held-out training-graph
G-J-G screen produced 643 determinants and 589 mixed-spin shots, but its best
`K=500` endpoint was `-116.11234298462492 Eh`. An eight-generator
Jordan--Wigner mixed-spin double-excitation screen produced only 14--19
determinants and remained support-short. These are zero-HQC negative design
diagnostics; the local gate remains closed.

The bounded follow-up is now complete. Target-graph J=`0.30` and J=`1.00`
checks reached only `-116.08317410533223 Eh` and `-116.02993109268293 Eh` at
`K=500`. The 32-generator Pauli double screen hit its 900-second local runtime
bound without a result. Hamiltonian-ranked sparse doubles were feasible, but
the best target-graph-plus-double result was `-116.04562150918551 Eh` at
`K=500`; a sparse 8/16/32/64-edge Jastrow scan remained support-short at
`K=500`. No new emulator or physical execution is authorized.

The DMRG-informed follow-up is also complete and remains negative. The
coefficient-weighted CSF transition G-J-G screen reached at best
`-116.21111681254564 Eh` at `K=100`; the DMRG-derived mixed-spin double screen
was support-short; and the partial-MPS one-RDM natural-orbital screen reached
only `-116.08140072685875 Eh` at `K=500`. Measured-only natural-basis Ext-SQD
recovery reached `-116.31546282792279 Eh` at 2,099 returned determinants. The
canonical G8/D32 measured-support EN recovery at `-116.42884505015698 Eh` at
`K=50000` is the strongest currently verified local endpoint, still 151.155
mHa above the `-116.58 Eh` local gate. No new emulator or physical execution
is authorized.

A separate zero-HQC block2 production diagnostic completed M=500 and M=1000
at `-116.60305698924347 Eh` and `-116.6051498552224 Eh`. These are stronger
non-converged variational diagnostics only. The M=2000 promotion was stopped
for memory safety at approximately 25.6 GiB RSS; no M=2000 or reverse result is
claimed. The local sampler gate remains closed and emulator/physical execution
remains disabled.

A new canonical-FCIDUMP-only rank-3 sparse sampler produced at most 18 unique
valid determinants across nine bounded candidates; all were support-short at
`K=100`. It is a negative zero-HQC architecture ablation, and the gate remains
closed.

A 20,000-shot replay of the frozen best LUCJ candidate was terminated after
more than 20 minutes without writing an archive. The completed 10,000-shot
artifact remains authoritative; the replay is recorded only as a zero-HQC
runtime diagnostic.

The latest zero-HQC ensemble ablation combined the covariance and held-out
guided-support measured archives. It reached `-116.37919522804992 Eh` at
K=2,500 and `-116.39614431688385 Eh` in the matched 99-anchor, eight-iteration
recovery, both weaker than the certified single-stratum endpoint. This is a
negative ablation; future work must change the sampler or recovery mechanism,
not pool the same streams. The local gate remains closed.

The higher-rank recovery follow-up kept the frozen 99-determinant measured
anchor and expanded the selected-CI coefficient core to 500. EN recovery
reached `-116.39617096126682 Eh` at K=2,500,
`-116.4040807707839 Eh` at K=5,000, and
`-116.41111702877984 Eh` at K=10,000, with 7,837 rank-3-plus and 9,009
mixed-spin determinants in the K=10,000 basis. ASCI-style ranking reached
`-116.39581816745559 Eh` at K=2,500. This historical branch is below the
current verified canonical endpoint and remains 168.883 mHa above the
`-116.58 Eh` gate. The
K=10,000 endpoint required 2,643 seconds locally, so recovery scalability is
now an explicit engineering limitation. A new incremental CSR implementation
reproduced the established K=5,000 and K=15,000 ordered bases exactly and
reduced the K=15,000 runtime from 4,935.5 to 1,122.4 seconds, but it does not
improve sampler quality or the energy endpoint. Extending the same frozen
policy to K=25,000 reached `-116.4199865975137 Eh`, but its historical sample
archive does not reproduce under the hash-linked rerun and is not promoted as
canonical evidence. The reproducible canonical baseline is now the G8/D32
recovery at `-116.42138990799783 Eh` and `K=25000`. No new emulator or
physical execution is authorized.

A matched coefficient-core-1,000 incremental recovery at K=15,000 reached
`-116.41699031674086 Eh` with residual `5.189193469473973e-13` in 1,813.7
seconds. It improves the core-500 K=15,000 result by 1.578 mHa, but remains
far above the local gate and is slower than the core-500 trajectory.

The heterogeneous G-J-G follow-up reordered, blocked, or angle-rolled the
second Givens layer and used covariance-ranked cross-spin Jastrow edges. The
full 38-pair variants hit the explicit sparse-state bound; the reduced
eight-pair scale-2, 5,000-shot confirmation reached 704--805 unique
determinants but only `-116.2252363481581 Eh` at K=500. This family is also a
negative zero-HQC diagnostic.

Two further zero-HQC architecture diagnostics were completed. Density-assisted
opposite-spin-controlled hopping reached 430 unique determinants at 20,000
shots but remained K=500 support-short. Direct and factorized rank-4
double-pair-transfer candidates reached at most 48 unique determinants at
1,000 shots. Both families remain negative diagnostics; they do not open the
local gate.

The retained Dice checkpoint was subsequently exported in a separate native-WSL
restart directory and verified as 1,573,366 ranked determinant/coefficient
records. The export has coefficient norm squared `1.000000000000026` and
`0.9823544196856023` mixed-spin coefficient mass; its manifest is
`results/qat_phase_b5_2fe2s/dice/dice_export_manifest.json`. Dice-guided HF-path
and transition-edge screens remained support-short with zero held-out hits,
and the covariance-graph G-J-G MPS screen reached its 900-second local runtime
bound without an archive. These are reference/design diagnostics only; the
state remains `LOCAL_SAMPLER_WEAK` and no emulator or physical execution is
authorized.

The follow-up larger-angle Dice path screen produced 377 unique determinants
and one held-out hit at scale 0.15, remained support-short at K=500, and hit
the two-million-state bound at scale 0.20. The exact-sparse Dice covariance
G-J-G continuation hit the same bound for all 12 candidates before sampling.
Both are recorded as bounded zero-HQC runtime/support diagnostics only.

The subsequent complete Dice transition graph was also screened. Its best
all-spin candidate reached 853--896 unique determinants but only about
`-116.207912 Eh` at K=500 and zero held-out hits; measured-only recovery
reached `-116.3919827980 Eh`, below the certified `-116.4154127588 Eh`
endpoint. Reduced Givens wrappers did not improve it, the full wrapper hit the
two-million-state bound, and training-angle fitting was either near-zero
overlap or runtime-limited. This family is closed as a negative diagnostic.

The Dice CSV convention was subsequently audited and corrected. Dice strings
written by `format(mask, '020b')` are standard big-endian binary text and must
be decoded with `int(bits, 2)` to recover repository masks; the previous
character-reversal reader was wrong. The correction is limited to Dice CSV
readers and does not alter public Davidson or natural-orbital readers. The
pre-audit artifacts remain retained historical diagnostics, while corrected
v2 screens and their hashes are recorded in
`results/qat_phase_b5_2fe2s/validation/dice_bit_convention_audit.json`.
The corrected high-angle path reached 564 unique determinants and remained
K=500 support-short; measured-only K=5000 recovery reached
`-116.41886630099515 Eh`, weaker than the canonical K=50000 baseline. The
state remains `LOCAL_SAMPLER_WEAK`; no HQC, emulator, or provider execution
was added by this audit.

A new zero-HQC measured-anchor recovery audit tested the same incremental
EN_TOP_B recovery from three 99-determinant anchors. The frozen frequency
top-99 anchor remained best at `-116.39617096126682 Eh` at `K=2500`; a
rank/spin round-robin anchor reached `-116.39604327160525 Eh`, and a
rank/spin-constrained farthest-point anchor reached `-116.39588703995692 Eh`.
Anchor diversification therefore did not improve the measured-support
endpoint, and the local gate remains closed. See
`results/qat_phase_b5_2fe2s/recovery/diverse_anchor_recovery_screen.json`.

A separate zero-HQC low-rank factorized pair screen then applied rank-1 and
rank-2 SVD approximations of the complete canonical occupied-to-virtual
opposite-spin pair-amplitude matrix inside the frozen Givens scaffold. The
rank-1 and rank-2 candidates produced only 38 and 47 unique valid determinants
in 1,000 shots and were both support-short at `K=100` and `K=500`. This
compressed pair-excitation family is negative and does not open the local
gate. See
`results/qat_phase_b5_2fe2s/local_sampling/low_rank_pair_factorized_screen.json`.

A sector-preserving spin-exchange screen was also completed in the canonical
basis. The 8-exchange variants produced only 1--2 unique valid determinants in
1,000 shots and were support-short at `K=100/K=500`; the 16- and 32-exchange
variants exceeded the explicit 2,000,000-state sparse bound. This family is a
negative support/runtime diagnostic and does not open the local gate. See
`results/qat_phase_b5_2fe2s/local_sampling/spin_exchange_sparse_screen.json`.
An occupied--virtual edge-coverage rerun with a beta-angle factor of `1.5`
still produced only 2--6 unique determinants for the 8-edge candidates, while
the 16-edge candidates again exceeded the sparse-state bound. The asymmetric
coverage control therefore does not rescue the family; its artifact is
`results/qat_phase_b5_2fe2s/local_sampling/spin_exchange_asymmetric_coverage.json`.

An interleaved Givens/mixed-double schedule was then tested to isolate layer
ordering. The best candidate produced 120 unique valid determinants and a
`K=100` energy of `-116.26045271302785 Eh`; every candidate remained
`K=500` support-short. Interleaving therefore did not solve the support
bottleneck. See
`results/qat_phase_b5_2fe2s/local_sampling/interleaved_double_givens_screen.json`.

A higher-body non-Gaussian screen tested sparse three-body density phases
`exp(-i theta n_p n_q n_r)` between the frozen Givens layers. Canonical
pair-strength-ranked alpha-alpha-beta and beta-beta-alpha triples produced at
most 84 unique valid determinants in 1,000 shots; all candidates were
support-short at `K=100` and `K=500`. The three-body Jastrow family does not
open the local gate. See
`results/qat_phase_b5_2fe2s/local_sampling/three_body_jastrow_screen.json`.

A uniform random-angle control assigned independent angles to the frozen
generation-2 alpha and beta Givens edges. Across six 1,000-shot local
candidates, the best result had 440 unique valid determinants and
`-116.20892285753827 Eh` at `K=100`; all candidates were `K=500`
support-short. This is a control on angle asymmetry rather than a promoted
correlated sampler, and it does not open the local gate. Its artifact is
`results/qat_phase_b5_2fe2s/local_sampling/independent_spin_givens_screen.json`.

A shot-level randomized correlated-double ensemble was tested with 32
distinct 16-generator circuits and 2,048 total shots. It produced 358 unique
valid determinants and `-116.15760443872918 Eh` at `K=100`, with `K=500`
support-short. Incremental EN recovery from the full 358-anchor ensemble
reached `-116.41264154475051 Eh` at 10,000 determinants with residual
`1.5022534710819046e-13`, weaker than the 99-anchor/core-1000 endpoint at
`-116.41699031674086 Eh`. The randomized ensemble is therefore a negative
support/recovery ablation and is not promoted. Its artifacts are
`results/qat_phase_b5_2fe2s/local_sampling/randomized_double_ensemble_high_screen.json`
and
`results/qat_phase_b5_2fe2s/recovery/incremental_randomized_ensemble_core1000_10000.json`.

A shared-angle spin-adapted double-group screen coupled mixed-spin
complements with matched alpha-alpha and beta-beta doubles by spatial
excitation. Across six 1,000-shot candidates, the best produced 320 unique
valid determinants and `-116.13124304493049 Eh` at `K=100`; all candidates
were `K=500` support-short. Shared spin-adapted angles did not rescue the
support bottleneck. Its artifact is
`results/qat_phase_b5_2fe2s/local_sampling/spin_adapted_double_group_screen.json`.

A target-free multi-reference seeded ensemble initialized circuits from HF
plus Hamiltonian-ranked double-excitation determinants before applying eight
mixed-spin double rotations. Its best of four settings used 32 seeds and
produced 157 unique valid determinants with `-116.1729264598253 Eh` at
`K=100`; every setting was `K=500` support-short. Changing HF initialization
alone did not solve the support bottleneck. Its artifact is
`results/qat_phase_b5_2fe2s/local_sampling/multireference_seeded_double_screen.json`.

The deterministic canonical Hamiltonian excitation walk reached
`-116.40469077437815 Eh` at `K=500`. Its randomized Trotter-order/jitter
extension reached at best `-116.37564063231419 Eh` at `K=500`. Incremental EN
recovery from the deterministic walk's 563 measured anchors reached
`-116.41259265929868 Eh` at 10,000 determinants with residual
`1.5437398388297327e-13`, slightly weaker than the established
`-116.41699031674086 Eh` endpoint. The walk extension is not promoted. Its
artifacts are
`results/qat_phase_b5_2fe2s/local_sampling/stochastic_hamiltonian_walk_screen.json`
and
`results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_10000.json`.

Extending the historical deterministic-walk anchors to `K=25,000` reached
`-116.42140294953903 Eh` with residual `3.5280301047762175e-13`, but its
sample archive is not canonical-provenance-valid and is retained as a
diagnostic only. The strongest verified canonical zero-HQC recovery remains
the G8/D32 result at `-116.42138990799783 Eh` and `K=25000`, still above the
`-116.58 Eh` local gate. The historical artifact is
`results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_25000.json`.

The same 563 measured anchors were extended to `K=50,000` with the unchanged
EN coefficient-core-1,000 policy. The run reached
`-116.42770592020366 Eh` with residual `2.4130149447431825e-13`, returned
50,000 determinants in 50 iterations, and took `6396.373177953 s`. This is a
`6.303 mHa` improvement over the K=25,000 walk recovery but remains
`152.294 mHa` above the `-116.58 Eh` local gate. The artifact is
`results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_50000.json`;
no emulator or physical execution is authorized.

The same deterministic-walk recovery was extended to `K=100,000` with the
unchanged 563 measured anchors, EN_TOP_B policy, coefficient core 1,000, and
batch size 1,000. It reached `-116.45887534479947 Eh` with residual
`3.0685008552707816e-13`, returned 100,000 determinants in 100 iterations,
and took `13623.275578327 s`. This improves K=50,000 by `31.169 mHa` but
remains `121.125 mHa` above the `-116.58 Eh` local gate. The artifact is
`results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_100000.json`;
no emulator or physical execution is authorized.

A matched broader-anchor control used 991 measured determinants from the
L2/T=0.5 walk and reached only `-116.41189316485921 Eh` at `K=10000`; it was
not promoted. A dense cross-spin LUCJ screen was also not promoted: the
completed onsite candidate produced 51 unique determinants, while the shifted
geometry was inconclusive because it hit a 900-second local runtime bound.
These tests used zero HQC and no provider calls.

A one-layer `G–J–G` screen with 20 onsite cross-spin phase edges reached 575
unique determinants and `-116.29087658956095 Eh` at `K=500` after 2,000
shots, slightly below the existing J8/L1 control. It is recorded as a
zero-HQC negative ablation, not a promoted sampler.

The established Hamiltonian-walk anchors were then tested with coefficient
core 2,000 at `K=10000`; the recovery hit its 30-minute local runtime bound
without a certified output. No energy or basis is claimed from that attempt.

The combined-spin `G–J–G` `J16/L1` scale-4 candidate produced 539 unique
determinants and `-116.29419553939326 Eh` at `K=500` after 2,000 shots. It
was slightly weaker than J8/L1 and remains an unpromoted zero-HQC ablation.

The earlier spin-complete double continuation used the public natural-orbital
FCIDUMP and is diagnostic only. The corrected canonical-FCIDUMP rerun at
scales `0.30` and `0.45` reached `-116.29081938110802 Eh` and
`-116.28865696583362 Eh` at `K=500`; neither point is promoted.

A held-out covariance-driven adaptive Jastrow follow-up tested four
prospective cross-spin angle patterns using 150 design shots and independent
1,000-shot confirmations for two selected candidates. The best confirmation
reached `-116.24000610082119 Eh` at `K=100` with 366 unique valid determinants
and was `K=500` support-short; the other reached `-116.22703257470397 Eh` with
370 unique determinants and was also support-short. This is a negative
zero-HQC sampler diagnostic, recorded in
`results/qat_phase_b5_2fe2s/local_sampling/adaptive_jastrow_followup_20260815.json`.
