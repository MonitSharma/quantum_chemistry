# BUDGET-SQD determinant discovery

This repository contains two scientific workflows for quantum chemistry:

- **BUDGET-SQD** on `main`: fixed-budget determinant discovery for a 40-qubit `[2Fe-2S]` active space, with matched classical continuations and Quantinuum emulator/physical-transfer evidence.
- **AutoSQD** on `autosqd`: the separate adaptive/overnight AutoSQD experiments.

The branches are intentionally separate. This README describes the BUDGET-SQD branch.

## Current result

The repository is now in the zero-HQC Phase B5 2Fe-2S QAT-readiness gate. The frozen B4 audit remains the classical evidence baseline: official Dice SHCI reached 1,573,366 determinants on the canonical Tracker Hamiltonian, and the retained checkpoint has now been exported and independently decoded at `-116.5277641310 Eh`. The refreshed Tracker HCI reference is `-116.605425 Eh`; no historical physical stream crossed it. The strongest verified canonical zero-HQC recovery currently reaches `-116.42884505015698 Eh` at `K=50000`, still `151.155 mHa` above the `-116.58 Eh` gate. The previously reported `-116.45887534479947 Eh` walk endpoint used a natural-orbital sample archive with the canonical Hamiltonian and is retained as a basis-mismatched diagnostic only. The current B5 state is `LOCAL_SAMPLER_WEAK`: no new emulator or physical job is authorized until a local correlated-sampler/recovery trajectory reaches the gate. The matched ASCI and HCI recovery-policy comparisons, Dice-guided Jastrow screen, target-activity-selected G-J-G screen, and fixed-`K` utility optimization were negative at the QAT scale; ASCI finished at `-116.42121935181157 Eh` at `K=25000`, HCI reached `-116.39654435481722 Eh` at `K=5000`, and the target-guided sampler diagnostics produced zero held-out target hits with K=500 support shortfall. The full-G1 target-activity preflight (G1=38, G2=8, J8) hit 2,125,290 exact-sparse states against a 2,000,000-state bound before sampling and is recorded as a runtime diagnostic only. The frozen canonical G8/D32 continuation now reaches `K=50000` with residual `2.1642163849531263e-13` and remains below the local gate.

- [B4 calibration checkpoint](docs/BUDGET_SQD_2FE2S_B4_BACKEND_CALIBRATION.md)
- [Final QAT campaign report](docs/BUDGET_SQD_2FE2S_FINAL_QAT_CAMPAIGN_REPORT.md)
- [B5 master protocol](docs/BUDGET_SQD_2FE2S_B5_MASTER_PROTOCOL.md)
- [B5 target-support gap report](docs/BUDGET_SQD_2FE2S_B5_TARGET_SUPPORT_GAP_REPORT.md)
- [B5 final attack report](docs/BUDGET_SQD_2FE2S_QAT_FINAL_ATTACK_REPORT.md)
- [B5 Davidson top-512 support audit](results/qat_phase_b5_2fe2s/davidson/top512_support_analysis.json)
- [B5 guided Davidson 512 support audit](results/qat_phase_b5_2fe2s/davidson/optimized_512_support_analysis.json)
- [B5 validation result](results/qat_phase_b5_2fe2s/validation/b5_validation.json)
- [B5 final validator result](results/qat_phase_b5_2fe2s/validation/final_attack_validation.json)
- [Final programme disposition](results/qat_phase_b4_2fe2s/final_programme_disposition.json)
- [B4 decision record](results/qat_phase_b4_2fe2s/b4_decision_record.json)
- [Live Tracker snapshot](results/qat_phase_b4_2fe2s/tracker_live_snapshot.json)

The earlier H2-1 and Helios-1E results below remain frozen evidence strata; they are not being regenerated or pooled with B4.

The strongest supported conclusion is candidate-specific and endpoint-specific:

> On physical H2-1, the frozen BUDGET-SQD circuit produced useful anchor-novel determinants and positive fixed-budget utility for the secondary `K=100, r=5` endpoint. The primary `K=100, r=10` endpoint remained support-limited, so no 100-shot replication of the primary discovery circuit was authorized.

The result is not a quantum-advantage claim, an emulator-to-hardware prediction, or a causal attribution of the gain to chemistry-informed circuit design.

### B5 local correlated-sampler update

The canonical LUCJ ordering `U exp(iJ) U^dagger` is now implemented and
audited separately from the historical exploratory G-J-G baseline. Its focused
zero-HQC `J8/L2/scale=4` screen produced 99 unique valid determinants, 40
mixed-spin shots, and rank-2/rank-3 support at 1,000 shots, but remained
support-short at `K=100/K=500`. No emulator or physical execution is authorized
from this result. Structured recovery from that frozen archive reached
`-116.35719210197172 Eh` at `K=500` with HCI and `-116.35698473913462 Eh`
with ASCI. A bounded recovery-axis screen improved the best endpoint to
`-116.36082921935247 Eh` using EN selection, coefficient core 99, and batch
100, still above the local `-116.58 Eh` gate. See the [B5 final attack report](docs/BUDGET_SQD_2FE2S_QAT_FINAL_ATTACK_REPORT.md)
and [runtime diagnostic](results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_runtime_diagnostic.json).
The bounded 2,000-shot continuation produced more support but a weaker
`-116.35861771083624 Eh` K=500 recovery, so more shots alone did not open the
gate.

A measured-only anchor-selection audit then held the incremental EN recovery
fixed and compared frequency top-99, rank/spin round-robin, and
rank/spin-constrained farthest-point anchors. At `K=2500`, the frequency
anchor remained best at `-116.39617096126682 Eh`; the two diversified anchors
were weaker at `-116.39604327160525 Eh` and `-116.39588703995692 Eh`.
Diversifying the measured anchor therefore did not improve the local endpoint.
See [`diverse_anchor_recovery_screen.json`](results/qat_phase_b5_2fe2s/recovery/diverse_anchor_recovery_screen.json).

A separate low-rank factorized pair screen compressed the complete canonical
occupied-to-virtual opposite-spin pair-amplitude matrix to rank 1 and rank 2
inside the frozen Givens scaffold. The two candidates produced only 38 and 47
unique valid determinants in 1,000 shots and were support-short at `K=100` and
`K=500`; this family is not promoted. See
[`low_rank_pair_factorized_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/low_rank_pair_factorized_screen.json).

A canonical sector-preserving spin-exchange layer was then tested between the
frozen Givens layers. Eight exchange edges produced only 1--2 unique valid
determinants in 1,000 shots, while 16 and 32 edges exceeded the explicit
2,000,000-state sparse bound. This family is not promoted; see
[`spin_exchange_sparse_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/spin_exchange_sparse_screen.json).
An occupied--virtual edge-coverage rerun with a beta-angle factor of `1.5`
still produced only 2--6 unique determinants for the 8-edge candidates, and
16 edges again exceeded the sparse-state bound. See
[`spin_exchange_asymmetric_coverage.json`](results/qat_phase_b5_2fe2s/local_sampling/spin_exchange_asymmetric_coverage.json).

