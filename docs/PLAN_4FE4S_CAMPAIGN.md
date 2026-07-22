# 4Fe-4S SQD campaign — plan review + optimized code architecture

## Verdict

**The plan is viable and, frankly, unusually well-designed** — disciplined budget
control, correct emulator/hardware division of labour, correlation-screened
ansätze, matched-shot comparisons, hardware-only primary result, shot-prefix
reuse, and workstation-bounded post-processing. It reflects how a serious group
would actually run this. Adopt it as the backbone. Below: what's confirmed, five
refinements that matter, and the code stack to execute it most efficiently.

## Confirmed correct
- **72 qubits** for [4Fe-4S] (54e, 36o) = 36 spatial × 2 spin-orbitals. ✔
- **Statevector emulation ~32 qubits**, **stabilizer can't do arbitrary-angle LUCJ**
  (non-Clifford). ✔ (verified against `HeliosEmulatorConfig`.)
- **Mixed strategy** (reduced-model emulator + full-size compile/cost on Helios-1SC +
  full-size hardware) — right, and the *only* affordable way. ✔
- **Helios-1SC is free** and gives predicted cost → drive shot counts from it. ✔
- **Native parameterized `RZZ(θ)`** for number-number Jastrow — real Helios advantage. ✔
- **Nested active-space reductions** (freeze/downfold, not qubit-deletion) for the
  reduced models. ✔ — deleting qubits gives an unphysical Hamiltonian.
- **Hardware-only primary + hybrid ablation labelled separately** — exactly right for a
  defensible tracker submission. ✔
- **Shot-prefix analysis** (25/50/100/200/400 from one stream) — the single best
  cost-saver in the plan. ✔

## Five refinements that matter

1. **Add the MPS emulator as a third option** (your "no full-72q emulation" is only true
   for statevector). `MatrixProductStateSimulator` on Helios-1E can emulate **>32 qubits for
   the *sparse* S variant** (bounded entanglement) — a cheap, noiseless full-size sanity
   check that statevector can't give. Dense D1/D2 will blow up χ, so keep them to Helios-1SC
   + hardware. Net: S gets a full-72q *noiseless emulator* reference; D1/D2 don't.

2. **The shot budget is genuinely tight — quantify it up front.** A dense 72q LUCJ is
   ~2 HQC/shot, so the 2400-HQC main run buys **~1000 shots**. SQD on 72 qubits from ~1000
   noisy shots is the campaign's central risk: you may not sample enough distinct valid
   determinants. This *raises* the stakes on (a) correlation screening (concentrate amplitude
   on few important configs), (b) configuration recovery (S-CORE), and (c) a *good* CCSD-seeded
   ansatz so HF-region samples aren't wasted. Your plan already leans this way — make it the
   explicit design driver.

