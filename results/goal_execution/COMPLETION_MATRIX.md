# Classical-first goal completion matrix

Status values are `complete`, `in progress`, `blocked by evidence`, or
`not started`. A local proxy is never promoted to emulator or hardware
evidence.

| Lane | Required deliverable | Status | Current evidence / gate |
|---|---|---|---|
| Budget | Append-only predicted/capped/actual ledger | complete | `HQC_LEDGER.csv`; new-goal spend starts at zero |
| Budget | Establish conservative paid-execution balance | complete | user-reported 182,000; Nexus quota endpoint exposes no HQC field, so no larger balance is inferred |
| N2 | Frozen Hamiltonian/circuit/sample/result provenance | complete | corrected 16q manifest with hashes and remote identifiers |
| N2 | Frozen 24q/28q finalists and recovery policy | complete | reps2/reps3 selection and fixed one-iteration S-CORE |
| N2 | Matched quantum/classical proposal comparison | complete | ideal 500 beats diagonal-CI at 18x19; noisy+S-CORE does not beat diagonal-CI per determinant at 50x50 |
| N2 | Three-geometry local references/response | complete | R=1.1, 1.5, 3.0 packages and local pilot |
| N2 | Independent noisy replication/shot response | in progress | GOAL-001 ideal 2,000-shot replicate costed and ledgered; noisy remains gated on its completion |
| N2 | 24q/28q MPS 10-shot smokes | not started | 24q must pass before 28q |
| 2Fe-2S | Provenance and molecule-specific inputs | complete | canonical CAS(30e,20o) FCIDUMP frozen; candidate uses molecule-specific parameters, not N2 angles |
| 2Fe-2S | Open-shell recovery and baselines | complete | spin-complete S-CORE tests pass; RHF converged, CCSD explicitly unconverged, HCI kept as external reference |
| 2Fe-2S | Costed 40q finalist/launch packet | complete | SC: 1/10/50/100 shots = 12/69/325/644 HQC; 100-shot 5%-margin cap 676.2; execution unauthorized |
| 4Fe-4S | Provenance and strongest classical comparison | complete | 54e/36o FCIDUMP verified; fresh DMRG M500 and legacy discrepancy are explicitly unconverged |
| 4Fe-4S | Sparse/ensemble local design | complete | three-tree CAS(8e,8o) proxy improves support/error over S-chain; not a full-system claim |
| 4Fe-4S | Cost/support launch packet | complete | 72q readiness is false; existing 50-shot S-r1 estimate is 993.12 HQC and full support is unmeasured |
| ML | Immutable grouped dataset/interface | complete | controller v2: 700 rows, 131 leakage-safe groups |
| ML | Frozen objectives/baselines/evaluation harness | complete | validator-only contract: 378 exact-FCI primary rows; external-HCI rows report-only; six leakage/reference gates pass |
| ML | Train/select controller | blocked by evidence | noisy replication and shot-response readiness gate not met |
| Hardware | Hardware-ready packets | in progress | preparation only |
| Hardware | Real Helios execution | blocked by authorization | zero submitted; explicit user approval required |
| Audit | Tests, links, claims and independent audit | in progress | final integration gate |

This matrix is updated as evidence arrives. “Blocked by evidence” is an
intentional scientific stop condition, not permission to weaken a criterion.
