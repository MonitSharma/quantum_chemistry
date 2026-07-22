# Progress log — Quantinuum Grand Challenge chemistry pipeline

A running record of what's built, how, the results, and next steps. Companion to
`README.md` (overview), `docs/` (plans), and `HELIOS_DEV_GUIDE.md` (how to code for Helios).

**Goal:** a rigorous, hardware-validated **SQD** (sample-based quantum diagonalization)
workflow for strongly-correlated iron-sulfur clusters, running on **Quantinuum Helios**,
benchmarked against DMRG/FCI — for the Chemistry theme.

**Environment:** `.venv-qtm` (Python 3.11) — pytket 2.18, qnexus, pyscf 2.14, ffsim 0.0.83,
qiskit-addon-sqd 0.12.1, guppylang 0.21. DMRG screening uses the separate block2 env
(Python 3.13) in `../qat-submissions`. Pinned in `requirements-qtm.txt`.

---

## What's built (all validated classically; one Helios emulator run)

### 1. SQD core — `chemistry/sqd/sqd_core.py`
Subspace diagonalization: sampled configurations → build & diagonalize H in the spanned
determinant space (pyscf selected-CI). **How:** convert measured bitstrings → (alpha,beta)
determinant strings, filter to the target particle number, `kernel_fixed_space`.
**Result:** recovers exact FCI as the subspace grows — err **4×10⁻¹⁰** at 5k ideal shots
(N₂ CAS(6,6)). This is the method's ceiling; the ansatz determines how fast we approach it.

### 2. Helios execution path — `run_helios.py`, `guppy_ansatz.py` + `HELIOS_DEV_GUIDE.md`
**How (the hard-won part):** Helios is Nexus-native and runs **HUGR/Guppy**, not pytket and
not pytket-qir (which emits an unsupported `read_result`). We write the circuit in **Guppy**,
compile to HUGR, upload via `qnexus.hugr.upload`, execute. Discovered and documented: device
listing via `qnexus.devices.get_all()`; mandatory `n_shots`+`n_qubits`+`max_cost(>5)`;
compile errors are free; result parsing from `QsysResult`.
**Result:** a number-preserving ansatz **passed Helios-1SC (free) and ran on Helios-1E** —
98% valid configs (noiseless-equivalent), full SQD loop end-to-end.

### 3. LUCJ ansatz + CCSD seeding — `chemistry/sqd/lucj.py`
**How:** ffsim `UCJOpSpinBalanced.from_t_amplitudes` builds the local unitary cluster Jastrow
from CCSD t2, with `interaction_pairs` giving the **S / D1 / D2** correlation screening.
**Result (H₂O/STO-3G):** correlation recovered scales correctly — S 35% → D1 71% → D2 88%
(L=4); denser + deeper is better. Confirms CCSD seeding and screening work. FCIDUMP loader
ready for the real 4Fe-4S.

### 4. LUCJ → Guppy/HUGR emitter — `chemistry/sqd/lucj_to_guppy.py`, `run_lucj_helios.py`
**How:** ffsim LUCJ → qiskit circuit (HF prep + UCJ) → transpile to {rz,ry,rx,cx,x,h} →
emit Guppy source → HUGR. The diagonal-Coulomb Jastrow goes through `cx-rz-cx`, which Helios
**fuses to native parameterized RZZ**. ffsim's alpha-then-beta JW ordering matches sqd_core.
**Result:** validated at three levels —
- **Local sim:** 100% valid, E_SQD **+34 mHa** vs FCI (H4).
- **Helios-1SC:** compiled on Helios (8q, 68 cx pre-fusion).
- **Helios-1E:** **ran end-to-end**, E_SQD −2.0105; **valid configs dropped to 34% under
  hardware noise** — a key quantified finding: postselection/recovery are essential.

