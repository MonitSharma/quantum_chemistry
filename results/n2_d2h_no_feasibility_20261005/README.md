# N₂ 3.00 Å: symmetry and orbital-basis feasibility — 5 October 2026

Exploratory, classical, 4 vCPU / 15 GiB container, block2 SU(2) DMRG. The Hamiltonian is
rebuilt with PySCF: N₂, R = 3.00 Å, cc-pVDZ (28 functions), all electrons, RHF in D2h.
`E_nuc` = 8.64322777836 Eh, identical to the live FCIDUMP `ECORE`. E_RHF = −107.99407877 Eh.
Because CAS(14e,28o) is the full basis, any orbital rotation leaves the spectrum unchanged.
Equivalence to the live FCIDUMP bytes has **not** been checked here (they are not in Git).

## Same schedule, random start, 8 sweeps per M

| Setup | M=250 (Eh) | M=500 (Eh) | Wall s (M=250 / 500) |
|---|---:|---:|---:|
| C1, canonical RHF (production setup) | −108.9548325 | −108.9594662 | 360 / 651 |
| D2h, canonical RHF | −108.9162798 | −108.9589308 | 72 / 79 |
| D2h, natural orbitals (from D2h M=250) | −108.9506483 | −108.9599594 | 74 / 78 |

## Warm ladder: D2h, NOs from a D2h M=500 run, 6 sweeps per M

| M | Energy (Eh) | Wall s (4 threads) | Production C1 (n2 branch) |
|---:|---:|---:|---|
| 500 | −108.9600717 | 61 | −108.959620 (676 s) |
| 1000 | −108.9612712 | 163 | −108.961174 (3,463 s); GAOPT −108.961270 (2,118 s) |
| 1500 | −108.9614011 (earlier identical-protocol run) | 334 | −108.961398 (9,303 s) |
| 2000 | −108.9614555 | 584 | −108.961457 (10,792 s) |
| 3000 | OOM-killed at the 15 GiB container limit | — | M2500 −108.961483, 127 GiB RSS |

QAT HCI: −108.9614962 Eh. QAT HI-VQE: −108.9612287 Eh.

Production wall times used 18 or more threads. These runs are single-seed and the final sweep
energies are not independently replayed. Treat them as a cost and representation comparison, not
as records. Scripts: `scripts/product_space_sci/n2_symmetry_orbital_comparison.py` and
`scripts/product_space_sci/n2_d2h_natural_orbital_dmrg.py`. Raw logs: `*.txt`.