An interleaved Givens/mixed-double schedule was tested as a layer-ordering
control. Its best candidate produced 120 unique valid determinants and
`-116.26045271302785 Eh` at `K=100`; all candidates were `K=500`
support-short. See
[`interleaved_double_givens_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/interleaved_double_givens_screen.json).

A higher-body non-Gaussian screen tested sparse three-body density phases
`exp(-i theta n_p n_q n_r)` between the Givens layers. Canonical
alpha-alpha-beta and beta-beta-alpha triple phases produced at most 84 unique
valid determinants in 1,000 shots and were support-short at `K=100/K=500`.
See [`three_body_jastrow_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/three_body_jastrow_screen.json).

A uniform random-angle control assigned independent angles to the frozen
generation-2 alpha and beta Givens edges. With 1,000 local shots per
candidate, the best of six candidates produced 440 unique valid determinants
and reached only `-116.20892285753827 Eh` at `K=100`; every candidate was
`K=500` support-short. This tests angle asymmetry, not a new correlated
sampler, and does not open the local gate. See
[`independent_spin_givens_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/independent_spin_givens_screen.json).

A shot-level randomized correlated-double ensemble was also tested. The
broader setting used 32 distinct 16-generator circuits, 2,048 total shots,
and a 256-generator canonical MP2 pool; it produced 358 unique valid
determinants, reached `-116.15760443872918 Eh` at `K=100`, and remained
`K=500` support-short. Incremental EN recovery from those 358 anchors reached
`-116.41264154475051 Eh` at 10,000 determinants with residual
`1.5022534710819046e-13`, weaker than the certified 99-anchor/core-1000
`-116.41699031674086 Eh` endpoint. Circuit-level randomization therefore did
not improve downstream recovery and is not promoted. See
[`randomized_double_ensemble_high_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/randomized_double_ensemble_high_screen.json)
and its [recovery artifact](results/qat_phase_b5_2fe2s/recovery/incremental_randomized_ensemble_core1000_10000.json).

A shared-angle spin-adapted double-group screen then coupled the mixed-spin
complement and matched alpha-alpha/beta-beta doubles for each selected
spatial excitation. Across six 1,000-shot candidates, the best produced 320
unique valid determinants and reached `-116.13124304493049 Eh` at `K=100`;
all candidates were `K=500` support-short. Shared spin-adapted angles did not
rescue the support bottleneck. See
[`spin_adapted_double_group_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/spin_adapted_double_group_screen.json).

A target-free multi-reference seeded ensemble then initialized circuits from
HF plus Hamiltonian-ranked double-excitation determinants before applying
eight mixed-spin double rotations. The best of four settings used 32 seeds
and reached only 157 unique valid determinants and `-116.1729264598253 Eh`
at `K=100`; every setting was `K=500` support-short. Changing HF
initialization alone therefore did not solve the support bottleneck. See
[`multireference_seeded_double_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/multireference_seeded_double_screen.json).

