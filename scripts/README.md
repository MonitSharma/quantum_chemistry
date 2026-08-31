# Scripts

Scripts are classified here without changing their paths or import behavior. The existing phase directories remain valid historical and operational entry points.

| Proposed area | Current directories | Role |
|---|---|---|
| `scripts/2fe2s/` | `scripts/qat_phase_b1` through `scripts/qat_phase_b9`, `scripts/residual_phase2` | 2Fe programme experiments; future navigation target |
| `scripts/n2/` | `scripts/hardware`, `scripts/overnight`, `scripts/validation` | N₂ geometry and retained-MPS workflows; future navigation target |
| `scripts/4fe4s/` | `scripts/full_trimci_coo`, `scripts/hardware` | 4Fe classical-first and scale diagnostics; future navigation target |
| `scripts/analysis/` | `scripts/analysis/` | Curated figure and report generation |
| `scripts/certification/` | `scripts/certification/` | Canonical state and evidence validation |
| `scripts/hpc/` | `scripts/hpc/`, `scripts/hardware/`, `scripts/overnight/` | Server launch, monitoring, and resource workflows |
| `scripts/legacy/` | Historical phase scripts | Deferred destination only; no files moved now |

The exact mapping, status labels, and deferred refactor boundary are recorded in [METHODS_AND_SCRIPTS_MAP.md](../docs/repository/METHODS_AND_SCRIPTS_MAP.md).
