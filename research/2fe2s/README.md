# 2Fe-2S

## A. What is the problem?

This is an open-shell electronic-structure benchmark with:

- 30 active electrons;
- 20 spatial orbitals;
- 40 spin orbitals;
- `MS = 0`, with 15 alpha and 15 beta electrons.

In the `MS=0` determinant sector,

`dim(H_MS=0) = choose(20,15)^2 = 240,374,016`.

That is large enough to make ordinary dense diagonalization impossible, while still being tractable for carefully configured matrix-free FCI on the available HPC system. Strong correlation means that important determinants are spread across many excitation ranks, so a compact approximation can miss chemically important support even when its energy looks plausible.

## B. Benchmark definition

| Property | Value |
|---|---|
| Hamiltonian ID | `2fe_2s_30e_20o` |
| NORB | 20 |
| NELEC | 30 |
| Nalpha, Nbeta | 15, 15 |
| FCIDUMP SHA-256 | `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414` |
| QAT snapshot commit | `e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1` |

## C. Current answer

| Quantity | Value |
|---|---|
| Certified Rayleigh energy | **`-116.60560899122787 Ha`** |
| HCI benchmark | `-116.605425 Ha` |
| Improvement below HCI | **`0.183991 mHa`** |
| Independent replay residual | `9.5242e-5 Ha` |
| Variational | Yes |
| Solver converged | No |
| CI vector retained | Yes, server-side and hash-linked |

We have established a normalized trial state whose independently evaluated Rayleigh quotient lies below the accepted HCI benchmark. This is a rigorous one-sided variational statement, but not an exact eigenvalue or two-sided FCI error bound.

## DMRG and quantum bridge

The MPS ladder is a classical representation study on the pinned QAT FCIDUMP.
It is a useful reference for quantum-sampling and SQD proposal utility, but it
is not a quantum result. M=4000 completed a 10-sweep, two-cycle-converged run;
its terminal result and the Hamiltonian line-ending reconciliation are
summarized in the [Block2 ladder guide](classical/BLOCK2_DMRG_LADDER.md). The
exploratory quantum pathway and matched-control requirements are in the
[quantum sentinel plan](hybrid/QUANTUM_SENTINEL_PLAN.md). The [closing plan](CLOSING_PLAN.md) sets out the route to a two-sided
energy enclosure and a hybrid entry, and the [Helios core-embedding
plan](hybrid/HELIOS_CORE_EMBEDDING_PLAN.md) details the quantum stage.

## D. What methods did we try?

| Method | Best energy (Eh) | Scale | Outcome |
|---|---:|---|---|
| FCI / Davidson | **`-116.6056089912`** | Full CAS | Best certified variational result; residual not converged |
| DMRG / Block2 | `-116.6056065133` | M=1000→2000→4000 | M=4000 cycle-converged after 10 sweeps; final checkpoint not independently replayed; see the [MPS ladder](classical/BLOCK2_DMRG_LADDER.md) |
| OrbOpt selected CI | `-116.5789050364` | 53,158 determinants | Converged selected space; superseded by full-CAS result |
| Dice / SHCI | `-116.5277641310` | 1,573,366 determinants | Memory-limited |
| BUDGET-SQD recovery | `-116.4213899080` | K=25,000 | Negative support/recovery result |
| HI-VQE | `-116.6046821` | External QAT reference | Comparison point, not our result |

## E. What did we learn?

- Full CAS is tractable on the available CPU/HPC configuration, but the eigensolver residual remains open.
- Orbital optimization can substantially improve compact selected spaces.
- Near-Gaussian and fixed-budget samplers missed important correlated support.
- Strong classical controls exceeded the apparent sampling advantage.
- 2Fe-2S is now primarily a ground-truth calibration system for new algorithms.

## F. Evidence

- [Canonical status](../../results/project_state/CANONICAL_STATUS.json)
- [Rayleigh certificate](../../results/2fe2s_classical_closeout/RAYLEIGH_CERTIFICATE.json)
- [Execution manifest](../../results/2fe2s_classical_closeout/EXECUTION_MANIFEST.json)
- [Orbital-optimization report](../../docs/residual_phase2/RESIDUAL_PHASE2_FINAL_REPORT.md)
- [Dice export manifest](../../results/qat_phase_b5_2fe2s/dice/dice_export_manifest.json)
- [Campaign closeout](../../docs/BUDGET_SQD_2FE2S_FINAL_QAT_CAMPAIGN_REPORT.md)

For the research plan, reproduction instructions, and lane summaries, see [STATUS.md](STATUS.md), [METHODS.md](METHODS.md), and [REPRODUCE.md](REPRODUCE.md).

## Curated primary figures

These six figures are the programme-level visual summary; regenerate them with `python scripts/analysis/generate_2fe_primary_figures.py`. The larger historical plot inventory remains archived in its original result directories.

- [Energy ladder](figures/energy_ladder.png)
- [Convergence toward final energy](figures/convergence_to_final_energy.png)
- [DMRG error versus discarded weight](figures/dmrg_discarded_weight.png)
- [Representation size versus energy error](figures/representation_size_vs_error.png)
- [Historical sampler closeout](figures/sampler_closeout.png)
- [Recorded resources versus achieved error](figures/resources_vs_error.png)