The deterministic canonical Hamiltonian excitation walk was the strongest
recent shallow lead, reaching `-116.40469077437815 Eh` at `K=500`. A
randomized Trotter-order/jitter extension instead reached at best
`-116.37564063231419 Eh` at `K=500`. Incremental EN recovery from the
deterministic walk's 563 measured anchors reached
`-116.41259265929868 Eh` at 10,000 determinants with residual
`1.5437398388297327e-13`, slightly weaker than the established
`-116.41699031674086 Eh` endpoint. The walk extension is therefore not
promoted. See
[`stochastic_hamiltonian_walk_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/stochastic_hamiltonian_walk_screen.json)
and its [walk recovery](results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_10000.json).

A reproducibility pilot of the randomized walk used four one-layer
FCIDUMP-only candidates at 1,000 shots. The best candidate reached
`-116.10067811965179 Eh` at `K=100` with 238 unique valid determinants; the
best support count was 327 and every candidate was `K=500` support-short.
This pilot was zero-HQC and is a negative confirmation of the prior result,
so the randomized ordering/jitter family is not expanded or promoted. See
[`stochastic_hamiltonian_walk_pilot_20260815.json`](results/qat_phase_b5_2fe2s/local_sampling/stochastic_hamiltonian_walk_pilot_20260815.json).

Extending the historical deterministic-walk anchors to `K=25,000` produced
`-116.42140294953903 Eh` with residual `3.5280301047762175e-13`, but the
sample archive is not canonical-provenance-valid and is retained as a
diagnostic only. The strongest verified canonical zero-HQC recovery remains
the G8/D32 measured-support result at `-116.42138990799783 Eh` and `K=25000`,
which is `158.610 mHa` above the `-116.58 Eh` local gate and does not
authorize execution. Its ordered basis and manifest are recorded in
[`canonical_g8_d32_incremental_core1000_25000.json`](results/qat_phase_b5_2fe2s/recovery/canonical_g8_d32_incremental_core1000_25000.json).
The historical walk artifact is retained at
[`incremental_hamiltonian_walk_core1000_25000.json`](results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_25000.json).

The same 563 measured anchors were then extended to `K=50,000` with the
unchanged EN coefficient-core-1,000 policy. The certified Rayleigh energy
reached `-116.42770592020366 Eh` with residual `2.4130149447431825e-13`, an
improvement of `6.303 mHa` over the K=25,000 walk recovery. The run returned
exactly 50,000 determinants after 50 selection iterations and took
`6396.373177953 s` (~106.6 minutes). It remains `152.294 mHa` above the
`-116.58 Eh` local gate, so emulator and physical execution remain disabled.
The result and ordered determinant manifest are recorded in
[`incremental_hamiltonian_walk_core1000_50000.json`](results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_50000.json)
and its companion manifest.

The same deterministic-walk recovery was finally extended to `K=100,000`
with the unchanged 563 measured anchors, EN_TOP_B policy, coefficient core
1,000, and batch size 1,000. It reached the certified Rayleigh energy
`-116.45887534479947 Eh` with residual `3.0685008552707816e-13`, exactly
100,000 returned determinants after 100 selection iterations, and a runtime
of `13623.275578327 s` (~3.78 hours). This improves K=50,000 by
`31.169 mHa`, but still leaves `121.125 mHa` to the `-116.58 Eh` local gate.
The emulator and physical gates therefore remain closed. See
[`incremental_hamiltonian_walk_core1000_100000.json`](results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_100000.json)
and its separately hashed determinant manifest.

A matched broader-anchor recovery used the 991 measured determinants from the
L2/T=0.5 Hamiltonian-walk candidate. At 10,000 determinants it reached
`-116.41189316485921 Eh` with residual `3.26530282337001e-13` in
`1448.9 s`, weaker than the established K=10,000 core-1,000 trajectory.
The broader-anchor branch is therefore closed as a negative recovery
control. See
[`incremental_hamiltonian_walk_L2_T0p5_core1000_10000.json`](results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_L2_T0p5_core1000_10000.json).

The dense geometry-defined cross-spin LUCJ family was not promoted. The
onsite 20-edge, two-layer candidate returned 250/250 valid shots but only
51 unique determinants and was support-short at both K=100 and K=500. The
matched shifted geometry was inconclusive because it exceeded a 15-minute
local runtime bound without returning samples. These are zero-HQC
diagnostics; neither candidate is promoted. See
[`cross_spin_architecture_onsite_j20_s4_250.json`](results/qat_phase_b5_2fe2s/local_sampling/cross_spin_architecture_onsite_j20_s4_250.json)
and the [shifted-geometry runtime diagnostic](results/qat_phase_b5_2fe2s/local_sampling/cross_spin_architecture_shifted_j20_s4_250_runtime_diagnostic.json).

A narrow one-layer LUCJ follow-up (`U†–J–U`, eight onsite cross-spin edges,
scale 1.5) was also tested at 250 shots. The direct cuTensorNet backend
returned 250/250 valid shots but only two unique determinants, with 249 HF
shots; the Aer MPS route failed its memory preflight before sampling. This
candidate is not promoted. See
[`new_correlated_sampler_LUCJ_J8_L1_S1p5_250_direct.json`](results/qat_phase_b5_2fe2s/local_sampling/new_correlated_sampler_LUCJ_J8_L1_S1p5_250_direct.json)
and the [Aer runtime diagnostic](results/qat_phase_b5_2fe2s/local_sampling/new_correlated_sampler_LUCJ_J8_L1_S1p5_250_aer_runtime_diagnostic.json).

A one-layer `G–J–G` follow-up with 20 onsite cross-spin edges and scale 4
was screened at 250 and 2,000 shots. The larger confirmation remained fully
sector-valid and reached 575 unique determinants, 110 proxy target hits,
0.562887 target coefficient-mass coverage, and `-116.29087658956095 Eh` at
`K=500`. It was slightly weaker than the existing J8/L1 control and is not
promoted; the circuit uses 20 cross-spin phase interactions and 96 logical
two-qubit interactions. See
[`cross_spin_j20_L1_S4_250.json`](results/qat_phase_b5_2fe2s/local_sampling/cross_spin_j20_L1_S4_250.json)
and [`cross_spin_j20_L1_S4_2000.json`](results/qat_phase_b5_2fe2s/local_sampling/cross_spin_j20_L1_S4_2000.json).

A coefficient-core-2,000 recovery of the established Hamiltonian-walk anchors
was also attempted at `K=10,000`. It remained CPU-bound for the full
30-minute local bound and produced no certified energy or determinant basis;
the attempt is preserved as a runtime diagnostic and does not change the
local gate.

The matched combined-spin `G–J–G` candidate with 16 Jastrow edges (16
cross-spin and 16 same-spin phase interactions) was also screened at 2,000
shots. It returned 539 unique determinants and `-116.29419553939326 Eh` at
`K=500`, slightly weaker than the J8/L1 control, while using 108 logical
two-qubit interactions. It is not promoted.

The earlier spin-complete double sampler continuation used the public
natural-orbital FCIDUMP (`adb401…`), so its scale-0.45 result is retained only
as a natural-basis diagnostic and is not canonical QAT evidence. A corrected
canonical-FCIDUMP rerun (`bd6ef3…`) at scales `0.30` and `0.45` returned 629
and 651 unique determinants, with `K=500` energies `-116.29081938110802 Eh`
and `-116.28865696583362 Eh`, respectively. Neither canonical point is
promoted.

A bounded held-out covariance-driven Jastrow follow-up then tested four
prospectively generated cross-spin angle patterns with 150 design shots and
independent 1,000-shot confirmations for the two selected candidates. The
best confirmation produced 366 unique valid determinants and
`-116.24000610082119 Eh` at `K=100`; it was `K=500` support-short. The second
confirmation reached `-116.22703257470397 Eh` with 370 unique determinants and
was also `K=500` support-short. This adaptive non-Gaussian family is a
negative zero-HQC diagnostic and does not open the local gate. See
[`adaptive_jastrow_followup_20260815.json`](results/qat_phase_b5_2fe2s/local_sampling/adaptive_jastrow_followup_20260815.json)
and its raw sample archive.

### B5 Dice reference export

The retained Dice checkpoint is now available as a verified ranked determinant
export: [`dets.bin`](results/qat_phase_b5_2fe2s/dice/dets.bin), with its parser
manifest and coefficient-mass audit in
[`dice_export_manifest.json`](results/qat_phase_b5_2fe2s/dice/dice_export_manifest.json).
The export contains 1,573,366 determinants, has coefficient norm squared
`1.000000000000026`, and carries `0.9823544196856023` mixed-spin coefficient
mass. Dice-guided HF-path and transition-edge screens remained support-short
with zero held-out hits; the Dice-derived MPS covariance screen reached its
900-second local runtime bound without samples. These artifacts strengthen the
reference diagnosis but do not open the emulator or physical gates.
The larger-angle Dice path continuation reached 377 unique determinants with
one held-out hit at scale 0.15 and hit the explicit two-million-state bound at
scale 0.20; an exact-sparse Dice covariance G-J-G continuation hit that bound
for all 12 candidates before sampling. These remain zero-HQC diagnostics and
do not open the local sampler gate.
The complete Dice transition follow-up (all admissible same-/mixed-spin
doubles, reduced Givens wrappers, measured-only recovery, and training-angle
fitting) was also negative. The best screen reached 896 unique determinants
and `-116.2079118632 Eh` at K=500; recovery reached `-116.3919827980 Eh`,
below the certified `-116.4154127588 Eh` endpoint. The full Givens wrapper and
full angle fit were runtime-limited. No emulator or physical execution is
authorized.
An audit then corrected the Dice CSV decoder: strings emitted by
`format(mask, '020b')` must be parsed with `int(bits, 2)`, not by reversing the
characters. The corrected v2 screens are hash-linked in
[`dice_bit_convention_audit.json`](results/qat_phase_b5_2fe2s/validation/dice_bit_convention_audit.json).
The strongest corrected high-angle path produced 564 unique determinants but
remained K=500 support-short; its measured-only K=5000 recovery reached
`-116.41886630099515 Eh`, weaker than the canonical `-116.42884505015698 Eh`
baseline. This is a provenance correction, not a gate-opening result; all
corrected screens used zero HQC and zero provider calls.
Follow-up canonical screens at J8/L2 scales 6 and 8 and J16/L2 scale 4
produced finite direct K=100 endpoints, but all remained support-short at
K=500. The bounded recovery-axis result therefore still favors
J8/L2/scale=4.
The combined-spin and same-spin J16 controls also remained support-short at
K=500; fixed EN recovery reached `-116.35630077469874 Eh` and
`-116.35870802999936 Eh`, respectively, below the recovery-axis best.
The separate guided Davidson 512 support is now available as a hash-linked
partial reference: its projected energy is `-116.37046267584526 Eh`, and the
best 10,000-shot correlated archive captures `0.9216281990078959` of its
re-diagonalized coefficient weight. This does not imply full-state overlap or
QAT-target recovery.
The determinant-hash held-out graph follow-up was weaker: its best completed
1,000-shot screen reached 63 unique determinants and 0.7434 guided-support
weight, remaining support-short at K=100. The result is preserved as a
zero-HQC negative design diagnostic. A measured-only K=500 recovery-order
diagnostic kept frequency ordering as the best endpoint at
`-116.30948786955302 Eh`; balanced excitation-rank and spin-sector orderings
were weaker. A bounded one-iteration reduced-core recovery reached
`-116.35539948697607 Eh`, below the existing recovery-axis best, while a denser
20-edge cross-spin architecture exceeded the local 300-second simulator limit
without returning a sample. These diagnostics do not open the local gate.

The two-layer cross-spin `J8` follow-up was also tested with the repository's
exact sparse joint-state fallback. The state exceeded the explicit 2,000,000
determinant simulator bound before sampling, so no energy or support claim is
made. The corrected layer-count plumbing and runtime diagnostic are preserved
in [`run_sparse_correlated_sampler_screen.py`](scripts/qat_phase_b5/run_sparse_correlated_sampler_screen.py)
and [`correlated_sampler_sparse_gjg_L2_2k.json`](results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_sparse_gjg_L2_2k.json).

With CUDA-Q restored, the same `J8` architecture was evaluated at 2,000 shots
using the corrected layer count. The one-layer control produced 601 unique
determinants and a `K=500` energy of `-116.29541020609098 Eh`; the two-layer
candidate produced 1,366 unique determinants but a weaker `K=500` energy of
`-116.28618558483937 Eh`. Matched `K=2,500` EN recovery gave
`-116.39612357383308 Eh` for one layer and `-116.39596855859679 Eh` for two
layers, so the extra layer worsened recovery by `0.155 mHa`. The two-layer
family is not promoted. See the paired sampler and recovery artifacts in
`results/qat_phase_b5_2fe2s/local_sampling/` and
`results/qat_phase_b5_2fe2s/recovery/`.

A one-layer angle-scale `1.5` control produced 598 unique determinants and
`-116.29483349643947 Eh` at `K=500`, slightly weaker than the matched scale-1.0
control by `0.577 mHa`; it was not sent to recovery.

The corrected sparse EN recovery implementation was then extended beyond
`K=500`: from a 99-determinant measured anchor it reached
`-116.38962690304429 Eh` at 2,099 determinants and
`-116.398650660827 Eh` at 4,099 determinants, both with explicit Rayleigh and
residual checks. Starting from all 1,709 measured determinants was weaker in a
bounded comparison (`-116.37245741215915 Eh`). MP2-initialized LUCJ and
MP2-derived fixed-Givens Jastrow diagnostics remained support-short at `K=100`.
The newly archived public natural-orbital reference projects its top-512
support to `-116.48626027879892 Eh`, but natural-basis LUCJ, held-out target
graph G-J-G, and compressed mixed-spin double-excitation screens did not
recover that support. The full vector remains unavailable locally, and no
public determinant is inserted into quantum samples or recovery.

Additional bounded zero-HQC screens were also negative. Target-graph J-scale
checks at `J=0.30` and `J=1.00` reached only `-116.08317410533223 Eh` and
`-116.02993109268293 Eh` at `K=500`. The 32-generator Pauli double screen hit
its 900-second local runtime bound without returning a candidate. A faster
Hamiltonian-ranked sparse double layer was feasible, but its best combined
target-graph result was only `-116.04562150918551 Eh` at `K=500`; a sparse
Jastrow graph-size scan over 8, 16, 32, and 64 edges remained support-short at
`K=500`. These diagnostics reinforce the current `LOCAL_SAMPLER_WEAK` gate.

The subsequent DMRG-informed batch was also completed locally. A CSF
transition-derived G-J-G screen reached at best `-116.21111681254564 Eh` at
`K=100`; a DMRG-derived mixed-spin double screen remained support-short; and
a one-RDM-derived natural-orbital screen reached only
`-116.08140072685875 Eh` at `K=500`. Measured-only Ext-SQD recovery in the
natural basis reached `-116.31546282792279 Eh` at 2,099 returned determinants,
still below the canonical measured-support recovery result. The partial MPS
was used for graph/basis diagnostics only, not as a converged energy reference
or as a source of recovery determinants.

A separate zero-HQC block2 production diagnostic completed the canonical
2Fe–2S forward stages M=500 and M=1000 at `-116.60305698924347 Eh` and
`-116.6051498552224 Eh`. Both remain non-converged diagnostic variational
states; the M=2000 promotion was stopped for memory safety at approximately
25.6 GiB RSS. This does not change the `LOCAL_SAMPLER_WEAK` state or authorize
emulator/physical execution. See
[`production_dmrg_reference_summary.json`](results/qat_phase_b5_2fe2s/reference/production_dmrg_reference_summary.json).

The subsequent canonical-FCIDUMP-only rank-3 sparse sampler was also negative:
its nine bounded candidates produced at most 18 unique valid determinants and
were all support-short at `K=100`. It spent zero HQC and is recorded at
[`hamiltonian_triple_sparse_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_triple_sparse_screen.json).

