# 4Fe-4S SQD on Helios — detailed execution workplan

Operationalizes the four-phase plan (with the five refinements from
`PLAN_4FE4S_CAMPAIGN.md`). **Budget:** hardware 7,539 HQC (strict 5,000 cap for the
campaign), emulators 187,022 HQC. **No HQC is spent before Phase 2.**

Legend: 🖥️ classical/laptop (free) · 🧪 emulator (HQC) · ⚛️ hardware (HQC) · ✅ done.

---

## Phase 0 — foundations (🖥️ free)

| # | Task | Tool / file | State |
|---|------|-------------|-------|
| 0.1 | Verify FCIDUMP identity | `sha256 4fe_4s_54e_36o.fcidump`, record hash | ☐ |
| 0.2 | SQD subspace solver | `chemistry/sqd/sqd_core.py` (→ FCI to 1e-10) | ✅ |
| 0.3 | Helios path (Guppy→HUGR→Nexus) | `run_helios.py`, `guppy_ansatz.py` (ran on Helios-1E) | ✅ |
| 0.4 | **LUCJ + CCSD seeding + S/D1/D2 screening** | `chemistry/sqd/lucj.py` (validated on H₂O) | ✅ |
| 0.5 | Helios coding reference | `HELIOS_DEV_GUIDE.md` | ✅ |

## Phase 1 — classical screening & circuit design (🖥️ free)

Goal: produce S / D1 / D2 **for 4Fe-4S** and the reduced models, seeded + screened.

1. **CCSD seed on 4Fe-4S** (36o): `molecular_data_from_fcidump(4fe_4s.fcidump)` →
   `ccsd_amplitudes` (polynomial cost; runs on the laptop — *not* a qubit simulation).
2. **Screening inputs**: natural-orbital occupations (pyscf), **DMRG mutual-information
   matrix** (block2 — add `orbital_mutual_information` helper), large-|t2| and Jastrow-|J_ij|
   couplings. Prioritize **Fe–Fe, Fe–S, and opposite-spin** pairs.
3. **Build S / D1 / D2** with `lucj.build_lucj(..., variant=...)` (screening via
   `interaction_pairs`). Start D1≈30% of pairs, D2≈60% — refine from the reduced-model sweep.
4. **Symmetry asserts (by construction)**: `N_α`, `N_β`, `S_z` conserved (ffsim sector +
   number-preserving gates). ⚠️ **`S²` is NOT** — plan spin-adapted / open-shell S-CORE and
   target the intended [4Fe-4S] multiplet in the classical diagonalization.
5. **LUCJ → Guppy emitter** (the next code bridge): translate each rep's orbital rotations
   (Givens networks) + diagonal Coulomb (native **`RZZ` via `cx-rz-cx`**) into a Guppy program.
   Reuse `guppy_ansatz.py`'s generator pattern.

**Exit:** S/D1/D2 Guppy programs for 4Fe-4S (72q) + the 16/24/28/32q reduced models,
particle-number-verified, ready to compile.

## Phase 2 — full-72q compile & cost study (🖥️ free — Helios-1SC)

Run S/D1/D2 (72q) through **Helios-1SC** (`run_helios.py --device Helios-1SC`). Record per
variant: native **`RZZ` count**, total native 2q, 2q depth, 1q count, SPAM ops, **predicted
HQC/shot**, `n_qubits`. Compute `c_v = (C_v(n)-5)/n`, `n_max = ⌊(B-5)/c_v⌋`.
Also compile each to a **heavy-hex (IBM-style)** coupling map vs **Helios all-to-all** and
tabulate 2q/SWAP/depth — the architecture claim. **Do not pick shot counts before this.**

## Phase 3 — reduced-model emulator tuning (🧪 emulator, ample budget)

Nested active spaces **16 / 24 / 28 / 32 qubits** (pyscf downfold/freeze — valid Hamiltonians,
not qubit deletion). For each: exact FCI/DMRG ref; run S/D1/D2 on **Helios-1E** with
`NoErrorModel` (noiseless) and `QSystemErrorModel` (realistic); shots ∈ {100,500,1000,5000};
recovery ∈ {postselect, open-shell S-CORE (`qiskit-addon-sqd`), cluster-aware, screened
expansion}. Plot `E_SQD` vs shots / unique dets / subspace dim / diag time.
Optionally add the **MPS emulator** for a full-72q *noiseless* S reference (bounded χ).

**This phase (not hardware) decides:** S-CORE params, batch size, determinant cap, recovery
iterations, D1/D2 density threshold, whether an extra LUCJ layer pays, dense-vs-sparse
energy-per-sample.

## Phase 3.5 — 2Fe-2S (40q) hardware de-risk (⚛️, ~300 HQC)

Before spending 72q budget, run the full pipeline on **2Fe-2S (40q)** hardware once: confirms
Guppy 40q → Helios-1 → S-CORE end-to-end at real scale, cheaply.

## Phase 4 — 4Fe-4S hardware campaign (⚛️, 5,000-HQC cap)

`max_cost` per job = a hard cap; jobs self-terminate above it.

| Stage | Cap | Purpose | Stop-if |
|-------|----:|---------|---------|
| 4A pilots (S ≤250, D1 ≤350) | 600 | does 72q run? real cost? valid-`N` frac? unique dets? | cost ≫ predicted; valid-`N` collapses; D1 ≤ S |
| 4B matched S vs D1 | 1,400 | **same shot count** (+ equal-HQC aux); energy/shot & /HQC | — |
| 4C main (winner) | 2,400 | one big job; **shot-prefix curve** 25/50/100/200/400; bootstrap CI | — |
| 4D replication | 400 | 2nd independent job → stability/reproducibility | — |
| 4E reserve | 200 | not preallocated | — |

## Post-processing discipline

- **Primary tracker energy = hardware-only** `S_hardware + deterministic recovery`. Never mix
  emulator samples into the headline.
- **Optional ablation** `S_hybrid = S_hardware ∪ S_emulator`, labelled "hardware-plus-emulator
  augmented" — auxiliary only.
- **Subspace caps** |S| ≤ {50k,100k,250k} (workstation memory — no HPC). Rank configs by
  hardware frequency, connectivity to high-weight dets, PT score, spin/`N` validity. Report
  `E_SQD` vs cap — the point: reached energy with a *workstation-processable* subspace.

## Deliverables (four separated result groups)

1. Reduced-model emulator validation (16-32q; exact refs; noisy/noiseless; S/D1/D2 + recovery).
2. Full-72q compile study (native gates, depth, cost/shot, all-to-all vs heavy-hex).
3. Hardware results (pilot, matched S vs D1, main winner + shot curve, replication).
4. Classical comparison (TrimCI −327.175; converged DMRG/SHCI when ready; E vs det count / time / memory).

## Immediate next code (🖥️ free, no HQC)
1. `orbital_mutual_information` helper in block2 (screening input).
2. **LUCJ → Guppy emitter** (native `RZZ`) — the one missing bridge; unblocks Phases 2-4.
3. `qiskit-addon-sqd` integration in `sqd_core.py` (open-shell S-CORE recovery).
4. Reduced-model driver (downfold → ref → emulator sweep).