3. **Insert 2Fe-2S (40q) as the hardware stepping-stone** between the 32q emulator and the
   72q hardware run. It's a real iron-sulfur cluster, fits Helios comfortably, is cheap, and
   de-risks the *full* pipeline (Guppy 40q ansatz → hardware → S-CORE) before you commit
   72-qubit HQC. Slot it as "Stage 4A′" ahead of the 4Fe-4S pilot. (This was the original
   mentor steer, and it de-risks exactly what Phase 4A can't.)

4. **Spin is not automatically handled.** Number-number Jastrow + orbital rotations preserve
   `N_α, N_β, S_z` — but **not `S²`**. [4Fe-4S] is a specific antiferromagnetically-coupled
   spin state; a broken-`S²` subspace can converge to the wrong multiplet. Use
   **spin-adapted / open-shell S-CORE** and target the intended `S²` in the classical
   diagonalization (pyscf can project). Verify the sampled subspace supports the target spin.

5. **Your classical reference isn't ready.** The laptop DMRG is a partial M≤500/1000
   checkpoint — fine for *screening* (occupations, mutual information) but **not** as the
   accuracy anchor. Finish a converged block2 DMRG (or SHCI) for 4Fe-4S before the writeup;
   until then, anchor against the tracker's TrimCI −327.175 / SQD −326.913.

## Optimized code stack (what to use, what exists, what to build)

| Stage | Best tool | Status |
|-------|-----------|--------|
| Integrals, active spaces, CCSD seed, frozen-core reductions | **pyscf** (`CASCI/CASSCF`, `AVAS`, `mp2/ccsd`) | ✅ installed |
| DMRG reference + **orbital mutual information** for screening | **block2** (`get_orbital_entropies`, 1-/2-orbital RDMs) | ✅ installed; MI helper to add |
| **LUCJ ansatz** construction + CCSD seeding + screening | **ffsim** (Flatiron) — purpose-built for LUCJ (orbital rotations + diagonal Coulomb `RZZ`), t2→LUCJ params | ⬜ add `pip install ffsim` (build in a scratch env; use it to *design* params/edges, then emit Guppy) |
| Circuit → Helios | **Guppy → HUGR → qnexus** | ✅ working (`guppy_ansatz.py`, `run_helios.py`) — generalize to LUCJ (native `RZZ` via `cx-rz-cx`) |
| **SQD + S-CORE recovery** (open-shell) | **qiskit-addon-sqd** (self-consistent configuration recovery, spin-aware) feeding Helios samples; `pyscf.fci.selected_ci` for the fixed-space solve | ✅ core built (`sqd_core.py`); add qiskit-addon-sqd for recovery |
| Cost/shot budgeting | Helios-1SC predicted cost → `n_max` formula | ✅ pattern in `run_helios.py` / HELIOS_DEV_GUIDE §4 |

**Why this stack is optimal:** ffsim gives you the *correct, efficient* LUCJ structure and
CCSD-seeded parameters (don't hand-roll it); block2 gives the mutual-information matrix to
*screen* the Jastrow edge set (S/D1/D2); qiskit-addon-sqd gives the *published* open-shell
S-CORE so your recovery is a known-good method, not a bespoke one; and the Guppy/HUGR path is
the only thing that actually runs on Helios. You already own the two hardest-won pieces (the
validated SQD core and the working Helios path).

### Build order (no HQC spent until Phase 2)
1. **Screening kit** (classical, free): FCIDUMP hash-check → pyscf CASCI/NOs → block2 MI matrix
   → rank Fe–Fe / Fe–S / opposite-spin pairs → emit S / D1 / D2 **edge sets**.
2. **LUCJ→Guppy emitter**: ffsim LUCJ (orbital rotations + `RZZ` Jastrow on the selected edges,
   CCSD-seeded) → generate Guppy source (native `RZZ` via `cx-rz-cx`) → HUGR. Assert
   `N_α, N_β, S_z` conservation by construction.
3. **Reduced-model harness** (16/24/28/32q): pyscf downfold → FCI/DMRG ref → Helios-1E
   (noiseless + `QSystemErrorModel`) × {S,D1,D2} × {100,500,1000,5000 shots} × {postselect,
   S-CORE, cluster-aware} → SQD energy curves. **This chooses all tunables.**
4. **Full-72q compile study** (Helios-1SC, free): S/D1/D2 → native `RZZ` count, 2q depth,
   predicted cost, `n_max`. Plus the IBM-heavy-hex-vs-Helios-all-to-all compile comparison.
5. **Hardware campaign** exactly as your Phase 4 (add the 2Fe-2S stepping-stone), strict
   per-job `max_cost`, shot-prefix energy curves, ≥2 independent runs.

## Bottom line
Viable — and better structured than most. The two things that will decide success are (a)
**ansatz quality + screening** (because shots are scarce) and (b) **spin-correct S-CORE
recovery**. Build the screening kit and the ffsim→Guppy LUCJ emitter next; both are free
(no HQC) and unblock everything downstream.
