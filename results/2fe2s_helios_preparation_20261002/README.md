# Helios preparation: zero-HQC evidence, 2 October 2026

**No paid jobs and 0 HQCs spent. Not hardware ready.** Free Helios-1SC costing
was performed; this is distinct from the local/server experiments' zero provider
calls. All bounded server experiments ran under `nohup` and have completed.
Existing N2 jobs were left running.

## Plot correction

The near-zero Phase A / QAT annotation in `research/2fe2s/figures/energy_ladder.png`
now appears to the right of its marker, clear of the method name. The generator
is versioned at `scripts/reporting/generate_2fe_primary_figures.py` and supports
`--only-energy-ladder`. No energies were changed.

## Physical Hamiltonian and spin audit

`spin_backend_audit.json` independently checks the Hamiltonian and S² actions
against full-FCI fixtures. Complete-space Hamiltonian parity is within 4.45e-16
Eh; S² agrees exactly. An incomplete-space fixture reproduces the trap:
penalized residual 1.16e-15 Eh, physical residual 0.0390 Eh, S²=0.001523.
Projection can break commutation of H and S², so convergence of a penalized
operator does not certify a physical singlet eigenstate.

The saved October recovery vector was independently replayed without modifying
its source: E=−116.42539164869234 Eh, physical projected residual
0.09015149820624965 Eh, true S²=0.01576795817957255. The independent and PySCF
spin actions differ by only 7.62e-17 in norm. The previous rejection stands.
This diagnoses a concrete failure mode; it does not establish that every
large-space failure has only this cause.

## Comparable public benchmark and bounded replay

`benchmark_comparison.json` pins public source commits and download hashes.
The published SQD FCIDUMP matches our canonical LF Hamiltonian **byte-for-byte**,
SHA-256 `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`.
Its tables report minima −116.42170054307668 Eh for state A and
−116.45371333835925 Eh for states B/C at dimension 56,250,000. These are table
values, not independently replayed states or certified ground-state records.

The pinned Quantum Advantage Tracker records the HI-VQE hardware entry at
−116.6046821 Eh, on IBM Heron r2. The actual issue link is
[Tracker #114](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/114).
This remains a provisional comparison target, not an exhaustive global quantum
record audit or independently replayed HI-VQE result.

Three public raw sample batches were decoded with a restricted NumPy unpickler,
without executing downloaded Python. Under the documented standard Qiskit
bit-order assumption, strict 15α/15β filtering retains 37/35/31 joint pairs.
The archive lacks an embedded decoder certificate; mapping reproduction remains
open. HF-anchored projections of dimensions 38/36/32 passed residual checks
(≤1.51e-11 Eh) and independent diagonal parity (≤3.13e-13 Eh).
`public_subset_replay.json` is a **bounded pipeline replay**, not a reproduction
of the published recovered 56-million-dimensional calculation. No claim of
hardware valid-sector performance is made from this tentative decoding.

## Joint 40-qubit circuits and exact-program free costing

Three Hamiltonian-initialized, **unfitted** number-preserving recipes were built:
A sparse one-layer, B richer one-layer, C two-layer. They use adjacent fermionic
Givens rotations and same-/opposite-spin density phases. No full-CAS vector or
DMRG amplitudes are circuit inputs. The small exact-state fixture passes particle
number, nonzero opposite-spin correlation, and transpilation equivalence checks;
this is not a full 40-qubit spin certificate.

QPY circuits, generated Guppy sources, HUGR hashes, parameter manifests and SC
quotes are saved in `circuits/`. Installed `qnexus.hugr.cost_confidence` was
checked to target `Helios-1SC`; the guard and implementation hash are recorded.
The API reports these **95% confidence maximum predicted HQC costs** for future
execution of each entire joint program:

| Unfitted circuit | Pre-native CX | 10 shots | 100 shots | 500 shots |
|---|---:|---:|---:|---:|
| A | 212 | 12 | 71 | 333 |
| B | 348 | 15 | 104 | 497 |
| C | 272 | 14 | 86 | 405 |

These are estimates, not charges or guaranteed final costs. They are not separate
per-spin quotes. Fitted circuits must be recompiled and requoted before spending.

## Ideal smoke and bounded initialization scan

`ideal_smoke.json`: all three initial recipes produced only HF in 256 shots at
both MPS bond caps 64 and 128. A subsequent 27-point rotation/phase scale scan
used 512 shots per point, with a 40-half-string solve cap and no spin penalty.
The strongest raw energy, −116.24057545233704 Eh, has S²≈0.02399 and is rejected.

The screening winner passing numerical/singlet checks was A with rotation scale
1 and phase scale 4. Three new seeds, 2,048 shots each, at MPS cap 128 gave
E=−116.22176028197556 Eh, projected physical residual 5.86e-14 Eh and S²≈8.35e-32.
This is 15.944 mEh below HF but **382.922 mEh above the HI-VQE comparison**.
It is a converged small sampled-space singlet, not a full-CAS eigenstate or
evidence of quantum advantage. MPS-cap doubling is a smoke check, not a rigorous
simulator error bound. See `initialization_scan.json` for raw counts and settings.

This grid scan is not variational circuit training. It lacks a matched classical
support control and the five-seed, cost-matched promotion panel. **No hardware
promotion follows.** The screened circuit is separately compiled/costed in
`circuits_screened/`; it is still not a trained finalist.
Its separate free SC quote is also 12/71/333 predicted HQC for 10/100/500
shots at 95% confidence, with 212 pre-native CX gates.

## Next work and stop rule

Fit a materially richer Hamiltonian-driven joint circuit, with explicit spin
validation and bounded selected spaces; first verify that it can approach the
record target in ideal tests. Freeze a matched classical proposer/control,
decoder and resource budget, run the five-seed ideal panel, then recompile and
cost the exact finalist. Only a successful, affordable panel can justify asking
to use emulator/hardware credits. The current shallow initialized probes do not
support spending those credits.

## Reproduction and detached execution

Use the repository venv. Server tasks used CPUs 18–21, four PySCF/Aer threads,
single-thread BLAS, 8–16 GiB address-space caps and 10–30 minute timeouts after
checking available resources. PIDs: spin replay 4166776, public subset replay
4168355, ideal smoke 4168977, initialization scan 4170362; all exited normally.
Dedicated `*.nohup.log` files remain under this directory on the server.

Scripts: `audit_2fe2s_spin_backend.py`, `fetch_2fe2s_benchmark_data.py`,
`reproduce_public_2fe2s_subset.py`, `prepare_helios_joint_sampler.py`,
`smoke_helios_joint_ideal.py`, `scan_helios_joint_initialization.py`, all under
`scripts/validation/`. Downloaded external inputs are ignored by Git and pinned
by hash in the evidence. Re-fetch and extract before rerunning the subset replay.
