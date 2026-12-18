# Research log

## 2026-12-15 · Archive and feasibility study

**Scope and state.** Completed repository inspection, literature comparison, extraction and preliminary retrospective analysis. Local main started at `9c89049` with tracked and untracked work in other programmes. Consulted root guidance, canonical ledger, status pages, original workers, archived receipts and prior failure gates. No edits to those campaigns, no server writes, no solver launches and no paid hardware.

**SMU preflight.** Read-only through `smu_server`. At 08:49 Singapore time the host reported LHC-104-070, 144 logical CPUs on four NUMA nodes, 503 GiB RAM, 403 GiB available, 7.5/8 GiB swap used and 2.6 TiB free on the home filesystem. Load averaged about 63 with active Python workloads. No matching N₂ DMRG process appeared in the account check. numactl was present and squeue, qstat and bjobs were absent from PATH. No conclusion about future availability follows. Checkout identities are in [the inventory](DATA_INVENTORY.md).

**Discovery.** Traced 19 primary workers to the October NO campaign, the additional 1.50 Å refined run and November high-M continuations. Verified 38 compact receipt hashes after newline normalization, 19 run-integral references, nine live and nine QAT hashes and nine November U hashes against archived evidence and the frozen file inventory. The 3.00 Å live file exceeded the initial 4 MB metadata cutoff. Raised the snapshot limit to 8 MB and verified the full SHA-256. This is a file and receipt check. We did not repeat the energy or integral contractions.

**Data release.** [Build](../../scripts/adaptive_dmrg/build.py) produced 79 entries including summaries and prepared clones, 282 stages, 2,499 observations from 63 identifiers, 559 matched log pairs, 43 occupation records and 56 replay observations. Preserve the 21 completed M=2500 sweeps in the interrupted run, the missing result at the 15 GiB feasibility limit, ten failed historical source comparisons, three failed October transformation checks and failed stability gates. The older archive manifest is complementary to the new snapshot.

**Interpretation.** At 2.00 Å a 4.125 µEh sweep-to-polished-state shift and a 14.599 µEh October-to-November replay gap coexist. The first 1.50 Å state is a stronger counterexample at 151.585 µEh. The initial 5 µEh strict oracle opportunity is 9.95 of 34.30 summed hours. The original ledger's 20,604 s aggregate agrees with polishing alone. No claim of achieved savings or exact convergence. The [prior-work review](LITERATURE_REVIEW.md) identifies the 2025 PAH energy correction as a direct comparator.

**Verification.** Ran the four [offline commands](README.md) and inspected both PNGs. Seven tests passed. For a clean-input check we extracted only the manifest's repository inputs from local HEAD blobs into a temporary directory, included the frozen server snapshot, new scripts and tests, and repeated the build. All ten scientific CSVs and both PNGs were byte-identical. The raw input inventory itself is sensitive to Git line endings. No local-only timing logs are required.

**Resume here.** Read [results](RESULTS.md) and [experiment design](EXPERIMENT_PROTOCOL.md). The next decision is whether to fund the small endpoint rechecks and matched forks. No expensive work has been authorized by this initial study. Recheck SMU resources and provenance immediately before any future approved workload. Keep original scratch immutable and separate the new logs, PIDs and outputs. Do not train on reserved test geometries.

## Offline continuation · early-sweep predictions

Added four strict observation cutoffs, five continuous outcomes and six tolerance probabilities. Evaluated constant, least-squares, ridge, Gaussian process, forest, boosted stump and quantile models using NumPy. The Gaussian process screen made no 5 or 10 µEh selections and incorrectly flagged the original 1.50 Å state at 50 µEh. The separate controller decision function requires calibration that these data cannot provide.

Run all six commands in [README](README.md) for the expanded release. Twelve tests passed both locally and in a temporary build from the original Git blobs and the frozen SMU snapshot. All eighteen scientific CSV files and three PNGs matched byte-for-byte. The [new report](EARLY_FORECASTS.md) contains the assumptions and scores. The next step remains the proposed matched orbital experiment. No solver or hardware job was started.
