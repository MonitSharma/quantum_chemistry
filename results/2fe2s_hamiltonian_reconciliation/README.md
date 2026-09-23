# 2Fe–2S Hamiltonian identity reconciliation

Status: `RESOLVED_SAME_HAMILTONIAN` (2026-09-23)

## Finding

The full-CAS certificate records SHA-256 `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`; the Block2 FCIDUMP in the repository has SHA-256 `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`. The certified file itself was not recovered from its original path. However, converting the tracked LF FCIDUMP to CRLF reproduces the certified `e95634…` hash exactly. This identifies the hash difference as line-ending serialization.

The comparison tool reports `NUMERICALLY_IDENTICAL` at tolerance 0 for the reconstructed CRLF serialization and the tracked DMRG FCIDUMP: maximum absolute differences in h1, ERI, and ECORE are all zero. The evidence therefore supports direct FCI-to-DMRG energy comparisons. The exact-hash reproduction and numerical comparison are recorded in [`RECONCILIATION_CERTIFICATE.json`](RECONCILIATION_CERTIFICATE.json) and [`live_e95634_vs_dmrg_bd6ef.json`](live_e95634_vs_dmrg_bd6ef.json).

The pinned upstream tracker commit `e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1` serves the LF serialization (`bd6ef…`). The server download confirmed this. The `e95634…` serialization is consistent with a Windows checkout that converted line endings. The FCIDUMP files should remain hash-pinned and `.gitattributes` now disables text conversion for `*.fcidump`.

## Numerical tool

[`chemistry/validate/compare_fcidump.py`](../../chemistry/validate/compare_fcidump.py) reads FCIDUMP files and emits byte, numerical, orbital-permutation, and invariant checks. The report here compares the canonical DMRG file with a reconstructed CRLF serialization, not with the absent original file. Its separate archived-RHF validation is in [`tool_validation_bd6ef_vs_archived_rhf.json`](tool_validation_bd6ef_vs_archived_rhf.json); that weaker `INVARIANTS_MATCH_ONLY` verdict is not used as proof of the `e95634…` identity. Five focused tests are in [`tests/test_compare_fcidump.py`](../../tests/test_compare_fcidump.py).

## Consequence for results

The FCI certificate and Block2 DMRG ladder represent the same FCIDUMP integral content. DMRG-to-FCI gaps can be reported directly. The old `ecore_eh = -8.95570250938335` entry in the classical record-campaign audit is a misparse; the FCIDUMP ECORE is 0.0, and that number matches a one-electron integral. Frozen historical certificates remain unchanged; this reconciliation record explains their hash discrepancy.
