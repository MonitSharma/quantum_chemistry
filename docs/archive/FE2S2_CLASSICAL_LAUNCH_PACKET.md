# 2Fe-2S classical completion and launch packet

Status date: 2026-07-27  
External cost incurred by this lane: **0 HQC**  
Real-hardware submission status: **not authorized and not submitted**

## Scientific identity

The only Hamiltonian used here is the tracker
`2fe_2s_30e_20o.fcidump`, SHA-256
`bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`.
Its header independently fixes `NORB=20`, `NELEC=30`, and `MS2=0`, hence
40 qubits and the `(N_alpha,N_beta)=(15,15)` sector.

The tracker README identifies the chemical system as synthetic
`[Fe2S2(SCH3)4]2-`, so the molecular charge is `-2`. It describes the active
orbitals as localized-DFT orbitals generated with BP86/TZP-DKH and an sf-X2C
Hamiltonian. The FCIDUMP and README do not encode a nuclear geometry or a
separate geometry hash; that missing geometry-level provenance must remain
explicit in any paper or hardware claim.

The circuit packet transforms the tracker integrals to a converged RHF
canonical basis within the same 20-orbital space. CCSD amplitudes, LUCJ angles,
and the recovery Hamiltonian all use that transformed basis. This avoids the
common but fatal mistake of sampling in one orbital basis and diagonalizing in
another.

## Reference-energy truth table

| Energy (Eh) | Kind | Permitted claim |
|---:|---|---|
| `-116.605425` | tracker HCI submission | external selected-CI benchmark |
| `-116.60560149015248` | fresh local direct-spin0 candidate | **unconverged**, `<S^2>=0.009266`; not exact |
| `-116.6054788854` | legacy local JSON | provenance-poor historical value; not exact |
| `-116.6046821` | tracker HI-VQE | external quantum benchmark |

There is currently no certified exact FCI energy in this workspace. In
particular, the fresh 27,327-second calculation must not be called FCI truth
because its own result says `converged=false`.

## Local classical evidence

The reproducible packet generator converged RHF at
`-116.20581611847048 Eh`. A 100-cycle CCSD run reached
`-116.40570934074651 Eh` but did not converge, so it is retained only as a
documented seed/baseline. Strong multireference character is also visible in
the available natural occupations, which range from about `1.999` down to
`0.604`.

Matched Cartesian determinant-subspace comparisons use the same transformed
Hamiltonian and the same `unique-alpha x unique-beta` resource metric:

| Cartesian dimension | diagonal selected-CI error vs HCI | random-valid range vs HCI |
|---:|---:|---:|
| 16 | `378.213 mHa` | `1839.180–2136.468 mHa` |
| 64 | `375.455 mHa` | `1503.878–2371.299 mHa` |
| 256 | `374.772 mHa` | `1429.574–1778.642 mHa` |

This establishes that chemically ranked classical proposals beat uniform
random proposals by a very large margin, but it does not establish chemical
accuracy.

`pyblock2` is absent from the active WSL environment, so no local result is
mislabelled as DMRG. The exact continuation command is below.

## Open-shell recovery result

The molecule-specific test deliberately corrupted samples in two sectors:

- singlet target `(15,15)`, `S^2=0`;
- open-shell `M_S=1` target `(16,14)`, `S^2=2`.

Raw particle-valid fractions were `33.3%` and `50.0%`. S-CORE restored both to
`100%` particle validity. A necessary Fe-S correction was added: after
particle repair, each spatial occupation pattern is explicitly closed under
all alpha/beta assignments of its singly occupied orbitals. With this spin
closure, the solver returned `S^2=0.0000375` and `2.0000615`, both inside the
frozen `0.005` tolerance. Particle recovery without this closure returned the
wrong spin and is forbidden for production.

## Frozen 40-qubit cost candidate

Candidate: `fe2s2-spanning-r1-ccsd-seeded`