A 20,000-shot replay of the frozen best LUCJ candidate was stopped after more
than 20 minutes without producing an archive; the completed 10,000-shot result
remains authoritative. This zero-HQC runtime limitation is recorded in
[`correlated_sampler_lucj_j8_L2_scale_4p0_20k_runtime_diagnostic.json`](results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j8_L2_scale_4p0_20k_runtime_diagnostic.json).

The subsequent zero-HQC two-stratum sampler-ensemble ablation also remained
negative. Combining the 10,000-shot covariance sampler with the held-out
guided-support sampler reached `-116.37919522804992 Eh` at K=2,500, `1.287 mHa`
weaker than its single-stratum control; under the matched 99-anchor
recovery it reached `-116.39614431688385 Eh`, weaker than the certified
single-stratum `-116.398650660827 Eh` endpoint. The ensemble is not promoted,
and emulator/physical execution remains disabled.

The final zero-HQC follow-ups did not change that gate. The partial-MPS
SU(2)-to-Sz expansion preserved probability mass but failed the strict
occupation check expected of a converged reference, so it was used only for
spin-graph diagnostics. Its measured-only graph sampler reached
`-116.23501765254633 Eh` at K=100 and is a negative ablation. At K=2,500,
expanding the measured anchor from 99 to 500, 1,000, and all 1,709 determinants
gave progressively weaker EN results; the HCI core-500 control reached
`-116.38198929483468 Eh`, also below the EN core-500 trajectory. The direct
cuTensorNet and dense cross-spin attempts are runtime diagnostics without
returned samples. These results reinforce `LOCAL_SAMPLER_WEAK`; no emulator or
physical job is authorized.

