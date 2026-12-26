# Reproducibility

This page separates the lightweight repository checks from the resource-intensive benchmark reproductions. Start with the canonical state and the promoted manifests; do not infer a scientific claim from an energy value alone.

## Environments

| Environment | Purpose | Evidence to record |
|---|---|---|
| Local | Tests, toy Hamiltonians, small selected spaces, and report generation | OS, Python/package versions, Git commit |
| HPC | FCI, DMRG, larger selected-CI runs, and resource measurements | Host, CPU affinity, NUMA policy, memory limit, scratch path, runtime |
| Quantinuum | Provider-backed quantum or hybrid execution when explicitly authorized | Provider/job identifier, circuit or submission hash, shots, HQC usage, returned result hash |
| IBM historical | Archived topology and hardware comparisons | Backend, job identifier if available, circuit/result hashes, historical status |

Environment names do not imply that a calculation was run there. The result record must state actual resource use.

## Provenance contract

Every promoted or certified result should record:

| Field | Requirement |
|---|---|
| Git commit | Exact source revision used for the run |
| Hamiltonian SHA | SHA-256 of the exact FCIDUMP or geometry-indexed Hamiltonian |
| Environment | Local, HPC, Quantinuum, or IBM historical, with host details |
| Random seed | Explicit seed, or `not applicable` for deterministic work |
| CPU affinity | Thread count, core binding, and NUMA policy where relevant |
| Result SHA | SHA-256 of the result or vector artifact |
| Certificate | Link to independent replay, residual, sector, spin, and resource evidence |

The canonical identifiers are in [`results/project_state/CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json). Copied artifacts additionally use promotion manifests with origin paths and origin hashes; see [`results/README.md`](results/README.md).

## Small smoke test

From the repository root:

```bash
python scripts/certification/validate_project_state.py
python scripts/reporting/validate_links.py
python -m pytest -q tests/test_project_state.py tests/test_research_portfolio.py
```

This checks the canonical schema, particle/spin sectors, current status mirrors, promotion origins, reporting outputs, and navigation links. It does not launch chemistry or consume HPC/QPU resources.

## 2Fe–2S FCI

1. Read the live FCIDUMP hash, sector, vector hash, and solver metadata in [`CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json).
2. Use the promoted certificate package in [`results/certified/2fe2s/`](results/certified/2fe2s/) and its `PROMOTION_MANIFEST.json` to verify origin hashes.
3. On HPC, use the exact execution settings recorded in [`EXECUTION_MANIFEST.json`](results/2fe2s_classical_closeout/EXECUTION_MANIFEST.json): solver, cycle limit, thread/NUMA policy, memory limit, and scratch policy.
4. Replay the durable vector with the independent Hamiltonian action and compare Rayleigh energy, norm, residual, variance, spin, 1-RDM trace, vector SHA, and FCIDUMP SHA against [`rayleigh_certificate.json`](results/certified/2fe2s/rayleigh_certificate.json).

The vector is intentionally not stored in Git. A clean checkout can validate the metadata and certificate, but a numerical replay requires access to the server-side vector at the path recorded in the vector manifest.

## N₂ DMRG

N₂ is a nine-instance geometry family. Select a geometry from [`research/n2/GEOMETRIES.md`](research/n2/GEOMETRIES.md), verify its FCIDUMP hash in [`HAMILTONIAN_MANIFEST.json`](results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json), and use `Nα=Nβ=7`.

For the existing 3.00 Å operational workflow, run its preflight before any long job:

```bash
bash scripts/hardware/run_n2_overnight.sh --preflight
```

The script is an HPC operation and should be launched only after checking current process, memory, scratch, and scheduler state. Record bond length, ordering, bond dimension, sweep history, discarded weight, wall time, CPU affinity, and result hash. All nine geometries (`0.80–3.00 Å`) are now validated with SU(2) DMRG `M = 5000–6000` (see [`n2_m2_full_9geoms_CERT.md`](results/audits/n2_m2_full_9geoms_CERT.md)) and deployable `D = 9.5M` hybrid singlets cover all four primary anchors ([`n2_high_d_hybrid_CERT.md`](results/audits/n2_high_d_hybrid_CERT.md)).

## 4Fe–4S selected CI

Use the live Hamiltonian and singlet sector from [`CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json). The promoted K=10,000 selected-space evidence is under [`results/promoted/4fe4s/`](results/promoted/4fe4s/).

For a strict replay of an existing selected-space result, the output directory must contain the result, summary, replay data, and wavefunction artifacts expected by [`strict_redial.py`](scripts/full_trimci_coo/strict_redial.py). A typical invocation is:

```bash
python scripts/full_trimci_coo/strict_redial.py \
  --output-dir <completed-result-directory> \
  --label 4fe4s-k10k \
  --residual-target 1e-8
```

Record the selected determinant count, variational energy, residual, vector/basis hash, FCIDUMP hash, runtime, peak memory, and whether the result is a selected-space certificate or a full-CAS claim. The EN-PT2 value is diagnostic and must not be promoted as variational.

## Publication figures and LaTeX preprint

```bash
python scripts/plotting/generate_publication_figures.py
tectonic -X compile docs/manuscript/paper.tex
```

The first command regenerates Figs. 1–4 (`PNG`/`PDF`/`SVG`) in `research/figures/` directly from audited JSON artifacts. The second compiles the 13-page preprint PDF at [`docs/manuscript/paper.pdf`](docs/manuscript/paper.pdf).

## Detailed programme pages

- [2Fe–2S reproduction notes](research/2fe2s/REPRODUCE.md)
- [N₂ reproduction notes](research/n2/REPRODUCE.md)
- [4Fe–4S reproduction notes](research/4fe4s/REPRODUCE.md)
- [Reporting and validation tools](scripts/reporting/)
