# Independent integration validation

Validation snapshot: **2026-07-27T16:50:45+08:00**

Scope: the current repository workspace, excluding virtual environments and
the live GOAL-001 Helios manifest. No external job was submitted, cancelled or
modified during this validation.

## Outcome

**PASS with three test-harness/reporting notes.** All executable scientific unit
checks, Python syntax checks, structured JSON parses, locally verifiable
artifact hashes, Markdown local links, Git whitespace checks and HQC budget
invariants passed.

| Check | Evidence | Result |
|---|---:|---|
| Python syntax | 58 files parsed with `ast.parse` | PASS |
| Structured JSON | 53 files parsed | PASS |
| Scientific unit checks | 13 checks across N2 configuration, angle units, replication guard, orbital basis and 4Fe-4S topology | PASS |
| 2Fe-2S recovery smoke | Existing immutable artifact: 2 cases, 100% recovered particle validity and target-spin pass in both | PASS |
| File/hash consistency | 41 locally accessible path/SHA-256 pairs, 0 mismatches, 0 missing | PASS |
| Markdown links | 37 Markdown files, 16 relative local links, 0 missing | PASS |
| Git patch hygiene | `git diff --check` returned no errors | PASS |
| HQC ledger | 1 goal row; 3,857.7 HQC unresolved cap; 178,142.3 HQC preserved after commitments | PASS |
| Per-job HQC boundary | Proposed 5,000 HQC accepted; 5,000.01 HQC rejected | PASS |

The hash pass intentionally did not read the live
`HELIOS_16Q_MANIFEST.json`. Paths under WSL `/home` were also excluded from
this independent file-hash sweep. The check covered all path/hash pairs that
were directly accessible from the repository/Windows mount and found no
mismatch.

## Commands and evidence

Python syntax and JSON were checked without creating bytecode:

```text
PYTHONDONTWRITEBYTECODE=1
rg --files -g '*.py' -g '!**/.venv*/**' | AST parser
Python file count=58
AST parse PASS

rg --files -g '*.json' -g '!**/.venv*/**' | JSON parser
JSON file count=53
JSON parse PASS
```

The executable tests were run with the WSL project environment
`.venv-qtm/bin/python`. Results were:

```text
chemistry/validate/test_n2_hpc_profile.py                 1 passed
chemistry/sqd/test_guppy_angle_units.py                   3 passed
chemistry/sqd/test_n2_replication_guard.py                3 passed
chemistry/reduced/test_orbital_basis.py                   3 passed
chemistry/reduced/test_evaluate_4fe4s_candidates.py       3 passed
                                                        ----------
Total                                                    13 passed
```

`results/fe2s2_classical/OPEN_SHELL_RECOVERY_TEST.json` was parsed and
independently asserted to contain `pass: true`, two cases, 100% recovered
particle-sector validity and a target-spin pass for every case.

The ledger was validated with:

```powershell
wsl.exe --cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge `
  env PYTHONDONTWRITEBYTECODE=1 `
  .venv-qtm/bin/python chemistry/validate/check_hqc_ledger.py
```

Its final snapshot was:

```json
{
  "goal_rows": 1,
  "completed_actual_hqc": 0,
  "unresolved_caps_hqc": 3857.7,
  "committed_if_submitted_hqc": 3857.7,
  "goal_limit_hqc": 20000.0,
  "remaining_if_submitted_hqc": 178142.3,
  "minimum_preserved_hqc": 162000.0,
  "per_job_limit_hqc": 5000.0,
  "passed": true
}
```

A second run with `--proposed-cap 5000` passed with 8,857.7 HQC committed
and 173,142.3 HQC remaining. A negative boundary run with
`--proposed-cap 5000.01` exited nonzero with the expected
`outside [0,5000.0]` error.

## Actionable notes

1. `python -m unittest discover -s chemistry -p test_*.py` reports zero tests.
   The test directories are not discoverable packages, while
   `test_n2_hpc_profile.py` uses a pytest-style function. The project WSL
   environment does not currently contain `pytest`. This validation invoked
   every actual unit check explicitly, so it is not a current correctness
   failure, but CI should either install pytest or add a repository-native test
   runner that fails when zero tests are collected.
2. `chemistry/fe2s2/test_open_shell_recovery.py` is named like a unit test but
   is a command-line artifact generator requiring `--system` and `--output`.
   Keep its existing result as scientific evidence, but rename/document it as
   a smoke runner or add a small side-effect-free unit wrapper.
3. `HQC_STATUS.md` correctly reports zero *actual* goal spend while GOAL-001 is
   unresolved, but it does not show the 3,857.7-HQC committed cap or the
   178,142.3-HQC balance after commitments. The CSV and executable checker are
   authoritative; the human-readable status should show both actual and
   committed balances after the live job resolves.

There are no integration failures that justify changing a scientific gate or
submitting another external job.
