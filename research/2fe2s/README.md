# 2Fe-2S mini research project

## Question

Can a strongly correlated CAS(30e,20o) QAT Hamiltonian be solved and then used as a ground-truth reference for determinant-selection, compression, orbital-basis, ML-proposal, and residual-sampling algorithms?

## Benchmark

- Hamiltonian: `2fe_2s_30e_20o`
- Sector: `NORB=20`, `NELEC=30`, `MS2=0`, `(Nalpha,Nbeta)=(15,15)`
- Determinant sector: 240,374,016 alpha-beta determinants
- Live FCIDUMP/QAT SHA-256: `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`

## Current conclusion

The best project result is a certified variational Rayleigh value of `-116.60560899122787 Eh`, below the accepted external HCI value `-116.605425 Eh`. The vector and independent replay are preserved. The eigensolver is not established as converged: the independently replayed residual is `9.524221061736138e-05 Eh`.

Phase 1 is complete. Production record-seeking is frozen. The full-CAS vector is now the calibration dataset for algorithm research; a tighter high-memory FCI study is deferred and optional.

## Read next

- [Status and certification gates](STATUS.md)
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
