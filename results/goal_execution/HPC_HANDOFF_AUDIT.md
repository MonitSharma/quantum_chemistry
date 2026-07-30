# HPC continuation and launch-handoff audit

Audit time: 2026-07-27 (Asia/Singapore)  
Scope: N2, 2Fe-2S and 4Fe-4S classical/HPC continuation and launch artifacts  
External work performed by this audit: **none** (no Nexus calls and no
high-memory calculations)

## Verdict and repair update

The audit originally found that none of the three handoffs met the strict
reproducibility definition. The N2 and 4Fe-4S handoff defects identified here
were repaired without committing or discarding user changes:

- **N2:** this is now explicitly a fresh forward calculation, not a continuation
  from the laptop M=1000 state. The exact command uses a stable run root,
  verifies a content-addressed dirty-worktree source manifest, records the RSS
  limit in the configuration hash, and checkpoints before another bond
  dimension when measured RSS has reached 110 GiB. GB/GiB units are corrected.
- **2Fe-2S:** the molecule-specific candidate, its inputs and its SC cost record
  are internally hash-consistent. The statement that `pyblock2` is unavailable
  is stale: a compatible local environment exists. The DMRG smoke is therefore
  unattempted, not externally blocked. The packet contains no ideal-emulator or
  hardware execution program, appropriately preventing an unsafe submission
  but leaving the launch handoff incomplete.
- **4Fe-4S:** the packet correctly says that 72q is not ready. Its recorded
  input hashes are consistent. The raw `running` checkpoint is now labelled
  `historical_interrupted_not_resumable`, with scratch absence recorded. The
  invalid resume command was replaced by an exact fresh M=250,500 smoke command
  using the controlled block2 interpreter, required Hamiltonian root and a new
  Linux-local result root. The SC cost remains only a placeholder-amplitude
  structure, not a frozen molecule-specific HUGR.

The detailed findings below are retained as the audit trail. The completion
matrix near the end records their post-repair status.

## Audit snapshot

### Host capacity

- WSL reports 25 GiB RAM, 8 GiB swap, and about 24 GiB currently available.
- WSL ext4 has about 781 GiB free; `/mnt/c` has about 191 GiB free.
- A controlled block2 environment is present at
  `/home/monitsharma/.venv-block2/bin/python`; both `pyblock2` and `block2`
  import successfully there. The recorded block2 version in existing results
  is `0.5.3`.
- Neither the default WSL Python nor `.venv-qtm` contains `pyblock2`. The
  correct conclusion is therefore “available in a separate controlled
  environment,” not “absent from WSL.”

### Canonical input verification

All canonical inputs referenced by the three handoffs exist on this machine and
match their declared SHA-256:

| System | File | SHA-256 | Result |
|---|---|---|---|
| N2 | `n2_3-00_14e_28o.fcidump` | `5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb` | match |
| 2Fe-2S | `2fe_2s_30e_20o.fcidump` | `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7` | match |
| 4Fe-4S | `4fe_4s_54e_36o.fcidump` | `4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53` | match |
| Tracker | `submissions.json` | `03dd63e141d9d01c7c58af1e28132b19a6b1c0d953faac4bea80870f444feb2c` | match |

The four frozen 2Fe-2S artifacts (`system_npz`, CCSD seed, operator NPZ and
Guppy source) all match the hashes in
`FE2S2_CAMPAIGN_MANIFEST.json`. The manifest itself matches the hash recorded
by `HELIOS_1SC_COST.json`.

Every input artifact embedded in the 4Fe-4S launch packet also matches:
FCIDUMP, tracker README, tracker submissions, fresh and legacy DMRG JSON,
candidate results and the historical SC-cost JSON.

## Original defects (retained audit trail)

### 1. N2 clean-checkout command cannot currently run

