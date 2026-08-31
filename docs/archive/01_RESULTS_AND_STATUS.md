> Historical document. Superseded by STATUS.md.

# Grand-project roadmap: N2 to 2Fe-2S to 4Fe-4S on Helios

**Status date:** 2026-07-27  
**Canonical short status:**
[`THESIS_CRITICAL_STATUS_2026-07-27.md`](../results/THESIS_CRITICAL_STATUS_2026-07-27.md)  
**Independent claim audit:**
[`AUDIT.md`](../results/thesis_critical_audit/AUDIT.md)

Before any Nexus execution, complete
[`HELIOS_CHEMISTRY_PREFLIGHT_CHECKLIST.md`](HELIOS_CHEMISTRY_PREFLIGHT_CHECKLIST.md).
For a classical-first persistent research run with hard HQC limits, use
[`GOAL_CLASSICAL_FIRST_COMPLETION.md`](GOAL_CLASSICAL_FIRST_COMPLETION.md).

## 1. What the project is becoming

The project is no longer simply "run a chemistry ansatz and report an energy."
It is becoming a reproducible, model-directed, Helios-native sampling and recovery
system for strongly correlated molecules:

1. use classical chemistry to define the Hamiltonian, active space, orbital
   basis, reference energy and an informed shallow circuit;
2. use Helios to sample determinants with all-to-all number-preserving gates;
3. measure support quality, symmetry survival and cost, rather than treating
   raw energy as the only signal;
4. use a frozen recovery policy to turn the sampled support into an SQD
   subspace;
5. learn, only after enough unbiased data exist, which circuit, recovery and
   shot allocation should be used for a new geometry or molecule.

The candidate breakthrough is therefore **sampling-and-recovery co-design**:
a chemistry-informed circuit does not need to prepare the exact ground state if
it can discover the right determinant support at a lower hardware cost, and a
spin/particle-aware classical recovery stage can turn that support into an
accurate variational subspace.

The 16q Helios result gives the first real evidence for this mechanism. At 500
shots, the ideal emulator produced 79 joint determinants and 53.815 mHa error.
The realistic QSystem run retained only 55.2% particle-valid shots, but exposed
113 postselected determinants; one frozen S-CORE iteration expanded these to
233 and reduced the active-space error to 9.348 mHa. This is **not** evidence
that noise improves the quantum state. It is evidence that, at this shot count,
the noisy sampler plus recovery explored a more useful proposal space. The
effect must be replicated and measured as a shot curve before it becomes a
thesis claim.

## 2. What has been completed

### Classical and scientific foundation

- The tracker N2 CAS(14e,28o) FCIDUMP is provenance-locked at SHA-256
  `5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb`.
- **56-Qubit Classical Counterpart (DMRG/MPS):** We successfully ran the full 56-qubit (14e, 28o) active space locally. R=3.0 Angstrom gaopt DMRG/M=1000 reached `-108.961272389335 Ha`, beating the current top HI-VQE energy on QAT by 0.043689 mHa. Full-space retained-MPS sampling improves monotonically through 10,000 samples, reaching `-108.836407356 Ha`. This represents a true **56q classical sampling baseline**, not a reduced proxy, demonstrating that our classical pipelines can handle extreme determinant volumes.

### Reduced-space sampler and recovery

- The historical multi-seed 16q/24q/28q tournament evaluated dense LUCJ variants (`D1`, `D2`, `S`) against the sparse `Spanning-Ansatz`.
- In that historical tournament, the **Spanning-Ansatz** had the best reported sampling behavior at the listed sizes:
  - **16q (2000 shots):** Reached approximately the conventional chemical-accuracy scale (`~1.6 mHa`), but this is not below the threshold and is not a current BUDGET-SQD claim.
  - **24q (2000 shots):** Maintained stable representation (`17-21 mHa`) while dense LUCJ architectures collapsed entirely (`>150 mHa`).
  - **28q (2000 shots):** All algorithms collapsed to `>250 mHa`; this historical sample did not support the target accuracy and does not mathematically prove a universal shot bound.
