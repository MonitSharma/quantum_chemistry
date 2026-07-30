# Independent scientific and reproducibility audit

Project roadmap: [`GRAND_PROJECT_ROADMAP.md`](../../docs/GRAND_PROJECT_ROADMAP.md).

Audit date: 2026-07-27  
Scope: the complete classical-first goal charter, including N2, 2Fe-2S,
4Fe-4S, controller, HQC-ledger, Helios-1SC, and Helios-1E evidence. Raw
numerical results were treated as immutable.

## Verdict

**The goal is not yet complete.** The project has a strong N2 local evidence
package, a corrected 16q Helios path, a costed 2Fe-2S candidate, and a
well-bounded 4Fe-4S feasibility packet. It does not yet have the completed N2
emulator validations, a scientifically promoted 2Fe-2S finalist, a
full-system-supported 4Fe-4S candidate, or a controller evaluation harness.
No real-hardware evidence exists, which is correct under the authorization
gate.

The completion matrix must distinguish *packet complete* from *scientific lane
complete*:

| Lane | Audited status | Claim boundary / missing gate |
|---|---|---|
| N2 local/classical | substantially complete | matched 16q comparison and three-geometry local proxy exist; full CAS(14e,28o) DMRG remains explicitly non-converged |
| N2 Helios | in progress | one 2,000-shot ideal replication is submitted; matching noisy replication and 24q/28q MPS smokes are incomplete |
| 2Fe-2S packet | packet complete, science incomplete | reference is external HCI, CCSD is unconverged, DMRG is absent, and the cost candidate has no ideal-sampling evidence |
| 4Fe-4S packet | feasibility packet complete, not launch-ready | local circuit results are CAS(8e,8o) proxies; full 54e/36o support is unmeasured and the exact frozen HUGR requires recosting |
| AI controller | dataset/interface complete, harness incomplete | readiness is false; no frozen objective/baseline/prospective evaluation program was found |
| HQC control | passing with one unresolved commitment | 3,857.7 HQC is reserved by `GOAL-001`; actual new-goal cost is not yet known |
| Real hardware | correctly blocked | zero hardware jobs were submitted; explicit user approval remains mandatory |

The artifacts support the following limited N2 conclusions:

- the corrected 16q Guppy emitter agrees with its Qiskit circuit and completed
  a 10-shot ideal Helios-1E execution with 100% particle-sector validity;
- one HF-initialized S-CORE iteration, with no cap, is the frozen local recovery
  policy for the R=3.0 24q/28q reps3 streams;
- reps2 remains the frozen 24q circuit and reps3 is promoted for 28q under the
  predeclared matched-seed decision rule;
- the retained-MPS conversion is internally validated and its sampled
  Cartesian SQD energy improves monotonically through 10,000 samples;
- geometry-specific 16q/24q references and the local 16q three-geometry pilot
  are materialized with provenance.

They do **not** support a noisy-Helios chemical-accuracy claim, a
quantum-versus-MPS superiority claim, a full-space chemical-accuracy claim,
iron-sulfur accuracy claim, controller training, or real-hardware readiness.
The canonical controller artifact is
`/home/monitsharma/n2-ai-dataset/controller_ready_v2/N2_CONTROLLER_DATASET.json`,
not the stale `/home/monitsharma/n2-ai-dataset/N2_AI_DATASET.json`.
Controller v2 correctly records `controller_training_ready=false`,
`controller_trained=false`, and `controller_selected=false`.
It is `controller_design_ready=true`: its 700 records, 384 admissible rows, and
131 frozen sample/split groups are sufficient for controller-interface and
offline-evaluation design, but not for fitting or selecting a controller.
It includes the completed `ideal_500` and `noisy_500` stages through an
immutable source snapshot.

## Blocking findings

### 1. MPS and S-CORE headline results use different solver spaces

The retained-MPS curve constructs the Cartesian product of unique alpha and
beta strings. At 10,000 samples this is 155,600 determinants, although only 790
joint determinants were observed. The 28q/10,000-shot frozen S-CORE result
diagonalizes 2,078 recovered joint determinants, with an alpha-times-beta
envelope of 81,992.

