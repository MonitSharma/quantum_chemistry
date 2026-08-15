# BUDGET-SQD Phase B5 master protocol

Status: active zero-HQC research protocol, fail-closed before emulator or physical execution.

Branch: `main`  
System: `2fe_2s_30e_20o`  
Starting checkpoint: `aac0c8072f090fb27351ea617820d18b2d53aa8d`  
Canonical FCIDUMP SHA-256: `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`

## Mission and claim boundary

The objective is a defensible BUDGET-SQD-assisted improvement on the live
Quantum Advantage Tracker quantum/hybrid variational energy for the exact
canonical `[2Fe-2S]` Hamiltonian. The immediate target is a variational energy
below the refreshed live quantum record; a claim of quantum advantage requires
a separate matched-resource audit. N2 is out of scope. The `autosqd` branch is
isolated and is not part of this campaign.

The frozen B4 evidence remains the baseline:

- Dice/SHCI reached `-116.5277641139 Eh` at 1,573,366 determinants. The
  retained checkpoint has since been exported and independently decoded as a
  ranked determinant/coefficient state at `-116.5277641310 Eh`; see
  `results/qat_phase_b5_2fe2s/dice/dice_export_manifest.json`.
- The strongest historical quantum-seeded SCI result is
  `-116.3585710099624 Eh`.
- As the historical B4 baseline, the best committed hardware-realistic local
  Givens sampler reached `-116.31921386990427 Eh` at `K=500`. The strongest
  verified canonical zero-HQC recovery endpoint is the G8/D32
  measured-support trajectory at `-116.42138990799783 Eh` and `K=25000`; it
  remains above the local gate and is not an emulator or physical result.
  Historical K=25,000 walk continuations are retained only when their sample
  archive and canonical-basis provenance are explicitly validated.
- The B4 disposition is
  `2FE2S_QAT_PATH_VALID_HQC_EXTENSION_REQUIRED`.

These values are evidence, not permanent targets. The live Tracker must be
refreshed immediately before any final decision.

## Non-negotiable execution rules

1. Preserve all B1–B4 artifacts and raw provider responses.
2. Do not submit emulator or physical jobs while the local correlated-sampler
   gate is closed.
3. Do not move the scientific problem to N2.
4. Do not train on physical test output or use physical samples to choose a
   prospective circuit.
5. Do not use PT2 as the final Tracker energy; the reported endpoint is an
   explicit variational Rayleigh quotient in a frozen determinant subspace.
6. Do not pool emulator and physical replicates.
7. Do not exceed 120 HQC on the emulator or 150 HQC on physical hardware
   without a separately approved extension.
8. Never overwrite a raw quantum artifact or silently change determinant
   ordering, Hamiltonian, orbital basis, circuit, or recovery thresholds after
   a gate is frozen.

## Phase A — freeze and audit

The Phase A audit is recorded in
`results/qat_phase_b5_2fe2s/phase_a_environment.json`. At the checkpoint,
the B4 validator passed and the regression suite reported `68 passed, 19
deselected`; Phase B5 has spent zero provider/HQC resources. The machine state
is tracked in `global_state.json`, initially `REFERENCE_INCOMPLETE`.

The B5 directory is partitioned so that reference data, sampler design, local
sampling, recovery, provider evidence, figures, tables, and accounting remain
separate. Existing B1–B4 directories are immutable evidence strata.

## Phase B — target-state reference

Before new quantum execution, attempt the following in order:

1. The 1.57M Dice run has been exported and verified. Preserve
   `results/qat_phase_b5_2fe2s/dice/dets.bin`, its parser manifest, and the
   ranked top-10,000 CSV; do not regenerate or reorder this reference unless a
   documented parser defect is found.
2. Inspect the accessible block2 DMRG MPS. Export one- and two-body observables,
   spin-resolved quantities when the symmetry/API supports them, orbital
   correlation information, and ranked CSF/determinant samples. Keep its
   partial/non-converged status explicit.
3. Inspect the public Davidson reproduction at
   `https://github.com/Osgood001/2fe2s-variational-benchmark`. If the exact
   vector is obtainable, verify its SHA-256, shape, norm, and Rayleigh energy.
   Estimate memory first; do not force severe swap.
4. Build ranked target sets at 1,000, 5,000, 10,000, 50,000, and 100,000
   determinants where the reference supports them. Each row must retain alpha
   bits, beta bits, coefficient, absolute coefficient, rank, excitation rank,
   and alpha/beta rank components.
5. Compute coefficient mass `W(S) = sum_{d in S} |c_d|^2` using a normalized
   reference. Counts alone are not sufficient.
6. Create a consensus only across compatible RHF orbital bases and record any
   source that cannot be merged.

## Phase C — correlation structure

For the reference and frozen historical samples, compute excitation-rank
distributions, rank and spin-class coefficient mass, mixed-spin target support,
and target coefficient mass captured by the generation-2 baseline. Construct
independently motivated sparse graphs using available occupation covariance,
mutual information, two-RDM cumulants, determinant-transition frequency,
mixed-spin excitation frequency, and Dice/HCI importance. Candidate edge sets
must include explicit alpha-beta Jastrow edges and be screened at 8, 16, 24,
32, 48, and 64 edges where meaningful.

The required narrative artifact is
`results/qat_phase_b5_2fe2s/correlations/TARGET_SUPPORT_GAP_REPORT.md`.
Fe/S orbital labels must not be invented without provenance.

## Phase D — correlated sampler

The generation-2 separate alpha/beta Givens circuit is the baseline, not the
main research direction. The primary family is a sparse, number-preserving
non-Gaussian LUCJ circuit:

