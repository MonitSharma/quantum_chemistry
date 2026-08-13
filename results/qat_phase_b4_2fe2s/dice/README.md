# Phase B4 Dice/SHCI backend audit

This namespace records the first Linux/WSL production-backend attempt required by the final 2Fe–2S QAT protocol.

The official upstream source is `https://github.com/sanshar/Dice.git`, cloned in disposable WSL storage at commit `f0f0850de73f2f02953ff6552315889d47255b6f`. The build uses Ubuntu 22.04 WSL2, x86_64, GCC/G++ 11.4, OpenMPI 4.1.2, Eigen 3.4.0, and locally extracted Boost 1.74 development/runtime packages. No provider, emulator, costing, or hardware calls are involved.

The production input is [input_epsilon1_sweep.dat](input_epsilon1_sweep.dat). The canonical Tracker FCIDUMP is used through a temporary symlink at runtime; its repository copy and hash remain frozen under `results/qat_phase_b1_2fe2s2/hamiltonian/`.

The upstream small-test script is not treated as a blanket pass: core O₂ energy/RDM, restart, reference-determinant, H₂He RDM, H₂O/H₂CO RDM, and lowest-energy-determinant checks passed; the hchain transition-RDM section requires an unavailable separate `shci` Python module, and one upstream fullrestart tolerance check failed. These limitations are recorded in `small_test_summary.json`.