These are valid but different SQD definitions and different Hamiltonian sizes:
the MPS result is full CAS(14e,28o), or 56 qubits, while the quantum proxy is a
reduced CAS(14e,14o), or 28 qubits. Equal sample counts are not matched
classical resources. Do not claim that the quantum sampler beats or loses to
the retained MPS until both are evaluated with the same Hamiltonian, solver
space convention, determinant cap, and reference.

### 2. No controller may be trained from controller v2 yet

Controller v2 records `helios_noisy_completed=true` but deliberately keeps
`helios_noisy_replication_or_shot_curve=false`; one noisy point is evidence, not
a replicated response curve. Controller v2 correctly excludes
all 150 legacy best-of tournament rows, all 30 duplicated matched-repetition
views, and all 120 recovery validation-seed rows from its usable set. It retains
384 potentially usable rows and preserves immutable source snapshots.

The six MPS rows remain marked usable even though their error label is relative
to an independent, non-exact HCI comparison value, whereas reduced-space rows
use exact active-space FCI errors. A future trainer must either exclude these
rows from the primary error model or stratify the objective by
`reference_kind`/domain. The noisy-emulator gate and this label-semantic policy
must be resolved before training.

### 3. Finalist cost is not finalist executability

Helios-1SC returned the following estimates:

- 24q: 8,288 HQC at 2,000 shots and 41,418 HQC at 10,000 shots;
- 28q: 15,549 HQC at 2,000 shots and 77,722 HQC at 10,000 shots.

Both finalist records also state `execution_possible=false`. The cost check
therefore validates and prices the HUGR; it does not prove that the current
Helios-1E simulator configuration can execute 24q or 28q. Each
`within_reporting_cap` flag compares one job with 188,000 HQC. It is not a
cumulative campaign-budget check, and replicated jobs can exceed the balance.
That historical reporting flag must not be used for this goal; the governing
limits are 5,000 HQC per job and 20,000 HQC additional cumulative spend.

### 4. Recovery code path has reporting-only source drift

`RECOVERY_POLICY_RESULTS.json` records driver SHA-256
`750d9754af42ae2a392b7a2cd0a01c79d736d3a1dac140a739d0eeb4864982a3`.
The current `chemistry/reduced/reprocess_n2_recovery.py` is
`681249a59df978fb295a178433fd4e4b12158731b633a1936748387fcef4cdd5`.

Source-drift attestation: after the numerical run, the only edit added
`selected_rows`/`condition_groups` inside `write_summary` and emitted the
"Frozen-policy statistics across all three seeds" Markdown table (current
lines 251-258 and 301-313). It did not change sample loading, tuning/validation
splits, recovery, diagonalization, aggregation, ranking, or policy selection.
The numerical JSON was not regenerated or edited. Its WSL and repository copies
both have SHA-256
`a1a5bb5aeb0e189a8e0b97833af56db81945daadee65dfe9386fa97e08ca36f5`.
This is sufficient as a reporting-only attestation; a costly numerical rerun is
not required. Archive the recorded source version or this attestation with the
result.

### 5. The 2Fe-2S cost candidate is not a scientific finalist

The molecule identity is well bounded: the tracker FCIDUMP hash is
`bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`,
with 30 electrons, 20 orbitals, `MS2=0`, charge -2, and a target singlet
sector. The saved RHF-basis system, amplitude, operator, QPY, Guppy source, and
FCIDUMP hashes all match their manifest records.

The energy labels are also appropriately cautious:

- `-116.605425 Ha` is an external tracker HCI benchmark, not exact FCI;
- the fresh `-116.60560149015248 Ha` direct-spin0 calculation records
  `converged=false` and `<S^2>=0.009266`, so it is not exact truth;
- RHF converged, but the 100-cycle CCSD energy did not;
- no 2Fe-2S DMRG result exists because `pyblock2`/`block2` is absent from the
  active `.venv-qtm` environment.

The particle/spin recovery smoke passes for synthetic corruptions in the
`(15,15), S=0` and `(16,14), S=1` sectors. It validates an implementation
mechanism, not recovery quality on samples emitted by the 40q circuit. Its
strong target-spin penalty must be fixed and revalidated prospectively before
production.

Helios-1SC genuinely costed the frozen 40q HUGR at 12/69/325/644 HQC for
1/10/50/100 shots. That establishes syntax and price only. The candidate uses
an unconverged CCSD seed and has not passed a local tensor-network or ideal
emulator sampling smoke. Consequently, the completion matrix entry
“open-shell recovery and baselines: complete” is too broad: the *smoke and
available baseline table* are complete, while the molecule's classical
convergence and scientific-finalist gates remain open.

