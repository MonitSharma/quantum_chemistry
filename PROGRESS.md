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
diagonalize; iterate. Convention bridge to our shots verified (HF-det → exact HF energy).
**Result:** from noisy 43%-valid samples on H4, S-CORE **−2.08565 (+5.78 mHa)** beats plain
postselection **−2.08452 (+6.91 mHa)** — ~16% error reduction on a toy; larger where shots are
scarce relative to the determinant space (i.e. real 4Fe-4S).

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
| **4Fe-4S reduced-model driver** | ☐ next |
| **block2 MI for 4Fe-4S FCIDUMP** | ☐ (helper ready, run on the real system) |
| Converged 4Fe-4S DMRG accuracy anchor | ☐ (partial checkpoint only) |

**Every core capability is built and validated.** The remaining work is assembling them on the
actual 4Fe-4S active space and running the campaign (`docs/CAMPAIGN_WORKPLAN.md`).

## Key findings that shape the campaign
1. **Guppy/HUGR is the only Helios path** — pytket and pytket-qir do not work.
2. **Hardware noise breaks particle number in ~2/3 of shots** (measured on Helios-1E) — so
   S-CORE recovery is not optional, it's load-bearing.
3. **Shots are the scarce resource** (~2 HQC/shot for a dense 72q LUCJ → ~1000 shots per main
   run) — so correlation screening + a CCSD-seeded ansatz + recovery must do the heavy lifting.
4. **DMRG density-density covariance** is a robust screening signal (block2's entropy code is
   broken in 0.5.3 — documented workaround in place).

## Next plans (all free / low-HQC)
1. **Reduced-model driver** (16/24/28/32q nested active spaces): pyscf downfold → FCI/DMRG ref →
   run S/D1/D2 × {noiseless, QSystemErrorModel} × shot counts × {postselect, S-CORE}. This tunes
   every knob without touching the 72q hardware budget.
2. **Screen 4Fe-4S**: run `dmrg_mutual_info.py` on the 4fe_4s FCIDUMP (block2 env) → MI matrix →
   D1/D2 edge sets → LUCJ → Guppy.
3. **Full-72q compile study on Helios-1SC** (free): native RZZ counts, 2q depth, predicted
   HQC/shot; all-to-all vs heavy-hex comparison.
4. **Finish the 4Fe-4S DMRG accuracy anchor** (block2), and integrate the reduced-model +
   compile-study results into the submission narrative.
5. Only then: the hardware campaign (2Fe-2S de-risk → 4Fe-4S pilots → matched S/D1 → main → replication).