`docs/N2_HPC_CONTINUATION_PACKAGE.md` requires a clean checkout and invokes
`--profile hpc_forward`. The repository is currently at commit
`26b9b0ef3684a4a8e3e9e32b001464da84e0f3b1`, with 69 dirty/untracked paths at
audit time. `hpc_forward` is an uncommitted modification to
`chemistry/validate/run_n2_curve.py`; it is absent from the checked-in version.
The profile test and the handoff document are also untracked.

Therefore:

1. the current working tree fails the command's own clean-tree guard; and
2. a clean checkout of the recorded `HEAD` rejects `--profile hpc_forward`.

The package instructs the operator to archive a commit/patch hash, but it does
not provide one that contains the required code. Before transfer, commit the
handoff implementation or produce a content-addressed patch/bundle and record
the source hashes and environment lock in a machine-readable manifest.

Pre-repair local source hashes, retained only as an audit snapshot:

- `run_n2_curve.py`:
  `367693d881f36b9e2c9a3e1f8f199bbea8be655e1ee1db5c96d86a4c96a8f489`
- `dmrg.py`:
  `15867228606e937c04b14961d0ff44acaa826ea43fa22e696d45a117a508ffaa`
- `N2_HPC_CONTINUATION_PACKAGE.md`:
  `1e5e03545a6ee0b3e348c987e079ed4d8f63b29daabe655d041f7d08087af6b4`

### 2. N2 is a fresh forward run, not a resume from the saved M=1000 state

The command creates a new timestamped `RUN_ROOT` and runs M=250, 500, 1000,
1500 and 2000. The saved M=1000 checkpoint uses a different configuration
hash, while `dmrg.py` resumes only when the complete configuration hash,
FCIDUMP hash, checkpoint path and scratch path match. Consequently the old
M=1000 MPS cannot be resumed by the advertised command.

This is scientifically defensible as an independent clean HPC calculation, but
the document must stop calling it a resumable continuation unless it provides a
tested checkpoint-migration mechanism. For resumption after interruption of the
new HPC run, the operator must reuse the exact same `RUN_ROOT`; recomputing the
timestamp starts a different run. That resumption command and fixed run
identifier are not currently written down.

### 3. N2 memory stop is documentary, not executable

The package says “stop before M=2000 if peak RSS exceeds 110 GiB.” One
`run_dmrg` call executes every bond dimension in sequence. The resource monitor
records peak RSS, but neither `run_n2_curve.py` nor `dmrg.py` accepts a maximum
RSS threshold or pauses between M=1500 and M=2000. Without an external
scheduler/monitor, the stated stop cannot be applied before the next stage.

The HPC handoff needs either:

- separate stage jobs with an explicit promotion decision after M=1500; or
- a tested in-run RSS limit that checkpoints and exits before starting M=2000.

It also lacks a scheduler submission file, wall-time request, scratch-size
request, environment lock and a signal/preemption test. “At least 128 GiB” is a
reasonable node envelope, not yet an executable resource profile.

### 4. N2 memory units are inconsistent

The raw measured peaks include:

- 20,399,812,608 bytes = 20.40 GB = 19.00 GiB;
- 21,568,094,208 bytes = 21.57 GB = 20.09 GiB;
- 23,120,965,632 bytes = 23.12 GB = 21.53 GiB.

The handoff labels the 20.4-23.1 range and the 45.9/81.6 projections as GiB,
although the underlying campaign reports decimal GB. This does not change the
WSL decision—M=1500 and M=2000 still exceed 25 GiB—but the units must be fixed
before requesting HPC memory.

### 5. 2Fe-2S DMRG is unattempted, not blocked by installation

`FE2S2_CLASSICAL_LAUNCH_PACKET.md` and the machine-readable manifest say that
`pyblock2` is absent and recommend installing it. The controlled environment
`/home/monitsharma/.venv-block2` already imports the needed packages. The
smoke profile declares a 6 GB block2 stack, well below the current WSL memory
envelope.

