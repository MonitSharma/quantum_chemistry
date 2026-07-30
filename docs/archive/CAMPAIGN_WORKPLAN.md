# 4Fe-4S SQD on Helios — detailed execution workplan

> **2026-07-27 sequencing update:** do not jump directly from the old Phase 2
> cost study to 72q execution. N₂ has now validated the Helios plumbing and
> exposed the central proposal-diversification/recovery mechanism, but it still
> needs noisy replication, a response curve and matched baselines. The transfer
> order is now **N₂ calibration → 2Fe-2S 40q de-risk → 4Fe-4S 72q stretch**.
> The full dependency gates and breakthrough definition are in
> `GRAND_PROJECT_ROADMAP.md`. This file remains the detailed 4Fe-4S workplan,
> not authorization to submit a 72q job.

Operationalizes the four-phase plan (with the five refinements from
`PLAN_4FE4S_CAMPAIGN.md`). **Balance (23 Jul 2026):** 7,000 hardware HQC and
186,109.24 Helios-1E HQC. Keep a **5,000-HQC hardware campaign cap** and a 2,000-HQC
emergency/finale reserve. Cap pre-hardware emulator development at 50,000 HQC unless
the shot-scaling evidence justifies more. **Phase 2 is free; no paid HQC before Phase 3.**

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
| 0.6 | Reproducible Python 3.11 environment | `requirements.txt`, environment preflight | ✅ |

## Phase 1 — classical screening & circuit design (🖥️ free)

Goal: produce S / D1 / D2 **for 4Fe-4S** and the reduced models, seeded + screened.

1. **Full-system seed:** direct 36-orbital RHF/CCSD does not converge for this multireference
   FCIDUMP. Use the validated downfolded CCSD seeds and the full 36-orbital DMRG-covariance
   screening map; do not present a fictitious full-system CCSD solution.
2. **Screening inputs complete:** `results/mi_4fe4s_36o.npy` ranks the physical Fe–Fe/Fe–S
   correlations; nested 16/24/28q downfolded models are built and benchmarked.
3. **S / D1 / D2 LUCJ complete:** construction, screening, S-CORE, and Guppy emission are
   implemented. The remaining design problem is truncating the costly orbital rotations while
   retaining chemistry-guided sampling reliability.
4. **Symmetry asserts (by construction)**: `N_α`, `N_β`, `S_z` conserved (ffsim sector +
   number-preserving gates). ⚠️ **`S²` is NOT** — plan spin-adapted / open-shell S-CORE and
   target the intended [4Fe-4S] multiplet in the classical diagonalization.
5. **LUCJ → Guppy emitter complete:** translate each rep's orbital rotations
   (Givens networks) + diagonal Coulomb (native **`RZZ` via `cx-rz-cx`**) into a Guppy program.
   Reuse `guppy_ansatz.py`'s generator pattern.

**Exit achieved for full LUCJ.** The next exit is a truncated/ensemble candidate that meets both
the reduced-model accuracy curve and an affordable Helios-1SC shot budget.

## Phase 2 — full-72q compile & cost study (🖥️ free — Helios-1SC)

**Cost query complete (23 Jul 2026):** S r1 = 19.76, D1 r1 = 21.97, and D1 r2 = 38.47
marginal HQC/shot (all 95% confidence). Raw results: `results/lucj_helios_cost.json`.

Still record per
variant: native **`RZZ` count**, total native 2q, 2q depth, 1q count, SPAM ops, **predicted
HQC/shot**, `n_qubits` for the eventual truncated candidate ansatz.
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

Use the 186,109.24-HQC emulator balance deliberately: local Aer remains the broad sweep engine;
Helios-1E validates only finalists under the realistic error model. Initial Helios-1E cap:
**50,000 HQC**, leaving >136,000 HQC for finalist tuning and reproductions.

## Phase 3.5 — 2Fe-2S (40q) hardware de-risk (⚛️, ~300 HQC)

Before spending 72q budget, run the full pipeline on **2Fe-2S (40q)** hardware once: confirms
Guppy 40q → Helios-1 → S-CORE end-to-end at real scale, cheaply.

## Phase 4 — 4Fe-4S hardware campaign (⚛️, 4,700 HQC after the 300-HQC de-risk)

`max_cost` per job = a hard cap; jobs self-terminate above it.

| Stage | Cap | Purpose | Stop-if |
|-------|----:|---------|---------|
| 4A full-LUCJ diagnostic | 1,100 | S r1 and D1 r1 at 25 matched shots; hardware baseline only | do not scale if diversity/validity is poor |
| 4B truncated/ensemble pilot | 600 | validate the affordable finalist selected in Phase 3 | stop if projected accuracy needs more than 5,000 HQC |
| 4C main (candidate winner) | 2,200 | one job/ensemble; shot-prefix curve sized from its live cost | — |
| 4D replication | 600 | independent repeat → stability/reproducibility | — |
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
1. Preserve the completed N₂ tournament, recovery and finalist-cost artifacts;
   do not reopen selection using emulator outcomes.
2. Replicate the 16q QSystem result and measure the real-noise shot response.
3. Validate the prepared 24q/28q MPS smoke path and measure bond-dimension
   sensitivity before buying large shot counts.
4. Build **chemistry-guided truncated LUCJ / circuit ensembles** for 2Fe-2S:
   preserve a connected spanning graph and pool complementary shallow circuits.
5. Cost the 2Fe-2S finalists, finish its open-shell recovery gate and compare
   Helios all-to-all against heavy-hex.
6. Promote a design to 4Fe-4S only if the 40q evidence predicts enough
   determinant support inside the hardware HQC budget.
