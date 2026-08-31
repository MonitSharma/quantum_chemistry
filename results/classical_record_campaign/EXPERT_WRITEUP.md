# Classical QAT-Chemistry Campaign: Technical Postmortem and Request for Expert Guidance

**Status date:** 28 August 2026 (Singapore time)
**Scope:** purely classical calculations for the QAT exact Hamiltonians of N₂, 2Fe₂S, and 4Fe₄S.
**Purpose:** document what was attempted, what is actually certified, what failed, and what an expert should recommend next.

## 1. Executive summary

We attempted to solve all three target families with classical variational methods and to beat the best published classical numbers in the Quantum Advantage Tracker (QAT) data. We have **not** achieved that objective.

The main issue is not that the programs crashed. The runs are generally numerically healthy and reproducible at the intermediate level. The issue is that the chosen production calculations do not reach the required combination of:

1. a sufficiently low variational energy;
2. a strict, reproducible convergence criterion; and
3. an independently replayable wavefunction/selected-space certificate.

For N₂, the current DMRG setup reaches bond dimension (M=2000), but the energy changes and discarded weights remain too large for the strict gate. The 2.00 Å run has exhausted its 20-sweep allowance without converging. The 3.00 Å run is still running at (M=2000), but has not yet converged. A straightforward (M=2500) continuation is not safe on one 128–129 GiB NUMA node: the (M=2000) runs already reach roughly 90 GiB RSS, so the next stage is expected to require a memory-aware implementation or a multi-node/distributed strategy.

For 2Fe₂S, we have certified intermediate selected-CI states and a passing independent determinant replay, but they are far above the QAT target. A strict nested (B=2500) expansion is currently running on NUMA node 0. Its result is not yet available.

For 4Fe₄S, the completed (K=10{,}000) full-COO selected-CI pilot is far above the target. Its EN-PT2 value is diagnostic and nonvariational; it cannot be submitted as a variational record.

The appropriate conclusion is therefore: **the present methods are useful diagnostics and have produced valid intermediate certificates, but they are not yet the right production strategy for the requested benchmark challenge.**

## 2. Original objective and constraints

The campaign brief required a classical-only effort on the exact QAT Hamiltonians:

| System | Problem size | QAT classical reference | Record threshold used |
|---|---:|---:|---:|
| 2Fe₂S | 30 electrons, 20 orbitals | −116.605425 Eh (HCI) | below −116.605426 Eh |
| 4Fe₄S | 54 electrons, 36 orbitals | −327.175 Eh (TrimCI) | below −327.175001 Eh |
| N₂ | 14 electrons, 28 orbitals | −108.9614962 Eh at 3.00 Å (HCI) | below −108.9614972 Eh at published precision |

The N₂ target was a nine-point dissociation curve: 0.80, 0.90, 1.00, 1.10, 1.20, 1.50, 2.00, 2.50, and 3.00 Å. The current production effort only reached the difficult 2.00 Å and 3.00 Å points; it did not complete a certified nine-point curve.

All production work was intended to remain classical. The campaign metadata records zero provider calls, zero emulator-HQC calls, and zero physical-HQC calls. Each target was tied to an exact FCIDUMP SHA-256 hash; the hashes are recorded in `TARGET_LEDGER.json`.

## 3. Hardware and process isolation

The server has four physical NUMA nodes, each with approximately 128–129 GiB of memory. We deliberately bound jobs to individual nodes to avoid contention with the running calculations:

| Job | Binding | Purpose |
|---|---|---|
| N₂ 3.00 Å | NUMA node 1, physical CPUs 18–35 | DMRG production run |
| N₂ 2.00 Å | NUMA node 2, physical CPUs 36–53 | DMRG strict restart |
| 2Fe₂S nested expansion | NUMA node 0, physical CPUs 0–17 | selected-space expansion |
| Earlier 2Fe₂S residual diagnostic | NUMA node 3 | completed residual scaling/replay |

The N₂ commands explicitly used `numactl --physcpubind=... --membind=...`, with 18 OpenMP threads and single-threaded BLAS libraries. A 100 GiB RSS guard was used before advancing to another bond dimension. This isolation worked operationally: the jobs consumed CPU continuously, logs advanced, and no memory-kill or NUMA-related crash was observed.

## 4. What we tried

### 4.1 Reproduction and selected-CI pilots

