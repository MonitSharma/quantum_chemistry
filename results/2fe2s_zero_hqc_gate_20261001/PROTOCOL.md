# Zero-HQC 2Fe–2S feasibility and free costing

Authorized by the user on 2026-10-01. No paid emulator or hardware execution.
This is a new feasibility study; historical no-promotion protocols remain intact.

## Target and identity

Use the full CAS(30e,20o), 15 alpha / 15 beta electrons and the canonical
FCIDUMP SHA-256 `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`.
The recorded HI-VQE comparison is −116.6046821 Eh, with a proposed 0.2 mEh
headroom target of −116.6048821 Eh. This is the repository's recorded target;
refresh the live benchmark before any paid campaign or external record claim.

## Classical ideal-sampling test

Copy the replay-certified M=2000 KET_BEST checkpoint; fingerprint the source
before and after. Convert SU2 to SZ in the copy. Sample determinants directly
using Block2 StochasticPDMRG |MPS|² sampling, not a truncated CSF table and not
the full-space Davidson vector. Canonicalize occupations using the stored
Fiedler permutation. Require every draw to contain 15 alpha and 15 beta electrons.

Use seeds 20261001, 20261002, 20261003. For each seed, draw 8,192 joint
configurations: alpha of the first 4,096 and beta of a disjoint subsequent
4,096 form independent spin streams. Retain the original joint samples for
diagnostics. Raw nested per-spin prefixes: 128, 256, 512, 1024, 2048, 4096.
Use the common union of alpha/beta strings for spin-exchange-symmetric SQD.
The product space is capped at 4,000,000 determinants. A capped point is not
an energy result or proof of a universal method failure.

For solved points, record Rayleigh energy, eigenvalue, projected residual,
spin expectation and resource use. An energy crossing requires projected
residual <1e−7 Eh and |S²|<1e−5. These are selected-space checks, not a full
ground-state certificate. Spin-exchange symmetry alone is not a singlet proof.

## Cost-matched bounded recovery

Free syntax-checker quotes determine per-replicate ideal sample counts:
590, 330, 228 shots per spin, corresponding to one/two/three scaffold blocks.
Freeze these counts before looking at selected-space energies.
For each count and each seed, apply two classical selected-CI expansions.
Keep all initial strings. Add at most 256 strings per iteration; hard cap
1,400 half-strings. Select the smallest threshold in the grid
0.1, 0.05, 0.02, 0.01, 0.005, 0.002, 0.001, 0.0005, 0.0002, 0.0001 that
fits the resource cap. This threshold choice uses size only, not final energy.
The HF-only control receives identical bounded expansion.
Report no growth, unconverged solves, spin violations and resource caps.

These are ideal sampling plus specified finite recovery tests, not a general
upper bound on everything a quantum circuit or unrestricted classical recovery
could achieve. A successful ideal test is necessary evidence for this design,
not proof that the proposed shallow circuit reproduces the MPS distribution.

## Free costing

Compile explicit 20-qubit circuits with 15 occupied qubits and one, two, or
three blocks. Each block has 20 occupation-preserving mixers with changing
matchings and 10 within-spin density phases. Check the Qiskit mixer
decomposition up to global phase. Upload Guppy/HUGR programs and call only
qnexus.hugr.cost_confidence, served by Helios-1SC for target Helios-1.
Never call start_execute_job or another execution endpoint.

Scaffold angles are deterministic and unfitted. All initial references have
15 occupied qubits, but fitted angles/reference layouts can change compiled
cost. Requote the actual trained program before proposing a paid campaign.
Quotes here are for Helios-1 hardware; do not assert an identical emulator
charge without checking its billing rules.

## Resources and decision

Server inspection: LHC-104-070, branch 2fe2s, pre-existing changes preserved.
N2 workers use physical CPUs 0–17 and 36–53. Use CPUs 18–25 for the initial
sampler/raw curve; at most eight OpenMP threads, BLAS threads one, 64 GiB
address-space limit, nice=5. Use nohup, dedicated logs and PID files.
No scheduler was found. Source wavefunctions and N2 work remain untouched.

Hold paid work unless the ideal cost-matched pipeline crosses the target
repeatably, a fitted circuit reproduces the required useful sampling at that
budget, and noise validation passes. Failure within this bounded study does
not rule out different circuit families or greater classical recovery budgets.