The held-out adaptive-Jastrow CUDA-Q cuTensorNet smoke also failed before
sampling with `CUTENSORNET_STATUS_INSUFFICIENT_WORKSPACE` followed by a process
segmentation fault. It is recorded as a runtime diagnostic only and used zero
HQC.

The subsequent higher-rank recovery screen kept the same frozen 99-determinant
measured anchor and broadened the selected-CI coefficient core to 500. EN
recovery reached `-116.39617096126682 Eh` at `K=2500`,
`-116.4040807707839 Eh` at `K=5000`, and `-116.41111702877984 Eh` at
`K=10000`, with 7,837 rank-3-plus and 9,009 mixed-spin determinants in the
latter basis. A manifest-enabled continuation reached `-116.41541275883344 Eh`
at `K=15000`, with 12,381 rank-3-plus and 13,744 mixed-spin determinants and a
separately hashed ordered determinant manifest. ASCI-style ranking reached
`-116.39581816745559 Eh` at `K=2500`. The `K=15000` result improves the
`K=10000` endpoint by 4.296 mHa but remains 164.587 mHa above the `-116.58 Eh`
local gate and required 4,935.5 seconds. The new incremental CSR recovery
runner reproduces the established `K=5000` and `K=15000` ordered bases exactly,
while reducing wall time to 381.0 and 1,122.4 seconds, respectively. This is a
recovery-scalability improvement, not a sampler-quality improvement, and the
local gate remains closed. Full-core and batch-500 `K=5000` attempts were
preserved as runtime diagnostics; none used HQC or provider calls. See
[`higher_rank_recovery_summary.json`](results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_summary.json).

The same incremental EN policy was extended to `K=25000` using the frozen
99-determinant measured anchor and coefficient core 500. It reached
`-116.4199865975137 Eh` with residual `4.4072957475207976e-13`,
23,252 mixed-spin and 21,681 rank-3-plus determinants, in 1,887.9 seconds.
This improves the `K=15000` endpoint by 4.574 mHa but remains 160.013 mHa
above the `-116.58 Eh` local gate. See
[`incremental_higher_rank_recovery_25000.json`](results/qat_phase_b5_2fe2s/recovery/incremental_higher_rank_recovery_25000.json)
and its ordered determinant manifest.

A matched coefficient-core-1,000 recovery at `K=15000` reached
`-116.41699031674086 Eh` with residual `5.189193469473973e-13` in 1,813.7
seconds. It improves the core-500 `K=15000` result by 1.578 mHa, but remains
well above the local gate and is slower than the core-500 trajectory.

Two additional zero-HQC architecture diagnostics were completed. A
density-assisted hopping layer, in which opposite-spin occupation controls a
same-spin hop, produced 430 unique determinants at 20,000 shots but remained
support-short at `K=500`. A direct spin-balanced rank-4 double-pair-transfer
screen and its factorized pair-rotation control reached at most 48 unique
determinants at 1,000 shots. These families are preserved as negative
diagnostics and do not open the emulator or physical gates.

A heterogeneous G-J-G follow-up changed the second Givens-layer ordering and
used covariance-ranked cross-spin Jastrow edges. The full 38-pair variants hit
the explicit sparse-state bound. A reduced eight-pair scale-2, 5,000-shot
confirmation reached 704--805 unique determinants but only
`-116.2252363481581 Eh` at `K=500`; this family is also negative.
Changing the beta-layer angles by factors `1.5` and `0.5` did not help: the
spin-asymmetric confirmation reached only 320--329 unique determinants and
remained support-short at `K=500`.

To test coefficient-core sensitivity, the same 99-determinant measured anchor
was recovered with core 1,000. It reached `-116.39786273830678 Eh` at
`K=2500` and `-116.40578366968167 Eh` at `K=5000`, with residual
`1.1967546338832335e-13`. Extending the same run reached
`-116.41298046540783 Eh` at `K=10000`, with residual
`1.4840895304588785e-13`, 7,978 rank-3-plus determinants, and 9,083 mixed-spin
determinants. The `K=10000` point improves the matched core-500 endpoint by
1.863 mHa but remains 167.020 mHa above the local gate after 3,081.7 seconds.
See
[`higher_rank_recovery_core1000_10000.json`](results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_core1000_10000.json).

An attempted core-1,000 continuation to `K=15000` was stopped at a 90-minute
zero-HQC local bound without writing an archive. It is recorded only as a
runtime diagnostic; no energy or determinant basis is claimed from that
attempt. See
[`higher_rank_recovery_runtime_diagnostics.json`](results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_runtime_diagnostics.json).

The bounded cross-spin Jastrow angle sweep at scales 0.25, 0.75, 1.5, and 3.0
also remained negative: all four 1,000-shot candidates were sector-valid, but
all were support-short at `K=500`, and their fixed `K=100` energies ranged from
`-116.24291881629912 Eh` to `-116.24601668670249 Eh`. The sweep spent zero HQC
and is recorded in
[`correlated_sampler_cross8_angle_sweep_summary.json`](results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_cross8_angle_sweep_summary.json).