We first reproduced the available classical-style workflows and established exact input hashes, result metadata, independent replay outputs, and strict redial checks. The pilots used explicit determinant spaces and sparse/full-COO Hamiltonian representations where feasible.

This was useful for validating the plumbing, but the selected spaces were not large or adaptive enough to approach the production targets for the iron-sulfur systems.

### 4.2 2Fe₂S OrbOpt selected-CI state

The initial certified OrbOpt selected-CI state contained 53,158 determinants:

- energy: **−116.57890503641825 Eh**;
- strict residual norm: **1.3786×10⁻¹³**;
- strict redial: PASS;
- independent replay: PASS.

This is a genuine certified variational intermediate state, but it is approximately 26.5 mHartree above the QAT classical reference. It is not close enough to count as a record.

We then ran residual-selection scaling from a large parent space. At (K=44{,}798), selecting (B=1000) determinants with the multireference EN-PT2 diagnostic produced:

- diagnostic energy: **−116.57910389491774 Eh**;
- independent determinant replay: PASS;
- replay energy: **−116.57910389491566 Eh**;
- replay residual norm: **1.34×10⁻¹³**;
- replay basis size: 45,798 determinants.

The replay proves that the determinant payload and diagonalization are reproducible. However, the EN-PT2 label is important: this result is a selection/scaling diagnostic, not a new certified record below the QAT threshold. It remains approximately 26.3 mHartree above the reference.

The small-core streaming implementation was validated against reference candidate keys, couplings, diagonal terms, EN inputs, and HCI scores at (K=50,100,250). A larger streaming profile at (K=3834) generated 6,917,503 unique external candidates and 30,192,750 raw connected excitations with only about 2.2 GiB peak RSS. This demonstrated that external-space generation can be made memory-efficient. It did not by itself solve the resulting variational expansion.

At the time of this report, the next true nested expansion is running:

- source space (S_0=53{,}158);
- selected batch (B=2500);
- nested Hamiltonian dimension (K=55{,}658);
- NUMA node 0;
- approximately 5 h 40 min elapsed at the latest check;
- strict diagonalization still in progress; no certificate yet.

### 4.3 4Fe₄S full-COO selected-CI pilot

The completed (K=10{,}000) pilot produced:

- reported variational energy: **−327.0426859012167 Eh**;
- EN-PT2 diagnostic energy: **−327.0724849889195 Eh**;
- total wall time: approximately **3,716 s**;
- exact FCIDUMP hash: `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af`.

The variational pilot is about 132.3 mHartree above the QAT classical reference. Even the lower EN-PT2 diagnostic remains about 102.5 mHartree above it, and EN-PT2 is nonvariational and cannot be used as the record energy. The 4Fe production expansion was consequently placed on hold pending a better selected-space/streaming/DMRG design.

### 4.4 N₂ DMRG pilots and strict restarts

The N₂ production method was finite-(M) DMRG with:

- Fiedler orbital ordering;
- seed 1234;
- forward bond-dimension schedule (M=250,500,1000,1500,2000);
- 18 OpenMP threads;
- a two-site/ Davidson-style solver path;
- no reverse schedule in the HPC profile;
- minimum 6 sweeps and maximum 20 sweeps per bond dimension;
- strict restart settings: energy tolerance (10^{-10}) Eh, Davidson tolerance (10^{-10}), early Davidson threshold (10^{-7}), and 8 zero-noise sweeps.

The first 2.00 Å and 3.00 Å runs used looser defaults and stopped without strict convergence. We preserved those artifacts and launched fresh strict runs rather than relying on resume logic, because a resumed result containing (M=2000) as a completed bond dimension would skip that stage instead of extending it.

## 5. N₂ results and convergence diagnosis

### 5.1 N₂ at 2.00 Å

The strict restart ran through its 20-sweep limit at (M=2000) and wrote:

- `converged: false`;
- `status: partial`;
- `final_variational_energy: null`;
- `latest_variational_energy: −108.98513296418952 Eh`;
- best variational energy in the record: **−108.98513296418952 Eh**.

The last sweep-to-sweep changes were still on the order of (10^{-9}) Eh, with a final change around (3.7 \times 10^{-9}) Eh. The strict implementation requires at least three stable zero-noise sweeps whose energy changes are all at or below (10^{-10}) Eh. Therefore this is a valid **unconverged variational bound**, not a converged solution.

