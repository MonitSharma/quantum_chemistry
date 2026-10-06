# QAT N₂/cc-pVDZ CAS(14e,28o) FCIDUMPs (public tracker copies)

Downloaded 2026-10-06 from
`quantum-advantage-tracker/quantum-advantage-tracker.github.io@main:data/variational-problems/hamiltonians/n2_ccpvdz/`.
Hashes are in `SHA256SUMS`. The 3.00 Å file hashes to `5c80d819…fb4`, the "historical" hash in
`results/n2_phase2/provenance/FCIDUMP_PROVENANCE_AUDIT.json` that was recorded as unavailable.
The other eight files' hashes differ from the project's live-manifest hashes. Compare the live
files on the server with the same invariant check before equating them.

`EQUIVALENCE_PYSCF_D2H.json` compares each file with the Hamiltonian rebuilt by PySCF:
N₂ at R, cc-pVDZ, all electrons, RHF in D2h.

| Quantity | Result, all nine geometries |
|---|---|
| ECORE vs nuclear repulsion | identical |
| Eigenvalues of h1 | max difference ≤ 5e-13 |
| Eigenvalues of the (pq\|rs) supermatrix | max difference ≤ 3e-12 |
| RHF energy from the file's first 7 orbitals vs PySCF E_RHF | identical |

CAS(14e,28o) is the full basis, so these files are orbital rotations of the PySCF D2h
Hamiltonian. Energies computed in D2h natural orbitals are energies of the tracker Hamiltonian.
`scripts/server/n2_d2h_no_worker.py` repeats this check before every run.
