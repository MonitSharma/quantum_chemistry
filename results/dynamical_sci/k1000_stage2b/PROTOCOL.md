# Stage 2b protocol: expanded-candidate K_C=1000 dynamics

**Classification:** `EXPLORATORY_K1000_STAGE2B_EXPANDED_CANDIDATE_PANEL` (exploratory, not confirmatory).

## Frozen state and Hamiltonian

- Existing repository branch: `2fe2s`; run based on commit `f80fa0868946591ef06f3af01e53ea26ca40ec6f`.
- Start from the committed K_C=1000 determinant manifest and `core_coefficients.npy`; no SCI regeneration.
- Core hash: `b5fda58727e63135567bae926624c60a11812367ebce81a79e6e3d9fd6f03f81`.
- Ordered core hash: `194eee3e31c832c95c843eb963142a756f2252e414cce597877c48cf02d7272c`.
- Hamiltonian SHA-256: `60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba`.
- Frozen core energy: `-116.32894235281775 Eh`; reconstructed coefficient norm: 1.

## Candidate and propagation support

- Arm A is the existing signed residual plus bounded two-hop EN proposer, beam size 100.
- Retain its top L=10,000 novel determinants in existing deterministic score order.
- Freeze the common propagation support as the ordered 1,000 core determinants followed by Arm A's top 10,000; all B/C/E calculations use the same 11,000 determinants and same projected sparse Hamiltonian.
- Arm A energy controls use its own top B candidates for B={100,250,500,1000}.
- B, C, and E select only external determinants by descending probability, with deterministic determinant-bitstring tie breaks. Every selected support is rediagonalized with the same sparse eigensolver (`tol=1e-9`); residual acceptance threshold is `2e-8 Eh`.

## Dynamics configurations

- Evaluate each time separately: `t={0.1,0.25,0.5,1.0}` atomic units. Never average probabilities across times for selection.
- B: exact incoherent determinant ensemble weighted by `|c_i|^2`.
- C: coherent packets of sizes `{2,4,8}`. References use the existing deterministic descending coefficient-magnitude ordering; signed SCI coefficients are retained within each packet.
- E: existing determinant-basis phase-scrambled propagation, 4 slices and 128 seeded trajectories per time. The seed is `20260927 + round(1000*t)`; record the marginal probability standard error.
- The static `|c_i|^2` D control is omitted from repeated energy evaluation because it has no support outside the frozen core.
- Hybrid: for each B/time/packet-size, use `ceil(B/2)` A-ranked candidates and `floor(B/2)` new C-ranked candidates, then fill C-first and A-second to exactly B unique additions. Report both construction origin and membership in A-top-B/C-top-B.

## Recorded outputs

`energy_results.csv`, `contrasts.csv`, `support_overlap.csv`, `a_rank_diagnostics.csv`, `selected_determinants.csv`, `probability_diagnostics.csv`, `hybrid_diagnostics.csv`, and compressed `probability_distributions.npz`; `summary.json` and `resource_summary.json` contain hashes, exact command, versions, thread environment, timing, RSS, and status. `REPORT.md` summarizes all cells and the decision. Checkpoints under `cache/` and `probabilities/` permit resuming after interruption.

## Execution and scope

The full run used `nohup`, the repository's existing `.venv`, and `MKL_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1`. PID and log are `job.pid` and `nohup.log`. No quantum hardware, cloud, provider API, emulator, Phase-B data, or full-CAS oracle was accessed.

The propagation universe comes from Arm A's top 10,000 candidates. The experiment tests whether dynamics promotes useful configurations from deeper in that classical-generated pool; it cannot demonstrate discovery outside that pool or represent full-CAS evolution. No K_C=10,000 calculation was started.
