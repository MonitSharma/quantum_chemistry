# 4Fe-4S classical-first runbook

This runbook rebuilds the local 4Fe-4S evidence and prepares the next launch
gate. It is **not** authorization for a Nexus, Helios-1E or real-hardware job.
Both commands below are local and spend zero HQC.

## Frozen identity

- Tracker instance: `4fe_4s_54e_36o`
- Active space: 54 electrons in 36 spatial orbitals
- Sector: `MS2=0`; the present recovery target is singlet `S=0`
- System qubits: 72 before implementation ancillas
- Expected FCIDUMP SHA-256:
  `4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53`
- Orbital provenance: localized Fe 3d and S 3p active orbitals from a
  BP86/TZP-DKH calculation with an sf-X2C Hamiltonian, as recorded in the
  tracker Hamiltonian README.

Stop if the header or hash differs.

## Rebuild the sparse candidate evidence

From WSL, in the repository root:

```bash
FCIDUMP=/absolute/path/to/4fe_4s_54e_36o.fcidump

.venv-qtm/bin/python chemistry/reduced/evaluate_4fe4s_candidates.py \
  --fcidump "$FCIDUMP"
```

The program:

1. verifies the full FCIDUMP identity and the 36x36 screening matrix;
2. constructs a frozen-core CAS(8e,8o) proxy in an active-RHF basis;
3. compares one costed sparse chain and three complementary connected spanning
   trees at 50, 100, 500 and 2,000 shots over three fixed seeds;
4. applies a predeclared 3% independent bit-flip proxy and three S-CORE
   iterations targeting `S²=0`;
5. compiles the same circuit structures at 72 qubits only to count gates; and
6. writes `results/4fe4s_classical_first/candidate_results.json`.

Reduced-space energy and support are architecture diagnostics only. They must
never be reported as accuracy or support for the full 54e/36o Hamiltonian.

## Rebuild the evidence/launch packet

```bash
TRACKER_SUBMISSIONS=/absolute/path/to/tracker/submissions.json

.venv-qtm/bin/python chemistry/validate/build_4fe4s_launch_packet.py \
  --fcidump "$FCIDUMP" \
  --tracker-submissions "$TRACKER_SUBMISSIONS"
```

This verifies hashes and writes:

- `results/4fe4s_classical_first/launch_packet.json`
- `results/4fe4s_classical_first/README.md`

The packet keeps RHF, CISD, two unconverged local DMRG runs, tracker SQD and
TrimCI in the full 54e/36o table. There is currently no full-system HCI/SHCI
artifact, and TrimCI is not relabelled as HCI.

## Current stop decision

The existing Helios-1SC measurement for `S-r1` is:

- 25 HQC for 1 shot;
- 1,981 HQC for 100 shots;
- 95% reported confidence;
- approximately 50 shots under a 1,000-HQC hard cap.

The final molecule-specific parameter program still requires a fresh exact
Helios-1SC cost. Do not submit it. A 72-qubit launch remains blocked until all
of the following pass:

1. the 2Fe-2S 40-qubit pipeline de-risk succeeds;
2. molecule-specific parameters, pair lists, circuit and HUGR hashes are frozen;
3. the exact frozen HUGR passes Helios-1SC and fits the declared cap;
4. spin-aware recovery and support thresholds are fixed prospectively;
5. a full-system MPS or equivalent support diagnostic shows that the affordable
   shot count can populate a useful determinant space; and
6. the user explicitly approves any real-hardware submission.

If those gates do not pass, the correct outcome is a classical stretch-target
result plus a quantified hardware infeasibility finding—not an underpowered
72-qubit energy run.

## Historical DMRG checkpoint and fresh restart

The existing M=250,500 JSON is historical non-converged evidence. Its raw
status says `running`, but the recorded scratch directory is absent and no
matching DMRG process is active. It is **not resumable**. Do not edit the raw
JSON to make it look complete and do not reuse its result directory.

If a fresh local/HPC restart is chosen, use the controlled block2 environment,
a new Linux-local result root, and the required Hamiltonian root:

```bash
REPO=/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge
HAMILTONIAN_ROOT=/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems/hamiltonians/4fe_4s
RUN_ROOT=/home/monitsharma/4fe4s-dmrg/$(date -u +%Y%m%dT%H%M%SZ)

cd "$REPO"
test "$(sha256sum "$HAMILTONIAN_ROOT/4fe_4s_54e_36o.fcidump" | cut -d' ' -f1)" = \
  "4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53"
mkdir -p "$RUN_ROOT"

OMP_NUM_THREADS=8 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  /home/monitsharma/.venv-block2/bin/python \
    chemistry/validate/run_dmrg_benchmarks.py \
    --hamiltonian-root "$HAMILTONIAN_ROOT" \
    --results-dir "$RUN_ROOT" \
    --only 4fe4s --profile smoke \
    --threads 8 --orderings fiedler --seeds 1234
```

This is a fresh M=250,500 smoke, not a continuation. Preserve the old JSON
separately. Inspect the new resource and convergence measurements before
starting a separate laptop-profile run. The 96 GB-stack HPC profile is not
suitable for the current 25 GiB WSL environment.

After the molecule-specific parameters are frozen, the free structure-only SC
check can be refreshed with:

```bash
.venv-qtm/bin/python chemistry/sqd/cost_full_lucj.py \
  --variants S-r1 \
  --out results/4fe4s_classical_first/s_chain_sc_recost.json
```

That command contacts Nexus and is therefore intentionally not run by the local
classical audit. It still uses placeholder amplitudes; it verifies the exact
`S-r1` architecture, but it does not replace the final frozen-HUGR cost.
