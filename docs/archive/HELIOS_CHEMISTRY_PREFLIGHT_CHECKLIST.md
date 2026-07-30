# Helios chemistry preflight checklist

Use this checklist for every cost query, emulator job and hardware job. A failed
item stops submission; it is not a warning to ignore.

## A. Scientific identity

- [ ] Molecule, geometry, charge, spin, orbital basis and active space are named.
- [ ] Hamiltonian file exists and its SHA-256 matches the frozen manifest.
- [ ] Reference energy belongs to this exact Hamiltonian and basis.
- [ ] RHF/CCSD/DMRG convergence status is recorded; unconverged data are labelled
      as seeds or diagnostics, not certified references.
- [ ] Natural orbitals were generated at this geometry; no orbital basis was
      copied from a different geometry.
- [ ] Electron counts `(N_alpha,N_beta)` and bit ordering are explicit.

## B. Circuit identity

- [ ] Frozen parameter NPZ and metadata hashes match.
- [ ] Qiskit, ffsim, qnexus, Guppy and HUGR versions are recorded.
- [ ] Executable circuit hash, Guppy source hash and HUGR package hash are recorded.
- [ ] Qiskit radians are emitted as Guppy `angle(theta / pi)`.
- [ ] Local angle round-trip error is below the declared tolerance.
- [ ] Number-preserving circuit leakage is below tolerance before upload.
- [ ] Two-qubit gate count and selected ansatz/repetition match the frozen decision.
- [ ] A compiler/version-induced hash change is explained; it is never silently
      called the original circuit.

## C. Nexus configuration

- [ ] Program is Guppy/HUGR, not an unsupported pytket/QIR path.
- [ ] `target_region` is omitted unless the account entitlement was verified.
- [ ] Ignored simulator/error-model seeds are omitted, including `seed=None`.
- [ ] `system_name`, simulator, runtime and error model are explicit.
- [ ] Statevector, stabilizer or MPS was chosen deliberately; 98 hardware qubits
      are not treated as an emulator statevector guarantee.
- [ ] MPS jobs record `chi`, precision, zero threshold and approximation language.
- [ ] Helios-1SC syntax/cost result is saved before an execution request.
- [ ] Remote executability has been demonstrated for this simulator/size, or the
      job is explicitly a tightly capped smoke.

## D. Cost and duplicate guard

- [ ] Predicted HQC and confidence are recorded.
- [ ] `max_cost` includes a small declared margin and remains below a hard cap.
- [ ] Total campaign spend includes ideal, noisy, geometries and replications.
- [ ] The cumulative plan fits the remaining balance with a reserve.
- [ ] Manifest has no submitting, submitted or completed stage with the same key.
- [ ] A new replication has an explicit replication ID; duplicate protection is
      never bypassed by deleting a manifest entry.
- [ ] Job reference is written immediately after creation.

## E. Returned-result validation

- [ ] Job/result IDs, actual HQC and timestamps are recorded.
- [ ] Returned shot count equals requested shot count.
- [ ] Raw samples are saved before recovery and their hash is recorded.
- [ ] Particle-sector validity is measured before any energy calculation.
- [ ] Ideal jobs meet the predeclared sector-validity gate.
- [ ] Failed attempts remain archived and are not pooled with corrected attempts.
- [ ] Postselection and recovered results are reported separately.
- [ ] Frozen recovery policy is applied without choosing an iteration from the
      observed energy.
- [ ] Unique joint determinants and alpha-times-beta Cartesian envelope are
      reported as different quantities.

## F. Claim and dataset checks

- [ ] Error is labelled against exact active-space FCI, independent HCI, DMRG or
      another reference kind; unlike labels are not pooled silently.
- [ ] Chemical accuracy is claimed only when the predeclared threshold is crossed.
- [ ] A noisy improvement is described as support/recovery behavior, not better
      physical state fidelity.
- [ ] Quantum/classical comparisons use the same Hamiltonian, solver-space
      convention, determinant cap and cost definition.
- [ ] Tuning and validation seeds remain separated.
- [ ] Nested prefixes, raw/noisy views and shared sample hashes remain in one
      dataset group.
- [ ] Best-of/outcome-selected rows and validation rows are excluded from training.
- [ ] Controller training starts only after its frozen readiness gates pass.

## G. Final go/no-go

- [ ] Independent reviewer or audit script found no blocking mismatch.
- [ ] Exact launch command and expected maximum spend are copied into the run log.
- [ ] The current job retires a named scientific risk.
- [ ] If the job succeeds, the next decision is known.
- [ ] If the job fails, the stop condition prevents automatic escalation.

Only submit when every applicable item is checked.

