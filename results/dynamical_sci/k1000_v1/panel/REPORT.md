# K_C=1000 exact/Krylov dynamics panel

Exploratory projected-space experiment using the recovered frozen K_C=1000 state. No quantum circuit, provider call, Phase-B data, or full-CAS oracle was used. All evolution arms share the same 2000-determinant support and start from the same state.

- Core hash: `b5fda58727e63135567bae926624c60a11812367ebce81a79e6e3d9fd6f03f81`
- Hamiltonian SHA-256: `60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba`
- Time grid (atomic units): `[0.1, 0.25, 0.5, 1.0]`; probabilities are uniformly averaged over times.

| Arm | Nominal B | New determinants | Energy (Eh) | Δ vs core (mEh) | Solver residual | Status |
|---|---:|---:|---:|---:|---:|---|
| A_residual_two_hop | 100 | 100 | -116.368842623200 | -39.900270 | 1.129e-13 | ok |
| B_determinant_ensemble | 100 | 100 | -116.367496403303 | -38.554050 | 1.015e-13 | ok |
| C_coherent_packets | 100 | 100 | -116.368100995875 | -39.158643 | 2.676e-13 | ok |
| D_static_joint | 100 | 0 | -116.328942352818 | 0.000000 | 1.824e-13 | no_novel_support |
| E_phase_scrambled | 100 | 100 | -116.367650377358 | -38.708025 | 1.792e-13 | ok |
| A_residual_two_hop | 250 | 250 | -116.374001829938 | -45.059477 | 1.571e-13 | ok |
| B_determinant_ensemble | 250 | 250 | -116.373474932151 | -44.532579 | 4.064e-13 | ok |
| C_coherent_packets | 250 | 250 | -116.374299398028 | -45.357045 | 2.520e-13 | ok |
| D_static_joint | 250 | 0 | -116.328942352818 | 0.000000 | 1.824e-13 | no_novel_support |
| E_phase_scrambled | 250 | 250 | -116.374074119375 | -45.131767 | 1.231e-13 | ok |
| A_residual_two_hop | 500 | 500 | -116.381055350881 | -52.112998 | 1.589e-13 | ok |
| B_determinant_ensemble | 500 | 500 | -116.380447870134 | -51.505517 | 1.283e-13 | ok |
| C_coherent_packets | 500 | 500 | -116.380460265382 | -51.517913 | 9.021e-14 | ok |
| D_static_joint | 500 | 0 | -116.328942352818 | 0.000000 | 1.824e-13 | no_novel_support |
| E_phase_scrambled | 500 | 500 | -116.380706686393 | -51.764334 | 2.279e-13 | ok |
| A_residual_two_hop | 1000 | 1000 | -116.388185346332 | -59.242994 | 1.503e-13 | ok |
| B_determinant_ensemble | 1000 | 1000 | -116.388185346332 | -59.242994 | 2.052e-13 | ok |
| C_coherent_packets | 1000 | 1000 | -116.388185346332 | -59.242994 | 2.815e-13 | ok |
| D_static_joint | 1000 | 0 | -116.328942352818 | 0.000000 | 1.824e-13 | no_novel_support |
| E_phase_scrambled | 1000 | 1000 | -116.388185346332 | -59.242994 | 1.767e-13 | ok |

## Interpretation controls

Arm A is the exact signed residual plus bounded two-hop EN comparator (M=100). B is the exact incoherent determinant mixture. C keeps coherence within groups of eight CI references. D uses the exact static joint |c|² distribution and cannot add support beyond the core. E phase-scrambles determinant-basis phases between four evolution slices; it uses 128 random-phase trajectories per time point.

Dynamic supports are selected by exact probability rank within the common A-generated candidate pool, an ideal-sample upper-bound analysis with no finite shot noise. The E distribution is Monte Carlo estimated; inspect its standard-error field in `summary.json`. This fixed-time run is exploratory, not a preregistered confirmatory result.

The computation is exact/Krylov propagation under the sparse Hamiltonian projected into the shared 2000-state basis. It does not represent full-CAS evolution.
