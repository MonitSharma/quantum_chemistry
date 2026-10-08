# Checkpoint, 8 October 2026

The project is paused here so the results can be read and the next direction chosen. This page is
the reading guide: for each molecule, the question, what is now established, how much to trust
it, what is still open, and the options. Numbers are in hartree (Eh); lower is better. The
authoritative values are in the [canonical ledger](../results/project_state/CANONICAL_STATUS.json).

**One sentence per molecule**

- **N₂:** a replayed classical curve now beats the tracker's HCI at all nine bond lengths.
- **2Fe–2S:** solved classically; the project now knows exactly how large a selected space must be
  to reach the tracker's quantum entry, and has a validated large-scale eigensolver (SBD).
- **4Fe–4S:** a replayed classical energy 62 mEh below the tracker's TrimCI entry, the ground spin
  basin identified, and a better orbital set found; not yet converged.

**What is still running:** only the 4Fe–4S lane-A extension to M = 3000 (started 13:00 SGT on
8 October, about 54 cores). It finishes, replays and spin-checks itself; nothing waits on it.
To stop it: see [the run notes](../results/server_campaigns_20261008/README.md).

## How to read "replayed", "variational", "converged"

| Term | Meaning here |
|---|---|
| Variational | The energy belongs to an actual wavefunction, so it is an upper bound to the exact answer in that Hamiltonian. |
| Replayed | The stored wavefunction was reloaded in a fresh process and its energy recomputed from the written integrals; all replays here agree to 10⁻¹² Eh or better. |
| Converged | The energy no longer changes when the method is enlarged. **None of the DMRG energies below is converged**; they are replayed finite-size upper bounds. |
| Basin | For the iron–sulfur clusters, which irons' spins align. Different basins give different energies, so an energy is quoted with its basin. |

## N₂ dissociation (cc-pVDZ, CAS(14e,28o), nine bond lengths)

**Question.** Can a replayable classical calculation match or beat the tracker's HCI value at every
geometry of the N≡N bond-breaking curve?

**Established.**
- All nine geometries are 0.6–15.9 µEh below QAT HCI and 64–276 µEh below QAT HI-VQE, using
  spin-adapted DMRG in D2h natural orbitals at M = 4000 (5000 at 1.50 Å). Before this, most were
  13–88 µEh above HCI.
- The lesson was orbitals, not bond dimension: the same M in canonical orbitals stayed above HCI.
  1.50 Å needed one round of orbital refinement.
- The tracker's FCIDUMPs were checked against the live files before every run; all nine are exact
  orbital rotations of the PySCF Hamiltonian.

**Trust.** High for "below HCI" (replayed, variational). Not converged: the last bond-dimension step
still lowered energies by 1.7–21 µEh; a rough extrapolation puts the limits 10–26 µEh below HCI.

**Open / next options.**
1. State a per-geometry convergence error bar (extrapolation or one more step at 2.00–3.00 Å).
2. Decide whether to submit the replayed curve to the tracker as a classical entry.
3. Use N₂ as the small, well-understood test bed for any new hybrid workflow.

Read: [N₂ page](n2/README.md) · [campaign records](../results/server_campaigns_20261006/README.md)

## 2Fe–2S (CAS(30e,20o), 2.4×10⁸ determinants)

**Question.** With the exact answer in hand, what would a sampling method such as SQD have to
achieve to reach the tracker's numbers, and against which classical control should it be judged?

**Established.**
- Full-space variational record −116.60560912042881 Eh (residual 9.9×10⁻⁸), 0.93 mEh below QAT
  HI-VQE and 0.18 mEh below QAT HCI.
- Truth curve: keeping the top 7,000 strings per spin (49 million determinants) in natural
  orbitals passes HI-VQE; canonical orbitals are 11.5 mEh short at that size; a classical ladder
  with no knowledge of the answer is still 0.11 mEh short at 9,000 strings. That ladder is the
  matched control for any sampler.