The M=250,500 smoke should therefore be classified as a feasible, potentially
multi-hour local job that has not been run. It should use the explicit block2
interpreter and Linux ext4 result/scratch storage. The later M=1000-4000
schedule has no measured memory curve, so it is neither proven feasible nor
proven impossible; promote one stage at a time after recording RSS, scratch and
wall time.

The 2Fe-2S preparation and cost scripts are untracked. No clean checkout or
source commit in the packet contains them. Their generated data are
hash-consistent, but the generating software is not yet a transferable
artifact.

### 6. 2Fe-2S launch handoff stops at costing

The SC result is strong as a cost envelope:

- exact circuit hash:
  `ea10e54db3f9c09e896360b136bf1956b85fb300be4dc34ad391aef4e1716471`;
- exact HUGR-package hash:
  `a46e070a987112b8222cd186a9313d9f3cb62357c5f31996c38cb326373d2e87`;
- 100-shot prediction: 644 HQC; 5% cap: 676.2 HQC.

However, the candidate is explicitly seeded by unconverged CCSD and has not
passed ideal sampling. The cost script intentionally has no execute API. No
non-statevector 40q ideal-smoke command, emulator command, real-hardware
execution command, returned-shot validator, duplicate-job manifest or
resumption/result-ingestion command exists for this molecule.

That omission is the correct safety state today, but it means “cost candidate”
is complete while “hardware/emulator launch packet with exact next-gate
commands” is not.

### 7. 4Fe-4S resume command is invalid and the checkpoint is not resumable

The launch packet records:

```text
.venv-qtm/bin/python chemistry/validate/run_dmrg_benchmarks.py
  --results-dir results/production_fresh/4fe4s
  --only 4fe4s --profile laptop --resume
```

This cannot run:

- `--hamiltonian-root` is required but omitted;
- `--resume` is not a supported option (resume is already the default);
- `.venv-qtm` has no `pyblock2`; and
- the referenced scratch directory does not exist.

The checkpoint is `status="running"`, `converged=false`, with completed
M=250,500 stages, but no associated DMRG process is active. Because the MPS
scratch is absent, it cannot resume from M=500; a new result root is required
for a clean restart if preservation of the old JSON matters.

The checkpoint's recorded 0.85 GiB peak RSS and zero scratch usage are also not
credible capacity evidence for advancing to M=750/1000. Treat those stages as
unattempted until a fresh monitored run establishes their resource curve.

### 8. 4Fe-4S is not a frozen quantum launch packet

The packet correctly sets both emulator and hardware readiness to false. Its
historical SC result is generated from deterministic placeholder amplitudes and
contains no frozen molecule-specific circuit/HUGR hash. The projected 50-shot
cost of about 993.12 HQC is therefore an architecture estimate only.

There is no:

- molecule-specific 72q parameter artifact;
- exact final Guppy/HUGR hash;
- fresh SC cost of that HUGR;
- full-system support diagnostic;
- executable emulator/hardware submission and ingestion path; or
- reproducible full-system HCI/SHCI artifact.

This is a valid documented stop decision, not a launch-ready handoff. The
untracked 4Fe-4S candidate and packet-builder scripts also require a committed
source identity or content-addressed bundle.

## What is impossible on this WSL PC versus merely unattempted