The canonical Hamiltonian-ranked Givens--double--Givens follow-up reached
`-116.27591975414113 Eh` at `K=100` with 327 unique determinants; all nine
bounded candidates were support-short at `K=500`, and a 12-pair continuation
hit its explicit two-million-state limit. The production M=1000 block2 MPS
was reopened in a separate diagnostic directory, but its optional RDM export
and CSF-only retry exceeded bounded local limits without an archive. The
extractor now records those failures and supports CSF-only mode. A new
held-out adaptive Jastrow-angle runner was also added, but its two-candidate
direct-MPS smoke exceeded 15 minutes without a completed archive. These are
runtime/provenance diagnostics only; no emulator or physical execution is
authorized. See [`adaptive_jastrow_runtime_diagnostic.json`](results/qat_phase_b5_2fe2s/local_sampling/adaptive_jastrow_runtime_diagnostic.json).

The retained M=1000 DMRG scratch was also reopened read-only for CSF export.
Both a `1e-4` cutoff/10,000-CSF attempt and a `1e-2` cutoff/5,000-CSF attempt
were CPU-bound for approximately nine and five minutes, respectively, without
writing an archive. The M=1000 state therefore remains an energy-only partial
reference; no coefficient distribution is claimed. See
[`production_m1000_csf_export_runtime_diagnostic.json`](results/qat_phase_b5_2fe2s/dmrg/production_m1000_csf_export_runtime_diagnostic.json).

A zero-HQC 10,000-shot continuation of the best canonical G8--D32 candidate
produced 1,357 unique valid determinants and 6,953 mixed-spin valid shots, but
reached only `-116.27652453047635 Eh` at `K=100` and
`-116.28398945845589 Eh` at `K=500`. The family remains support/energy-limited;
the shot increase did not open the local gate. See
[`canonical_givens_double_sparse_g8_d32_10k.json`](results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g8_d32_10k.json).

A bounded double-scale sensitivity screen tested scales 0.15, 0.45, 0.60,
and 0.90 at 5,000 shots, then confirmed only the best 0.15 point at 10,000
shots. The confirmed scale-0.15 result reached `-116.28949628836266 Eh` at
`K=500`, weaker than the prior scale-0.30 result at
`-116.28398945845589 Eh`; scale tuning does not open the local gate. The
summary and raw archives are in
[`canonical_givens_double_sparse_scale_sweep_summary.json`](results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_scale_sweep_summary.json).

The frozen G8--D32 10,000-shot archive was then used as a measurement-only
recovery proposal. EN recovery with 500 measured anchors reached
`-116.3927512467207 Eh` at `K=2500` (coefficient core 250), and a core-500
continuation reached `-116.40366526386767 Eh` at `K=5000` with residual
`1.4588880027155196e-13`. The subsequent canonical `K=25000` continuation
reached `-116.42138990799783 Eh` with residual
`2.2590406059936705e-13`, still 158.610 mHa above the `-116.58 Eh` local
gate. These are zero-HQC recovery results, not QAT crossings; see
[`canonical_g8_d32_incremental_core1000_25000.json`](results/qat_phase_b5_2fe2s/recovery/canonical_g8_d32_incremental_core1000_25000.json),
as well as
[`canonical_givens_double_sparse_g8_d32_recovery_2500.json`](results/qat_phase_b5_2fe2s/recovery/canonical_givens_double_sparse_g8_d32_recovery_2500.json)
and
[`canonical_givens_double_sparse_g8_d32_recovery_5000.json`](results/qat_phase_b5_2fe2s/recovery/canonical_givens_double_sparse_g8_d32_recovery_5000.json).

As a separate alternative, the archived unconverged CCSD `t2` amplitudes were
used only to initialize a sparse paired-double sampler. The best 5,000-shot
candidate reached `-116.27790115508122 Eh` at `K=500`; its 10,000-shot
confirmation reached `-116.2776628037418 Eh` with 1,520 unique determinants.
Because the CCSD calculation is unconverged and the sampler remains far below
the local gate, this is a diagnostic only. See
[`run_ccsd_seeded_double_sparse_screen.py`](scripts/qat_phase_b5/run_ccsd_seeded_double_sparse_screen.py)
and the corresponding local-sampling artifacts.

A bounded factorized LUCJ follow-up used the same unconverged CCSD amplitudes
with sparse topology and amplitude-ranked pair sets. All three 500-shot
Qiskit Aer MPS candidates returned only the Hartree--Fock determinant: 500/500
shots were particle-sector valid, but each candidate had one unique determinant
and was support-short at both `K=100` and `K=500`. The compiled circuits were
47--161 layers deep with 120--352 CX gates. This is a zero-HQC support-collapse
diagnostic, not a QAT-ready result. See
[`run_ccsd_factorized_lucj_screen.py`](scripts/qat_phase_b5/run_ccsd_factorized_lucj_screen.py)
and
[`ccsd_factorized_lucj_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/ccsd_factorized_lucj_screen.json).

Increasing the factorized LUCJ orbital-rotation budget to 20 was tested as a
bounded follow-up. The 40-qubit Aer MPS run remained CPU-bound for about ten
minutes without returning counts, so it was stopped without claiming samples;
the runtime diagnostic is
[`ccsd_factorized_lucj_g20_1k_runtime_diagnostic.json`](results/qat_phase_b5_2fe2s/local_sampling/ccsd_factorized_lucj_g20_1k_runtime_diagnostic.json).
Separately, locally optimizing eight Hamiltonian-ranked double-rotation angles
produced only 31 unique determinants and was support-short at `K=100` and
`K=500`; its optimized energy was `-116.08041656238848 Eh`, far below the
`-116.58 Eh` local gate. This zero-HQC optimization diagnostic is recorded in
[`locally_optimized_double_sparse_g8_5k.json`](results/qat_phase_b5_2fe2s/local_sampling/locally_optimized_double_sparse_g8_5k.json)
and does not authorize execution.

A spin-balanced singles-plus-doubles optimizer was also screened. The bounded
4+4 candidate produced 50 unique determinants and an optimized energy of
`-115.83406444852253 Eh`, remaining support-short at `K=100` and `K=500`.
The 8+8 continuation became CPU-bound during its support-restricted objective
and was stopped without an archive; it is recorded as a runtime diagnostic in
[`locally_optimized_singles_doubles_8x8_5k_runtime_diagnostic.json`](results/qat_phase_b5_2fe2s/local_sampling/locally_optimized_singles_doubles_8x8_5k_runtime_diagnostic.json).
This closes the bounded local-optimization family without opening an HQC gate.

A utility-directed optimizer was then tested with eight and sixteen diverse
Hamiltonian-ranked mixed-spin double generators. The 8-generator state could
reach only 33 determinants and remained support-short. The 16-generator run
optimized the exact top-100 proxy to `-116.22836588845523 Eh` with 122 reachable
determinants, but 5,000 sampled shots yielded only 77 unique determinants. A
measured-only K=2,500 EN recovery from those 77 anchors reached
`-116.39156606485898 Eh` with residual `1.44318754440731e-13`; it is weaker
than the current verified canonical `-116.42138990799783 Eh` endpoint. The sampler and recovery
artifacts are
[`sampler_utility_optimization_g16_5k.json`](results/qat_phase_b5_2fe2s/local_sampling/sampler_utility_optimization_g16_5k.json)
and
[`sampler_utility_optimization_g16_recovery_2500.json`](results/qat_phase_b5_2fe2s/recovery/sampler_utility_optimization_g16_recovery_2500.json).
This closes the bounded utility-objective test without opening the local gate.
A 20,000-shot confirmation of the same optimized state produced 92 unique
determinants. Recovery from those 92 measured anchors reached
`-116.39192684877905 Eh` at `K=2500` with residual `3.046630568885e-13`, only
0.361 mHa better than the 5,000-shot confirmation and still 188.073 mHa above
the local gate. The larger shot count therefore does not solve the support
bottleneck; see
[`sampler_utility_optimization_g16_20k.json`](results/qat_phase_b5_2fe2s/local_sampling/sampler_utility_optimization_g16_20k.json)
and
[`sampler_utility_optimization_g16_20k_recovery_2500.json`](results/qat_phase_b5_2fe2s/recovery/sampler_utility_optimization_g16_20k_recovery_2500.json).

Direct higher-rank support was tested separately with a diverse triple layer.
Removing duplicate alpha/beta hole-particle identities increased the reachable
support relative to the historical triple screen, but the 16- and 32-generator
families produced only 19–50 unique determinants per 2,000-shot candidate.
Every candidate remained support-short at `K=100` and `K=500`; no recovery was
eligible. The zero-HQC artifact is
[`diverse_triple_sparse_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/diverse_triple_sparse_screen.json),
with runner
[`run_diverse_triple_sparse_screen.py`](scripts/qat_phase_b5/run_diverse_triple_sparse_screen.py).
This closes the direct-triple proposal branch.

