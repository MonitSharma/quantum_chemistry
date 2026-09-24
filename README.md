# 2Fe–2S CAS(30e,20o): methods, results, and quantum research path

This repository's main research story is the 2Fe–2S strongly correlated active-space benchmark. The goal is to establish trustworthy classical references, then test whether quantum-generated samples add value beyond matched classical proposals.

![Energy above the certified full-CAS result for every method tried on 2Fe–2S](research/2fe2s/figures/energy_ladder.png)

**In one picture:** the lowest independently rechecked full-space CI Rayleigh value is −116.60560912042881 Ha from the Phase B explicit vector. It is a variational upper bound with residual 9.86×10⁻⁸ Ha, not a converged eigenvalue. M=4000 DMRG is 2.607 µHa above it; the earlier direct-spin-0 full-CAS replay is 0.1292 µHa above it. Both are below the accepted HCI and HI-VQE entries. Earlier quantum-sampling attempts (green) stayed about 177 mHa away. Closing that gap on Helios is the next step; see [Quantum plan: Helios](#quantum-plan-helios).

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

The lowest currently verified explicit full-space state is the Phase B PySCF `direct_spin1` Davidson vector. Its independently reconstructed Rayleigh quotient is **−116.60560912042881 Eh** in the 240,374,016-determinant `(15α,15β)` sector. This is a one-sided variational upper bound, not an exact or solver-converged ground-state energy. The older project `direct_spin0` certificate remains a separate replayed state at −116.60560899122787 Eh.

| Method | Energy (Eh) | Gap above Phase B best (mHa) | Result |
|---|---:|---:|---|
| Phase B full-space Davidson | −116.60560912042881 | 0 | 72 recorded updates; residual `9.8649e−8 Eh`; fresh direct/RDM/norm/spin checks passed; solver did not converge |
| Phase A / QAT issue #239 reproduction | −116.60560912042631 | `2.50e−9` | Exact-hash reproduction; residual `6.9016e−7 Eh` |
| PySCF direct-spin-0 full CAS | −116.60560899122787 | `1.292e−4` | Independently replayed variational state; residual `9.5242e−5 Eh` |
| Block2 DMRG, M=4000 | −116.60560651330825 | 0.002607 | 10 sweeps; two stable cycles; final checkpoint replay not recorded |
| Block2 DMRG, M=2000 | −116.60554090347244 | 0.068217 | 24 sweeps; two stable cycles; fresh-process replays passed |
| Block2 DMRG, M=1000 | −116.6050357755166 | 0.573345 | `KET_BEST` replay-certified; refinement missed its convergence target |
| HCI (issue #187) | −116.605425 | 0.184120 | Accepted external classical reference |
| HI-VQE (issue #114) | −116.6046821 | 0.927020 | Accepted external hybrid reference |
| Orbital-optimized selected CI | −116.5789050364 | 26.7041 | 53,158 determinants; converged selected space |
| Dice / SHCI | −116.5277641310 | 77.8450 | 1,573,366 determinants; memory-limited |
| Best prior sampler, K=50,000 | −116.42884505016 | 176.764 | Nonvariational proposal plus classical recovery |
| BUDGET-SQD recovery, K=25,000 | −116.4213899080 | 184.219 | Negative support/recovery result; nonvariational |

Phase A reproduced the QAT issue #239 explicit vector from the canonical FCIDUMP (SHA-256 `bd6ef317…`) and froze its vector at SHA-256 `45e63bb6…`. Phase B started from that exact state with `max_space=64`: two complete 32-update blocks followed by eight updates in block 3. The best endpoint lowers the Phase A Rayleigh value by only `2.50×10⁻¹² Eh` (`0.00250 nEh`), so this energy change is tiny. Its residual is about **7.0× smaller** than Phase A. PySCF stopped on a linearly dependent trial subspace; a fresh restart yielded zero new updates. The target residual `1e−8 Eh` was not reached, and B96 was not eligible under the two-stall/four-block gate, so it was not run. The Phase A vector and Hamiltonian are unchanged.

The Phase B verification found norm² `0.9999999999999993`, direct/RDM energy difference `3.98×10⁻¹³ Eh`, and ⟨S²⟩ `5.96×10⁻¹¹`. Phase B used 64 physically bound cores across verified NUMA nodes 0–3; the recorded attempt wall time was about 2.02 h and peak RSS was 128.7 GiB. See the [Phase B report](results/2fe2s_davidson_issue239_reproduction/phase_B/report.md) for block-by-block hashes, energy/residual changes, stop reason, and independent verification JSON. The full CI vector remains server-side and is not in Git.

Block2 M=4000 used 36 physical cores, finished in about 3.59 hours, peaked at 183.3 GiB RSS, and ended with discarded weight `2.75644e−7`. Its complete sweep record is [`production_result.json`](results/2fe2s_dmrg_m4000_production/production_result.json); the [DMRG ladder guide](research/2fe2s/classical/BLOCK2_DMRG_LADDER.md) explains the separate Ritz and direct energies and convergence checks.

![DMRG direct energy after each sweep, M=2000 then M=4000](research/2fe2s/figures/convergence_to_final_energy.png)

![Phase B explicit-vector energy and residual over the recorded Davidson updates](research/2fe2s/figures/davidson_phase_b_progress.png)

![Phase B runtime and peak memory by B64 block](research/2fe2s/figures/davidson_phase_b_block_resources.png)

![Wall time and peak memory of each classical run](research/2fe2s/figures/resources_vs_error.png)

![Energy by diagonalized subspace size relative to the best verified Phase B state](research/2fe2s/figures/representation_size_vs_error.png)

## External comparison points

These are accepted QAT results, not results produced by this repository's calculations.

| Method | Energy (Eh) | Difference from HCI (mHa) | Source/status |
|---|---:|---:|---|
| HCI | −116.605425 | 0 | Accepted classical reference, QAT issue 187 |
| HI-VQE | −116.6046821 | +0.743 | External hybrid reference, QAT issue 114 |

The Phase B Rayleigh value is 0.184120 mHa below HCI; M=4000 DMRG is 0.181513 mHa below HCI. Since the integral identity is reconciled, these cross-method comparisons use the same Hamiltonian content.

## What we have learned

- The project direct-spin-0 solve used about 8 h and 67 GiB; its residual remains `9.52e−5 Eh`. The separate issue #239 reproduction and Phase B continuation reach `9.86e−8 Eh`, but the residual target was not met and neither is called an exact eigenvalue.
- DMRG is an independent check: M=4000 lies 2.607 µHa above the best verified Phase B vector on the same Hamiltonian. Phase B changed the issue #239 energy by only 0.00250 nEh while reducing its residual about sevenfold.
- Compact classical subspaces, such as selected CI (53k determinants) and Dice SHCI (1.6M determinants), stay tens of mHa away. The strong correlation spreads across many determinants.
- Phase B safely stopped when the Davidson trial subspace became linearly dependent; no `max_space=96` run was launched because the protocol trigger was not met.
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
- Figures are generated by [`scripts/analysis/generate_2fe_primary_figures.py`](scripts/analysis/generate_2fe_primary_figures.py) from the committed result records; the Phase B progress and block-resource plots are included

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
