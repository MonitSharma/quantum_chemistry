# Official TrimCI/COO upstream method audit

Audit date: 2026-08-24. Source was inspected on HPC at
`/home/hclau/quantum_chem/upstream/TrimCI-438dafd`.

## Frozen upstream provenance

- Repository: `https://github.com/hao-zhang-quantum/TrimCI`
- Frozen commit: `438dafd51c1680a67cdcf85f2dd96497e004540a`
- Commit title: `README: describe TrimCI as auto-initializing`
- Commit is the upstream `main` head at audit time.
- Pointed tag: `v0.2.0-paper`; project version in `pyproject.toml`: `0.2.0`.
- The newer `v0.2.0` tag points elsewhere (`242e434...`), so this program
  keeps the historically pinned commit explicit rather than silently changing
  the reproduction target.

## Actual execution path

The official friendly entry point is `trimci.ground_state(...)`. For an
FCIDUMP, the project calls `ground_state_from_fcidump`, which:

1. translates `Config` into a Phase-0 dictionary and an ordered expansion
   phase list;
2. calls upstream `run_full` for stochastic core discovery and Phase-0 orbital
   optimization;
3. writes `dets_phase0.npz`;
4. copies the Phase-0 optimized FCIDUMP for expansion;
5. calls `run_expansion` with checkpoint and output directories for enabled
   expansion phases; and
6. returns variational energy, PT2 history, determinants, coefficients,
   diagnostics, final integrals, and the cumulative orbital rotation.

This confirms that the complete three-phase workflow is available in the
official API when `enable_phase1=True` and `enable_phase2=True`. The old
weekend runner disabled both and therefore was not a full COO run.

## Default/config semantics at the pinned commit

`Config` defaults include:

- Phase 1 and Phase 2 enabled;
- Phase-0 `num_runs=64`, `n_cpu_workers=1`, `orbopt=True`,
  `orbopt_cycles=10`, `max_dets_phase0=100`, `threshold=1e-2`;
- Phase-1 cap `1,000,000`, growth factor `1.1`, orbital refinement enabled,
  max orbital iterations `50`, gradient tolerance `1e-3`;
- Phase-2 cap `100,000,000`, growth factor `2.0`, PT2 enabled;
- `seed=None` means fresh entropy; an integer seed derives deterministic
  Phase-0/PT2 sub-seeds.

The friendly `ground_state` helper derives a log-scale Phase-0/Phase-1/Phase-2
split from the requested final determinant count. For a reproduction, the
program will use an explicit `Config` and record every field rather than rely
on that convenience split.

## Artifact semantics

The upstream `Result` object exposes:

- `energies.var`: variational total energy in Hartree;
- optional PT2 correction separately;
- alpha and beta determinant bit arrays;
- coefficient vector and normalization helper;
- phase wall times, determinant counts, expansion history, config, and paths;
- Phase-0 orbital-optimization `U`, `h1`, and `eri` NPZ data;
- expansion checkpoint integrals and cumulative `U_total`.

`Result.save_npz` persists determinant bits, coefficients, energy metadata,
history, and diagnostics. The project wrapper must additionally copy the
orbital NPZ/checkpoint files, environment, input hash, and explicit certificates
into the campaign artifact directory. Summary JSON alone is insufficient.

## Checkpoint and threading facts

The checkpoint module documents binary `TCPT` determinant checkpoints and
`TCPI` integral checkpoints. The determinant format stores version, count,
round, energy, alpha bits, beta bits, and float64 coefficients; 128-bit
determinants use two uint64 segments per spin. The expansion path uses a
checkpoint directory and can be inspected/restarted only when its input/config
provenance matches exactly.

The C++ backend uses OpenMP and the Python layer controls concurrent workers.
The production program will characterize 1/4/8/18 workers on a bounded
representative input before any large run, with BLAS/OpenMP oversubscription
disabled unless measured otherwise.

## Gate implication

The upstream implementation is available and exposes the required full
workflow/artifacts. The next gate is an official reference reproduction with
explicit persistence and independent project-side Rayleigh replay. No live
QAT target claim is authorized before that gate passes.
