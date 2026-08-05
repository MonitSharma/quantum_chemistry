# Quantinuum provider-error report

## Scope

This report documents the phase-three provider failures without changing any
experimental artifact. The repeated error was:

`Selene error: Parsing error: Unexpected end of stream (code: 1000)`

The phase-three campaign recorded 15 jobs: ten completed and five failed. The
failure records carry Nexus references, shot counts, circuit HUGR hashes, source
hashes, parameter hashes, and zero actual HQC charge. HUGR hashes are taken from
`helios_1e_phase3_jobs.json`; Nexus references and billing status are taken from
`emulator_budget_ledger_phase3.json`.

## Failed jobs

| Label | Nexus reference | Shots | HUGR hash | Source SHA-256 | Parameter SHA-256 | Actual HQC |
|---|---|---:|---|---|---|---:|
| phase3-control-random-100-001 | `89718dbd-d622-487d-aa81-2f49dc34b485` | 100 | `7feeddf85e57fcbb23dd28b6794fd7cb7e85c7a55500fe4652950ddae46d1a5` | `0e9db63f9c4eacb77d6d7d5682f3f27db9c2405d4ebe29db66ac48ef689296bc` | `d1b0dcbc7720452a33b88cde417479bc8453e13ead49b0865dca5e71730ee983` | 0.0 |
| phase3-uniform-100-001 | `720beb0c-10d8-4af2-bae9-4afad2df92f9` | 100 | `a6f15a632cc1d2fa8dff8ebca2ec95823d9c591b03bcb5408a014379d3aeea6e` | `74cd859262b2db39311e352a51fa64c01b39dde36722452d223d025fea5b50ed` | `f6bda3ae60933a83fe5fa7462f99f0d31d20bfb94fe16d855cb0bb49beeb4de8` | 0.0 |
| phase3-uniform-100-002 | `1b94a6cd-7268-4f05-9c30-ee990f5685ad` | 100 | `a6f15a632cc1d2fa8dff8ebca2ec95823d9c591b03bcb5408a014379d3aeea6e` | `74cd859262b2db39311e352a51fa64c01b39dde36722452d223d025fea5b50ed` | `f6bda3ae60933a83fe5fa7462f99f0d31d20bfb94fe16d855cb0bb49beeb4de8` | 0.0 |
| phase3-shuffled-100-001 | `de804d75-2eb0-47e2-92c4-7821f2b86a90` | 100 | `fb09984fd282ae9ca0bda67eedb65637e916a0ac1f3e53d096b69f6b83043a41` | `1170a3c0e05f9306cee9c5cc1e1b7f1fdf3a4bd864b5a8125d442eb4bdf7a6b5` | `fe6bb6f01f95912d98bf448727bdf309120553e4c495039c085f7c859abe3eba` | 0.0 |
| phase3-random-tree-100-001 | `5fddfd83-73d0-4d3c-9ac1-1ba6a1627309` | 100 | `9bbf5fd1d5fb42ca9c90b7ca898c3a1bf7c78b660f37cd2515e6d9016bf98f2f` | `464eec07d4617bba7f0c66e36935093f45ff991e7c0460e0d2fb62fa03b8d3c4` | `7af5dc6a9db5abf7e42cd394d99d78b37e22080086057e749751f27c8b92f642` | 0.0 |

All five failed records explicitly have `provider_confirmed_zero_charge: true`.
No sample stream was produced or imputed for a failed job.

## Successful comparison cases

The same HUGR/source/parameter combinations were not uniformly successful at
100 shots. All four promoted ablations completed their 25-shot discovery jobs.
The HF, one-Givens, and near-zero validity controls completed at 100 shots.
The shuffled-angle and random-tree controls each had one successful 100-shot
replication, while uniform-angle failed at both 100-shot attempts. The primary
generation-2 100-shot replication also completed. Thus, lower-shot success does
not establish that a circuit is reliable at 100 shots; it only shows that the
failure is not a deterministic rejection of the circuit identity.

The successful 100-shot control/ablation records were charged 13.60, 14.72,
34.88, 34.88, and 34.88 HQC as recorded in the phase-three ledger. The five
failed jobs were charged zero HQC.

## Interpretation and follow-up requirement

The available evidence identifies a repeated provider/parser failure, not its
root cause. The failure pattern is insufficient to distinguish a shot-count
limit, result-stream truncation, transient service issue, or circuit-specific
serialization interaction. A future balanced ablation campaign should be
attempted only after Quantinuum has reviewed these Nexus references together
with the identical HUGR hashes and the repeated error string. The current
manuscript treats failed jobs as missing provider observations and does not use
them as negative scientific results.
