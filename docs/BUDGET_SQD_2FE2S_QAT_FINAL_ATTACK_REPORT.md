# BUDGET-SQD 2Fe-2S final attack report

Status: `LOCAL_SAMPLER_WEAK`

This is the current B5 closeout report. It is a machine- and evidence-backed
status report, not a QAT submission. The canonical system is
`2fe_2s_30e_20o`; the canonical FCIDUMP SHA-256 is
`bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`.

The live Tracker snapshot was refreshed on 2026-08-14 and byte-for-byte
matches the frozen source snapshot. It records HI-VQE at
`-116.6046821 Eh` and HCI at `-116.605425 Eh`; the public Davidson reproduction
is recorded separately and is not present as an accepted Tracker submission in
that snapshot. See [the live snapshot](../results/qat_phase_b5_2fe2s/reference/tracker_live_snapshot_2026-08-14.json).

## Answers to the 50 required questions

1. **Current live QAT quantum target:** `-116.6046821 Eh` (HI-VQE, Tracker issue #114).
2. **Current strongest live classical reference:** `-116.605425 Eh` (HCI, Tracker issue #187).
3. **Davidson reference obtained:** The full 1.79-GiB Davidson vector is not in this worktree, but the public reproduction was verified at commit `22c3ff682752f49159d8c1a9bc305507857ec20c`. Its reported full-space result is `-116.60560912042631 Eh`, with residual `6.901557706123275e-7 Eh` and `converged=false`. The separately imported guided 512 support is projected to `-116.37046267584526 Eh`; the archived natural-orbital top-512 support is projected to `-116.48626027879892 Eh`. Both are partial support references rather than the full coefficient vector.
4. **Dice 1.57M state exported:** Yes. The retained Dice checkpoint was restarted locally and exported as 1,573,366 ranked determinant/coefficient records. The binary export is [`dets.bin`](../results/qat_phase_b5_2fe2s/dice/dets.bin), with parser manifest [`dice_export_manifest.json`](../results/qat_phase_b5_2fe2s/dice/dice_export_manifest.json); its SHA-256 is `6f638c7762354bdbb71f5a70c025e48b3640061e2542dee8b8b992b968f209f2`, and the decoded coefficient norm squared is `1.000000000000026`.
5. **DMRG state/RDM information:** A partial block2 MPS was read successfully. One- and two-RDMs and 1,148,189 diagnostic CSF samples were exported, but the MPS is non-converged and the SU(2) export does not support validated spin-resolved rank analysis.
6. **Best target-state reference:** The exported Dice variational state is now the strongest locally available coefficient-ranked reference: 1,573,366 determinants at `-116.5277641310 Eh`, with unit coefficient norm to numerical precision. It is supplemented by the public Davidson-derived natural-orbital top-512 support and partial DMRG covariance/RDM diagnostics; those remain separate bases and are not inserted into quantum recovery.
7. **Rank-1 important coefficient weight:** The B4 top-1,000 proxy carries `0.33301364564646857`; the exported Dice state carries approximately `0.002408` across rank-1 determinants.
8. **Rank-2 weight:** The B4 proxy carries `0.5522125147598563`; the exported Dice state carries approximately `0.223890`.
9. **Rank-3 weight:** The B4 proxy carries `0.08117441111725453`; the exported Dice state carries approximately `0.253947`.
10. **Rank-4+ weight:** The B4 proxy carries `0.03359942847642059`; the exported Dice state carries approximately `0.519754` across ranks 4-9. The public Davidson support remains a separate re-diagonalized support reference.
11. **Mixed-spin coefficient weight:** The B4 proxy carries `0.5611924673792562`; the exported Dice state carries `0.9823544196856023` mixed-spin coefficient mass. The historical physical union contained zero mixed-spin hits.
12. **Generation-2 captured target weight:** The union of the five frozen H2 streams captured `0.26596274348181065` of the B4 proxy coefficient mass and had no overlap with the public Davidson top-512 support. These are historical-support diagnostics, not a correlated-sampler result or a full-state overlap estimate.
13. **Why generation 2 is limited:** It is principally separate alpha/beta Gaussian Givens evolution. The exported Dice reference shows coefficient mass concentrated in rank 2-6 and `98.235%` mixed-spin support, while the historical physical support contained no mixed-spin target hits. Dice-guided path and transition-edge screens remained support-short, so the export diagnoses the missing structure but does not by itself solve circuit reachability.
14. **Correlated sampler families built:** A 36-candidate prospective G-J-G grid (same-spin, cross-spin, combined; 1–2 Jastrow layers; 8–64 edges), a secondary paired-double comparator, density-assisted hopping, rank-4 pair transfer, and a heterogeneous G-J-G ordering diagnostic.
15. **Best correlated family:** Among the four bounded candidates screened, `b5_cross_spin_jastrow_8_L1` is best by the K=100 endpoint (`-116.24795647382213 Eh`) and by B4-proxy coefficient-mass coverage (`0.5030892638725625`). A focused J8 angle scan at scales 0.5 and 2.0 did not improve the endpoint. It is not promoted as QAT-ready: the K=500 10,000-shot recovery reached only `-116.30948786955302 Eh`.
16. **Native two-qubit interactions:** Primary G-J-G logical interaction count is `76 + J_edges × layers` before provider compilation. A concrete cross-spin J8/L1 candidate therefore has 84 logical interactions; native Quantinuum counts remain unmeasured.
17. **Cross-spin correlation edges:** The design grid explicitly includes 8, 16, 24, 32, 48, and 64 requested cross-spin/combined edges where the available graph supports them. Every cross-spin candidate contains explicit alpha-beta Jastrow terms.
18. **Ideal local determinant support generated:** The corrected CUDA-Q cuTensorNet screen generated 374, 362, 386, and 368 unique valid determinants at 1,000 shots for the four candidates. The best canonical candidate generated 1,709 unique valid determinants at 10,000 shots. The natural target-graph G-J-G diagnostic generated 643 unique determinants with 589 mixed-spin shots; the compressed double screen generated only 14--19.
19. **Correlated target coefficient mass captured:** The four-candidate 1,000-shot screen captured `0.4747469262685545`–`0.5030892638725625` of the B4 proxy mass. The best candidate captured `0.7030192691903145` at 10,000 shots and overlapped the separately imported guided Davidson 512 support in 163 unique determinants, carrying `0.9216281990078959` of that support's re-diagonalized coefficient weight. The canonical J8/L2/scale=4 1,000-shot archive carried `0.7790594136744355` of the guided support weight. A new determinant-hash held-out guided-support graph screen reached `0.7434220002325532` guided-support weight at 1,000 shots for J8/L2/scale=4; J16 and the tested angle variants were lower. These are support diagnostics, not full Davidson-state overlap estimates.
20. **Correlated fixed-K energy:** The best canonical candidate reached `-116.24795647382213 Eh` at K=100 and `-116.30948786955302 Eh` at K=500 in the 10,000-shot corrected local screen. The imported guided Davidson 512 support projects to `-116.37046267584526 Eh`, while the public natural top-512 support projects to `-116.48626027879892 Eh` in its own basis. The natural target-graph G-J-G angle sweep reached only `-116.11234298462492 Eh` at K=500; J=0.30 and J=1.00 checks reached `-116.08317410533223 Eh` and `-116.02993109268293 Eh`. The larger sparse J8--J64 graph-size screen remained support-short at K=500, and the Hamiltonian-ranked sparse correlated screen reached only `-116.04562150918551 Eh` at K=500.
21. **Ext-SQD recovered energy:** The frozen exact-joint recovery audit has a K=500 quantum-frequency mean of `-116.32946898965865 Eh`. The basis-validated canonical G8/D32 measured-only EN_TOP_B continuation reached `-116.42884505015698 Eh` at `K=50000` with residual `2.1642163849531263e-13`; this is the strongest currently verified canonical local endpoint, improves the prior K=25000 result by `7.455 mHa`, and remains `151.155 mHa` above the `-116.58 Eh` gate. The prior canonical G8/D32 `K=25000` recovery reached `-116.42138990799783 Eh`, while a later canonical walk rerun reached `-116.39576716372333 Eh` at `K=2500` and a hash-linked G-J-G rerun reached `-116.3947244877085 Eh` at `K=2500`. The previously reported `-116.4199865975137 Eh` continuation and `-116.45887534479947 Eh` 100,000-determinant walk used historical sample archives whose basis provenance or raw hash could not be reproduced; they are retained as audit diagnostics, not canonical QAT evidence.

A zero-HQC measured-anchor audit then held the incremental EN_TOP_B recovery
fixed while comparing three 99-determinant anchors drawn from the same frozen
10,000-shot archive. The frequency top-99 anchor reached
`-116.39617096126682 Eh` at `K=2500`; rank/spin round-robin reached
`-116.39604327160525 Eh`, and the rank/spin-constrained farthest-point policy
reached `-116.39588703995692 Eh`. Anchor diversification therefore did not
improve the endpoint and is not promoted as a prospective recovery policy.

A separate low-rank factorized pair screen compressed the complete canonical
occupied-to-virtual opposite-spin pair-amplitude matrix to ranks 1 and 2
inside the frozen Givens scaffold. The two 1,000-shot candidates produced 38
and 47 unique valid determinants and were support-short at both `K=100` and
`K=500`; this secondary family is not promoted.

A canonical sector-preserving spin-exchange layer was also screened between the
frozen Givens layers. The 8-exchange variants produced only 1--2 unique valid
determinants in 1,000 shots and were support-short at `K=100` and `K=500`;
16- and 32-exchange variants exceeded the explicit 2,000,000-state sparse
bound. This family is not promoted.
An occupied--virtual edge-coverage rerun with a beta-angle factor of `1.5`
still produced only 2--6 unique determinants for the 8-edge candidates, while
the 16-edge candidates again exceeded the sparse-state bound. The asymmetric
coverage control does not rescue the family.

An interleaved Givens/mixed-double schedule was then tested to isolate layer
ordering. The best candidate produced 120 unique valid determinants and a
`K=100` energy of `-116.26045271302785 Eh`; all candidates remained `K=500`
support-short. Interleaving did not solve the support bottleneck.

A higher-body non-Gaussian screen tested sparse three-body density phases
`exp(-i theta n_p n_q n_r)` between the frozen Givens layers. Canonical
alpha-alpha-beta and beta-beta-alpha triple phases produced at most 84 unique
valid determinants in 1,000 shots and were support-short at `K=100` and
`K=500`; this family is not promoted.

A uniform random-angle control assigned independent angles to the frozen
generation-2 alpha and beta Givens edges. Across six 1,000-shot local
candidates, the best candidate produced 440 unique valid determinants and
`-116.20892285753827 Eh` at `K=100`; every candidate was `K=500`
support-short. This is an angle-asymmetry control, not a promoted correlated
sampler, and it does not open the local gate. The artifact is
`results/qat_phase_b5_2fe2s/local_sampling/independent_spin_givens_screen.json`.

A shot-level randomized correlated-double ensemble used 32 distinct
16-generator circuits, 2,048 total shots, and a 256-generator canonical MP2
pool. It produced 358 unique valid determinants and reached
`-116.15760443872918 Eh` at `K=100`; the aggregate was `K=500`
support-short. Incremental EN recovery from the 358 measured anchors reached
`-116.41264154475051 Eh` at 10,000 determinants with residual
`1.5022534710819046e-13`, weaker than the 99-anchor/core-1000
`-116.41699031674086 Eh` endpoint. The ensemble therefore does not improve
downstream recovery and is not promoted. Its local screen and recovery
artifacts are
`results/qat_phase_b5_2fe2s/local_sampling/randomized_double_ensemble_high_screen.json`
and
`results/qat_phase_b5_2fe2s/recovery/incremental_randomized_ensemble_core1000_10000.json`.

A shared-angle spin-adapted double-group screen coupled the mixed-spin
complement and matched alpha-alpha/beta-beta doubles for each selected
spatial excitation. Across six 1,000-shot candidates, the best produced 320
unique valid determinants and reached `-116.13124304493049 Eh` at `K=100`;
all candidates were `K=500` support-short. Shared spin-adapted angles did not
rescue the support bottleneck, so this family is not promoted. The artifact
is `results/qat_phase_b5_2fe2s/local_sampling/spin_adapted_double_group_screen.json`.

A target-free multi-reference seeded ensemble initialized circuits from HF
plus Hamiltonian-ranked double-excitation determinants before applying eight
mixed-spin double rotations. The best of four settings used 32 seeds and
produced 157 unique valid determinants with `-116.1729264598253 Eh` at
`K=100`; every setting was `K=500` support-short. Changing HF initialization
alone did not solve the support bottleneck, so this control is not promoted.
The artifact is
`results/qat_phase_b5_2fe2s/local_sampling/multireference_seeded_double_screen.json`.

The deterministic canonical Hamiltonian excitation walk reached
`-116.40469077437815 Eh` at `K=500`. A randomized Trotter-order/jitter
extension reached at best `-116.37564063231419 Eh` at `K=500`. Incremental EN
recovery from the deterministic walk's 563 measured anchors reached
`-116.41259265929868 Eh` at 10,000 determinants with residual
`1.5437398388297327e-13`, slightly weaker than the established
`-116.41699031674086 Eh` endpoint. This walk extension is not promoted. The
artifacts are
`results/qat_phase_b5_2fe2s/local_sampling/stochastic_hamiltonian_walk_screen.json`
and
`results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_10000.json`.

Extending the historical deterministic-walk anchors to `K=25,000` reached
`-116.42140294953903 Eh` with residual `3.5280301047762175e-13`, but its
sample archive is not canonical-provenance-valid and is retained as a
diagnostic only. The strongest verified canonical zero-HQC recovery remains
the G8/D32 result at `-116.42138990799783 Eh` and `K=25000`, still above the
`-116.58 Eh` local gate. The historical ordered-basis artifact is
`results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_25000.json`.

The natural-orbital reference audit added a public top-512 projected-energy
reference at `-116.48626027879892 Eh`, but the full vector remains unavailable.
Natural-basis LUCJ, a held-out target-graph G-J-G sweep, and an explicit
eight-generator mixed-spin double-excitation screen were all run locally with
zero HQC; none opened the local gate.

### Additional bounded local screens

The J-scale follow-ups at `J=0.30` and `J=1.00` were weaker than the earlier
`J=0.70` target-graph result. The attempted 32-generator Pauli-decomposed
mixed-spin double screen was stopped at its 900-second local bound before any
candidate completed; its runtime diagnostic is preserved and no provider was
called. A Hamiltonian-ranked sparse fixed-sector double screen then tested
`J=8,16,32` at three angle scales and a high-angle `J=32` continuation. The
best standalone K=100 result was `-116.1937036683774 Eh`, and the best
target-graph-plus-double K=500 result was `-116.04562150918551 Eh`.
Finally, a sparse Jastrow graph-size scan at 8, 16, 32, and 64 cross-spin
edges produced no K=500 gate candidate; its best finite K=100 result was
`-115.97361948327284 Eh`. These are zero-HQC negative design diagnostics,
not QAT-ready circuits.

The two-layer cross-spin `J8` follow-up was tested with the repository's exact
sparse joint-state fallback after the optional CUDA-Q Python module was
unavailable in the local environment and Aer MPS could not allocate the
40-qubit circuit. The sparse state exceeded its explicit 2,000,000-determinant
bound before sampling. This is a simulator/runtime diagnostic only; no energy,
support, or gate evidence is claimed. The corrected layer-count plumbing and
diagnostic are preserved in
[`run_sparse_correlated_sampler_screen.py`](../scripts/qat_phase_b5/run_sparse_correlated_sampler_screen.py)
and
[`correlated_sampler_sparse_gjg_L2_2k.json`](../results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_sparse_gjg_L2_2k.json).

After restoring the pinned CUDA-Q 0.15.0 environment, the same `J8` architecture
was evaluated in a matched 2,000-shot depth comparison. The one-layer control
produced 601 unique determinants and `-116.29541020609098 Eh` at `K=500`; the
two-layer candidate produced 1,366 unique determinants but only
`-116.28618558483937 Eh`. Matched `K=2,500` EN recovery reached
`-116.39612357383308 Eh` for one layer and `-116.39596855859679 Eh` for two
layers. Thus the added layer increased support but worsened the downstream
recovery by `0.155 mHa`, and the two-layer family is not promoted. The paired
sampler and recovery artifacts are preserved under
`results/qat_phase_b5_2fe2s/local_sampling/` and
`results/qat_phase_b5_2fe2s/recovery/`.

A one-layer angle-scale `1.5` control produced 598 unique determinants and
`-116.29483349643947 Eh` at `K=500`, which is `0.577 mHa` weaker than the
matched scale-1.0 control. It was not promoted to recovery.

### Canonical-LUCJ local addendum

The canonical ordering `U exp(iJ) U^dagger` is implemented explicitly and
screened separately from the historical exploratory G-J-G ordering. The
four-candidate 1,000-shot canonical screen generated 3, 10, 6, and 5 unique
valid determinants and remained support-short at `K=100`. A focused
cross-spin `J8/L2/scale=4` candidate improved to 99 unique valid determinants,
30 B4-proxy hits, `0.3592063740733613` B4-proxy mass, 40 mixed-spin shots, and
rank-2/rank-3 support. Its fixed-budget endpoints still had support shortfall;
the bounded 10,000-shot attempt timed out after 19 minutes without an artifact.
This is useful local support evidence, not a QAT-ready result.

The same frozen 1,000-shot canonical sample archive was then passed through
the structured recovery screen in
[`canonical_lucj_structured_recovery.json`](../results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery.json).
The decoder explicitly converts SQD beta-MSB/alpha-MSB rows to the canonical
alpha/beta representation before ranking; the artifact records the ordered
basis manifests, source commit, command, environment, and a verified payload
hash. This is a zero-HQC local recovery result, not a new quantum execution.

The bounded recovery-axis comparison is recorded in
[`canonical_lucj_structured_recovery_axis_screen.json`](../results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery_axis_screen.json).
It compares coefficient-core sizes 50 and 99, HCI/ASCI/EN selection, and EN
batch sizes 25, 50, 100, and 200. Batch 100 was best; batch 200 slightly
regressed, so the result is not interpreted as monotonic scaling.

A bounded 2,000-shot continuation of the same canonical-LUCJ candidate is
also preserved in [`correlated_sampler_lucj_j8_L2_scale_4p0_2k.json`](../results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j8_L2_scale_4p0_2k.json).
It produced 149 unique valid determinants and 78 mixed-spin shots, but the
same EN core-149/batch-100 recovery reached only `-116.35861771083624 Eh` at
`K=500`. Thus increased sampling diversity did not improve the fixed-budget
endpoint in this continuation.

The follow-up angle/graph screen tested canonical J8/L2 at scales 6 and 8,
and canonical J16/L2 at scale 4. Their direct K=100 endpoints were
`-116.23650546002649 Eh`, `-116.23756816083203 Eh`, and
`-116.22464571008484 Eh`, respectively; all remained support-short at K=500.
The screen therefore favors the original J8/L2/scale=4 proposal and does not
justify further increase of Jastrow strength or graph size without a new
correlation-structure design.

The completed J16/L2 controls separate the graph families without changing the
interpretation. The combined-spin control produced 118 unique valid
determinants, 43 target hits, 57 mixed-spin shots, and a direct `K=100` energy
of `-116.22127130537257 Eh`; the same-spin control produced 164 unique valid
determinants, 39 target hits, 131 mixed-spin shots, and `-116.22662653815055
Eh` at `K=100`. Both remained support-short at `K=500`, so neither control
opens the local recovery gate.

Applying the same fixed EN core/batch recovery policy to those controls gave
`-116.35630077469874 Eh` for the combined-spin screen and
`-116.35870802999936 Eh` for the same-spin screen at `K=500`. The latter is
the stronger control recovery, but it remains below the recovery-axis best of
`-116.36082921935247 Eh` and far above the `-116.58 Eh` local gate.

### DMRG-informed follow-up

The partial block2 SU(2) export was used for three additional zero-HQC design
diagnostics. First, coefficient-weighted CSF hole/particle transitions were
mapped from the recorded Fiedler site order to the canonical FCIDUMP basis and
used to rank G-J-G edges. The best six-candidate result reached only
`-116.21111681254564 Eh` at `K=100`, with every K=500 candidate support-short.
Second, the same bounded DMRG sample information selected mixed-spin double
generators; the largest tested family produced 136 unique determinants and
remained support-short at K=100/K=500 except for a finite K=100 value of
`-116.20708959106294 Eh`. The implementation used the top 100,000
coefficient-squared CSF samples for bounded generator selection and did not
insert any CSF as a quantum determinant.

Third, the partial one-RDM was diagonalized after applying the recorded
Fiedler-to-canonical permutation, and the canonical Hamiltonian was transformed
with the resulting orthogonal rotation. A coupling-ranked natural-orbital
G-J-G screen reached only `-116.08140072685875 Eh` at K=500. Measured-only
natural-basis Ext-SQD recovery from the strongest target-graph archive reached
`-116.31546282792279 Eh` at a 2,099-determinant returned basis. The partial MPS
is explicitly a basis/graph diagnostic rather than a converged energy
reference, and these results do not open the local gate.

A separate zero-HQC block2 production diagnostic completed canonical forward
stages M=500 and M=1000 at `-116.60305698924347 Eh` and
`-116.6051498552224 Eh`, respectively. Both stages remain non-converged under
the strict runner criterion, so they strengthen the local variational
reference trajectory only; they do not provide a converged target-state
coefficient distribution. The M=2000 promotion was intentionally stopped when
external monitoring observed approximately 25.6 GiB RSS and approximately 1.8
GiB available RAM. No M=2000 or reverse-stage result is claimed. The provenance
summary is [`production_dmrg_reference_summary.json`](../results/qat_phase_b5_2fe2s/reference/production_dmrg_reference_summary.json).

A new canonical-FCIDUMP-only rank-3 sparse layer was then screened locally.
Across nine count/angle candidates it produced at most 18 unique valid
determinants, so every candidate was support-short at `K=100` and no recovery
energy was available. The layer used no public/DMRG support and spent zero
HQC; it is recorded as a negative architecture ablation in
[`hamiltonian_triple_sparse_screen.json`](../results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_triple_sparse_screen.json).

The secondary mixed-spin double-rotation family was also rerun against the
canonical Tracker FCIDUMP rather than the separate natural-orbital diagnostic
basis. The J32 candidates produced at most 180 unique measured determinants;
the best fixed-budget value was `-116.27011764443014 Eh` at `K=100` for
angle scale 0.30, and all candidates were support-short at `K=500`. This
genuine non-Gaussian family is therefore a negative canonical-basis sampler
screen, not a QAT-ready result. Its full provenance is in
[`canonical_hamiltonian_double_sparse_screen.json`](../results/qat_phase_b5_2fe2s/local_sampling/canonical_hamiltonian_double_sparse_screen.json).

Combining that family with a bounded generation-2 Givens scaffold produced a
canonical G-D-G screen. The best completed candidate was eight spatial Givens
pairs with 32 Hamiltonian-ranked mixed-spin doubles, reaching
`-116.27591975414113 Eh` at `K=100` from 327 unique determinants; all nine
bounded candidates were support-short at `K=500`. Extending the scaffold to
12 Givens pairs exceeded the explicit two-million-state local limit before
sampling and is preserved as a runtime/state diagnostic. This secondary family
does not open the local gate.

A zero-HQC 10,000-shot continuation of the same G8/D32 candidate produced
1,357 unique valid determinants and 6,953 mixed-spin valid shots. Its fixed
subspace energies were only `-116.27652453047635 Eh` at `K=100` and
`-116.28398945845589 Eh` at `K=500`, so the prior support shortage was not
merely a 1,000-shot artifact. The continuation remains a negative secondary
sampler result and is archived at
[`canonical_givens_double_sparse_g8_d32_10k.json`](../results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g8_d32_10k.json).

A bounded sensitivity screen tested double-layer scales 0.15, 0.45, 0.60,
and 0.90 at 5,000 shots. The best 5,000-shot point was scale 0.15, so it was
confirmed at 10,000 shots; it reached `-116.28949628836266 Eh` at `K=500`,
weaker than the prior scale-0.30 result at `-116.28398945845589 Eh`. The
scale sweep therefore does not open the local gate; all raw archives and the
selection policy are summarized in
[`canonical_givens_double_sparse_scale_sweep_summary.json`](../results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_scale_sweep_summary.json).

The frozen 10,000-shot G8/D32 archive was also passed to measurement-only EN
recovery. With 500 sampled anchors and coefficient core 250, the `K=2500`
endpoint was `-116.3927512467207 Eh` with residual
`1.259488641586191e-13`. A core-500 continuation reached
`-116.40366526386767 Eh` at `K=5000` with residual
`1.4588880027155196e-13`. A subsequent canonical core-1000 continuation
reached `-116.42138990799783 Eh` at `K=25000` with residual
`2.2590406059936705e-13`, still 158.610 mHa above the `-116.58 Eh` local
gate and not an emulator or physical result. The full provenance is in
[`canonical_givens_double_sparse_g8_d32_recovery_2500.json`](../results/qat_phase_b5_2fe2s/recovery/canonical_givens_double_sparse_g8_d32_recovery_2500.json)
and
[`canonical_givens_double_sparse_g8_d32_recovery_5000.json`](../results/qat_phase_b5_2fe2s/recovery/canonical_givens_double_sparse_g8_d32_recovery_5000.json),
with the continuation in
[`canonical_g8_d32_incremental_core1000_25000.json`](../results/qat_phase_b5_2fe2s/recovery/canonical_g8_d32_incremental_core1000_25000.json).

The archived CCSD `t2` amplitudes were also tested as an initialization-only
alternative in a sparse paired-double sampler. The source CCSD calculation is
unconverged and is not used as a reference. The best 5,000-shot candidate
reached only `-116.27790115508122 Eh` at `K=500`; a 10,000-shot confirmation
reached `-116.2776628037418 Eh` with 1,520 unique determinants. This family is
support/energy-limited and is not QAT-ready. Its runner is
[`run_ccsd_seeded_double_sparse_screen.py`](../scripts/qat_phase_b5/run_ccsd_seeded_double_sparse_screen.py).

A 20,000-shot replay of the frozen best LUCJ candidate was also attempted with
the direct tensor-network backend. It remained CPU-bound for more than 20
minutes without writing an archive and was terminated; the completed 10,000-
shot artifact remains authoritative. This is recorded as a runtime limitation,
not a negative energy result, at
[`correlated_sampler_lucj_j8_L2_scale_4p0_20k_runtime_diagnostic.json`](../results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j8_L2_scale_4p0_20k_runtime_diagnostic.json).

An exact-FCIDUMP CCSD-seeded ffsim LUCJ construction was also attempted as a
parameterized alternative. Its sparse one-layer circuit built successfully but
required 2,152 pre-fusion CX gates and depth 305; the cuTensorNet two-shot
smoke failed with an internal backend error before returning samples. It is
therefore a recorded resource/viability diagnostic, not scientific sampler
evidence. A separate 10-shot Aer MPS smoke of the frozen 40-qubit spanning
LUCJ QPY (depth 453, 8,315 operations) remained CPU-bound for 626 seconds
without returning counts and was interrupted. That result is preserved in
[`ccsd_seeded_lucj_runtime_diagnostic.json`](../results/qat_phase_b5_2fe2s/local_sampling/ccsd_seeded_lucj_runtime_diagnostic.json)
and likewise is not scientific sampler evidence.

A bounded factorized follow-up then used the same unconverged CCSD `t1/t2`
amplitudes with three compact pair policies: sparse-topology `J8`, ranked `J8`,
and ranked `J16` with two repetitions. The local Qiskit Aer MPS fallback
completed 500 shots for each candidate. Every shot was in the `(15,15)` sector,
but every candidate returned exactly one determinant, the Hartree--Fock
determinant, leaving both `K=100` and `K=500` support-short. Compiled depths
were 47, 66, and 161 with 120, 136, and 352 CX gates, respectively. This is a
support-collapse diagnostic and does not open `LOCAL_CORRELATED_SAMPLER_GATE`.
The runner and raw archive are
[`run_ccsd_factorized_lucj_screen.py`](../scripts/qat_phase_b5/run_ccsd_factorized_lucj_screen.py)
and
[`ccsd_factorized_lucj_screen.json`](../results/qat_phase_b5_2fe2s/local_sampling/ccsd_factorized_lucj_screen.json).

Increasing the factorized LUCJ orbital-rotation budget to 20 was tested as a
bounded follow-up. The 40-qubit Aer MPS run remained CPU-bound for about ten
minutes without returning counts, so it was stopped without claiming samples;
this is preserved in
[`ccsd_factorized_lucj_g20_1k_runtime_diagnostic.json`](../results/qat_phase_b5_2fe2s/local_sampling/ccsd_factorized_lucj_g20_1k_runtime_diagnostic.json).
As a separate local-optimization diagnostic, eight canonical-FCIDUMP-ranked
mixed-spin double-rotation angles were optimized against the exact local
FCIDUMP expectation value. The optimized sparse state had only 31 unique
determinants, was support-short at both `K=100` and `K=500`, and had optimized
energy `-116.08041656238848 Eh`; no public or DMRG determinants were inserted.
The artifact is
[`locally_optimized_double_sparse_g8_5k.json`](../results/qat_phase_b5_2fe2s/local_sampling/locally_optimized_double_sparse_g8_5k.json).
Neither diagnostic opens the local correlated-sampler gate.

A spin-balanced singles-plus-doubles optimizer was then screened with four
orbital-rotation pairs and four mixed-spin doubles. It produced 50 unique
determinants and an optimized energy of `-115.83406444852253 Eh`, with both
`K=100` and `K=500` support-shortfall. An 8+8 continuation became CPU-bound
inside the support-restricted objective and was stopped after the bounded local
time limit without writing samples. Its diagnostic is
[`locally_optimized_singles_doubles_8x8_5k_runtime_diagnostic.json`](../results/qat_phase_b5_2fe2s/local_sampling/locally_optimized_singles_doubles_8x8_5k_runtime_diagnostic.json).
This closes the bounded local-optimization family; no HQC gate is opened.

A utility-directed optimizer was then tested with eight and sixteen diverse
Hamiltonian-ranked mixed-spin double generators. The 8-generator state reached
only 33 determinants and remained support-short. The 16-generator run
optimized the exact top-100 proxy to `-116.22836588845523 Eh` with 122
reachable determinants, but 5,000 sampled shots yielded only 77 unique
determinants. An EN recovery using only those 77 measured anchors reached
`-116.39156606485898 Eh` at `K=2500`, with residual
`1.44318754440731e-13`, 1,305 rank-3-plus determinants, and 2,095 mixed-spin
determinants. This is weaker than the strongest measured-support endpoint
`-116.41541275883344 Eh` and remains 188.433 mHa above the `-116.58 Eh` local
gate. The full provenance is in
[`sampler_utility_optimization_g16_5k.json`](../results/qat_phase_b5_2fe2s/local_sampling/sampler_utility_optimization_g16_5k.json)
and
[`sampler_utility_optimization_g16_recovery_2500.json`](../results/qat_phase_b5_2fe2s/recovery/sampler_utility_optimization_g16_recovery_2500.json).
This utility-objective family is not promoted.
A 20,000-shot confirmation of the same optimized state produced 92 unique
determinants. Recovery from those measured anchors reached
`-116.39192684877905 Eh` at `K=2500`, with residual
`3.046630568885e-13`, an improvement of only 0.361 mHa over the 5,000-shot
confirmation and a remaining 188.073 mHa gap to the local gate. The increase in
shots therefore does not resolve the support bottleneck. The confirmation
artifacts are
[`sampler_utility_optimization_g16_20k.json`](../results/qat_phase_b5_2fe2s/local_sampling/sampler_utility_optimization_g16_20k.json)
and
[`sampler_utility_optimization_g16_20k_recovery_2500.json`](../results/qat_phase_b5_2fe2s/recovery/sampler_utility_optimization_g16_20k_recovery_2500.json).

Direct higher-rank support was tested separately with a diverse triple layer.
Removing duplicate alpha/beta hole-particle identities increased the reachable
support relative to the historical triple screen, but the 16- and 32-generator
families produced only 19–50 unique determinants per 2,000-shot candidate.
All four candidates remained support-short at `K=100` and `K=500`, so no
recovery was eligible. The result is preserved in
[`diverse_triple_sparse_screen.json`](../results/qat_phase_b5_2fe2s/local_sampling/diverse_triple_sparse_screen.json)
and its runner
[`run_diverse_triple_sparse_screen.py`](../scripts/qat_phase_b5/run_diverse_triple_sparse_screen.py).
This closes the direct-triple proposal branch.

A balanced three-stratum measured-only ensemble was also evaluated. It used
equal 5,000-shot prefixes from the frozen primary sampler, the CCSD-seeded
sparse-double sampler, and the utility-optimized sampler, producing 2,083
unique determinants across 15,000 rows. EN recovery from a fixed 99-determinant
anchor reached `-116.3920124970986 Eh` at `K=2500` with residual
`1.441722343017076e-13`, so the mixture did not improve the strongest
single-stratum recovery. The combined archive and report are
[`balanced_sampler_ensemble_recovery.npz`](../results/qat_phase_b5_2fe2s/recovery/balanced_sampler_ensemble_recovery.npz)
and
[`balanced_sampler_ensemble_recovery.json`](../results/qat_phase_b5_2fe2s/recovery/balanced_sampler_ensemble_recovery.json).
This closes the balanced-ensemble branch.

A final zero-HQC measurement-basis rotation diagnostic appended a
spin-balanced orbital-rotation layer to the frozen cross-spin G-J-G scaffold.
The 8/12-edge sweep and a shallow 1/2-edge confirmation all exceeded the
explicit 2,000,000-state sparse bound at 2,125,290 determinants before the
added layer could be applied. No samples, recovery, or energy claim is made.
This closes the rotated-measurement branch as a computationally infeasible
negative diagnostic; the artifacts are
[`rotated_measurement_sparse_screen.json`](../results/qat_phase_b5_2fe2s/local_sampling/rotated_measurement_sparse_screen.json),
[`rotated_measurement_sparse_screen_shallow.json`](../results/qat_phase_b5_2fe2s/local_sampling/rotated_measurement_sparse_screen_shallow.json),
and
[`run_rotated_measurement_sparse_screen.py`](../scripts/qat_phase_b5/run_rotated_measurement_sparse_screen.py).

A repeated non-Gaussian mixed-spin double-excitation screen tested whether one
Trotter pass was the support bottleneck. Repeating eight generators remained at
20 reachable states; expanding to 256 generators reached 1,946 unique
10,000-shot determinants. The best coefficient-weighted `K=500` screen was
`-116.3069929957288 Eh`, while measured-only EN recovery from its 99-anchor
support reached `-116.39582474739487 Eh` at `K=2500`, leaving a 184.175 mHa
gap to the local gate. This branch is negative. The CUDA-Q repeated-double
smoke independently hit the explicit 600-second local runtime bound without an
archive. The main artifacts are
[`repeated_double_sparse_J256_weighted.json`](../results/qat_phase_b5_2fe2s/local_sampling/repeated_double_sparse_J256_weighted.json),
[`repeated_double_sparse_J256_weighted_recovery_2500.json`](../results/qat_phase_b5_2fe2s/recovery/repeated_double_sparse_J256_weighted_recovery_2500.json),
and
[`target_double_excitation_repeated_r2_runtime_diagnostic.json`](../results/qat_phase_b5_2fe2s/local_sampling/target_double_excitation_repeated_r2_runtime_diagnostic.json).

A noncommuting double--Jastrow--double sandwich was also screened around a
bounded generation-2 Givens scaffold. All four 5,000-shot candidates completed
with 1.77--1.81 million exact sparse states; the best `K=500` energy was only
`-116.19250444130799 Eh`. The intervening Jastrow phase did not improve
fixed-budget utility, so this branch remains negative; see
[`double_jastrow_double_sparse_screen.json`](../results/qat_phase_b5_2fe2s/local_sampling/double_jastrow_double_sparse_screen.json).

Spin completeness was first tested with the public natural-orbital FCIDUMP,
not the certified canonical Hamiltonian. The 32-mixed/16-same-per-spin
candidate reached `-116.40411219026453 Eh` at `K=500` with 531 unique
determinants, but that result and its recovery are natural-basis diagnostics,
not canonical QAT evidence. A corrected canonical-FCIDUMP rerun at scales
0.30 and 0.45 reached only `-116.29081938110802 Eh` and
`-116.28865696583362 Eh` at `K=500`, with 629 and 651 unique determinants;
the family is not promoted. The earlier diagnostic artifacts are
[`spin_complete_double_sparse_screen.json`](../results/qat_phase_b5_2fe2s/local_sampling/spin_complete_double_sparse_screen.json),
[`spin_complete_double_M32_S32.json`](../results/qat_phase_b5_2fe2s/local_sampling/spin_complete_double_M32_S32.json),
and
[`spin_complete_double_recovery_2500.json`](../results/qat_phase_b5_2fe2s/recovery/spin_complete_double_recovery_2500.json),
and the corrected canonical rerun is
[`spin_complete_double_canonical_M32_S16_A0p30_A0p45.json`](../results/qat_phase_b5_2fe2s/local_sampling/spin_complete_double_canonical_M32_S16_A0p30_A0p45.json).

The final local sampler diagnostics tested two structurally different paths.
The Hamiltonian excitation walk used signed FCIDUMP couplings to drive
same- and mixed-spin excitation rotations. Its best shallow result was
`-116.40469077437815 Eh` at `K=500`; fixed measured-support EN recovery reached
`-116.3960424187196 Eh` at `K=2500`, leaving a `183.958 mHa` gap to the local
gate. The training-path sampler constructed a schedule from the training half
of the public top-512 support and measured held-out transfer without injecting
held-out determinants. It produced 12/256 held-out hits before layer-scale
optimization and 18/256 afterward, but recovery reached only
`-116.3958201310652 Eh`. Moreover, the optimized exact top-`K=500` proxy was
`-116.22808112377382 Eh`, while the final measured `K=500` utility was only
`-116.1394536343748 Eh`; this is a negative utility-prediction diagnostic.
Neither branch opens the local correlated-sampler gate. The provenance is in
[`hamiltonian_excitation_walk_screen.json`](../results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_excitation_walk_screen.json),
[`hamiltonian_excitation_walk_recovery_2500.json`](../results/qat_phase_b5_2fe2s/recovery/hamiltonian_excitation_walk_recovery_2500.json),
[`training_path_excitation_screen.json`](../results/qat_phase_b5_2fe2s/local_sampling/training_path_excitation_screen.json),
[`training_path_utility_optimization.json`](../results/qat_phase_b5_2fe2s/local_sampling/training_path_utility_optimization.json),
and
[`training_path_excitation_recovery_2500.json`](../results/qat_phase_b5_2fe2s/recovery/training_path_excitation_recovery_2500.json).

The retained M=1000 DMRG scratch was reopened read-only for CSF export. Both a
`1e-4` cutoff/10,000-CSF attempt and a `1e-2` cutoff/5,000-CSF attempt were
CPU-bound for approximately nine and five minutes, respectively, without
writing an archive. The M=1000 state remains an energy-only partial reference;
no coefficient distribution is claimed. This runtime limitation is recorded
in
[`production_m1000_csf_export_runtime_diagnostic.json`](../results/qat_phase_b5_2fe2s/dmrg/production_m1000_csf_export_runtime_diagnostic.json).

The frozen measured anchor was also recovered with a larger coefficient core
of 1,000. EN_TOP_B reached `-116.39786273830678 Eh` at `K=2500` and
`-116.40578366968167 Eh` at `K=5000`, with residual
`1.1967546338832335e-13`. Extending the same run reached
`-116.41298046540783 Eh` at `K=10000`, with residual
`1.4840895304588785e-13`, 7,978 rank-3-plus and 9,083 mixed-spin determinants
after 3,081.7 seconds. It improves the matched core-500 `K=10000` result by
1.863 mHa, but remains 167.020 mHa above the `-116.58 Eh` local gate. This is
a recovery-scaling result, not a QAT crossing; its provenance is in
[`higher_rank_recovery_core1000_10000.json`](../results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_core1000_10000.json).

The recovery implementation was then made incremental without changing the
proposal, scoring, coefficient-core, anchor, or selected-space policy. The
new CSR runner reproduced the established ordered-basis hashes exactly at
`K=5000` and `K=15000`. Its machine-readable results are
[`incremental_higher_rank_recovery_5000.json`](../results/qat_phase_b5_2fe2s/recovery/incremental_higher_rank_recovery_5000.json)
and
[`incremental_higher_rank_recovery_15000.json`](../results/qat_phase_b5_2fe2s/recovery/incremental_higher_rank_recovery_15000.json),
with separate determinant manifests. The measured wall times were 381.0 s and
1,122.4 s, compared with 816.8 s and 4,935.5 s for the prior implementation.
This is a zero-HQC engineering improvement; it does not change the sampler
quality, the local energy endpoint, or the closed execution gate.

The historical implementation was extended to `K=25000` without changing any
scientific input. It reached `-116.4199865975137 Eh` with residual
`4.4072957475207976e-13`, 23,252 mixed-spin and 21,681 rank-3-plus
determinants, in 1,887.9 s, but its sample archive did not reproduce under a
hash-linked rerun and it is not canonical QAT evidence. The ordered
determinant manifest is preserved alongside
[`incremental_higher_rank_recovery_25000.json`](../results/qat_phase_b5_2fe2s/recovery/incremental_higher_rank_recovery_25000.json).

The deterministic Hamiltonian-walk anchors were then extended to `K=50000`
with the unchanged EN coefficient-core-1,000 policy. The certified Rayleigh
energy reached `-116.42770592020366 Eh` with residual
`2.4130149447431825e-13`, exactly 50,000 returned determinants, and a runtime
of `6396.373177953 s`. This improves the same-walk K=25,000 result by
`6.303 mHa` but remains `152.294 mHa` above the `-116.58 Eh` local gate. The
machine-readable result is
[`incremental_hamiltonian_walk_core1000_50000.json`](../results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_50000.json),
with a separately hashed ordered determinant manifest. No emulator or
physical execution is authorized.

The same deterministic-walk recovery was extended to `K=100000` with the
unchanged 563 measured anchors, EN_TOP_B selection, coefficient core 1,000,
and batch size 1,000. It reached `-116.45887534479947 Eh` with residual
`3.0685008552707816e-13`, exactly 100,000 returned determinants after 100
iterations, and a runtime of `13623.275578327 s`. This improves K=50,000 by
`31.169 mHa` but remains `121.125 mHa` above the `-116.58 Eh` local gate, so
the emulator and physical gates remain closed. The result is
[`incremental_hamiltonian_walk_core1000_100000.json`](../results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core1000_100000.json),
with a separately hashed determinant manifest.

A matched broader-anchor recovery then used the 991 measured determinants
from the L2/T=0.5 Hamiltonian-walk candidate. With the same EN_TOP_B,
coefficient-core-1,000 policy, it reached `-116.41189316485921 Eh` at
10,000 determinants with residual `3.26530282337001e-13` in `1448.9 s`.
This is weaker than the established K=10,000 core-1,000 trajectory, so
broader raw support was not promoted as a recovery improvement. Its result
and ordered determinant manifest are
[`incremental_hamiltonian_walk_L2_T0p5_core1000_10000.json`](../results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_L2_T0p5_core1000_10000.json)
and its companion manifest.

The dense geometry-defined cross-spin LUCJ architecture was tested as two
matched 250-shot candidates. The onsite 20-edge, two-layer candidate returned
250/250 particle-valid shots but only 51 unique determinants and was support-
short at both K=100 and K=500. The shifted 20-edge geometry was inconclusive
because it did not return samples within a 900-second local runtime bound.
Both tests used zero HQC and no provider calls; the family is not promoted.
The artifacts are
[`cross_spin_architecture_onsite_j20_s4_250.json`](../results/qat_phase_b5_2fe2s/local_sampling/cross_spin_architecture_onsite_j20_s4_250.json),
[`cross_spin_architecture_shifted_j20_s4_250_runtime_diagnostic.json`](../results/qat_phase_b5_2fe2s/local_sampling/cross_spin_architecture_shifted_j20_s4_250_runtime_diagnostic.json),
and the bounded single-candidate selector in
[`run_cross_spin_architecture_screen.py`](../scripts/qat_phase_b5/run_cross_spin_architecture_screen.py).

A narrow one-layer LUCJ follow-up (`U†–J–U`, eight onsite cross-spin edges,
scale 1.5) returned 250/250 valid shots on direct cuTensorNet but only two
unique determinants, including 249 HF shots. The equivalent Aer MPS attempt
failed its memory preflight before returning counts. This candidate is a
runtime/support negative and was not promoted. Its artifacts are
[`new_correlated_sampler_LUCJ_J8_L1_S1p5_250_direct.json`](../results/qat_phase_b5_2fe2s/local_sampling/new_correlated_sampler_LUCJ_J8_L1_S1p5_250_direct.json),
[`new_correlated_sampler_LUCJ_J8_L1_S1p5_250_direct.npz`](../results/qat_phase_b5_2fe2s/local_sampling/new_correlated_sampler_LUCJ_J8_L1_S1p5_250_direct.npz),
and
[`new_correlated_sampler_LUCJ_J8_L1_S1p5_250_aer_runtime_diagnostic.json`](../results/qat_phase_b5_2fe2s/local_sampling/new_correlated_sampler_LUCJ_J8_L1_S1p5_250_aer_runtime_diagnostic.json).

A one-layer `G–J–G` follow-up with 20 onsite cross-spin edges and scale 4 was
then screened at 250 and 2,000 shots. The 2,000-shot confirmation was fully
sector-valid and returned 575 unique determinants, 110 proxy target hits,
0.5628871764637463 target coefficient-mass coverage, and
`-116.29087658956095 Eh` at `K=500`. It was slightly weaker than the existing
J8/L1 control (`-116.29541020609098 Eh` at the same budget), so the larger
edge count was not promoted. The candidate has 20 cross-spin phase
interactions and 96 logical two-qubit interactions. Its artifacts are
[`cross_spin_j20_L1_S4_250.json`](../results/qat_phase_b5_2fe2s/local_sampling/cross_spin_j20_L1_S4_250.json)
and
[`cross_spin_j20_L1_S4_2000.json`](../results/qat_phase_b5_2fe2s/local_sampling/cross_spin_j20_L1_S4_2000.json).

As a recovery-scalability check, the established 563-anchor
Hamiltonian-walk sample was passed to the same incremental EN_TOP_B runner
with coefficient core 2,000 and a `K=10,000` target. The run remained
CPU-bound for the explicit 1,800-second local bound and wrote no certified
energy or determinant manifest. It is preserved only as
[`incremental_hamiltonian_walk_core2000_10000_runtime_diagnostic.json`](../results/qat_phase_b5_2fe2s/recovery/incremental_hamiltonian_walk_core2000_10000_runtime_diagnostic.json);
no scientific energy claim is made.

The matched combined-spin `G–J–G` `J16/L1` scale-4 candidate was then
screened at 2,000 shots. All shots were particle-sector valid; the archive
contained 539 unique determinants and reached `-116.29419553939326 Eh` at
`K=500`, compared with `-116.29541020609098 Eh` for the existing J8/L1
control. Its 32 Jastrow phase interactions comprise 16 cross-spin and 16
same-spin terms, for 108 logical two-qubit interactions. The candidate is
not promoted. Its archive is
[`combined_j16_L1_S4_2000.json`](../results/qat_phase_b5_2fe2s/local_sampling/combined_j16_L1_S4_2000.json).

The natural-basis angle continuation at scale 0.45 remains archived as a
diagnostic only; it was not a canonical QAT experiment and was not passed to
recovery. The canonical rerun above is the authoritative spin-complete result.

A reproducibility pilot then tested four one-layer randomized-order/jitter
walk candidates at 1,000 shots using only canonical FCIDUMP couplings. The
best `K=100` energy was `-116.10067811965179 Eh` with 238 unique valid
determinants; the largest support was 327 determinants, and all four
candidates were `K=500` support-short. The pilot used zero HQC and no
provider calls, confirmed the negative family diagnosis, and was not
expanded. Its artifacts are
[`stochastic_hamiltonian_walk_pilot_20260815.json`](../results/qat_phase_b5_2fe2s/local_sampling/stochastic_hamiltonian_walk_pilot_20260815.json)
and
[`stochastic_hamiltonian_walk_pilot_20260815.npz`](../results/qat_phase_b5_2fe2s/local_sampling/stochastic_hamiltonian_walk_pilot_20260815.npz).

A bounded held-out covariance-driven adaptive Jastrow follow-up tested four
prospective cross-spin angle patterns with 150 design shots and independent
1,000-shot confirmations for two selected candidates. The best confirmation
produced 366 unique valid determinants and `-116.24000610082119 Eh` at `K=100`
and was `K=500` support-short; the second produced 370 unique determinants and
`-116.22703257470397 Eh` and was also support-short at `K=500`. This family is
a negative zero-HQC diagnostic, not a QAT candidate. Its machine-readable
result is [`adaptive_jastrow_followup_20260815.json`](../results/qat_phase_b5_2fe2s/local_sampling/adaptive_jastrow_followup_20260815.json).

Two additional zero-HQC sampler diagnostics are closed as negative. The
density-assisted hopping layer reached 430 unique determinants at 20,000
shots but remained `K=500` support-short. Direct rank-4 double-pair transfer,
its factorized pair-rotation control, and a Hamiltonian-ranked variant reached
at most 48 unique determinants at 1,000 shots. These tests used canonical
FCIDUMP-derived angles and did not inject Dice, Davidson, or DMRG determinants
into the measured proposal space.

The heterogeneous G-J-G follow-up retained the same generation-2 rotation
budget where feasible but reordered, blocked, or angle-rolled the second
Givens layer. It used the spatial covariance diagnostic only to rank explicit
alpha-beta Jastrow edges. The full 38-pair variants hit the 2,000,000-state
sparse bound. The reduced eight-pair scale-2, 5,000-shot confirmation reached
704--805 unique determinants and at best `-116.2252363481581 Eh` at `K=500`.
This is a negative architecture/resource diagnostic, not a QAT candidate.

Changing the beta-layer angles by factors `1.5` and `0.5` was also screened
at 5,000 shots; it reached only 320--329 unique determinants and remained
support-short at `K=500`. Spin-asymmetric scheduling is therefore not
promoted.

The coefficient-core-1,000 continuation at `K=15000` completed at
`-116.41699031674086 Eh` with residual `5.189193469473973e-13` in 1,813.7 s.
It improves the core-500 `K=15000` endpoint by 1.578 mHa, but remains far
above the local gate and is slower than the core-500 trajectory. Its ordered
determinant manifest is preserved in
[`incremental_higher_rank_recovery_core1000_15000_determinants.json`](../results/qat_phase_b5_2fe2s/recovery/incremental_higher_rank_recovery_core1000_15000_determinants.json).

The earlier attempted core-1,000 continuation to `K=15000` was stopped at a
90-minute zero-HQC local bound without writing an archive. It remains recorded
only as a runtime diagnostic; it is distinct from the completed incremental
run above. The diagnostic is preserved in
[`higher_rank_recovery_runtime_diagnostics.json`](../results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_runtime_diagnostics.json).

### Held-out guided-support graph follow-up

The imported 512-determinant support was split by a deterministic hash of each
alpha/beta determinant, rather than by CSV row order, so coefficient sorting
could not leak into the design/validation split. The design split carried
0.8750954084925447 of the support coefficient weight and the held-out split
carried 0.12490459150745559. The resulting covariance graph was used only to
choose Jastrow edges; no public determinant was appended to a measured
proposal or recovery basis.

The completed 1,000-shot screens were all zero-HQC and particle-sector-valid:
J8/L2/scale=4 produced 63 unique determinants and 0.7434220002325532 guided
support weight; J16/L2/scale=4 produced 44 and 0.7090162260901177; J8 at
scales 0.5 and 2.0 produced 16/0.6838694000269002 and
53/0.6937907892999041; covariance-weighted angles produced
34/0.7182868734936794. Every run remained support-short at K=100. The
complete graph, raw sample archives, and screen manifests are indexed in
RESULTS_INDEX.md. A larger measured-support recovery attempt was stopped
after 276 seconds before any result was written because the first
selected-CI expansion remained CPU-bound; that runtime limitation is preserved
separately and is not treated as a negative energy result.

### Measured-support recovery and architecture diagnostics

The measured-only `K=500` recovery-order screen compared the frozen frequency
ordering with deterministic excitation-rank and spin-sector round-robin
orderings. Frequency ordering remained best at `-116.30948786955302 Eh`;
the rank-balanced and spin-balanced orderings reached `-116.26999410730636 Eh`
and `-116.307138005506 Eh`, respectively. This indicates that the recovery
ordering itself is not the dominant missing-support problem.

A bounded one-iteration EN selected-CI expansion from a 99-determinant measured
anchor, with a reduced coefficient core of 20, returned a 500-determinant basis
at `-116.35539948697607 Eh` with residual `4.815588232908657e-14`. It is below
the prior recovery-axis best and is therefore a diagnostic, not a new primary
result. A geometry-defined 20-edge cross-spin Jastrow screen was stopped at a
300-second local runtime before any sample was returned; it consumed zero HQC
and is recorded only as a simulator-cost limitation.

The recovery implementation was then corrected to bound the sparse Lanczos
subspace and to certify the returned selected space with an explicit Rayleigh
quotient and residual. From the 99-determinant measured anchor, four EN
iterations reached `-116.38962690304429 Eh` at 2,099 determinants, and eight
iterations reached `-116.398650660827 Eh` at 4,099 determinants with residual
`1.3167212429163494e-13 Eh`. A bounded one-iteration run from all 1,709 unique
measured determinants reached `-116.37245741215915 Eh`, demonstrating that
more raw measured support can dilute the useful seed. The attempted full
5,000-determinant comparison was stopped during initial sparse-matrix
construction and is preserved as a runtime diagnostic.

### Expanded partial-MPS and measured-anchor follow-ups

The partial SU(2)-MPS archive was expanded coherently into Sz determinants as
a diagnostic only. The Clebsch–Gordan expansion preserved
`0.9913991935979412` of the determinant probability weight across
12,581,555 unique determinants, but the source MPS is non-converged and the
occupation validation error was `0.005666494341422412`. It is therefore not a
reference state and contributes no determinants to quantum recovery. A
probability-weighted spin graph derived from this expansion was used only to
choose sampler edges. The completed CUDA-Q MPS J8 graph candidate produced 259
unique valid determinants and reached `-116.23501765254633 Eh` at `K=100`,
with 237 mixed-spin determinants. This is a negative sampler ablation.
The bounded `g_j_g` scale checks at `0.25` and `2.0` reached
`-116.23195093825761 Eh` and `-116.22778012720282 Eh`, respectively, and
remained support-short at `K=500`. The canonical LUCJ ordering on the same
J8 graph was also rerun at the strongest tested scale (`L2`, scale 4) with
2,000 shots. It produced 220 unique determinants, 66 target-proxy hits, 140
mixed-spin shots, and only `-116.23068846459105 Eh` at `K=100`; it remained
support-short at `K=500`. The hash-linked artifact is
[`canonical_lucj_order_j8_L2_S4_2k.json`](../results/qat_phase_b5_2fe2s/local_sampling/canonical_lucj_order_j8_L2_S4_2k.json).
The scale-1 `g_j_g` point remains the best of this axis, but the complete
angle/ordering screen is negative. Increasing the graph to J16 and J24 at
scale 1.0 gave `-116.23803361302143 Eh` and `-116.23084616338173 Eh` at
K=100, with 183 and 138 unique determinants respectively; both were still
support-short at K=500. The J16 point is the best K100 result in this bounded
density screen, but the shrinking support makes it unsuitable for promotion.

Because the export carries an internal Fiedler ordering, a separate mapping
diagnostic compared the sampled strings before and after the recorded
site-to-canonical permutation. The canonical-order mapped result reached only
`-115.1570342082545 Eh` at `K=500`; the better raw internal-order value is not a
valid comparison to the canonical FCIDUMP Hamiltonian. This closes the
ordering concern without promoting the partial DMRG export to a recovery source.

The measured-only anchor sweep tested whether more of the frozen measured
archive improved a fixed `K=2500` recovery. With coefficient core 99, the
energies were `-116.38962690304429 Eh` for the 99-anchor,
`-116.38886356615593 Eh` for the 500-anchor,
`-116.38660958798525 Eh` for the 1,000-anchor, and
`-116.38048264373879 Eh` for the full 1,709-anchor. Broader measured anchors
therefore weakened this fixed-budget trajectory. The matched HCI_TOP_B
core-500 recovery reached `-116.38198929483468 Eh` at `K=2500`, below the EN
core-500 result. The larger core-500 anchor sweep was stopped before writing a
result after approximately 30 minutes and is recorded only as a runtime
diagnostic. The direct cuTensorNet graph screen and the dense 20-edge
cross-spin screen likewise returned no archive within their local runtime
limits.

### Two-stratum sampler-ensemble ablation

To test whether the broad covariance sampler and the held-out guided-support
sampler were complementary after recovery, their immutable measured archives
were combined prospectively and ranked with the same frequency/first-seen
rule. The union contained 1,713 unique valid determinants. The shared EN
recovery reached `-116.37919522804992 Eh` at a 2,500-determinant budget,
compared with `-116.38048264373879 Eh` for the covariance-only control: the
ensemble was `1.287 mHa` weaker.

The stricter matched comparison used the same 99-determinant measured anchor,
500-determinant batches, coefficient core 99, and eight recovery iterations as
the certified single-stratum endpoint. The ensemble reached
`-116.39614431688385 Eh` at 4,099 returned determinants, with an independently
replayed Rayleigh residual of `1.63865655363965e-13`, whereas the covariance-only
baseline reached `-116.398650660827 Eh`. The added guided stratum therefore
did not improve the fixed-budget recovery trajectory and is recorded as a
negative ablation, not as QAT-ready evidence. Raw source hashes and zero-HQC
accounting are preserved in [`sampler_ensemble_recovery_anchor99_5000.json`](../results/qat_phase_b5_2fe2s/recovery/sampler_ensemble_recovery_anchor99_5000.json).

As a separate initialization diagnostic, an active-space MP2 t2
double-factorization was restricted to the held-out cross-spin graph. The
principled LUCJ screen was support-short at K=100, and the corresponding MP2
phases on the fixed generation-2 Givens scaffold produced only two unique
determinants. Neither direction opens the local gate.

### Production-MPS extraction and adaptive-angle runtime diagnostics

The completed production block2 M=1000 MPS was reopened in a separate output
directory so the original scratch state remained untouched. The first export
raised a block2 assertion in the SU(2) one-RDM path. The extractor was repaired
to record optional observable failures and to support `--skip-observables`, but
the optional-RDM retry exceeded 17 minutes and the CSF-only retry exceeded a
15-minute local bound without writing an archive. Consequently, no production
M=1000 coefficient or RDM artifact is claimed; the existing partial-MPS
diagnostics remain the authoritative correlation source. The attempt ledger is
preserved in
[`production_m1000_extraction_runtime_diagnostic.json`](../results/qat_phase_b5_2fe2s/dmrg/production_m1000_extraction_runtime_diagnostic.json).

A new adaptive cross-spin Jastrow runner was implemented using only the
held-out covariance graph. It freezes the edge set, screens a prospectively
seeded angle family on design shots, and reserves independent confirmation
shots; it never injects public, DMRG, or measured determinants. Its two-
candidate direct-MPS smoke remained CPU-bound for approximately 15 minutes
without a completed sample archive. This is a simulator runtime diagnostic,
not a sampler result, and it does not change `LOCAL_SAMPLER_WEAK` or open any
HQC gate. See
[`adaptive_jastrow_runtime_diagnostic.json`](../results/qat_phase_b5_2fe2s/local_sampling/adaptive_jastrow_runtime_diagnostic.json)
and the runner
[`run_adaptive_jastrow_screen.py`](../scripts/qat_phase_b5/run_adaptive_jastrow_screen.py).

A separate one-candidate CUDA-Q cuTensorNet smoke failed before sampling with
`CUTENSORNET_STATUS_INSUFFICIENT_WORKSPACE` and then a segmentation fault. It
is preserved as a runtime diagnostic with zero HQC and no scientific result in
[`adaptive_jastrow_tensornet_runtime_diagnostic.json`](../results/qat_phase_b5_2fe2s/local_sampling/adaptive_jastrow_tensornet_runtime_diagnostic.json).
### Dice export and full-reference-guided screens

The B5 Dice checkpoint was successfully reopened in a separate native-WSL
directory and exported without changing the original checkpoint. The parser
verified the exact `(15,15)` particle sector, 20 spatial orbitals, 1,573,366
records, nonincreasing absolute-coefficient order, and coefficient norm
squared `1.000000000000026`. The full export is retained for reference
analysis and prospective generator design; it is never appended to a sampled
recovery basis.

Three zero-HQC Dice-guided diagnostics were then completed. The HF-path screen
used 5,000 alternating ranked design/held-out rows and eight candidates; its
best candidate produced 187 unique determinants and zero held-out hits. The
direct transition-edge screen used 2,000 design and 2,000 held-out rows and
four candidates; its best produced 120 unique determinants and zero held-out
hits. Both were support-short at `K=500`. A Dice weighted occupation-covariance
graph was also generated, but its four-candidate CUDA-Q MPS screen reached the
900-second local runtime bound without writing samples. These results are
recorded as negative or runtime diagnostics and do not open the local gate.

The Dice path screen was then extended to larger angles. At scale `0.15`, the
best `G128/L2` candidate produced 377 unique measured determinants and one
held-out hit, leaving the `K=500` recovery support-short; scale `0.20` exceeded
the explicit two-million-state bound. A separate exact-sparse Dice covariance
G-J-G continuation tested 12 candidates, but every candidate exceeded that
same state bound before sampling. These are bounded zero-HQC diagnostics, not
energy or recovery results, and the `LOCAL_CORRELATED_SAMPLER_GATE` remains
closed.

### Complete Dice transition and fitted-angle follow-up

The earlier Dice path decomposition was followed by a complete transition
graph: every admissible mixed-spin and same-spin double transition from each
training determinant contributed to the scored generator pool. The best
mixed-only screen produced 307 unique determinants and one held-out hit. The
all-spin `G64/L1/0.30` screen produced 853 unique determinants and a K=500
energy of `-116.2079116683 Eh`; its `G64/L2/0.15` continuation produced 896
unique determinants and `-116.2079118632 Eh`. Both had zero held-out hits.

Wrapping the same graph in four- and eight-edge prefixes of the frozen
generation-2 Givens scaffold produced about 925 unique determinants but no
better K=500 energy. The full 38-edge wrapper exceeded the explicit
two-million-state bound. Measured-only EN recovery from the best Dice archive
reached `-116.3919827980 Eh` at K=2500, while a measured union with the
strongest existing sampler reached `-116.3911245675 Eh`; neither improves the
certified `-116.4154127588 Eh` endpoint.

Finally, Powell fitting of transition angles against the Dice training
coefficients was tested with alternating held-out validation. Double-only and
four-edge cases had essentially zero training overlap and only 3--30 sampled
determinants; the full one-sided 38-edge fit exceeded a 60-second per-candidate
bound. These results close this particular Dice-transition design family as a
negative zero-HQC diagnostic. They do not authorize emulator or physical
execution.

### Dice CSV bit-convention audit and corrected screens

An integrity audit found that the Dice top-10,000 CSV readers had reversed the
characters of strings emitted by `format(mask, '020b')`. The correct decoder is
`int(bits, 2)`, which recovers the repository convention in which orbital 0 is
the least-significant bit. For the first CSV row, this changes the decoded
alpha mask from `0xeffe8` (legacy reversed reader, HF rank 4) to `0x17ff7`
(correct reader, HF rank 1). This correction applies only to Dice CSV readers;
the separately documented public Davidson and natural-orbital CSV readers were
not changed. Pre-audit Dice-derived artifacts remain immutable historical
diagnostics and are not promoted as current evidence.

All bounded Dice screens were rerun locally with the corrected convention. The
corrected target-activity, Jastrow-overlap, complete-transition, training-path,
reference-edge, sparse-correlated, conditional-hopping, and optimized-transition
artifacts are listed in the [bit-convention audit](../results/qat_phase_b5_2fe2s/validation/dice_bit_convention_audit.json).
The strongest corrected path screen produced 564 unique determinants at
scale 0.20 but remained `K=500` support-short. Its measured-only `K=5000`
recovery reached `-116.41886630099515 Eh`, below the prior canonical
`-116.42884505015698 Eh` recovery and far above the `-116.58 Eh` local gate.
The corrected evidence therefore fixes provenance and arithmetic without
changing the scientific disposition: `LOCAL_SAMPLER_WEAK`, zero new HQC, and
no emulator or physical authorization.

22. **Any local candidate reached -116.55:** No.
23. **Any local candidate reached -116.58:** No.
24. **Any local candidate reached -116.60:** No.
25. **Classical controls:** ASCI, HF-coupling, diagonal-connected, uniform, and existing matched classical continuation controls.
26. **Did existing emulator samples help:** They remain frozen historical evidence only; no B5 emulator sample was used to train the new sampler or authorize execution.
27. **New emulator jobs:** No.
28. **Number of new emulator jobs:** `0`.
29. **New emulator HQC:** `0`.
30. **Emulator recovery near/cross QAT:** Not tested in B5; the local gate was not opened.
31. **Physical device selected:** The frozen prior physical-transfer stratum used H2-1. B5 did not select or submit a new physical job.
32. **Why H2-1:** It was the active, previously validated transfer path while Helios was operationally unavailable/busy; H2 and Helios evidence remain separate strata.
33. **Physical jobs in the frozen primary stratum:** Five analyzed H2 streams: one 25-shot and four 50-shot primary/confirmation streams; separate smoke and HF-control jobs are not pooled with the primary result.
34. **Shots each:** 25, 50, 50, 50, and 50 for the five primary streams.
35. **HQC each:** The 50-shot H2 primary jobs record approximately `19.93 HQC` each; exact per-job ledger values remain in the frozen physical ledger.
36. **Physical determinants that mattered:** Across the five streams, 14 unique top-1,000 proxy targets were observed: 13 rank-1 and one rank-2; no rank-3, rank-4, or mixed-spin target was observed.
37. **Best physical-seeded variational energy:** `-116.3585710099624 Eh` (`H2_v2_25_quantum_r5`).
38. **Beat live HI-VQE:** No.
39. **Beat live HCI:** No.
40. **Beat Davidson reference:** No; the Davidson number is lower than both the live HI-VQE and HCI entries and is not locally reproduced.
41. **Independent energy replay:** Existing fixed-subspace results include independent Hamiltonian/residual checks; no B5 final QAT energy certificate exists because no crossing result exists.
42. **Residual:** No final B5 QAT residual. Individual exact-joint recovery rows record residuals in [the recovery audit](../results/qat_phase_b5_2fe2s/recovery/frozen_recovery_audit.json).
43. **Quantum component materially involved:** Not established. The historical H2 confirmation set contains one positive confirmatory row, but the aggregate evidence and B5 controls do not establish a quantum-specific causal contribution.
44. **Does matched classical recovery also cross:** No QAT crossing was obtained by the frozen matched controls or quantum-seeded recovery.
45. **Evidence for quantum-seed acceleration:** Candidate-specific fixed-budget utility existed in earlier analyses, but there is no QAT-target crossing or independently certified acceleration at the QAT scale.
46. **Is quantum advantage warranted:** No. The defensible wording is candidate-specific quantum-seeded determinant discovery with unresolved design attribution.
47. **QAT submission ready:** No.
48. **Exact issue body to submit:** None should be submitted now. The required stopping state is `QAT_SUBMISSION_READY_FOR_HUMAN_REVIEW` only after a certified energy beats the refreshed live target; this condition is not met.
49. **Strongest defensible publication claim:** “A reproducible fixed-budget BUDGET-SQD workflow generated useful determinant support on a frozen shallow circuit and showed candidate-specific fixed-budget utility on matched H2-1 evidence, while correlated-support limitations, QAT-target crossing, and chemistry-design attribution remain unresolved.”
50. **Exact next action:** Keep execution at zero HQC; retain the basis-validated canonical G8/D32 recovery as the numerical baseline and do not promote the negative LUCJ-ordering, J-scale, graph-size, Hamiltonian-ranked sparse-double, DMRG-informed, density-assisted-hopping, rank-4 pair-transfer, heterogeneous G-J-G, or two-stratum ensemble screens. The Dice CSV bit convention is now corrected and audited, but the corrected high-angle Dice path is still support-short and its K=5,000 recovery is weaker than the canonical baseline. The next priority is a materially better prospective correlated sampler or a demonstrably faster recovery method, not routine HQC execution. Do not request emulator costing or submit a physical job until the local gate is met.

## Current B5 gate

The package validator passes integrity but reports `execution_authorized=false`.
The correlated unit tests pass (`11 passed` in the WSL scientific environment).
The 36-candidate design grid and
the frozen recovery audit are complete. CPU Aer MPS was memory-limited, but the
validated local CUDA-Q cuTensorNet route completed the corrected four-candidate
screen and a 10,000-shot best-candidate recovery with zero provider calls. The
pre-fix screen artifact is not scientific evidence because its CUDA-Q bit-order
decoder was reversed; the corrected artifacts are
[the four-candidate screen](../results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_local_screen.json)
and [the 10,000-shot recovery](../results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_best_10k.json).
The backend diagnosis and bounded attempts remain in
[the runtime diagnostic](../results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_runtime_diagnostic.json).
The structured recovery rows are included in the generated recovery table and
the updated recovery/comparison figures. The best recovery-axis result remains
zero-HQC local evidence and does not authorize emulator or physical execution.

The previously recorded manifest-enabled continuation reached
`-116.4199865975137 Eh` at `K=25000`, but its historical sample archive does
not reproduce under the hash-linked rerun and its basis provenance is therefore
not sufficient for canonical QAT evidence. The deterministic-walk
`-116.45887534479947 Eh` endpoint has the same problem: its samples came from
the public natural-orbital FCIDUMP while recovery used the canonical Hamiltonian.
The strongest basis-validated canonical endpoint is now the G8/D32 recovery
at `-116.42138990799783 Eh` and `K=25000`; the earlier `K=5000` result
remains a valid lower-budget canonical baseline.

No emulator or physical execution is authorized from this state.

## Latest zero-HQC diagnostics

The partial DMRG mapping branch is now explicitly closed as weak. Four
site-to-canonical permutations were checked against the canonical FCIDUMP; the
best K=500 result was `-115.44118008479111 Eh`, from the reverse-recorded
permutation. The raw internal-order and alternative mappings are not promoted
to quantum proposals or production recovery inputs. The audit is recorded in
[the mapping permutation audit](../results/qat_phase_b5_2fe2s/dmrg/dmrg_mapping_permutation_audit.json).

A prospective Fiedler-ordered G-J-G screen then combined the DMRG-derived
held-out cross-spin graph with a 38-interaction Fiedler Givens scaffold. The
J8, J16, and J24 candidates each used 1,000 local Aer MPS shots and returned
100% particle-sector validity, but only 27, 28, and 30 unique valid
determinants, respectively. All three were support-short at both K=100 and
K=500, so this family is closed as a negative sampler diagnostic. The result
and raw archive are [here](../results/qat_phase_b5_2fe2s/local_sampling/fiedler_gjg_screen.json)
and [here](../results/qat_phase_b5_2fe2s/local_sampling/fiedler_gjg_screen.npz).
Both diagnostics used zero HQC and made zero provider calls; the local gate
therefore remains closed.

The recovery policy was then changed without changing the frozen quantum
support. ASCI-style top-B selection improved the canonical G8/D32 endpoint at
K=5,000 to `-116.40511187360535 Eh`, but its K=25,000 result was
`-116.42121935181157 Eh`, slightly weaker than EN_TOP_B at
`-116.42138990799783 Eh`. The alternative recovery policy therefore does not
open the local gate; both artifacts are recorded in the global evidence index.

A matched HCI_TOP_B recovery was then run on the same canonical G8/D32
measured archive, with 500 measured anchors, coefficient core 1,000, batch
size 1,000, and target `K=5,000`. It reached
`-116.39654435481722 Eh` with residual `1.4356606915000652e-13` in
`906.0399596000207 s`. This is weaker than both the matched ASCI K=5,000
result and the verified EN K=25,000 endpoint. The result closes the bounded
HCI/ASCI/EN recovery-policy comparison without opening the local gate. The
hash-linked artifact is
[`canonical_g8_d32_recovery_hci_core1000_5000.json`](../results/qat_phase_b5_2fe2s/recovery/canonical_g8_d32_recovery_hci_core1000_5000.json);
its ordered determinant manifest is recorded alongside it. No HQC or provider
calls were used.

### Target-activity-selected second Gaussian layer

Because the earlier target-guided Jastrow screen retained an arbitrary prefix
of the generation-2 Gaussian layer, a compact canonical G-J-G diagnostic
ranked the second-layer edges by Dice training-half coefficient-weighted
occupation-transition activity. The frozen first layer and held-out-stable
cross-spin Jastrow graph were retained; held-out Dice rows were validation-only
and measured samples alone defined the recovery input. Four candidates (J8/J16
with eight or sixteen selected second-layer Givens interactions) completed at
1,000 shots. They returned 47--74 unique valid determinants, zero held-out
target hits, and K=500 support shortfall. The largest exact sparse state had
19,200 determinants, so the negative result is not a state-limit artifact.
Reordering the second Gaussian layer does not rescue the missing correlated
support. The artifact is
[`dice_target_gjg_screen.json`](../results/qat_phase_b5_2fe2s/local_sampling/dice_target_gjg_screen.json),
with raw samples in the companion NPZ archive; no HQC or provider calls were
used.

A bounded Powell optimization then optimized the eight selected second-layer
Givens angles against the exact canonical fixed-`K=100` probability-ranked
subspace energy. The proxy improved from `-116.2165487557272 Eh` to
`-116.22472505954474 Eh` after 227 objective evaluations. However, the
5,000-shot measured support contracted from 95 to 44 unique determinants, and
both initial and optimized states had zero held-out target hits. The apparent
fixed-`K` proxy improvement therefore did not transfer to sampled support or
held-out target coverage. This negative optimization audit is preserved in
[`dice_target_gjg_utility_optimization.json`](../results/qat_phase_b5_2fe2s/local_sampling/dice_target_gjg_utility_optimization.json).

Finally, a target-guided G-J-G diagnostic fitted only sparse cross-spin
Jastrow angles on 5,000 Dice training rows and evaluated transfer on 5,000
held-out rows. With 16 leading generation-2 Givens interactions, the J8 and
J16 initial/optimized candidates returned 114, 99, 101, and 101 unique valid
determinants from 2,000 shots. All four had zero held-out target hits and
K=500 support shortfall. The training-overlap objective remained essentially
zero overlap, so this target-guided path is closed as a negative reachability
diagnostic. Its [machine-readable artifact](../results/qat_phase_b5_2fe2s/local_sampling/dice_guided_jastrow_overlap_screen_v3.json)
and [raw archive](../results/qat_phase_b5_2fe2s/local_sampling/dice_guided_jastrow_overlap_screen_v3.npz)
are preserved; no HQC or provider calls were used.

The same target-guided objective was preflighted with all 38 frozen
generation-2 Givens interactions. The exact sparse state exceeded the explicit
500,000-state bound at 665,334 states before sampling, for both the initial
and optimized J8 rows. This is recorded as a runtime/state-limit diagnostic,
not as support or energy evidence, in the [G38 preflight artifact](../results/qat_phase_b5_2fe2s/local_sampling/dice_guided_jastrow_overlap_g38_preflight.json).

The target-activity ordering was then tested with the complete frozen
generation-2 first layer rather than the compact 16-interaction scaffold.
The G1=38, G2=8, J8 exact-sparse preflight reached 2,125,290 states against
the explicit 2,000,000-state bound before sampling. It is therefore a
zero-HQC runtime/state-limit diagnostic only: it supplies no measured
support, energy, or recovery evidence and does not open the local gate. The
machine-readable record and empty raw-sample archive are preserved in the
[full-G1 preflight artifact](../results/qat_phase_b5_2fe2s/local_sampling/dice_target_gjg_fullg1_preflight.json)
and [archive](../results/qat_phase_b5_2fe2s/local_sampling/dice_target_gjg_fullg1_preflight.npz).

### Canonical measured-support recovery continuation

The frozen canonical G8/D32 sample archive was continued without changing
the 500 measured anchors, Hamiltonian, or recovery policy. `EN_TOP_B` with
coefficient core 1,000, batch size 1,000, and 50 iterations returned exactly
50,000 determinants at `-116.42884505015698 Eh`, with residual
`2.1642163849531263e-13`. This improves the K=25,000 endpoint by 7.455 mHa,
but remains 151.155 mHa above the `-116.58 Eh` local sampler gate. The
measured wall time was 7,752.2103169000475 s. The [recovery artifact](../results/qat_phase_b5_2fe2s/recovery/canonical_g8_d32_incremental_core1000_50000.json)
and its exact [50,000-determinant manifest](../results/qat_phase_b5_2fe2s/recovery/canonical_g8_d32_incremental_core1000_50000_determinants.json)
are hash-linked and use zero HQC and zero provider calls. This is a stronger
recovery baseline, not a gate-opening result.
