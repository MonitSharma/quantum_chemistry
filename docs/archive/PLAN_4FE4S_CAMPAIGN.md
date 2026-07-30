# 4Fe-4S SQD campaign — plan review + optimized code architecture

> **2026-07-27 transfer gate:** 4Fe-4S remains the grand stretch target, but
> execution is now explicitly gated by the N₂ calibration campaign and a
> successful 2Fe-2S 40q hardware de-risk. See `GRAND_PROJECT_ROADMAP.md` for
> the evidence ladder and breakthrough definition. This file describes the
> molecule-specific 4Fe-4S plan; it is not launch authorization.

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
   ~20–38 HQC/shot from the live Helios-1SC estimate, so the 2400-HQC main run buys only
   **~62–121 shots** with full LUCJ. SQD on 72 qubits from such a small sample is the
   campaign's central risk: you may not sample enough distinct valid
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
| DMRG correlation map for screening | **block2** density-density covariance workaround | ✅ `results/mi_4fe4s_36o.npy` built; block2 0.5.3 entropy path is broken |
| **LUCJ ansatz** construction + CCSD seeding + screening | **ffsim** (Flatiron) — purpose-built for LUCJ (orbital rotations + diagonal Coulomb `RZZ`), t2→LUCJ params | ✅ implemented and pinned |
| Circuit → Helios | **Guppy → HUGR → qnexus** | ✅ LUCJ passed Helios-1SC and small circuits ran on Helios-1E |
| **SQD + S-CORE recovery** (open-shell) | **qiskit-addon-sqd** feeding Helios samples; `pyscf.fci.selected_ci` for the fixed-space solve | ✅ implemented and validated on noisy reduced models |
| Cost/shot budgeting | Helios-1SC 1/100-shot native estimate → marginal cost | ✅ full LUCJ: 19.76–38.47 HQC/shot |

**Why this stack is optimal:** ffsim gives you the *correct, efficient* LUCJ structure and
CCSD-seeded parameters (don't hand-roll it); block2 gives the mutual-information matrix to
*screen* the Jastrow edge set (S/D1/D2); qiskit-addon-sqd gives the *published* open-shell
S-CORE so your recovery is a known-good method, not a bespoke one; and the Guppy/HUGR path is
the only thing that actually runs on Helios. You already own the two hardest-won pieces (the
validated SQD core and the working Helios path).

### Build order (no HQC spent until Phase 2)
1. **Screening kit complete** (classical, free): downfolded models + block2 covariance matrix
   rank Fe–Fe / Fe–S / opposite-spin pairs and emit S / D1 / D2 edge sets.
2. **LUCJ→Guppy emitter complete**: ffsim LUCJ (orbital rotations + `RZZ` Jastrow on selected edges,
   CCSD-seeded) → generate Guppy source (native `RZZ` via `cx-rz-cx`) → HUGR. Assert
   `N_α, N_β, S_z` conservation by construction.
3. **Reduced-model harness built; extend it** (16/24/28/32q): pyscf downfold → FCI/DMRG ref → Helios-1E
   (noiseless + `QSystemErrorModel`) × {S,D1,D2} × {100,500,1000,5000 shots} × {postselect,
   S-CORE, cluster-aware} → SQD energy curves. **This chooses all tunables.**
4. **Full-72q LUCJ costing complete**; next cost truncated/ensemble finalists and finish the
   IBM-heavy-hex-vs-Helios-all-to-all compile comparison.
5. **Hardware campaign only after the shot-scaling gate**, with the 2Fe-2S stepping-stone and strict
   per-job `max_cost`, shot-prefix energy curves, ≥2 independent runs.

## Bottom line
The original full-LUCJ hardware plan is **not viable at the available shot count**. The project
remains viable if a chemistry-guided truncated ansatz or circuit ensemble passes reduced-model
shot scaling. Spin-correct S-CORE is already working; cheap, reliable determinant sampling is
now the decisive research contribution and the hardware go/no-go gate.
