# 4Fe-4S mini research project

## Question

What classical representation and solver strategy can produce a defensible variational reference for the larger CAS(54e,36o) 4Fe-4S Hamiltonian before any quantum or hybrid campaign?

## Benchmark

- Hamiltonian: `4fe_4s_54e_36o`
- Sector: `NORB=36`, `NELEC=54`, `MS2=0`, `(Nalpha,Nbeta)=(27,27)`
- Live FCIDUMP/QAT SHA-256: `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af`

## Current conclusion

The programme is on classical-first hold. The best available project value is the exploratory TrimCI K=10k PT2 estimate `-327.0724849889195 Eh`; it is not a replayable variational certificate. The accepted external classical TrimCI reference is `-327.175 Eh`.

The next gate is a certified classical baseline with a persisted vector, independent replay, residual, sector checks, and explicit memory/runtime accounting. Quantum/hybrid work remains blocked until that gate is met.

## Read next

- [Status and certification gate](STATUS.md)
- [Results and claim boundaries](RESULTS.md)
- [Methods tried](METHODS.md)
- [History and failures](HISTORY.md)
- [Current plan](PLAN.md)
- [Reproduction path](REPRODUCE.md)

## Figures

- [Overview](figures/overview.png)
- [Energy comparison](figures/energy_comparison.png)
- [Convergence](figures/convergence.png)
- [Resource scaling](figures/resource_scaling.png)