| Work item | Classification | Evidence |
|---|---|---|
| N2 R=3.0 M=1500/2000 forward anchor | **Not feasible under the current 25 GiB WSL cap** | M-squared capacity estimate is about 45.9/81.6 decimal GB; both exceed the envelope |
| N2 M=250-1000 repeat | Feasible but low value | Already completed locally; repeating it is only useful as part of a clean independent HPC schedule |
| 2Fe-2S M=250,500 DMRG smoke | **Merely unattempted locally** | 6 GB declared stack; controlled block2 environment and ample ext4 storage exist |
| 2Fe-2S M=1000-4000 DMRG | Unknown; staged measurement required | No molecule-specific RSS/scratch curve exists; do not call it impossible before the smoke |
| Dense 40q statevector sampling | **Not feasible locally** | Complex128 state alone is about 16 TiB, excluding simulator overhead |
| 2Fe-2S tensor-network ideal smoke | Unattempted | No runner/configuration is frozen; absence of dense-statevector capacity does not rule out MPS/TN |
| 4Fe-4S M=250,500 fresh monitored restart | Feasible in principle, long-running | It ran previously, but the scratch/resume artifact was lost |
| 4Fe-4S laptop M=750/1000 | Unknown; unattempted after the stale checkpoint | Current telemetry is insufficient; test only through staged promotion |
| 4Fe-4S HPC profile M=1500-3000 | **Not feasible under current WSL cap** | The encoded profile reserves a 96 GB block2 stack |
| Dense 72q statevector sampling | **Impossible on this workstation** | Complex128 state alone is 64 ZiB |
| 4Fe-4S reduced CAS(8e,8o) candidate diagnostics | Complete locally | Existing candidate JSON is hash-verified; it is a proxy, not full-system support evidence |
| Full 4Fe-4S HCI/SHCI reproduction | Externally underspecified, not proven mathematically impossible | No solver input/run package or result artifact exists in the workspace |

## Completion assessment against the goal

| Goal requirement | N2 | 2Fe-2S | 4Fe-4S |
|---|---|---|---|
| Canonical input identity/hash | pass | pass | pass |
| Exact runnable classical continuation command | pass: fresh forward command, fixed root and enforced inter-stage gate | partial: smoke command exists but stale interpreter claim | pass: exact fresh smoke command; old run correctly non-resumable |
| Pinned transferable environment/source | pass: content-addressed dirty-worktree manifest plus recorded versions | fail | pass for handoff scripts through the same source manifest |
| Memory/profile claim evidence | partial: measured through M=1000, projections clearly labelled after unit repair | fail: no DMRG measurements | fail: checkpoint telemetry is not usable for sizing |
| Stop conditions | pass: 110 GiB inter-stage gate implemented; scheduler hard limit still required | partial: scientific gates exist, no resource gates | pass as a decision gate; execution remains blocked |
| Resumption artifacts | pass prospectively for an interrupted fresh HPC run using the same fixed root; laptop M=1000 intentionally not reused | none | pass as honest classification: old scratch absent, fresh smoke uses a new root |
| Frozen SC-costed quantum candidate | not assessed by this HPC audit | pass as cost candidate only | fail: placeholder structure only |
| Exact emulator/hardware next-gate commands | outside N2 HPC package | fail/incomplete | fail/incomplete |
| Honest readiness label | pass | pass (“cost candidate,” not finalist) | pass (not ready) |

## Minimum handoff repairs and status

1. **Complete for N2/4Fe handoff:** freeze the relevant dirty-worktree source
   by content hash and record the validated block2, NumPy, psutil and Python
   versions.
2. **Complete:** add the N2 inter-stage RSS gate, a fixed-run-root resumption
   command and correct GB/GiB units. An HPC scheduler hard memory boundary
   remains required because no in-process sampler can prevent a within-stage
   allocation spike.
3. Run the 2Fe-2S M=250,500 smoke from the existing block2 environment on ext4;
   preserve its result JSON, scratch tree, environment, source identity and
   measured resource curve.
4. **Complete:** replace the broken 4Fe-4S resume record, preserve the stale
   JSON as historical evidence, and provide a fresh-smoke command with a new
   result root.
5. Keep 2Fe-2S and 4Fe-4S execution disabled until each has a molecule-specific
   ideal-smoke/validator path, duplicate guard, exact final HUGR hash and fresh
   SC cost. Real hardware still requires explicit user approval.

Current claim: **the N2 fresh-HPC and 4Fe-4S fresh-smoke handoffs are
independently reproducible from the content-addressed source snapshot; 2Fe-2S
DMRG and both large-molecule quantum execution paths remain incomplete.**