A balanced three-stratum measured-only ensemble was also evaluated. It used
equal 5,000-shot prefixes from the frozen primary sampler, the CCSD-seeded
sparse-double sampler, and the utility-optimized sampler, producing 2,083
unique determinants across 15,000 rows. EN recovery from a fixed 99-determinant
anchor reached `-116.3920124970986 Eh` at `K=2500` with residual
`1.441722343017076e-13`, so the mixture did not improve the strongest
single-stratum recovery. The combined archive and recovery report are
[`balanced_sampler_ensemble_recovery.npz`](results/qat_phase_b5_2fe2s/recovery/balanced_sampler_ensemble_recovery.npz)
and
[`balanced_sampler_ensemble_recovery.json`](results/qat_phase_b5_2fe2s/recovery/balanced_sampler_ensemble_recovery.json).
This closes the balanced-ensemble branch.

A final zero-HQC measurement-basis rotation diagnostic was attempted by
appending a spin-balanced orbital-rotation layer to the frozen cross-spin
G-J-G scaffold. The 8/12-edge sweep and a shallow 1/2-edge confirmation all
hit the explicit 2,000,000-state sparse bound at 2,125,290 determinants before
the added layer could be applied. No samples or energy claims were produced;
this closes the rotated-measurement branch as a computationally infeasible
negative diagnostic. See
[`rotated_measurement_sparse_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/rotated_measurement_sparse_screen.json),
[`rotated_measurement_sparse_screen_shallow.json`](results/qat_phase_b5_2fe2s/local_sampling/rotated_measurement_sparse_screen_shallow.json),
and
[`run_rotated_measurement_sparse_screen.py`](scripts/qat_phase_b5/run_rotated_measurement_sparse_screen.py).

A repeated non-Gaussian mixed-spin double-excitation screen then tested whether
one Trotter pass was the support bottleneck. Repeating eight generators stayed
at 20 reachable states; expanding to 256 generators reached 1,946 unique
10,000-shot determinants. The best coefficient-weighted `K=500` screen was
`-116.3069929957288 Eh`, and measured-only EN recovery from its 99-anchor
support reached `-116.39582474739487 Eh` at `K=2500`, still 184.175 mHa above
the local gate. The repeated-double branch is therefore negative. Its CUDA-Q
repetition smoke also hit the explicit 600-second local runtime bound without
an archive. See
[`repeated_double_sparse_J256_weighted.json`](results/qat_phase_b5_2fe2s/local_sampling/repeated_double_sparse_J256_weighted.json),
[`repeated_double_sparse_J256_weighted_recovery_2500.json`](results/qat_phase_b5_2fe2s/recovery/repeated_double_sparse_J256_weighted_recovery_2500.json),
and
[`target_double_excitation_repeated_r2_runtime_diagnostic.json`](results/qat_phase_b5_2fe2s/local_sampling/target_double_excitation_repeated_r2_runtime_diagnostic.json).

Finally, a noncommuting double--Jastrow--double sandwich was screened around a
bounded generation-2 Givens scaffold. All four 5,000-shot candidates completed
with 1.77--1.81 million exact sparse states; the best `K=500` energy was only
`-116.19250444130799 Eh`. The Jastrow phase did not improve fixed-budget
utility, so this branch also remains closed.
[`double_jastrow_double_sparse_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/double_jastrow_double_sparse_screen.json)
records the result.

Spin completeness was first tested in the public natural-orbital basis, not
the certified canonical basis. Those 32-mixed/16-same-per-spin numbers
(`-116.40411219026453 Eh` at `K=500`) are therefore diagnostic only and must
not be compared directly with canonical QAT energies. The corrected
canonical rerun reached only `-116.29081938110802 Eh` at `K=500` for scale
0.30 and `-116.28865696583362 Eh` for scale 0.45; this family is not
promoted. See
[`spin_complete_double_sparse_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/spin_complete_double_sparse_screen.json),
[`spin_complete_double_M32_S32.json`](results/qat_phase_b5_2fe2s/local_sampling/spin_complete_double_M32_S32.json),
and
[`spin_complete_double_recovery_2500.json`](results/qat_phase_b5_2fe2s/recovery/spin_complete_double_recovery_2500.json).

Two final zero-HQC sampler diagnostics were then completed. A coupling-driven
Hamiltonian excitation walk reached `-116.40469077437815 Eh` at `K=500` and,
after fixed measured-support EN recovery, `-116.3960424187196 Eh` at `K=2500`.
This remains `183.958 mHa` above the `-116.58 Eh` local gate. A separate
training-path sampler used the public top-512 support only to construct a
training schedule and validated transfer on held-out determinants: 12/256
held-out hits before optimization and 18/256 after layer-scale optimization.
However, recovery reached only `-116.3958201310652 Eh`; the optimized exact
top-`K=500` proxy (`-116.22808112377382 Eh`) also failed to predict its final
measured `K=500` utility (`-116.1394536343748 Eh`). These diagnostics are
negative and do not open an emulator or hardware gate. See
[`hamiltonian_excitation_walk_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_excitation_walk_screen.json),
[`hamiltonian_excitation_walk_recovery_2500.json`](results/qat_phase_b5_2fe2s/recovery/hamiltonian_excitation_walk_recovery_2500.json),
[`training_path_excitation_screen.json`](results/qat_phase_b5_2fe2s/local_sampling/training_path_excitation_screen.json),
[`training_path_utility_optimization.json`](results/qat_phase_b5_2fe2s/local_sampling/training_path_utility_optimization.json),
and
[`training_path_excitation_recovery_2500.json`](results/qat_phase_b5_2fe2s/recovery/training_path_excitation_recovery_2500.json).

