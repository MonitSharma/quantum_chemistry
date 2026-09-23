# 2Fe–2S CAS(30e,20o): methods, results, and quantum research path

This repository's main research story is the 2Fe–2S strongly correlated active-space benchmark. The goal is to establish trustworthy classical references, then test whether quantum-generated samples add value beyond matched classical proposals.

![Energy above the certified full-CAS result for every method tried on 2Fe–2S](research/2fe2s/figures/energy_ladder.png)

**In one picture:** we diagonalized the full 240-million-determinant active space and certified its energy (the zero on this chart). DMRG, an independent classical method, now agrees with it to 2.5 µHa, and both lie below the accepted HCI and HI-VQE tracker entries. Earlier quantum-sampling attempts (green) stayed about 180 mHa away. Closing that gap on Helios is the next step; see [Quantum plan: Helios](#quantum-plan-helios).

## Problem definition

| Property | Value |
|---|---|
| Active space | CAS(30 electrons, 20 spatial orbitals) |
| Spin sector | Singlet, `Nα=Nβ=15`, `MS=0` |
| Spin orbitals | 40 |
| Fixed-`MS` determinant dimension | 240,374,016 |
| Canonical DMRG FCIDUMP | `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7` |
| FCI certificate hash | `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414` |

The two hashes differ because LF-to-CRLF conversion of the canonical FCIDUMP reproduces the FCI certificate hash exactly. Comparing that reconstructed serialization with the canonical file gives identical one- and two-electron integrals and core energy at zero tolerance. The original CRLF file was not recovered; see the [reconciliation record](results/2fe2s_hamiltonian_reconciliation/README.md) for the evidence and method.

## Best classical results

The strongest project result is a PySCF direct-spin-0 full-CAS trial state with independently replayed Rayleigh energy **−116.60560899122787 Eh**. It is a certified variational upper bound, not a converged eigenvalue: the residual is `9.5242e−5 Eh`, and numerical eigensolver convergence remains open.

Block2 DMRG provides an increasingly accurate finite-bond-dimension MPS reference. The table reports direct energies of the persisted states and their gaps above the certified full-CAS Rayleigh energy.

| Method | Direct/result energy (Eh) | Gap to certified full-CAS value (mEh) | Outcome |
|---|---:|---:|---|
| PySCF direct-spin-0 FCI | −116.60560899122787 | 0 | Variationally certified; residual not converged |
| Block2 DMRG, M=1000 | −116.6050357755166 | 0.573216 | `KET_BEST` replay-certified; refinement missed its convergence target |
| Block2 DMRG, M=2000 | −116.60554090347244 | 0.068088 | 24 sweeps; two stable cycles; fresh-process replays of `KET` and `KET_BEST` passed |
| Block2 DMRG, M=4000 | −116.60560651330825 | 0.002478 | 10 sweeps; two stable cycles; final checkpoint has not had a fresh-process replay |
| Orbital-optimized selected CI | −116.5789050364 | — | 53,158 determinants; converged selected space, superseded by full CAS |
| Dice / SHCI | −116.5277641310 | — | 1,573,366 determinants; memory-limited |
| BUDGET-SQD recovery | −116.4213899080 | — | `K=25,000`; negative support/recovery result, nonvariational |

The M=4000 run used 36 physical cores, finished in about 3.59 hours, peaked at 183.3 GiB RSS, and ended with discarded weight `2.75644e−7`. Its complete sweep record is [`production_result.json`](results/2fe2s_dmrg_m4000_production/production_result.json); the [DMRG ladder guide](research/2fe2s/classical/BLOCK2_DMRG_LADDER.md) explains the separate Ritz and direct energies and the convergence checks.

![DMRG direct energy after each sweep, M=2000 then M=4000](research/2fe2s/figures/convergence_to_final_energy.png)

M=2000 passes the HCI reference within its first sweep and levels off 68 µHa above full CAS. Raising the bond dimension to 4000 removes 96% of the remaining error in three sweeps.

![Wall time and peak memory of each classical run](research/2fe2s/figures/resources_vs_error.png)

DMRG M=4000 is faster than the full-CAS solve but needs nearly three times the memory; the full-CAS solve fits in about 67 GiB.

## External comparison points

These are accepted QAT results, not results produced by this repository's calculations.

| Method | Energy (Eh) | Difference from HCI (mHa) | Source/status |
|---|---:|---:|---|
| HCI | −116.605425 | 0 | Accepted classical reference, QAT issue 187 |
| HI-VQE | −116.6046821 | +0.743 | External hybrid reference, QAT issue 114 |

The DMRG M=4000 direct energy is 0.181513 mHa below the HCI reference. The full-CAS Rayleigh value is 0.183991 mHa below HCI. Since the integral identity is reconciled, these cross-method comparisons use the same Hamiltonian content.

## What we have learned

- Full-CAS diagonalization is tractable on one HPC server (8 h, 67 GiB). Its residual is not yet converged, so the energy is a certified upper bound, not an exact eigenvalue.
- DMRG is an independent check: M=4000 lands 2.5 µHa above the full-CAS energy, and the external issue #239 Davidson result lands 0.13 µHa below it, on the same Hamiltonian.
- Compact classical subspaces, such as selected CI (53k determinants) and Dice SHCI (1.6M determinants), stay tens of mHa away. The strong correlation spreads across many determinants.
- About 30 static quantum-sampler circuits (LUCJ, Givens/Jastrow, Hamiltonian walks) with classical recovery stayed 140–320 mHa above full CAS. They were near-Gaussian and collapsed onto Hartree–Fock.

![Subspace size versus error for classical and quantum-sampled subspaces](research/2fe2s/figures/representation_size_vs_error.png)

## Quantum plan: Helios

A converged full-CAS eigenvector is the lowest possible variational energy, so no quantum method can beat the classical *energy* on 2Fe–2S. What a quantum run can show is that a Helios-sampled, classically diagonalized subspace **far smaller than the full CAS** gets below the accepted hybrid reference (HI-VQE, 927 µHa above full CAS), and whether it does so better than classical proposers given the same budget.

The plan puts only the hard part on the quantum computer:

```mermaid
flowchart LR
    A["Classical: DMRG orbital entanglement<br/>picks the Fe-3d core (10–12 orbitals)"] --> B["Helios (20–24 qubits): time-evolve a<br/>broken-symmetry state, sample core configurations"]
    B --> C["Classical: add ligand/environment excitations,<br/>diagonalize, certify"]
    C --> D{"Below HI-VQE?<br/>Better than matched<br/>classical proposers?"}
```

- The **core** is the ten Fe-3d orbitals whose antiferromagnetically coupled electrons make the wavefunction strongly multi-configurational. It runs on Helios as a 20–24-qubit circuit, deeper and less noisy per useful qubit than the earlier 40-qubit attempts.
- The **environment** (bridging-S and ligand orbitals, mostly doubly occupied) is treated classically with PT2-screened singles and doubles.
- A **zero-HQC oracle test** comes first: solve the core exactly, then check whether the split can reach HI-VQE at all. If a perfect quantum sampler could not get there, no hardware is spent.
- The 10-orbital core is small enough to solve exactly on a laptop, so on 2Fe–2S this is a rehearsal with an answer key. The same pipeline targets 4Fe–4S, where the Fe-3d core alone is about 20 orbitals.

Read the [Helios core-embedding plan](research/2fe2s/hybrid/HELIOS_CORE_EMBEDDING_PLAN.md) for stages, resource estimates, HQC tranches and kill rules. The [closing plan](research/2fe2s/CLOSING_PLAN.md) covers the classical side: certifying M=4000, and a Temple-inequality lower bound that would turn the full-CAS result into a two-sided enclosure. The [residual-utility sentinel plan](research/2fe2s/hybrid/QUANTUM_SENTINEL_PLAN.md) sets the matched-control and approval rules. No provider or hardware job has been run for this plan.

## 2Fe–2S research map

- [Overview and scientific claim boundaries](research/2fe2s/README.md)
- [Closing plan: enclosure and hybrid entry](research/2fe2s/CLOSING_PLAN.md)
- [Helios core-embedding plan](research/2fe2s/hybrid/HELIOS_CORE_EMBEDDING_PLAN.md)
- [Current status](research/2fe2s/STATUS.md)
- [Results ledger](research/2fe2s/RESULTS.md)
- [Methods tried](research/2fe2s/METHODS.md)
- [Reproduction instructions](research/2fe2s/REPRODUCE.md)
- [Block2 MPS ladder](research/2fe2s/classical/BLOCK2_DMRG_LADDER.md)
- [Hamiltonian identity evidence](results/2fe2s_hamiltonian_reconciliation/README.md)
- [Full-CAS Rayleigh certificate](results/2fe2s_classical_closeout/RAYLEIGH_CERTIFICATE.json)
- [M=4000 terminal result](results/2fe2s_dmrg_m4000_production/production_result.json)
- Figures are generated by [`scripts/analysis/generate_2fe_primary_figures.py`](scripts/analysis/generate_2fe_primary_figures.py) from the committed result records

## Other benchmark systems

The repository also tracks [N2 dissociation](research/n2/) and [4Fe–4S](research/4fe4s/). Their current headline values are maintained in the canonical project-state record below; the 2Fe–2S results above are the focus of this README.

<!-- GENERATED:HEADLINE_RESULTS:BEGIN -->
| System | Our best result (Eh) | Classical reference (Eh) | Difference (mHa) | Scientific label |
|---|---:|---:|---:|---|
| 2Fe-2S | -116.605608991228 | -116.605425000000 | -0.183991 | CERTIFIED |
| N2 3.00 A | -108.961456867634 | -108.961496200000 | 0.039332 | EXPLORATORY |
| 4Fe-4S | -327.042702321164 | -327.175000000000 | 132.297679 | VALIDATED |
<!-- GENERATED:HEADLINE_RESULTS:END -->

The generated table is checked against [`results/project_state/CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json). For broader repository context, see [`PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md), [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md), and the [`research/`](research/) index.
