# BUDGET-SQD `[2Fe-2S]` final QAT campaign report

Date: 2026-08-13
Branch: `main`
Hamiltonian: `2fe_2s_30e_20o`
Disposition: `2FE2S_QAT_PATH_VALID_HQC_EXTENSION_REQUIRED`

This report is a fail-closed scientific closeout of the current authorized
campaign. It records what is established, what is not established, and the
exact extension required before another emulator or physical submission. No
new provider call was made for this report or for the B4 sampler redesigns.

## Executive result

The exact Tracker Hamiltonian and its RHF representation are validated, Dice
SHCI was built and exercised under WSL2, and the frozen physical and emulator
evidence was reanalysed. No quantum-assisted variational energy crossed the
current live QAT quantum record. The strongest historical physical-seeded
SCI result is `-116.3585710099624 Eh`, while the live HI-VQE entry is
`-116.6046821 Eh` and the live HCI reference is `-116.605425 Eh`.

The best hardware-realistic local sampler reached `-116.31921386990427 Eh` at
`K=500`. Cross-spin designs recovered the missing determinant class but were
either support-short or too deep, and multi-reference initialization did not
improve the HF baseline. The present evidence therefore does not justify an
emulator or physical job. The next valid step is a method extension requiring
a more expressive correlated sampler and a separately authorized resource
envelope.

## 1. Target and references

1. The live QAT quantum target is the HI-VQE entry for `2fe_2s_30e_20o`:
   `-116.6046821 Eh`.
2. The strongest live classical reference is the HCI entry:
   `-116.605425 Eh`.
3. The live snapshot is
   `results/qat_phase_b4_2fe2s/tracker_live_snapshot.json`, retrieved on
   2026-08-13. The canonical FCIDUMP hash is
   `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`.
4. The snapshot contains the two current `[2Fe-2S]` entries and is not a
   submission certificate; a future submission must refresh it again.

## 2. Classical production backend

5. Dice/SHCI was built under WSL2/Linux from upstream commit
   `f0f0850de73f2f02953ff6552315889d47255b6f`. Compiler, MPI, Eigen, Boost,
   binary, and FCIDUMP hashes are recorded in
   `results/qat_phase_b4_2fe2s/backend_manifest.json`.
6. The production Dice extension reached `1,573,366` variational
   determinants at `-116.5277641139 Eh`, which is `77.6608861 mHa` above
   live HCI and `76.9179861 mHa` above live HI-VQE. The next threshold was
   stopped by the local memory boundary.
7. The independent PySCF selected-CI calibration reached
   `-116.4049140571 Eh` at `51,984` determinants, and the cross-backend replay
   agreed within `1.68e-9 Eh`. The internal exact fixed-subspace residuals
   are below `4e-13` in the audited endpoints.
8. The mature backend is therefore usable for calibration and variational
   replay, but the available local classical envelope did not reach the live
   HCI target.

## 3. Historical quantum seeds and SCI recovery

9. All five frozen H2 physical datasets were analysed independently:
   `H2_v2_25`, `H2_v2_50`, `H2_v3_confirm_01`, `H2_v3_confirm_02`, and
   `H2_v3_confirm_03`.
10. No historical stream crossed the live QAT target. The best quantum-seeded
    row was `H2_v2_25_quantum_r5` at `-116.3585710099624 Eh`, with a
    `246.853990 mHa` gap to HCI. The completed audit is
    `results/qat_phase_b4_2fe2s/physical_seeded_sci_k2000.json`.
11. The ten-iteration audit produced `K=501` for HF and `K=506` for seeded
    streams. A longer single-stream retry reached a local resource boundary
    after approximately 93 minutes and is recorded as an aborted diagnostic;
    it did not produce a hidden result.
12. The earlier zero-HQC restart gives the stronger matched classical
    calibration endpoint `-116.39993461206049 Eh`, still above both live
    targets. Quantum seeds improve some early fixed spaces, but no matched
    quantum-seed resource acceleration or target crossing is established.
13. The minimum determinant count, candidate budget, and iteration count at
    which a quantum-assisted QAT crossing occurs are therefore **not
    observed**.

## 4. Determinant support diagnosis

14. The independent target manifold is the top 1,000 non-HF determinants from
    an independent PySCF selected-CI state. Its composition is 50 rank-1,
    501 rank-2, 250 rank-3, and 199 rank-4 determinants.
15. Across the five physical streams, only 14 of those 1,000 targets were
    observed: 13 rank-1 and one rank-2; no rank-3, rank-4, or mixed-spin
    target was observed. The highest-coefficient missing target is
    `alpha=49151, beta=49151`, with absolute coefficient `0.1262634680` and
    rank 2.
16. This establishes `CURRENT_SAMPLER_SUPPORT_INSUFFICIENT`, especially for
    correlated mixed-spin support. The exact classical rediscovery
    first-passage table for every target determinant was not generated, so no
    stronger claim about individual classical discovery difficulty is made.
17. Measurement-only frequency ranking is deterministic, sector-aware, and
    validated. However, the direct mixed-spin screens show that adding target
    support without producing a good fixed-K energy is insufficient; the
    dominant unresolved issue is the circuit distribution and correlated
    recovery, not a proven ranking bug.

## 5. Sampler redesigns