- 40 qubits, one LUCJ repetition;
- a maximum-weight 19-edge same-spin spanning tree;
- 20 on-site plus 19 spanning opposite-spin pairs;
- 2,292 pre-fusion two-qubit gates;
- circuit SHA-256
  `ea10e54db3f9c09e896360b136bf1956b85fb300be4dc34ad391aef4e1716471`;
- all amplitudes and angles were generated from this 2Fe-2S FCIDUMP; no N2
  angles were reused;
- generated Guppy source compiles locally to a 941,983-byte HUGR package.

This is a **frozen cost candidate**, not yet a scientific finalist: its CCSD
seed is unconverged and it has not passed an ideal sampling test. Helios-1SC
costing completed at 95% confidence: 1/10/50/100 shots cost
12/69/325/644 HQC, respectively. With the frozen 5% margin, the 100-shot
maximum is 676.2 HQC. Those labels and gates must not be weakened.

## Reproducible commands

Run the classical packet from WSL:

```bash
cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge
FCIDUMP=/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems/hamiltonians/2fe_2s/2fe_2s_30e_20o.fcidump
TRACKER=/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems

OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 \
  ./.venv-qtm/bin/python chemistry/fe2s2/prepare_fe2s2_campaign.py \
  --fcidump "$FCIDUMP" \
  --tracker-readme "$TRACKER/hamiltonians/2fe_2s/README.md" \
  --tracker-submissions "$TRACKER/submissions.json" \
  --output-dir results/fe2s2_classical \
  --threads 8

OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 \
  ./.venv-qtm/bin/python chemistry/fe2s2/test_open_shell_recovery.py \
  --system results/fe2s2_classical/fe2s2_40q_rhf_basis.npz \
  --output results/fe2s2_classical/OPEN_SHELL_RECOVERY_TEST.json \
  --shots 12 --flip-probability 0.04 --seed 2718
```

After interactive `qnx login`, the following program makes free SC queries
only. It contains no execute API:

```bash
./.venv-qtm/bin/python chemistry/fe2s2/cost_fe2s2_finalist_helios.py \
  --manifest results/fe2s2_classical/FE2S2_CAMPAIGN_MANIFEST.json \
  --output results/fe2s2_classical/HELIOS_1SC_COST.json \
  --shots 1,10,50,100 \
  --hardware-cap-hqc 1000 --cost-margin 1.05
```

The cost program refuses changed hashes and limits its recommended shot count
to the largest queried anchor whose 5% margin fits within 1,000 HQC. It never
authorizes execution. A later hardware request must state the exact circuit
hash, scientific purpose, SC prediction, hard cap, and request explicit user
approval.

For the missing DMRG baseline, first install a compatible `pyblock2` in a
separate controlled WSL/HPC environment, then run:

```bash
python chemistry/validate/run_dmrg_benchmarks.py \
  --hamiltonian-root "$TRACKER/hamiltonians/2fe_2s" \
  --results-dir results/fe2s2_dmrg \
  --only 2fe2s --profile smoke --threads 8 \
  --orderings fiedler --seeds 1234
```

Only if the smoke converges should the profile advance to `laptop`, followed
by the reverse zero-noise schedule already encoded in the driver.

## Remaining gates, in order

1. Obtain a converged molecule-specific CCSD seed or explicitly replace it
   with a converged DMRG-covariance/selected-CI seed; regenerate and re-freeze
   if the circuit changes.
2. Complete DMRG `M=250,500` smoke and then a staged/reverse convergence study.
3. Run a local tensor-network or other non-statevector ideal sampling smoke;
   40 qubits must never be sent through a dense statevector assumption.
4. If the scientific finalist changes, re-run SC costing—but do not execute
   the pilot—only after all provenance, particle, spin, returned-shot and
   duplicate-job gates pass.
5. Present the exact at-most-1,000-HQC hardware envelope for explicit user
   approval. No real-hardware job is pre-authorized.

The highest-value next decision is whether to fund/install a controlled
`pyblock2` environment. A converged DMRG ordering/covariance baseline would
both strengthen the classical result and replace the unconverged CCSD seed in
the 40-qubit spanning candidate.