### 6. The 4Fe-4S packet proves feasibility boundaries, not readiness

The full-system FCIDUMP identity is verified at SHA-256
`4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53`
for 54 electrons in 36 orbitals (`MS2=0`, 72 system qubits). The fresh M=250
and M=500 DMRG stages are both non-converged. The fresh result still records
status `running`; that is artifact state, not evidence that a process is
currently active. The legacy M=500 result lacks an FCIDUMP hash, and the two
M=500 energies differ by 28.924 mHa. No extrapolation is defensible.

No full-system HCI/SHCI artifact is present. TrimCI is an external comparison
with unavailable convergence metadata and is correctly not relabelled HCI.

The chain and three spanning trees were locally evaluated only on a frozen-core
CAS(8e,8o) proxy. Their 72q gate counts are structural projections. The
three-tree ensemble is designed but explicitly `not_locally_scored_as_a_union`.
None of these rows measures full 54e/36o support or accuracy.

The existing Helios-1SC result prices the S-chain structure with placeholder
amplitudes at 25 HQC for one shot and 1,981 HQC for 100 shots. It projects
about 50 shots under the 1,000-HQC cap, but the packet itself requires a fresh
cost for the exact molecule-specific frozen HUGR. Thus “cost/support launch
packet complete” is true only as a *stop-decision packet*. It is not an
executable 72q launch approval.

### 7. The controller evaluation harness is missing

Controller v2 is internally consistent and correctly untrained. Among its 384
usable rows, 360 are assigned train, 12 validation, and 12 test; these
correspond to 24/3/3 split groups and 6/1/1 chemistry groups. Only two usable
rows are Helios-1E executions. Six usable MPS rows use an independent HCI
comparison reference, while the other error-labelled rows use reduced-space
FCI references.

The builder defines an allowlist, prohibited outcome columns, a primary error
label, leakage groups, and a provisional geometry split. No separate training
or evaluation program was found that freezes:

1. the controller decision to be predicted;
2. the multi-objective error/support/HQC score and missing-label handling;
3. non-learned baselines;
4. reference-kind/domain stratification;
5. nested-stream uncertainty and group-level metrics; and
6. a prospective, no-retuning transfer evaluation.

Therefore the completion-matrix claim “dataset/interface/harness: complete”
must be split: dataset/interface is complete, evaluation harness is not. Do
not train merely because the noisy replication gate later changes to true.

### 8. HQC spend is within cap, but unresolved cost is committed exposure

The ledger retains 1,891.08 HQC of historical pre-goal emulator executions.
Those rows predate the charter's 182,000-HQC baseline and are correctly
excluded from the 20,000-HQC *additional* allowance.

`GOAL-001` is a submitted 16q ideal 2,000-shot replication:

- predicted: 3,674.0 HQC;
- hard recorded cap: 3,857.7 HQC;
- actual: unresolved;
- job: `ccef874f-491d-45ff-ba9d-aea65d9a6ef2`.

The ledger checker passes: completed new-goal actual is 0, unresolved caps are
3,857.7, and the conservative committed balance is 178,142.3 HQC. The
human-readable HQC status is arithmetically correct when it says recorded
actual spend is zero, but it should also report the unresolved commitment and
the 178,142.3-HQC available-to-commit balance so “182,000 remaining” is not
misread as spendable. No additional paid job should be committed without
including this unresolved cap.

## High-priority interpretation findings

### Helios 16q

- The successful corrected job is `ideal_10`, attempt 2: 10/10 observed shots,
  100% valid sector, actual cost 23.34 HQC, and S-CORE error 176.681 mHa.
  Ten shots validate execution, ordering, and sector preservation only.
- A later corrected `ideal_500` job completed with 500/500 shots, 100% valid
  sector, 79 observed/recovered joint determinants, a Cartesian envelope of
  342, an error of 53.815 mHa, and actual cost 922.2 HQC. This is a valid
  ideal-emulator sampling point, but it remains far from chemical accuracy.
- The matching `noisy_500` job completed with 500/500 observed shots, 55.2%
  particle-sector validity, 233 recovered joint determinants, one-iteration
  S-CORE error 9.348 mHa, and actual cost 922.2 HQC. Its raw-sample SHA is
  `a3213f249c4e89a61903536b2188f0d1aadcce2d31deb2e19673beb42524ecd2`
  and matches the manifest.
