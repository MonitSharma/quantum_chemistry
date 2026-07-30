# Goal charter: classical-first grand-project completion

## Objective

Bring the Quantinuum chemistry project to a defensible classical-first
completion, with a small, targeted Helios emulator validation layer and a
hardware-ready package. Work autonomously through safe local tasks until every
completion criterion below is satisfied or a genuine external decision is
required.

Use these as governing references:

- `docs/GRAND_PROJECT_ROADMAP.md`
- `docs/HELIOS_CHEMISTRY_PREFLIGHT_CHECKLIST.md`
- `results/THESIS_CRITICAL_STATUS_2026-07-27.md`
- `results/thesis_critical_audit/AUDIT.md`

Preserve existing user changes and raw results. Do not weaken scientific gates
to make a run pass.

## Priority order

1. Complete all feasible classical, local and documentation work.
2. Use free Helios-1SC validation and costing where it retires a named risk.
3. Use Helios-1E only for small, predeclared finalist validations.
4. Prepare real-hardware launch packets, but do not submit real-hardware jobs
   without a new explicit user approval.

Parallelize independent local work when safe, but never let two agents write
the same files or run competing high-memory calculations.

## Hard HQC budget

Maintain an append-only HQC ledger with predicted, capped and actual cost for
every external job.

- Starting emulator balance for this goal: **182,000 HQC**.
- Maximum additional Helios-1E spend during this goal: **20,000 HQC total**.
- Maximum Helios-1E cost for one job: **5,000 HQC**.
- Preserve at least **162,000 emulator HQC** unless the user explicitly edits
  this goal.
- Maximum permitted real Helios hardware campaign: **1,000 HQC cumulative**.
- Real-hardware submissions are **not pre-authorized** by this charter. Stop
  and request explicit approval with the exact circuit, evidence, predicted
  cost, hard cap and scientific purpose.
- Helios-1SC syntax/cost queries are preferred before every paid job.
- If prior spend or the remaining balance cannot be verified, use the smaller
  defensible balance and do not submit.
- Never bypass a duplicate-job guard or delete a manifest record to resubmit.

## Authorized emulator scope

Helios-1E jobs are authorized without per-job confirmation only when all
applicable preflight-checklist items pass and the job stays inside both
emulator caps above. Limit execution to:

1. independent 16q ideal/noisy replication and a matched shot-response curve;
2. the prepared 24q 10-shot MPS smoke;
3. the prepared 28q 10-shot MPS smoke only if 24q passes;
4. the smallest additional bond-dimension or geometry diagnostic needed to
   interpret those smokes.

Do not launch 24q/28q 500-10,000-shot campaigns, 2Fe-2S emulator production,
4Fe-4S emulator production or any hardware job under this authorization.
Prepare and cost those launch packets instead.

## Classical completion criteria

### N2

- Freeze and verify Hamiltonian, circuit, sample and result provenance.
- Preserve the selected 24q/28q finalists and frozen recovery policy.
- Produce matched quantum/classical proposal comparisons on the same
  Hamiltonian, reference, solver-space convention and resource cap.
- Complete all feasible three-geometry local references and response analyses.
- Quantify ideal/noisy support, validity, recovered determinant count, error,
  variance and HQC without post-hoc iteration selection.
- Document what remains impossible on this Windows/WSL machine and provide an
  exact HPC continuation package rather than claiming convergence.

### 2Fe-2S

- Verify the molecule-specific FCIDUMP, exact/reference energy, charge, spin,
  active space and orbital basis.
- Build reproducible molecule-specific local tournament inputs; do not reuse N2
  angles.
- Implement and test open-shell/target-spin recovery.
- Establish classical random, selected-CI/CCSD and available MPS/DMRG baselines.
- Freeze and Helios-1SC-cost at least one shallow, spanning 40q finalist.
- Produce a real-hardware launch packet whose total proposed spend is at most
  1,000 HQC, but do not submit it.

### 4Fe-4S

- Verify Hamiltonian and active-space provenance.
- Consolidate the strongest feasible DMRG/HCI/TrimCI comparison and clearly
  label non-convergence.
- Design and locally test affordable sparse-spanning or complementary shallow
  circuit ensembles.
- Produce Helios-1SC costs, support projections, stop conditions and a
  hardware/emulator launch packet.
- Do not claim the 72q problem is hardware-ready unless projected support fits
  the declared budget.

### AI controller

- Keep immutable source snapshots and leakage-safe sample/geometry groups.
- Define features, objectives, baselines and prospective evaluation before
  training.
- Train/select a controller only if the frozen readiness gates pass, including
  noisy replication/shot-response evidence and reference-kind separation.
- Otherwise finish the controller interface, dataset and evaluation harness and
  report training as intentionally blocked.

## Mandatory stop conditions

Stop paid execution and continue local work when possible if:

- any hash, basis, electron count or environment identity is inconsistent;
- ideal particle-sector or returned-shot validation fails;
- MPS approximation settings or convergence semantics are unclear;
- a job exceeds either HQC cap;
- cumulative budget or duplicate-job state is uncertain;
- a result would require choosing recovery settings from validation outcomes;
- the next action is real hardware, a large production emulator job, destructive
  cleanup, or an unrelated external change.

## Definition of done

The goal is complete only when:

1. feasible classical N2, 2Fe-2S and 4Fe-4S deliverables above are implemented,
   tested, provenance-checked and documented;
2. the authorized small N2 emulator validations are complete or a documented
   external service limitation prevents them;
3. no real-hardware job has been submitted without explicit approval;
4. emulator spend is at most 20,000 HQC and the ledger reconciles predicted,
   capped and actual costs;
5. launch packets and exact commands exist for the next 2Fe-2S and 4Fe-4S
   emulator/hardware gates;
6. all claims distinguish local proxy, ideal emulator, noisy emulator and real
   hardware evidence;
7. tests, link checks and the independent scientific audit pass;
8. the final report states completed work, remaining blockers, HQC spent and
   preserved, reproducible commands, artifact hashes, and the single highest
   value next decision.

Do not mark the goal complete merely because a long calculation is difficult,
the context is large or the budget is nearly exhausted. Continue with safe
local work and produce resumable artifacts.