```
|psi> = (U exp(iJ) U^dagger) |HF>
```

with the explicitly labeled `G-J-G` ordering retained only as a historical
exploratory baseline. The canonical local implementation uses the circuit
order `U^dagger`, `J`, `U`; this is equivalent to the validated LUCJ operator
ordering when operators act right-to-left. See the primary LUCJ paper and the
ffsim/Qiskit implementation linked below.
The J layer must contain genuine number-number terms, including same-spin and
cross-spin terms such as `exp(-i theta[p,q] n[p,alpha] n[q,beta])`.
The existing `chemistry/sqd/lucj.py` and `chemistry/sqd/lucj_to_guppy.py` are
starting points, but the 2Fe–2S implementation must document its orbital basis,
pair selection, parameter source, and exact circuit lineage.

For each candidate record native and compiled resource diagnostics: ZZ/RZZ or
TK2 interactions, one-qubit phase count, depth, compiled two-qubit depth, and
total entangling gates. CX count alone is not the hardware metric. Explore
one and two correlated layers, same-spin-only, cross-spin-only, and combined
families. A secondary compressed paired/double-excitation family may be used,
but the prior naive 80-pattern/1280-CX construction is not acceptable as-is.

## Phase E–G — local optimization and recovery

Freeze a design/validation split and random seed before optimization. Optimize
downstream fixed-budget recovery, not raw sample entropy or tiny-space energy.
The objective combines coefficient-weight coverage, mixed-spin and higher-rank
support, determinant diversity, fixed-K variational energy, and hardware cost.

Use staged local screening (1,000, then 10,000, then 50,000–100,000 shots when
feasible) and prune candidates that do not materially improve correlated
support, target mass, or downstream recovery. The recovery layer starts from
unique sampled determinants, adds controlled connected singles/doubles and
justified higher-rank descendants, and ranks expansions with HCI/EN2/CIPSI or
ASCI-style scores. Evaluate matched budgets including `K=500, 1000, 2500,
5000, 10000, 25000, 50000, 100000` when computationally feasible.

At every budget include Dice/SHCI, HCI, EN/CIPSI, random-matched, and
excitation-matched random controls. The final energy is always the variational
Rayleigh quotient in the explicit subspace.

## Local gate before HQC

The gate remains closed unless a correlated candidate demonstrates substantial
improvement over generation-2 in mixed-spin important targets, rank-2/3/4
support, and coefficient mass, together with a large downstream recovery
improvement. The automatic trajectory screen is approximately
`E_local_recovered <= -116.58 Eh`; candidates worse than about `-116.55 Eh`
remain local. Hardware cost must be assessed for suitable H2 and Helios
families before any provider authorization.

The machine state may move to `LOCAL_SAMPLER_PROMISING` only when the support,
target-mass, recovery-energy, and cost evidence is complete and reproducible.

## Emulator gate

Only after the local gate passes may the campaign request a fresh cost and run
the emulator. The hard ceiling is 120 HQC, with a soft cap of 80 HQC. Submit
one 50-shot candidate first, analyze it completely, and authorize a second
candidate only if needed. A third 50-shot discriminator requires a specific
pre-registered unresolved question. The primary endpoint is recovered
variational energy under the frozen recovery protocol; also record sector
validity, target mass, mixed-spin hits, ranks, and useful unique determinants.
An emulator result at or below approximately `-116.595 Eh`, or a crossing of
the refreshed live quantum target, is required before physical escalation.

## Physical gate

Before any physical job, commit
`docs/BUDGET_SQD_2FE2S_QAT_PHYSICAL_PROTOCOL_V2.md` containing the live target,
Hamiltonian and basis certificates, exact circuit/parameters/Jastrow graph,
HUGR hash, backend, shots, ranking, recovery, controls, stopping rules, and
HQC budget. Physical execution is sequential, begins at 50 shots unless a
prospective cost analysis proves another count, and is capped at 150 HQC. H2
and Helios are compared using native resource estimates and transfer evidence;
neither is automatically preferred.

## Certification, adversarial audit, and submission

Every prospective result must include energy, determinant count, coefficient and
determinant-manifest hashes, Hamiltonian/basis hashes, job IDs, sample hash,
shots, HQC, runtime, hardware, and residual. Independently replay the Rayleigh
quotient to `1e-9 Eh` where possible (`1e-8 Eh` maximum). Audit HF-only,
strongest-classical, Dice, HCI/EN, and random matched controls at the same
budget. Refresh the live Tracker immediately before declaring success.

If the certified energy beats the live quantum target, build
`results/qat_final_2fe2s_submission/` and stop at
`QAT_SUBMISSION_READY_FOR_HUMAN_REVIEW`; do not automatically post an issue.
If the path remains scientifically strong but the automatic caps are
insufficient, stop at
`2FE2S_QAT_ADDITIONAL_RESOURCE_EXTENSION_REQUIRED` with an exact experiment,
expected benefit, and HQC request. Do not use a generic “backend blocked”
disposition until the adaptive alternatives above have been exhausted.

## External method references

The LUCJ implementation should be checked against the primary LUCJ paper,
the current ffsim LUCJ/number-number APIs, and the existing package emitter
before circuits are frozen:

- [LUCJ paper](https://pubs.rsc.org/en/content/articlepdf/2023/sc/d3sc02516k)
- [ffsim LUCJ and number-number API](https://qiskit-community.github.io/ffsim/dev/api/ffsim.html)
- [Quantum Advantage Tracker participation requirements](https://quantum-advantage-tracker.github.io/participate)

All B5 decisions are recorded in `results/qat_phase_b5_2fe2s/global_state.json`.