- Noisy S-CORE is much lower than ideal S-CORE at the same 500 shots because
  error-model corruption plus recovery creates a broader valid proposal set.
  This is an end-to-end noisy-emulator/recovery result, not evidence that the
  noisy prepared state is intrinsically more accurate.
- Attempt 1 also consumed 23.34 HQC but failed validation with only 20% valid
  shots. It is retained as `ideal_10_attempt_1` and must never be pooled with
  the corrected-emitter result.
- The snapshot nested in `job_ref.last_status` says `SUBMITTED`, while the
  enclosing stage and execution result say `completed`. Use the enclosing
  stage status; the nested reference is a submission-time snapshot.
- The local tournament value `1.6697 +/- 0.1378 mHa` is slightly outside the
  conventional 1.6 mHa threshold. Report it as near chemical accuracy within
  the reduced active space, not chemical accuracy achieved.
- `GOAL-001` is only submitted at this audit point. It has no returned samples,
  actual HQC, prefix curve, or scientific result yet. Do not describe its
  prediction or remote job identifier as completed evidence.

### Matched N2 proposal comparison

- Every comparison row uses the same frozen CAS(8e,8o) Hamiltonian, exact
  active-space FCI reference, and alpha-times-beta Cartesian solver shape.
- At the 500-shot ideal shape, Helios gives 53.815 mHa and diagonal selected CI
  gives 91.633 mHa. At the noisy+S-CORE 50x50 shape, Helios gives 9.348 mHa
  while diagonal selected CI gives 0.954 mHa.
- This supports advantage over uninformed proposals in selected rows, not a
  general quantum proposal advantage. The 16q diagonal-ranking cost is not
  included in the determinant cap and must be included before making an
  end-to-end cost claim.
- The retained MPS is intentionally excluded because it uses the full
  CAS(14e,28o), not this reduced CAS(8e,8o). A quantum-versus-MPS claim remains
  untested.
- `N2_MATCHED_COMPARISON.json` records the historical manifest hash
  `4354e6fe...` against a mutable live-manifest path. The live manifest now has
  a different hash because `GOAL-001` was appended and may change again as the
  submitted job resolves. The exact historical bytes remain available as
  `/home/monitsharma/n2-ai-dataset/controller_ready_v2/source_snapshots/helios_manifest_4354e6fe159cf16b.json`.
  Future packages must reference that immutable snapshot explicitly rather
  than expecting the mutable path to retain its old hash.

### Recovery and repetition comparison

- The recovery policy is selected on sampling seeds 1-2 and validated on seed
  3. The held-out result independently agrees with one HF-initialized
  iteration and no cap.
- The selection score gives one vote to every size/shot/seed observation, so
  28q receives three shot levels and 24q two. It is a predeclared R=3.0 policy,
  not evidence of universal optimality at other geometries or on Helios noise.
- The reps2/reps3 comparison is matched on size, shots, sampling-seed label,
  local bit-flip rate, initialization, recovery seed, cap, and fixed iteration.
  Different circuits necessarily have different sample streams; “matched”
  does not mean common random samples.
- The 24q reps2 choice follows its rule: at 5,000 shots reps3 improves the mean
  by only 10.7% and does not win every seed. The 28q reps3 promotion follows the
  same rule.

### Retained MPS

- SU(2)-CSF to Sz expansion preserves retained weight and agrees with the
  one-particle occupations within `5.68e-4`.
- The source retained DMRG MPS did not pass its strict convergence gate.
- The reported 125.089 mHa at 10,000 samples is a difference from an
  independent tracker HCI comparison value, not an exact error for the
  canonical FCIDUMP.
- The monotonic curve establishes support/energy convergence of this sampled
  retained state only; it does not certify the underlying MPS as the ground
  state.

### Three-geometry campaign

- The pilot freezes the interaction graph and construction/recovery procedure,
  not one identical numerical circuit. Geometry/basis-specific amplitudes and
  compiler pruning yield circuit hashes and two-qubit counts of
  672/704/676/704.
- R=3.0 DMRG-natural and canonical reductions are different active spaces.
  Their FCI energies and errors are not two seeds of one Hamiltonian.
