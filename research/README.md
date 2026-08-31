# Research programmes

This is the canonical navigation layer for the three benchmark programmes. It does not move or rewrite historical result directories. Current state is authoritative only in [`results/project_state/CANONICAL_STATUS.json`](../results/project_state/CANONICAL_STATUS.json); programme pages are short, human-readable views of that file.

- [`2fe2s/`](2fe2s/): [2Fe-2S], 20 spatial orbitals / 30 electrons
- [`n2/`](n2/): N₂ dissociation geometry family, 28 spatial orbitals / 14 electrons
- [`4fe4s/`](4fe4s/): [4Fe-4S], 36 spatial orbitals / 54 electrons

Each programme separates `classical/`, `quantum/`, `hybrid/`, and `certificates/`. Existing historical artifacts remain under their original paths until a later, individually audited migration.

Phase 1 is closed for 2Fe-2S. Phase 2 now prioritizes N2 Hamiltonian provenance and retained-MPS/representation analysis, using the certified 2Fe-2S vector as the ground-truth calibration reference.