18. The following zero-HQC families were screened against the frozen
    generation-2 family:

    - angle-scaled and repeated Givens layers;
    - marginal-trained Givens layers;
    - independent alpha/beta angle scaling;
    - targeted mixed-spin double excitations;
    - signed coefficient-weighted mixed-spin doubles;
    - partitioned mixed-spin unions;
    - mixed-spin unions combined with the best Givens layer;
    - multi-reference Givens starts.

19. The best committed hardware-realistic result is the two-layer symmetric
    Givens candidate `generation_2_hybrid_angle_3_layers_2_scale_2`:
    `-116.31921386990427 Eh` at `K=500`, with 1,693 unique valid determinants
    in the 10,000-shot ideal local screen. Its local basis-gate estimate is
    152 CX.
20. The best independent alpha/beta screen was
    `-116.3077844439401 Eh` at `K=500` and 152 CX. Multi-reference starts
    were worse; the best remained the HF start at `-116.30595174635386 Eh`.
21. The four-partition mixed-spin union produced only 73 ideal and 78 noisy
    ranked determinants, so it could not form a `K=100` subspace. Adding the
    best Givens stream reached only `-116.31280919530434 Eh` at `K=500`.
22. Signed coefficient weighting improved the direct mixed-spin `K=100`
    endpoint only to `-116.28580100310684 Eh` at the 80-pattern setting,
    with a 1,280 two-qubit-gate proxy. The structured four-qubit diagnostic
    estimates 25 CX per double-excitation pattern; this is not a competitive
    hardware envelope at 80 patterns.
23. The machine-readable redesign artifacts are in
    `results/qat_phase_b4_2fe2s/`. The B4 validator checks their schema,
    row counts, no-crossing condition, and zero-resource fields.

## 6. Emulator and physical execution

24. Historical emulator evidence consists of five successful independent
    100-shot generation-2 Helios-1E jobs, with positive candidate-specific
    fixed-budget gains. It does not establish chemistry-design attribution or
    a QAT crossing.
25. New emulator HQC in this continuation: `0`. No new emulator job was
    submitted because no locally screened candidate passed the fixed-K utility
    and compilation gate.
26. Historical physical evidence consists of the frozen H2 smoke/control and
    discovery/confirmation strata. New physical jobs in this continuation:
    `0`; new physical HQC: `0`.
27. The current transfer gate is fail-closed:
    `emulator_execution_allowed=false` and
    `physical_execution_allowed=false`. The exact gate is
    `results/qat_phase_b4_2fe2s/physical_transfer_gate.json`.

## 7. Certification and claims

28. The strongest final quantum-assisted energy currently available is the
    historical physical-seeded value `-116.3585710099624 Eh`; it is a
    variational fixed-subspace result with residual below `3e-13`, but it is
    not below HI-VQE or HCI.
29. The result does not beat live HI-VQE.
30. The result does not beat live HCI.
31. Independent Hamiltonian and selected-CI replay checks pass for the audited
    local calculations. A final QAT energy certificate, determinant manifest,
    coefficient hash, and second-code-path replay for a qualifying result do
    not exist because no qualifying result exists.
32. The reported SCI projections are variational upper bounds for their exact
    determinant subspaces. They must not be described as a QAT submission
    certificate.
33. No matched-resource quantum-seed acceleration is certified. Some small
    seeded spaces improve over HF, while stronger matched classical controls
    remain competitive or better at later endpoints.
34. A quantum-advantage claim is not warranted. The strongest defensible
    claim is that the frozen BUDGET-SQD circuit is a reproducible determinant
    proposal engine with candidate-specific emulator evidence and mixed
    physical fixed-budget utility, while correlated support and QAT-target
    attainment remain unresolved.

## 8. Submission status and next action

35. A QAT submission package is **not** ready. No directory named
    `results/qat_final_2fe2s_submission/` is created, because creating a
    submission manifest without a qualifying energy would be misleading.
36. There is no valid QAT issue body to submit. The next issue body should be
    generated only after a future candidate crosses the refreshed live quantum
    target and passes independent replay and resource accounting.
37. The strongest paper claim is therefore a candidate-specific,
    endpoint-specific method result—not quantum advantage and not a QAT record.
38. The exact next action is: obtain a high-memory selected-CI/SHCI determinant
    export or equivalent target-state reference beyond the 1,000-determinant
    diagnostic manifold; design a materially more expressive correlated
    number-preserving sampler; validate its fixed-K utility and local
    compilation; then request a fresh, capped emulator estimate. If that gate
    passes, the predeclared future emulator request is at most 120 HQC for two
    50-shot candidates plus one conditional discriminator; the physical request
    at this point is exactly 0 HQC. Do not submit another physical job from the
    present branch.

## Final resource disposition

The programme is not scientifically disproven. It is a valid QAT path whose
current authorized resource envelope is insufficient. The formal machine
readable disposition is
`results/qat_phase_b4_2fe2s/final_programme_disposition.json`:
`2FE2S_QAT_PATH_VALID_HQC_EXTENSION_REQUIRED`.

All B4 diagnostics used zero new HQC, zero new emulator jobs, zero new physical
jobs, and zero provider calls. The current branch remains the authoritative
BUDGET-SQD branch; `autosqd` remains out of scope.