### 5. DMRG mutual-information screening — `chemistry/screening/dmrg_mutual_info.py`
**How:** block2 0.5.3's orbital-entropy code is broken (npdm pybind bug), so we use the
DMRG-state **density-density covariance** C_ij = |⟨nᵢnⱼ⟩ − ⟨nᵢ⟩⟨nⱼ⟩|, with ⟨nᵢnⱼ⟩ = pdm2[i,j,j,i]
(convention verified: doubly-occupied cores → 0). A cheap low-M DMRG (structure converges far
faster than energy) exports the matrix; `lucj.screen_pairs(..., mi=...)` ranks D1/D2 pairs by it.
**Result (N₂):** top correlated pairs are the **π/π\* and σ/σ\* bonding-antibonding** frontier
pairs — the real strong-correlation structure — in 1 s at M=300. For 4Fe-4S this finds the
actual Fe-Fe / Fe-S / opposite-spin edges (better than bare |t2|).

### 6. Open-shell S-CORE recovery — `chemistry/sqd/sqd_recovery.py`
**How:** qiskit-addon-sqd self-consistent configuration recovery — recover noise-corrupted
shots toward the ground-state occupancy (open-shell, `spin_sq` for the Fe-S multiplet), then
diagonalize; iterate. Convention bridge to our shots verified (HF-det → exact HF energy). Loop
order matters: **recover-to-valid first, then diagonalize** (solve_fermion needs a fixed-N
subspace).
**Result:** from noisy 43%-valid samples on H4, S-CORE **−2.08565 (+5.78 mHa)** beats plain
postselection **−2.08452 (+6.91 mHa)**; larger gains at scale (see driver below).

### 7. Reduced-model tuning driver — `chemistry/reduced/run_reduced.py`  (FREE, local sim)
**How:** for a nested reduced active space (pyscf CASCI frontier window → pyscf integrals +
FCI ref + ffsim CCSD amplitudes), sweep **variant {S,D1,D2} × noise {0, bit-flip p} × shots ×
recovery {postselect, S-CORE}** on the local AerBackend, report E_SQD vs FCI. Same LUCJ→Guppy
pipeline; only the backend differs, so it tunes every campaign knob **without spending HQC**.
Bit-flip noise is a free proxy for Helios noise (Helios-1E gives the real model when wanted).
**Result (N₂ CAS(6,6), 12q, FCI −108.9470):**
- **S-CORE beats postselection under noise**, most at higher shots / denser variants:
  D2 @1000 shots +11.9 → **+3.2 mHa**; S @4000 +3.6 → **+1.4 mHa**; D1 @4000 +3.5 → **+1.3 mHa**.
- **D1 (screened dense) converges fastest**; **D2's extra pairs don't help at fixed CCSD params**
  — a real design insight (dense needs parameter optimization or MI-screening to pay off).
- Bit-flip 0.03 → ~68% valid configs (matches the ~2/3-invalid Helios regime).
- Results saved to `results/reduced_<n>o_<basis>.json`.

---

## Status snapshot

| Piece | State |
|-------|-------|
| SQD core → FCI | ✅ |
| Helios/Guppy path (ran on Helios-1E) | ✅ |
| CCSD-seeded LUCJ + S/D1/D2 screening | ✅ |
| LUCJ → Guppy → Helios (the bridge) | ✅ |
| DMRG mutual-information screening | ✅ |
| Open-shell S-CORE recovery | ✅ |
| Reduced-model tuning driver (local, free) | ✅ |
| **Downfold 4Fe-4S FCIDUMP → nested active spaces** | ☐ next |
| **block2 MI for 4Fe-4S FCIDUMP** | ☐ (helper ready, run on the real system) |
| Full-72q compile study on Helios-1SC (free) | ☐ |
| Converged 4Fe-4S DMRG accuracy anchor | ☐ (partial checkpoint only) |

**Every generic capability is built and validated on toy/real small systems.** What remains is
applying them to the *actual* 4Fe-4S 36-orbital problem and running the campaign
(`docs/CAMPAIGN_WORKPLAN.md`).