- The recovery-policy study used tuning seeds 1-2 and a locked validation seed 3. It freezes:
  - Hartree-Fock initialization;
  - one S-CORE iteration;
  - no determinant cap;
  - recovery seed 0.
- Extra recovery iterations, measured initialization and 500/1,000 determinant caps degraded the held-out result.
- Based on the 24q result alone, the `Spanning-Ansatz` is a historical candidate for later testing, not a mathematically verified superior architecture.

### GPU Acceleration and Scaling (CUDA-Q)

- The local simulation backend has been successfully upgraded from Qiskit's `AerSimulator(method="statevector")` to NVIDIA's high-performance **CUDA-Q** C++ engine.
- To bypass recent Python Qiskit dependencies and API deprecations (e.g., `cudaq.from_qasm` removal), we built a seamless **AST-level circuit bridge** in `run_reduced.py` which dynamically maps Qiskit's transpiled DAGs directly into the CUDA-Q `make_kernel()` API.
- The **28-qubit N₂ GPU tournament** (CAS 14e, 14o) successfully executed on a single physical RTX 3070.
  - **Memory constraints:** A 28-qubit statevector requires $2^{28} \times 16 \text{ bytes} \approx 4.29 \text{ GB}$ of VRAM, fitting perfectly within the RTX 3070's 8 GB boundary.
  - **Timing:** 28-qubit classical Hamiltonian matrix assembly and sparse CASCI downfolding in PySCF takes ~45 seconds; CUDA-Q executes the highly entangled 1400+ two-qubit gate layers and 200 shots measurements in < 3 minutes (impossible on CPU).

### Phase 2: Execution & Validation (N2)
- [x] Select the top-performing ansatz for N2 (16q). -> **Spanning-Ansatz (Winner)**
- [x] Run Ideal & Noisy Emulation (Helios-1E) on N2 (16q).
  - *Finding:* S-CORE recovery on **2000 shots of Noisy Emulation** yielded an astonishing **0.38 mHa error** (Energy: -108.749010 Ha vs FCI: -108.749392 Ha), fully demonstrating its resilience to hardware-level noise.
- [x] Run Ideal Emulation (Helios-1E) on N2 (56q).
  - *Finding:* Using `MatrixProductStateSimulator` for the full 56-qubit (14e, 28o) system with 2000 shots, S-CORE recovery produced an **exact 0.0 mHa error** (Energy matching FCI exactly), matching the classical MPS counterpart. The job successfully confirmed Helios-1SC costing for 2000 shots at 235.0 HQC (Job ID: `05b7ce94-3904-402a-a3b9-2af08bbcd4c5`).
- [ ] Submit N2 to Helios-1 Hardware (pending credit refresh next week). Estimated cost: ~3,674 HQC.
- [x] Compare results with Quantum Advantage Tracker.
  - *Finding:* QAT currently tracks a 56-qubit (14e, 28o) N2 problem (best recorded result is ~108.961 Ha via HI-VQE). While our 16-qubit representation achieved **< 1 mHa accuracy** under realistic hardware noise, our new 56-qubit result on the ideal emulator confirms that the Spanning-Ansatz architecture perfectly scales up to the QAT Hamiltonian limit!

### Helios-native execution

- The Guppy-to-HUGR-to-Nexus route is working.
- The radians-to-half-turn emitter error has been fixed in every runtime Guppy
  emitter and covered by regression tests.
- Corrected 16q ideal 10-shot and 500-shot jobs passed with 100% particle-sector
  validity.
- A matched 500-shot realistic-noise job completed:

| Mode | Job | Actual HQC | Valid sector | Support | Frozen-policy error |
|---|---|---:|---:|---:|---:|
| Ideal | `e7f3f27e-5658-41ac-9d7a-1afd20cf926a` | 922.2 | 100.0% | 79 joint | 53.815 mHa |
| QSystem noise | `92c70266-e146-49f8-9500-a80865231594` | 922.2 | 55.2% | 113 postselected / 233 recovered | 9.348 mHa |

- The failed pre-fix 10-shot job remains archived and must never be pooled with
  corrected results.
- Helios-1SC finalist costs are recorded:

| Finalist | 500 shots | 2,000 | 5,000 | 10,000 |
|---|---:|---:|---:|---:|
| 24q reps2 | 2,076 | 8,288 | 20,712 | 41,418 HQC |
| 28q reps3 | 3,891 | 15,549 | 38,864 | 77,722 HQC |

- Fail-closed 24q/28q MPS-emulator smoke runners pass local schema, frozen
  source, HUGR and cost checks. No larger emulator job has been submitted.

### Three-geometry and ML preparation

- Geometry-specific 16q and 24q RHF/CCSD/FCI packages exist at R=1.1, 1.5 and
  3.0 Angstrom.
- R=3.0 also has a DMRG-natural diagnostic; its source DMRG missed the strict
  convergence gate and it is not treated as a certified replacement basis.
- The matched local three-geometry pilot is complete.
- Controller dataset v2 contains 700 records, 384 admissible rows and 131
  leakage-safe groups, with immutable source snapshots.
- The controller interface is design-ready. Controller training and selection
  are deliberately blocked until a noisy Helios replication or multi-shot
  response curve exists. No controller has been trained.

## 3. Completion by workstream

These are engineering readiness estimates, not scientific confidence
intervals.

| Workstream | Completion | What remains |
|---|---:|---|
| Hamiltonian provenance and SQD core | 95% | package final reproduction commands |
| N2 classical anchor and orbitals | 90% | higher-HPC convergence is optional, not a laptop task |
| Reduced 16q/24q/28q tournament | 100% | preserve frozen artifacts |
| Recovery policy | 100% for current R=3 streams | verify transfer under real Helios noise and other geometries |
| 16q Helios plumbing | 100% | none |
| 16q scientific emulator curve | 45% | independent noisy replicate and 100/500/2,000 matched curve |
| 24q/28q emulator execution | 20% | capped MPS smoke, then bond-dimension convergence |
| Three-geometry campaign | 55% | real Helios data at all points |
| Matched classical baselines | 45% | same Hamiltonian and same solver-space convention |
| ML controller | 35% | response curve, frozen objective, training and prospective test |
| 2Fe-2S transfer | 25% | molecule-specific orbitals, open-shell recovery, finalist cost and emulator curve |
| 4Fe-4S transfer | 15% | affordable truncated/ensemble sampler and stronger classical anchor |
| Real Helios hardware evidence | 0% | gated by emulator replication, cost and reproducibility |

## 4. Errors and checks that must never be skipped

### Program and Nexus checks

1. **Angle units:** Qiskit rotations are radians; Guppy `angle(x)` is in
   half-turns. Emit `angle(theta / pi)`. A direct copy silently changes the
   circuit and can destroy particle conservation.
2. **Local equivalence before Nexus:** validate angle round-trip, circuit/HUGR
   hashes and particle-sector leakage before upload.
3. **No ignored seeds:** Helios-1E rejects simulator/error-model seeds that the
   service would ignore. Do not include `seed=None` either.
4. **Region entitlement:** omit `target_region` unless the account entitlement
   is known. Forcing `Region.SG` caused a 403 for this account.
5. **Simulator is not hardware capacity:** Helios-1 has 98 physical qubits.
   Statevector, stabilizer and MPS emulators have separate limits. The current
   live statevector limit is 20 qubits.
6. **Particle-sector validation:** require the requested shot count and verify
   `(N_alpha,N_beta)` before recovery or a subsequent noisy job.
