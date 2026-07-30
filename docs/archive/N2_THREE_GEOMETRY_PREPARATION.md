# N2 three-geometry reduced-space preparation

> **Completed state (2026-07-27):** geometry-specific 16q and 24q
> RHF/CCSD/FCI packages and the matched 16q local pilot are materialized.
> Canonical campaign copies are under
> `../results/three_geometry_campaign/`. R=3.0 canonical 24q FCI is certified,
> but its CCSD seed remained unconverged after 500 cycles. The R=3.0
> DMRG-natural variant is diagnostic because its source DMRG missed the strict
> convergence gate. The next step is matched real Helios validation, not
> another basis construction pass.

`chemistry/reduced/prepare_n2_three_geometry.py` prepares basis-consistent
Hamiltonian inputs for the 1.1, 1.5, and 3.0 Angstrom campaign.

The scientific distinction is deliberate:

- all three geometries receive a `canonical_frontier` reduction from their own
  tracker FCIDUMP;
- only R=3.0 receives `dmrg_natural_frontier`, because only that geometry
  currently has a retained-MPS 1-RDM and natural orbitals;
- the R=3.0 natural orbitals are mapped from the gaopt DMRG site order back to
  the original FCIDUMP order before the one- and two-electron integrals are
  rotated;
- R=1.1 and R=1.5 must not reuse the R=3.0 natural orbitals. They can gain
  natural-orbital variants after geometry-specific 1-RDM calculations.

Run from WSL:

```bash
cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge

PYTHON=/home/monitsharma/.venv-block2/bin/python
FCIDUMPS=/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems/hamiltonians/n2_ccpvdz
R3=results/n2_3p0_gaopt_s24_20260724T093411Z/R3p0000/gaopt_seed1234
OUT=/home/monitsharma/n2-campaign/three_geometry_inputs

"$PYTHON" chemistry/reduced/prepare_n2_three_geometry.py \
  --fcidump-dir "$FCIDUMPS" \
  --out-dir "$OUT" \
  --sizes 16q 24q 28q \
  --r3-result-json "$R3/result.json" \
  --r3-natural-orbitals "$R3/result_analysis/natural_orbital_coefficients.npy" \
  --r3-natural-occupations "$R3/result_analysis/natural_occupations.json"
```

Each `.npz` contains `h1e`, `eri`, effective `ecore`, electron counts, and the
exact core/active index lists. Its adjacent `.json` records source hashes,
basis definition, DMRG convergence status, and artifact hash. The top-level
`THREE_GEOMETRY_INPUTS.json` is the campaign manifest.

These are Hamiltonian inputs, not completed tournament systems. They
intentionally do not claim to contain an FCI reference or CCSD seed. Reference
and ansatz-seed generation must consume the same basis-labelled artifact.

Before comparing bases, use matched active-space size, ansatz optimization
budget, shot counts, recovery settings, and determinant-count reporting.
