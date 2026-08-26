# Overnight scientific report

Status: **PARTIAL_EVIDENCE_N2_RUN_ACTIVE**

The campaign began from `545c7758a866c66fbac2d79914dfa41b5f3398b0` and the
current development source is `0aeb6671242afcc1d393298fafd01d261d204fdf`.
Local, GitHub, and the two HPC mirrors are synchronized. The historical HPC
worktree was not modified or cleaned.

## Completed results

Strict re-diagonalization reused the frozen selected spaces with no search,
basis, or orbital changes. The 4Fe4S K10k, 2Fe2S K10k, N₂ 1.10 Å K1k, and N₂
2.00 Å K1k certificates pass the `1e-8` residual target. The strict energies
are respectively `-327.0427023211641`, `-116.43163051966366`,
`-108.92377831409783`, and `-108.91727800520293` Eh. Each is no higher than
the prior variational energy. Certificates and logs are retained beside the
HPC source results.

The 4Fe4S value remains a valid full-COO result with external comparability
unresolved; the nominal QAT references are method/scale-specific. A protocol
deviation is recorded because downstream 2Fe2S/N₂ work proceeded before that
hold was resolved.

Two bounded 2Fe2S diagnostics completed. Seed 7 produced
`-116.44337566441314 Eh` after strict re-diagonalization; seed 42 with effort
1.0 produced `-116.43183599078287 Eh`. The seed-7 result is the best observed
variant, while neither authorizes K50 promotion because the result remains
far above the external target/reference context.

The coefficient-ranked compact-core study gave projected energies of
`-116.32786558217525`, `-116.36171200435201`, and `-116.38645169386206` Eh
for K=50/100/250, with coefficient masses 0.790684/0.850709/0.915513.
This supports K=100 as the working cost/coverage compromise, while the
full-COO K50 promotion gate remains HOLD.

The prospective 2Fe2S residual campaign used a separately frozen K=100 core
and core-only connected single/double generation. It generated 436,031
external candidates without reading the known K10 tail during proposal
generation. Multireference EN/PT2 gains were 26.155, 35.121, 41.917, and
48.960 mHa at B=100/250/500/1000. This passes the prospective classical gate.
The earlier K10-tail experiment remains labelled only as a retrospective
residual upper-bound test.

An executable 40-qubit number-preserving Givens/Jastrow circuit with a
classical-mixture state-preparation model was built and sampled with an
internal sparse ideal sampler. Its gains were only about 0.05–0.06 mHa at
100–1000 shots versus the classical proposer, so provider preflight is
`NO_GO`. Provider, emulator, QPU, and HQC ledgers remain zero.

The AFQMC lane was corrected to `AFQMC_NOT_YET_INTEGRATED`; an isolated HPC
environment now contains ipie 0.7.1, but no nonvariational production run was
launched. The ML wording was corrected: the linear occupation-transfer model
beats random at B=250/500 but loses the strong coefficient control and is
rejected as the final proposer, not as ML generally.

## Active bounded work

One detached HPC job remains active: the N₂ 3.00 Å K1k pilot using the verified FCIDUMP hash
`ec6ce6eff33f73f521004a919fcbd8e2d38601fa0df44892529ce306a3862d0e`.
Their result files are not yet included in the final decision. They are
CPU-active and safe to leave detached overnight.

The authoritative test audit is in `results/overnight/HPC_TEST_AUDIT.json`:
21 relevant tests pass; eight optional correlated-sampler tests are classified
as environment failures because Qiskit/CUDA-Q are absent from the frozen
environment. The completed evidence archive is recorded on HPC under
`/home/hclau/quantum_chem/archives/overnight_completed_20260826/` with
SHA-256 `e0ed1f9151db2481deda8e9a7dc2ee381a8e850e96a6c79f138a4692dffaaf88`.

The exact next-morning decision is: collect the two active result files,
strict-certify them, archive and hash the full overnight tree, then retain
provider `NO_GO` unless a new circuit demonstrates matched-budget incremental
utility against the classical proposer.