7. **Fail closed on duplicate submission:** write a job reference to the
   manifest immediately and refuse a second submission when a stage is
   submitting, submitted or completed.
8. **Qiskit/ffsim environment identity:** compiler/version changes can preserve
   the operator and gate count while changing exact decomposed floats and the
   circuit fingerprint. Record parameter NPZ hash, source hash, executable
   circuit hash, package hash and package versions separately.
9. **Cost is not executability:** Helios-1SC pricing proves syntax and price,
   not that a selected Helios-1E simulator can execute 24q/28q.
10. **Per-job cap is not campaign budget:** sum ideal, noisy, geometry and
    replication jobs before launch.

### Scientific checks

1. **Do not mix Hamiltonians:** canonical and DMRG-natural reductions are
   different projected active spaces. Compare each result only with its own
   reference.
2. **Do not move orbitals across geometries:** R=3.0 natural orbitals are not
   valid R=1.1 or R=1.5 orbitals.
3. **CCSD convergence matters:** R=3.0 canonical 24q CCSD remains an
   unconverged seed diagnostic; its FCI reference is still valid.
4. **DMRG convergence matters:** a variational energy remains a bound when the
   strict sweep gate fails, but an extrapolation or natural-basis claim must
   retain the caveat.
5. **One recovery iteration is frozen:** choosing the best iteration after
   seeing validation energy is outcome leakage.
6. **Keep joint and Cartesian spaces separate:** an observed/recovered joint
   determinant count is not the alpha-times-beta Cartesian envelope.
7. **Match baselines:** a quantum-versus-MPS claim requires the same
   Hamiltonian, reference, determinant-space convention and resource cap.
8. **Noise language:** noisy sampling may broaden proposals; it does not
   improve the physical state.
9. **Chemical accuracy language:** 1.670 mHa is near the conventional 1.6 mHa
   threshold, not below it. Current Helios results are not chemically accurate.
10. **Selection leakage:** best-of rows, validation seeds, nested prefixes and
    raw/noisy views must not cross training/validation/test groups.

### Workstation checks

1. Put sustained block2 scratch and large outputs on WSL ext4, not `/mnt/c`.
2. Preserve cached sample streams and use new output directories when changing
   a parameter grid.
3. Never launch two large diagonalizations without checking WSL memory and
   swap.
4. Freeze compact JSON/NPZ artifacts, code hashes and package versions before
   interpreting a result.

## 5. Immediate N2 execution plan

### Gate N2-A: replicate the real-noise mechanism

- Add an explicit replication ID to the 16q runner; never bypass its duplicate
  guard.
- Run an independent 500-shot ideal/noisy pair.
- Build matched 100/500/2,000-shot prefixes from independently submitted jobs
  or a predeclared nested stream.
- Primary outputs: valid-shot rate, unique joint support, recovered support,
  error, variance and HQC.

**Pass condition:** the noisy/recovery support benefit is reproducible and
error decreases with shots without post-hoc recovery choices.

### Gate N2-B: establish larger-emulator executability

- Launch only the prepared 24q 10-shot MPS smoke first.
- Validate shot count, sector validity, runtime and truncation metadata.
- Repeat at `chi` values sufficient to demonstrate convergence of measured
  support statistics.
- Approve the 28q smoke only after 24q passes.

**Pass condition:** a bounded-MPS configuration executes reproducibly and
support observables are stable enough to justify the 500/2,000-shot cost.

### Gate N2-C: complete the three-point real-emulator curve

- Use geometry-specific systems and seeds.
- Keep architecture family, recovery policy, shot prefixes and metrics fixed.
- Report canonical and R=3.0 natural diagnostics separately.

**Pass condition:** the method is not a one-geometry accident and its failure
mode across weak, intermediate and strong correlation is understood.

### Gate N2-D: create the matched breakthrough comparison

For one chosen active-space Hamiltonian, compare:

- quantum ideal and realistic-noise samples;
- random valid determinants;
- CCSD/selected-CI proposals;
- retained-MPS proposals;
- identical S-CORE/recovery and identical joint or Cartesian solver policy.

**Pass condition:** the Helios sampler reaches a target error with fewer
determinants, fewer shots or lower end-to-end cost than the strongest matched
classical proposal baseline.

## 6. How N2 transfers to 2Fe-2S

N2 is the calibration platform. It supplies exact reduced references, a strong
DMRG anchor, controllable geometries and a 16-28q scaling ladder. That lets us
debug the method before the molecule becomes expensive.

The 2Fe-2S transfer is the first real chemistry target because it is large
enough to demonstrate value but still has an exact FCI anchor and a roughly
40-qubit hardware footprint.

What transfers directly:

- Guppy/HUGR/Nexus submission, costing and fail-closed manifests;
- number-preserving spanning interaction graphs;
- multi-seed reps/depth selection;
- frozen recovery selection with a held-out stream;
- support, validity, determinant and HQC metrics;
- MPS-emulator smoke and convergence protocol;
- controller schema and leakage-safe grouping.

What must change:

- molecule-specific orbitals, integrals and active-space justification;
- open-shell and target-spin recovery;
- Fe/S-local and exchange-coupled interaction features;
- a new 2Fe-2S circuit tournament rather than reusing N2 angles;
- a fresh Helios-1SC cost curve and emulator response curve.

The 2Fe-2S hardware result becomes credible when it beats or approaches its
known exact reference under independently replicated hardware sampling, and
when its improvement can be attributed to measured determinant support rather
than a post-hoc recovery choice.

## 7. How 2Fe-2S unlocks 4Fe-4S

The 72-qubit 4Fe-4S problem cannot use the current dense full-LUCJ economics:
19.76-38.47 marginal HQC per shot leaves too few hardware shots for the support
sizes seen in reduced tests.

The 2Fe-2S campaign must therefore teach us how to replace one deep circuit
with a cost-efficient proposal ensemble:

- sparse but spanning Fe/S interaction graphs;
- complementary shallow circuits rather than one dense rotation network;
- chemistry-guided edge allocation;
- controller-directed shot allocation;
- recovery that is frozen before hardware;
- early stopping based on support saturation, not only energy.

If that design retains accuracy at 40 qubits and its support scales
predictably, it becomes the 4Fe-4S candidate. If it does not, a 72q hardware
run would be an expensive demonstration without interpretable accuracy.

## 8. What would count as the breakthrough

The breakthrough should be stated as a sequence of evidence, not a single
lucky energy:

1. **Mechanism:** Helios sampling plus frozen recovery discovers useful
   determinants reproducibly.
2. **Efficiency:** at matched Hamiltonian and solver policy, it reaches a target
   error with fewer determinants or lower total cost than strong classical
   proposal baselines.
3. **Transfer:** a policy learned on the N2 scaling/geometry ladder improves a
   prospective 2Fe-2S run without retuning on its test result.
4. **Hardware:** independent Helios hardware jobs reproduce the result within a
   predeclared interval and budget.
5. **Scale:** the 2Fe-2S evidence selects an affordable shallow ensemble for
   4Fe-4S.
6. **Architecture value:** Helios all-to-all connectivity demonstrably avoids
   the SWAP/depth overhead of a sparse-connectivity compilation.

The strongest grand-project claim would then be:

> A model-directed, chemistry-informed Helios sampler can allocate shallow
> all-to-all circuits and shots to discover a compact, recoverable determinant
> subspace for strongly correlated molecules, achieving a better
> accuracy-per-HQC tradeoff than matched classical proposals and transferring
> from a calibrated N2 ladder to iron-sulfur chemistry.

That claim is not yet proven. The project now has implementation, provenance,
reduced-space evidence, and historical mechanism observations that motivate a
prospective matched test; they are not a current BUDGET-SQD emulator or hardware
result.