There is no exact 2.00 Å QAT classical submission in the current target snapshot, so a benchmark gap should not be invented for this geometry. The energy is useful for method diagnosis, but not for a final curve record.

### 5.2 N₂ at 3.00 Å

At the latest check, the strict run was still active after approximately 9 h 42 min wall time:

- NUMA node 1, CPUs 18–35;
- about 71.5 GiB RSS at that check;
- latest completed sweep: 17;
- energy: **−108.9614556595 Eh**;
- sweep 18 was in progress;
- gap to the QAT HCI reference: approximately **0.0405 mHartree** above the target.

The run is numerically advancing and generally lowering the energy, but it has not passed the strict convergence gate. The earlier unconverged run reached a similar neighborhood, so simply waiting for a few more sweeps may not be enough to establish a certified record. The current run must still be allowed to finish or stop cleanly before a definitive conclusion is made.

### 5.3 Why the higher tolerance did not make the values converged

Setting the solver tolerance to (10^{-10}) controls the Davidson inner solve and the convergence target. It does not guarantee that the finite-(M) DMRG state has reached the ground state. The outer sweep sequence can still show:

- finite-(M) truncation error;
- slow movement of the MPS tensors;
- discarded weights around (10^{-6}) in these runs;
- alternating forward/backward sweep behavior;
- energy changes above the strict outer-sweep threshold.

The code intentionally reports `converged: false` unless the complete zero-noise tail satisfies the outer criterion. That conservative behavior is correct for a benchmark certificate.

## 6. What went wrong, and what did not

### What did not go wrong

- The classical-only restriction was respected.
- Exact FCIDUMP hashes were tracked.
- Small-core streaming candidate generation passed reference comparisons.
- 2Fe₂S determinant replay and strict residual checks passed for the intermediate state.
- NUMA pinning and memory guards worked operationally.
- The active runs showed CPU activity and advancing logs rather than silent crashes.

### What did go wrong or remain inadequate

1. **The production ansatz was underpowered for the requested thresholds.** Finite-(M) DMRG at (M=2000) did not reach strict convergence for the difficult N₂ points.
2. **The stopping budget was too short for the observed convergence rate.** A sweep can take roughly 15–20 minutes at (M=2000), and 20 sweeps were consumed without satisfying the gate.
3. **The schedule omitted stronger convergence tools.** The HPC profile used forward-only bond growth, Fiedler ordering, one seed, and no reverse schedule or explicit orbital optimization in the production path.
4. **Memory scales sharply with (M).** The (M=2000) N₂ runs reached roughly 90 GiB RSS. A naive (M=2500) run is plausibly above the 120 GiB safety ceiling and cannot simply be launched unbound or on the already occupied node.
5. **2Fe₂S selection diagnostics were not enough.** PT2 lowered the extrapolated/diagnostic number but did not produce a variational state near the target. More intelligent selection and larger nested spaces are required.
6. **4Fe₄S was attacked with a representation that is too memory-heavy and too small.** A full-COO (K=10{,}000) pilot is not a credible path to a 54-electron/36-orbital benchmark without a distributed or much more selective algorithm.
7. **The nine-point N₂ deliverable is incomplete.** Only the 2.00 Å and 3.00 Å production points received this deep treatment; no certified full curve exists.
8. **Some local campaign ledgers lag the live server state.** The authoritative status for running jobs is the live SSH process/log state; the ledgers need synchronization after jobs finish.

## 7. Recommended questions for an expert

The most useful expert feedback would address these specific decisions:

### N₂ / DMRG

1. Is the present two-site DMRG implementation using the correct spin, particle-number, and point-group symmetry sectors for these FCIDUMPs?
2. Should we switch to one-site DMRG with subspace expansion, a stronger noise schedule, or a hybrid two-site/one-site schedule after (M=1000)?
3. Is the observed discarded weight around (10^{-6}) evidence that (M=2000) is fundamentally too small, and what (M) or DBSS target should be used?
4. Would natural-orbital/orbital optimization, a different ordering, or multiple independently seeded MPS states materially reduce the required (M)?
5. Can the implementation use block-sparse symmetry sectors, MPO compression, disk streaming, or distributed tensors so that (M=2500)–5000 is feasible without exceeding a node?
6. For the benchmark, is the strict outer-sweep criterion (10^{-10}) Eh appropriate, or should convergence instead be certified using an energy variance/residual bound plus independent replay?

### 2Fe₂S and 4Fe₄S / selected CI