## Current v3 confirmation gate

Protocol v3 is a new prospective study, not a rewrite of v2. It tests only the
new-study endpoint `K=100,r=5` with exactly 50 shots per independent H2-1 job.
The historical v2 `K=100,r=10` primary endpoint remains support-limited and is
not being rescued.

- Protocol: [`BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V3_R5_CONFIRMATION.md`](docs/BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V3_R5_CONFIRMATION.md)
- Fresh H2-1SC cost: 21 HQC per 50-shot primary job, 95% confidence; no cost-only HQC charged.
- Primary cap: three jobs / 70 incremental HQC maximum.
- Confirm-01: job `ff8d886e-17a0-432e-8862-833de8ea2214` completed at 19.93 HQC; it returned 33/50 sector-valid shots and 9 anchor-novel r=5 determinants.
- Confirm-01 supports the r=5 endpoint but is `REGISTERED_CLASSICAL_STRONGER` (registered excess `-0.00151075981952431 Eh`); it is not retried.
- Confirm-02 (`374c9acb-bf59-4b4a-ba9a-9ad07a69e3a2`) completed at 19.93 HQC; it returned 35/50 sector-valid shots and 7 anchor-novel r=5 determinants. It supports r=5 but is again `REGISTERED_CLASSICAL_STRONGER`.
- Confirm-03 (`33844313-1560-463d-bb51-5d2730aca448`) completed at 19.93 HQC with 39/50 sector-valid shots and 8 anchor-novel r=5 determinants. It produced `GQ=0.010220492449221297 Eh` and positive registered excess `0.008708177098299075 Eh`; it is the sole registered-classical win among the three v3 jobs.
- Zero-HQC analysis and figures: [`physical_h2/v3/`](results/budget_sqd_2fe2s/physical_h2/v3/)

| Evidence stratum | Result | Disposition |
|---|---|---|
| Helios-1E emulator | Five successful independent 100-shot generation-2 jobs; positive fixed-budget gains and positive mean excess over the strongest matched classical continuation | Reproducible candidate-specific emulator result; design attribution unresolved |
| H2-1 smoke | 10 shots, 7/10 sector-valid, 2 unique valid determinants; 7.98 HQC | Engineering transfer only |
| H2-1 HF control | 100 shots, 90/100 sector-valid and 90/100 exact HF; intermediate Wilson gate | Baseline/diagnostic, not a passed v1 gate |
| H2-1 v2 discovery | 25 and 50 shots analyzed independently; 5 and 6 anchor-novel determinants; positive `r=5` utility in both | Closed before `r=10` replication |
| Helios-1 physical smoke | One 10-shot job remains pending with no returned result as of 2026-08-14 | Separate pending stratum; not pooled with H2-1 |
| H2-1 v3 confirmation | Three independent jobs completed: 3/3 support-feasible, 3/3 positive GQ, 1/3 registered-classical wins; v3 spend 59.79 HQC. | `R5_PHYSICAL_UTILITY_WITH_MIXED_CLASSICAL_EXCESS`; no fourth job or near-zero control |

Physical H2-1 finalized spend is 113.77 HQC, including 53.98 HQC for protocol v2 and 59.79 HQC for v3 confirm-01/02/03. A duplicate 50-shot submission was cancelled while queued at 0 HQC and is documented rather than hidden.

## Start here

1. [Results index](docs/RESULTS_INDEX.md) — what was run, where the evidence lives, and what each result supports.
2. [Repository map](docs/REPOSITORY_MAP.md) — which directories are active, historical, generated, or branch-specific.
3. [Current status](STATUS.md) — the authoritative project disposition and next decision.
4. [BUDGET-SQD final report](results/budget_sqd_2fe2s/FINAL_REPORT.md) — emulator closeout.
5. [H2-1 v2 discovery closeout](docs/BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md) — physical-transfer closeout.
6. [Methods and claim boundaries](docs/BUDGET_SQD_2FE2S_METHOD.md) — frozen scientific protocol.
7. [H2-1 v3 closeout](docs/BUDGET_SQD_H2_V3_CONFIRMATION_CLOSEOUT.md) — final v3 outcome and claim boundaries.

## Repository layout

```text
chemistry/budget_sqd/                 scientific implementation and solvers
scripts/validation/                   reproducible analysis, gates, and recovery tools
results/budget_sqd_2fe2s/              frozen emulator and H2-1 evidence package
results/fe2s2_classical/              canonical [2Fe-2S] Hamiltonian/input data
docs/                                 current guides, protocols, and result navigation
docs/archive/                         historical plans and superseded roadmaps
analysis*/                            legacy or supporting analysis inputs
autosqd_overnight_patch/              AutoSQD-specific material; use branch autosqd
tests/                                regression and provenance checks
```

Do not infer scientific status from directory names alone. Use `docs/RESULTS_INDEX.md` and the machine-readable ledgers.

## Reproducibility note

The current package tracks the canonical Hamiltonian/input arrays and the BUDGET-SQD raw sample arrays used by the frozen analyses. Transient simulator caches, virtual environments, scratch files, and AutoSQD caches remain ignored. The tracked provenance manifests record hashes, job references, circuit lineage, and decoding rules.

The core validation command is:

```powershell
wsl.exe .venv-qtm/bin/python scripts/validation/validate_h2_campaign.py
wsl.exe .venv-qtm/bin/python -m pytest -q
```

These commands validate the H2-1 package and run the regression suite; they do not submit quantum jobs.

## Branch policy

Only two branches are maintained:

- `main` — BUDGET-SQD development, analysis, documentation, and frozen results.
- `autosqd` — AutoSQD development and experiments.

Do not create temporary long-lived experiment branches. Use commits on the appropriate branch, and create short-lived branches only when a review workflow requires one.
