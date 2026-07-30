# Chemistry Submission Plan — mapped to the five judging axes

> **2026-07-27 gate update:** this plan is subordinate to
> `GRAND_PROJECT_ROADMAP.md`. No real-hardware submission is authorized until
> the corrected N₂ noisy-emulator result has an independent replication/shot
> curve, the selected larger simulator path is executable, and the relevant
> circuit fits the cumulative—not merely per-job—HQC budget.

**Judging criteria (Quantinuum Grand Challenge):** ① solution accuracy · ②
hardware utilization · ③ commercial impact · ④ source-code quality · ⑤ scientific
impact. Three of five reward *using the hardware to do something valuable* — so we
lead with a constructive, pro-quantum chemistry story, not a classical supersession.

## The narrative in one sentence

> "We ran the hardest published iron-sulfur-cluster electronic-structure case on the
> connectivity that actually suits it (Helios, all-to-all), with SQD, and we can
> *prove* our numbers against DMRG/FCI references — here is the accuracy and
> resource improvement, and the path to advantage."

---

## Problem ranking & role

### ① Flagship — [4Fe-4S] (54e, 36o), ~72 qubits
The hardest published iron-sulfur SQD case. Existing tracker entries: SQD −326.913
(IBM Heron, heavy-hex), TrimCI −327.175 (best classical), CISD, RHF. **No DMRG
entry, and the only SQD ran on heavy-hex hardware.**

- **Our play:** SQD with a LUCJ-style ansatz on **Helios all-to-all** → quantify the
  two-qubit-gate / SWAP-overhead reduction vs the heavy-hex mapping, and the
  resulting accuracy/fidelity improvement. Validate against our own **block2 DMRG**
  baseline (which we compute — filling a real gap) and TrimCI.
- **Axis coverage:** ② hardware utilization (native connectivity, honest resource
  accounting) · ③ commercial (nitrogenase → fertilizer/energy) · ⑤ scientific
  (canonical strong-correlation benchmark) · ① accuracy (DMRG/TrimCI anchor).

### ② De-risking twin — [2Fe-2S] (30e, 20o), ~40 qubits
Smaller sibling; comfortably fits Helios and even H2-class devices. Existing:
HI-VQE, HCI −116.605425. **No SQD, no DMRG.**

- **Our play:** the *first* SQD **and** the *first* DMRG entry for this instance. This
  is the pipeline we harden on the emulator before spending flagship hardware time.
  Our DMRG already reaches a variational bound of **−116.60548** (beats HCI).
- **Axis coverage:** ① accuracy (near-exact, DMRG + FCI cross-check both feasible at
  20 orbitals) · ④ code quality (the reproducible, tutorialized pipeline).

### ③ Differentiated materials play — Anderson impurity (4i, 28b, 32e), ~64 qubits
Single existing entry (SKQD), **no classical reference at all.** This is the DMFT
workhorse for **correlated quantum materials** — battery-cathode oxides, high-Tc
superconductors, magnetism.

- **Our play:** provide the missing classical reference (DMRG — quasi-1D, DMRG-friendly
  with chain/star ordering) **and** a second quantum method (SQD), on a *fresher*
  industry story than iron-sulfur. Held in reserve if the chemistry field crowds
  around iron-sulfur.
- **Axis coverage:** ③ commercial (materials/batteries — the theme names batteries) ·
  ⑤ scientific (DMFT relevance) · ① accuracy (first classical anchor).

### ④ Supporting evidence — N₂ cc-pVDZ (14e, 28o), ~56 qubits, 9 bond lengths
8 of 9 bond lengths have zero submissions. Breaking a triple bond is a clean,
visual strong-correlation showcase.

- **Our play:** a full DMRG dissociation curve (cheap) + SQD at a couple of
  stretched points, as *supporting* evidence that the workflow tracks static
  correlation across a reaction coordinate. **Not** the headline (weak industry pull).

---

## Method detail (shared spine)

1. **Integrals:** read the tracker FCIDUMP (or regenerate via pyscf) → 1- and
   2-electron integrals, core energy, particle number, spin.
2. **Classical anchors (no HPC required):**
   - `block2` DMRG (SU(2), Fiedler reorder) → rigorous **variational upper bound**
     with a discarded-weight error bar.
   - `pyscf` FCI for spaces where it fits in 36 GB (2Fe-2S borderline; N₂ points) →
     **exact** anchor.
   - **MettleQ** independent laptop tensor-network cross-check.
3. **Ansatz:** chemistry-guided truncated LUCJ / shallow circuit ensemble, retaining
   CCSD/DMRG-informed determinant sampling while removing full LUCJ's dominant orbital rotations.
4. **Quantum execution:** construct with ffsim/pytket, emit **Guppy/HUGR**, and submit through
   qnexus to **Helios-1E** first; measure in the computational basis. Move to Helios
   hardware only once emulator accuracy is validated.
5. **SQD post-processing:** take the unique sampled configurations, build and
   diagonalize the Hamiltonian in that subspace (`pyscf` selected-CI machinery) →
   the SQD energy. Optionally self-consistent configuration recovery.
6. **Report:** SQD energy vs DMRG/FCI/TrimCI with error bars; two-qubit-gate counts
   and fidelity vs a heavy-hex mapping; runtime and shot budgets; one-command repro.

## Axis coverage matrix

| | ① Accuracy | ② HW util | ③ Commercial | ④ Code | ⑤ Science |
|---|:--:|:--:|:--:|:--:|:--:|
| 4Fe-4S (flagship) | ✔ DMRG/TrimCI | ✔✔ all-to-all vs heavy-hex | ✔✔ nitrogenase | ✔ | ✔✔ |
| 2Fe-2S (de-risk) | ✔✔ DMRG+FCI | ✔ | ✔ | ✔✔ tutorial | ✔ |
| Anderson (materials) | ✔ first ref | ✔ | ✔✔ batteries/DMFT | ✔ | ✔ |
| N₂ (support) | ✔✔ exact | ✔ | ○ | ✔ | ✔ |

## What "winning" looks like

- **Emulator milestone:** SQD on 2Fe-2S (Helios-1E) within chemical accuracy of
  DMRG/FCI, with the pipeline fully reproducible.
- **Hardware milestone:** at least one iron-sulfur SQD run on **real Helios**, with
  an honest resource/fidelity comparison to the heavy-hex baseline.
- **Deliverable:** a clean repo + a talk that leads with impact, backs every number
  with a classical anchor, and states the advantage *path* without overclaiming.
