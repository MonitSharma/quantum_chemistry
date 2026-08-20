# BUDGET-SQD 2Fe-2S pre-server WSL milestone

Status: `PRE_SERVER_READY_WITH_WARNINGS` (provider-free Stage A; LUCJ quarantined).

## Starting state and integrity

The checkout started on `main` at `9b358f981a3a577d34823ad3deab7db6a0739b09`, with pre-existing untracked local-sampling artifacts preserved. `PROJECT_HANDOFF_2FE2S_QAT.md` was absent. The canonical FCIDUMP is `results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump` and its SHA256 is `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`. The historical final validator is retained; this phase writes a new commit-linked integrity record.

Host audit: Windows PowerShell, Python 3.11.5, WSL2 Ubuntu 2 installed but stopped, 24 logical CPUs, 31.7 GiB RAM. Installed relevant packages: numpy 2.2.1, scipy 1.15.0, pytest 9.1.1, psutil 5.9.8. No server, provider, emulator, or QPU execution was performed.

## Engineering changes

`dynamic_sci.generate_candidate_partials` provides deterministic process-based source partitioning. Integral tensors are initialized once per worker; source-indexed results are merged in source order, preserving exact serial candidate ordering and floating-point accumulation. `run_incremental_higher_rank_recovery.py` exposes `--workers` and writes an iteration checkpoint containing provenance, ordered determinant basis hash, records, and metrics. Recommended multiprocessing environment is `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`.

`pre_server.py` adds a fully serialized correlated candidate specification, stable importance-score compression for G96/G64/G48/G32, common-settings seed manifests, and `C_cheap` novelty accounting. The benchmark generator records a bounded deterministic comparison under `results/qat_phase_b6_2fe2s/pre_server/benchmark_summary.json`. The recovery runner now reports candidate-generation, merge, diagonalization, scoring, checkpoint-I/O, total time, and RSS fields.

## Validation

The focused suite passed 17/17. It covers candidate generation equivalence, full selected-CI serial/parallel equivalence, deterministic compression, novelty accounting, matched-arm manifest structure, corrected Dice decoding, checkpoint/restart, invalid-checkpoint rejection, and fail-closed LUCJ status. The bounded benchmark checks worker counts 1/2/4/8 and exact dictionary equality. It is a correctness/scaling harness, not a claim of WSL speedup; process startup dominates the small fixture. The broader relevant suite was 23 passed, 2 CUDA-Q-dependent failures, and one separate validator collection failure because PyYAML is absent. The refreshed B6 validator is `results/qat_phase_b6_2fe2s/validation/pre_server_validation.json` and passes the FCIDUMP, source-commit ancestry, resource-zero, candidate-set, launcher, and LUCJ quarantine gates.

## Actual bounded compression and matched controls

The real corrected Dice schedule was screened at L2/A0.2 using 1,000 shots and a 100,000-state cap after the 5,000-shot/2,000,000-state attempt exceeded the local runtime budget. G32 produced 70 unique determinants and 10 held-out hits; G48 produced 109 and 16; G64 produced 138 and 20; G96 reached the explicit state limit and is not promoted. The frozen G128 reference remains 564 unique determinants and 57 held-out hits at 5,000 shots, with measured-only K=5,000 recovery `-116.41886630099515 Eh`.

Downstream EN recovery used the same coefficient core 100, batch 500, and measured-only policy. G32 reached `-116.40095402629139 Eh` at K=5,000 in 386.3s. G48 and G64 both reached about `-116.3924 Eh` at K=2,500 in 247.0s and 249.2s respectively; their K=5,000 attempts were deliberately not continued locally. G48/G64 are the compressed server survivors; G32 is retained as a lower-cost diagnostic, and G96 is dropped for state-limit failure. These are engineering/scientific narrowing results, not quantum-advantage claims.

The common seed harness evaluates corrected Dice G128, canonical G8/D32, MP2 denominator, ASCI, matched random, and Dice-training oracle/control arms under the same 100-anchor settings. Its K=100/K=500 energy trajectories and coupling-evaluation accounting are in `results/qat_phase_b6_2fe2s/pre_server/matched_seed_harness.json`; K=5,000 recovery references are recorded only from frozen historical artifacts, never injected into quantum-style support.

The LUCJ audit outcome is `LUCJ_IMPLEMENTATION_UNRESOLVED`: an ordered three-rotation inverse must reverse edge order, while the current custom representation only negates angles. It is explicitly excluded from the server candidate list.

## Frozen server campaign

The dry-run-by-default launcher is `scripts/qat_phase_b6/run_server_campaign.sh`. S0 reproduces a known endpoint. S1 runs corrected Dice G128 at K=10k, 25k, then 50k, stopping after each gate. Only WSL survivors should be promoted to S2 compressed candidates (initial shortlist G64/G48/G32), followed by matched classical controls and bounded DMRG M=1500/2000/3000 with memory gates. Use one process per physical core, one BLAS thread per process, and prefer one 18-core process group per NUMA node until server measurements justify another layout. No commands here SSH or submit jobs.

## Gates and risks

Integrity and provider-zero gates pass. Serial/parallel equivalence and focused restart serialization pass; a full 40-qubit recovery restart was deliberately not run locally because it is resource-expensive. The server handoff is portable and bounded. Main risks are Windows process-spawn overhead, NUMA placement not yet measured, and unresolved custom LUCJ ordering. The corrected Dice proposal remains a design distribution only; held-out determinants are not injected into measured support.

Resource ledger for this milestone: `provider_calls=0`, `emulator_hqc=0`, `physical_hqc=0`.
