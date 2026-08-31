# Legacy path map

This map records where a new researcher should start. The listed directories remain immutable until an individually audited migration is approved.

The original root-level paths were relocated on this branch while preserving their file content and, for diagnostic directories, their relative subdirectory structure. The baseline inventory in `CLEANUP_MANIFEST.json` records the pre-migration paths and hashes; regenerate the current inventory with `scripts/repository_manifest.py` after an approved migration.

| Existing path family | Programme/lane | Canonical navigation | Treatment |
|---|---|---|---|
| `results/qat_phase_b1_2fe2s` through `results/qat_phase_b9_2fe2s` | 2Fe-2S | `research/2fe2s/` | Historical campaign evidence; retain in place |
| `results/budget_sqd_2fe2s` | 2Fe-2S / quantum-hybrid | `research/2fe2s/quantum/` | Historical protocol and results; retain in place |
| `results/classical_record_campaign` | 2Fe-2S / classical | `research/2fe2s/classical/` | Campaign ledger and accepted references; retain in place |
| `results/2fe2s_classical_closeout` | 2Fe-2S / certificates | `research/2fe2s/certificates/` | Certification evidence; immutable |
| `results/2fe2s_phase1` | 2Fe-2S | `research/2fe2s/` | Phase-1 historical evidence; retain in place |
| `results/n2_*` | N2 | `research/n2/` | Geometry-specific evidence; retain explicit geometry keys |
| `results/n2_matched_comparison` | N2 / hybrid | `research/n2/hybrid/` | Matched-comparison evidence; retain in place |
| `results/4fe4s_classical_first` | 4Fe-4S / classical | `research/4fe4s/classical/` | Classical pilot evidence; retain in place |
| `results/full_trimci_coo` | 4Fe-4S / classical | `research/4fe4s/classical/` | TrimCI evidence; retain in place |
| `results/project_state` | Shared current state | `results/project_state/` | Canonical source; do not archive |
| `docs/archive/` | Historical context | `docs/archive/` | Read-only historical layer |
| `scripts/qat_phase_*` | Shared operations/methods | `scripts/` | Executable provenance; migrate only with tests |
| `analysis/`, `analysis_*`, `logs/`, `scratch/`, `.tmp_inspect/` | Shared diagnostics | `results/exploratory/` or `results/archived/` | Classify individually before migration |

## Naming rule

The phase-numbered directories are historical identifiers, not current-state labels. Current claims must be reached through `research/<problem>/` and resolved through `results/project_state/CANONICAL_STATUS.json`.