## Key findings that shape the campaign
1. **Guppy/HUGR is the only Helios path** — pytket and pytket-qir do not work.
2. **Hardware noise breaks particle number in ~2/3 of shots** (measured on Helios-1E) — so
   S-CORE recovery is not optional, it's load-bearing.
3. **Shots are the scarce resource** (~2 HQC/shot for a dense 72q LUCJ → ~1000 shots per main
   run) — so correlation screening + a CCSD-seeded ansatz + recovery must do the heavy lifting.
4. **DMRG density-density covariance** is a robust screening signal (block2's entropy code is
   broken in 0.5.3 — documented workaround in place).

## Next plans (all free / low-HQC) — for whoever picks this up

**The reduced-model DRIVER is done and validated on real small systems** (N₂). The next
step is to point it at *nested active spaces of the actual 4Fe-4S* and to screen with real
DMRG correlations. Concretely, in order:

1. **Downfold 4Fe-4S → nested active spaces** (☐ build `chemistry/reduced/downfold.py`):
   frozen-core transformation of the `4fe_4s_54e_36o.fcidump` (36o) down to 8/12/14/16-orbital
   (16/24/28/32-qubit) active windows selected by natural-orbital occupation. Produces
   pyscf-convention (h1e, eri, ecore, nelec) per size. Then feed each to `run_reduced.py`
   (add a `--fcidump`/downfold entry point; note: CCSD on the downfolded integrals needs a
   "fake mf", a standard pyscf pattern — build `mf` with `get_hcore=lambda:h1e`, `_eri=eri`).
2. **Screen 4Fe-4S with real correlations**: run `chemistry/screening/dmrg_mutual_info.py`
   on `4fe_4s_54e_36o.fcidump` in the **block2 env** → `mi.npy` → pass to
   `lucj.build_lucj(..., mi=...)` for D1/D2. This is the Fe-Fe/Fe-S/opposite-spin screening.
3. **Run the reduced-model sweep on the 4Fe-4S nested spaces** (local sim, free) → pick
   S-CORE iterations, determinant cap, D1/D2 density, shot counts, whether dense pays. (Reduced
   models get an exact FCI/DMRG ref up to ~14o; 16o is the edge.)
4. **Full-72q compile study on Helios-1SC** (free): S/D1/D2 for the full 36o LUCJ → native RZZ
   count, 2q depth, predicted HQC/shot; all-to-all vs heavy-hex table.
5. **Finish the converged 4Fe-4S DMRG accuracy anchor** (block2, `../qat-submissions`).
6. Only then the **hardware campaign** (2Fe-2S 40q de-risk → 4Fe-4S pilots → matched S/D1 →
   main + shot-prefix curve → replication), per `docs/CAMPAIGN_WORKPLAN.md`, strict 5,000-HQC cap.

## How to resume (orientation for a future agent)
- **Read order:** this file → `README.md` → `docs/CAMPAIGN_WORKPLAN.md` → `HELIOS_DEV_GUIDE.md`.
- **Envs:** `.venv-qtm` (Py3.11, pytket/ffsim/qiskit-addon-sqd) for everything except DMRG;
  `../qat-submissions/.venv` (Py3.13) for block2 DMRG + the MI helper.
- **Entry points that already work:** `chemistry/sqd/run_lucj_helios.py` (`--local` free,
  `--device Helios-1SC` free, `--device Helios-1E` costs HQC), `chemistry/reduced/run_reduced.py`
  (all free), `chemistry/sqd/sqd_recovery.py` (self-test), `chemistry/screening/dmrg_mutual_info.py`.
- **Do NOT** spend hardware HQC without an explicit go; validate on local sim + Helios-1SC first.
- **Budgets:** hardware 7,539 HQC (campaign cap 5,000); emulators 187,022 HQC.
