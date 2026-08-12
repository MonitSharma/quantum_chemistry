# B3 Dice/SHCI Build Attempt

Status: `DICE_SHCI_UNAVAILABLE`

The official Dice repository was cloned into an isolated temporary checkout and
the build was attempted without changing `.venv-qtm` or submitting any job.

- Source: `https://github.com/sanshar/Dice`
- Checkout: `f0f0850de73f2f02953ff6552315889d47255b6f`
- Host: macOS arm64 (`Apple clang 21.0.0`)
- Attempt: `make Dice -j2 HAS_AVX2=no BOOST=/nonexistent BOOST_ROOT=/nonexistent`
- Result: failed at the first compilation commands because Apple Clang does not
  support the Makefile's `-fopenmp` option.
- Additional blockers identified before compilation: Boost headers/libraries
  are not installed, and the Makefile's non-Intel link configuration includes
  Linux-only `-lrt`.

Representative compiler output:

```text
clang++: error: unsupported option '-fopenmp'
make: *** [obj/SHCI/Determinants.o] Error 1
```

No Dice executable was produced. A Linux x86_64/WSL or HPC toolchain with GNU
or Intel C++, OpenMP, Boost, Eigen, and the required MPI/HDF5 libraries would
be needed for a further isolated attempt. This failure is a backend-availability
result, not a quantum or classical energy result.
