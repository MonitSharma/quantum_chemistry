# AFQMC-SQD diagnostic status

Status: **BLOCKED_BY_HPC_ENVIRONMENT; NONVARIATIONAL_DIAGNOSTIC_ONLY**

The authorized HPC environment was checked on 2026-08-26. PySCF 2.14.0 is
available, but neither `ipie` nor an `afqmc` package is installed in the
frozen scientific virtual environment. No AFQMC production run was launched.

This is an environment/integration block, not a scientific AFQMC result. A
future run would first need the exact current-QAT FCIDUMP, trial-state
convention, walker population, time step, phaseless settings, determinant
subspace provenance, and a variational control. Any result would remain
nonvariational and could not replace the certified COO/TrimCI energies.

Provider, emulator, QPU, and HQC resource counts remain zero.