- The RIKEN SBD eigensolver (the diagonalizer in IBM's C++ SQD workflow) is built on the server and
  reproduces the project solver to 4×10⁻¹² Eh on a 4×10⁶-determinant space.
- Truncated product spaces can lower their energy by mixing spin states (⟨S²⟩ = 2.46 at 2,000
  strings, 4.6 mEh below the singlet value), so SQD/SBD energies need ⟨S²⟩ reported with them.

**Trust.** High: the record is a replayed full-space vector; the truth curve uses the exact vector.

**Open / next options.**
1. Design a sampler (quantum or learned) and test it against the 7,000-string target and the blind
   ladder, with spin control.
2. Close the Phase-B residual to 10⁻⁸ for a two-sided enclosure (optional).

Read: [2Fe–2S page](2fe2s/README.md) · [SBD validation](../results/sbd_validation_20261008/README.md)

## 4Fe–4S cubane (CAS(54e,36o), 8.9×10¹⁵ determinants)

**Question.** Can the project build a replayable classical baseline on the tracker's own
Hamiltonian that is strong enough to judge quantum or hybrid results?

**Established.**
- **Best energy −327.2369974 Eh**, spin-adapted DMRG in localized orbitals at M = 2000, replayed:
  62.0 mEh below QAT TrimCI, 2.6–10.0 mEh above the best published finite DMRG. Gate G1 passed.
- **Ground spin basin** (gate G3, M = 1000): Fe1–Fe2 and Fe3–Fe4 aligned, the pairs antiparallel;
  the other two pairings are 2.4 and 5.1 mEh higher. Earlier runs that landed 10–12 mEh high were
  trapped in other basins.
- **A better orbital set** (P2b): split-localized natural orbitals, run in the ground basin, are
  1.0 mEh lower than localized orbitals at M = 1000 with 4–6 times smaller truncation error.
- **Why earlier attempts failed:** canonical orbitals trap DMRG 0.4–1.0 Eh too high, and a
  10,000-determinant canonical selected space loses to one broken-symmetry determinant.
- **No shortcuts:** freezing sulfur orbitals for a smaller (quantum-sized) model costs 0.37–0.81 Eh;
  the singlet has no configuration above 0.1% weight.
- The tracker's FCIDUMP hash puzzle is solved (CRLF line endings), and IBM's own C++ SQD demo uses
  an orbital rotation of the same Hamiltonian.

**Trust.** High for the replayed energies and the basin ordering at M = 1000; the basin gaps and
the distance to the converged limit are finite-size estimates.

**Open / next options.**
1. Gate G2: compare extrapolations of the two orbital sets. Needs lane A at M = 3000 (running) and
   P2b at M = 2000 (about 155 GiB; not started).
2. Gate G4 / phase P4: the 4Fe–4S truth curve (how many determinants SQD-style methods need), now
   feasible with SBD; mind memory (10⁸–10⁹ determinants) and spin contamination.
3. Decide whether to submit the replayed M = 2000 energy to the tracker as a classical entry.
4. Quantum or hybrid work stays behind G4.

Read: [4Fe–4S page](4fe4s/README.md) · [plan](4fe4s/PLAN.md) ·
[pre-run experiments](4fe4s/prerun/README.md) · server records
[6 Oct](../results/server_campaigns_20261006/README.md),
[7 Oct](../results/server_campaigns_20261007/README.md),
[8 Oct](../results/server_campaigns_20261008/README.md)

## Decisions waiting for you

| Decision | Options |
|---|---|
| Tracker submissions | Submit the N₂ curve and/or the 4Fe–4S M = 2000 energy as classical entries, or hold until converged. |
| 4Fe–4S convergence effort | Finish G2 (one more large DMRG run) or stop at the current baseline. |
| Quantum direction | Start sampler design on 2Fe–2S with the measured targets, or hold until the 4Fe–4S truth curve (P4) exists. |