1. Should the next method be SHCI/Dice, ASCI, HCI, CIPSI, or a distributed selected-CI implementation rather than the current full-COO nested diagonalization?
2. What selection criterion and perturbative correction are appropriate for these strongly correlated iron-sulfur Hamiltonians?
3. Should orbitals be reoptimized between selected-CI expansions, and should natural orbitals be generated from a larger approximate state first?
4. What determinant-space sizes and memory model are realistic for beating −116.605426 Eh and −327.175001 Eh?
5. Can the external connected space be generated and reduced in a distributed streaming pass, with only the selected nested Hamiltonian retained for diagonalization?
6. Is a certified Davidson residual plus independent replay sufficient for the target record, or is an additional variational upper-bound audit required?

### Benchmark integrity

1. Please verify that the QAT numbers use exactly the same FCIDUMP convention, nuclear repulsion treatment, spin sector, orbital ordering/convention, and energy units as our inputs.
2. Please confirm whether the N₂ 3.00 Å reference is directly comparable to our `ec6ce6...` FCIDUMP and whether there are known classical results for the other eight geometries.
3. Please advise how much lower than the published decimal reference is required before claiming a record, given numerical rounding in the public QAT submissions.

## 8. Proposed next technical path

Pending expert feedback, the safest high-value path is:

1. Let the active 3.00 Å DMRG run finish and archive its full sweep history, MPS/checkpoint, residual data, and resource log.
2. Do not launch naive (M=2500) N₂ DMRG on a single NUMA node. First measure the memory model and implement one of: block-sparse symmetry, disk-backed tensor storage, MPO compression, distributed tensors, or a lower-memory selected-space method.
3. Treat the 2.00 Å (M=2000) output as a useful bound only. Do not label it converged. Use it to benchmark a revised DMRG schedule or a selected-CI cross-check.
4. Allow the active 2Fe₂S (B=2500) nested calculation to finish, then independently replay and certify it. Use the measured gain per determinant and CPU-hour to decide whether further nested selection is worthwhile.
5. Replace the 4Fe full-COO production plan with a distributed streaming selected-CI/SHCI/DMRG design before spending another large single-node run.
6. Resume the remaining N₂ geometries only after the revised method is calibrated on 2.00 Å and 3.00 Å; otherwise the nine-point curve will repeat the same convergence problem at scale.

## 9. Evidence and artifact locations

Local campaign metadata:

- `results/classical_record_campaign/CAMPAIGN_STATE.json`
- `results/classical_record_campaign/ACTIVE_JOBS.json`
- `results/classical_record_campaign/TARGET_LEDGER.json`
- `results/classical_record_campaign/NEXT_ACTIONS.md`
- `results/classical_record_campaign/2fe2s/2FE_CAMPAIGN_STATE.json`
- `results/classical_record_campaign/2fe2s/2FE_RESOURCE_LEDGER.json`

Authoritative server-side artifacts:

- 2Fe₂S certified OrbOpt/replay/scaling records: `/home/hclau/quantum_chem/quantinuum-challenge-exec/results/residual_phase2/2fe_orbopt/primary/`
- 2Fe₂S active nested expansion: `/home/hclau/quantum_chem/quantinuum-challenge-dev/results/classical_record_campaign/2fe2s/nested_b2500_20260828/`
- 4Fe₄S (K=10{,}000) pilot: `/home/hclau/quantum_chem/quantinuum-challenge-exec/results/full_trimci_coo/qat_4fe4s_k10k/`
- N₂ 2.00 Å strict run: `/home/hclau/quantum_chem/quantinuum-challenge-exec/results/classical_record_campaign/n2_2p00_dmrg_node2_strict/`
- N₂ 3.00 Å strict run: `/home/hclau/quantum_chem/quantinuum-challenge-exec/results/classical_record_campaign/n2_3p00_dmrg_node1_strict/`

The public target snapshot was pinned to QAT commit `e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1`. No record claim should be made until the target Hamiltonian hash, variational energy, strict residual/convergence evidence, and independent replay all agree.

## 10. Bottom line

The work has established a functioning classical validation and certification pipeline, but the main production algorithms have plateaued before the benchmark thresholds. The expert decision needed now is not merely “run longer”; it is whether to redesign the N₂ DMRG memory/convergence strategy and replace the iron-sulfur full-COO approach with a genuinely scalable distributed selected-space method.