- R=3.0 canonical 24q FCI is certified, but its CCSD calculation remains
  unconverged after 500 cycles. The CCSD energy is diagnostic only.
- Synthetic bit flips plus S-CORE can outperform the ideal local raw stream
  because recovery creates additional valid determinant proposals. This is
  data augmentation, not evidence that physical noise improves the state.
- Sub-1.6-mHa local proxy values at R=1.5 and R=3.0 are errors against their
  reduced-space FCI references. They are not full-basis, emulator, or hardware
  chemical-accuracy demonstrations.

## Reproducibility checks passed

- Helios Hamiltonian, frozen operator, Guppy source, tournament, corrected raw
  sample, and failed-attempt raw-sample hashes match their manifest records.
- Recovery cached-sample hashes match and WSL/repository numerical result
  copies are identical. The current driver differs from the recorded numerical
  driver by the reporting-only change attested above.
- Frozen repetition-candidate metadata and parameter hashes match.
- Finalist candidate metadata, parameters, and Guppy-source hashes match.
- MPS driver, FCIDUMP, expanded samples, and expansion-report hashes match.
- Three-geometry manifest validation passed all recorded source/output hashes,
  geometry labels, basis labels, and FCI-presence checks. WSL and repository
  copies match.
- Controller v2 JSON SHA is
  `b7e011f0ab81f2bec66bd88612f5a6551dad04f50cedaadc20a5d60b80494f3e`.
  Its recorded and current builder SHA both equal
  `bf00d7bf743839234118b243e07e0ff2eee517887f4a4b6530f1d8e817f22a97`.
  It freezes the final audited Helios source bytes under `source_snapshots/`
  with SHA
  `4354e6fe159cf16b451fd445784aa59ebd27dcf4df6800f2d34eb21de9c1be3b`,
  so later mutable-manifest updates do not destroy source provenance.
- The 2Fe-2S FCIDUMP, transformed-system, amplitude, operator, QPY, and Guppy
  source hashes match their manifest; its cost record points to the matching
  manifest hash.
- Every input hash recorded in the 4Fe-4S launch packet matches the current
  FCIDUMP, tracker metadata, fresh/legacy DMRG, candidate, and SC-cost files.
- The HQC ledger checker passes with 3,857.7 HQC unresolved and no completed
  new-goal actual cost.
- Twelve focused regression checks passed: three angle-unit/Hamming-weight/HUGR
  checks, three replication-namespace checks, three orbital-basis checks, and
  three 4Fe-4S topology/identity checks.

The finalist circuit fingerprints intentionally do not match after the ffsim
parameter round trip. The reports preserve both hashes and pass angle
round-trip/emitter checks. Treat the parameter NPZ hash plus execution-circuit
hash as the executable identity; do not call it a byte-identical reproduction
of the original Qiskit fingerprint.

## Required next evidence

1. Resolve `GOAL-001`, reconcile its actual HQC, validate every returned shot,
   and build all predeclared 100/500/2,000 prefixes without selecting a
   favorable prefix.
2. Only after the matching ideal record passes, execute the independently
   named noisy replication within the remaining committed budget. Quantify
   run-to-run variance; do not infer it from nested prefixes.
3. Run the authorized 24q 10-shot MPS smoke, then the 28q smoke only if 24q
   passes. Record bond dimension/truncation semantics and executability, not
   just Helios-1SC cost.
4. Make N2 matched provenance self-contained by referencing/copying the
   immutable `4354e6fe...` manifest snapshot and retaining raw-sample hashes.
5. Keep the 2Fe-2S candidate labelled “cost candidate” until a controlled
   DMRG/selected-CI seed or otherwise converged molecule-specific seed exists,
   the circuit passes an ideal non-statevector sampling smoke, and the recovery
   thresholds are validated prospectively on its samples.
6. Keep 4Fe-4S blocked until full-system support can be projected at the
   affordable shot count, molecule-specific parameters/HUGR are frozen, and
   that exact HUGR receives a fresh Helios-1SC cost. Do not use the CAS(8e,8o)
   proxy as 54e/36o evidence.
7. Implement and freeze the controller evaluation harness and reference-kind
   policy. Controller v2 must remain untrained until both the noisy-response
   gate and this harness gate pass.
8. Correct the completion matrix/status language so “packet complete” is never
   synonymous with “scientifically complete,” and show unresolved HQC caps as
   committed exposure.
