# Progress log — Quantinuum Grand Challenge chemistry pipeline

> **Current focus (2026-07-27): replicated N₂ emulator evidence and transfer.**
> The earlier "run the local tournament next" instruction is superseded. The
> tournament, recovery-policy selection, 24q/28q finalist selection,
> Helios-1SC costs, corrected 16q ideal/noisy Helios-1E pair, retained-MPS
> baseline and three-geometry local campaign are complete. The corrected
> 500-shot ideal/noisy pair produced 53.815/9.348 mHa under the same frozen
> one-iteration recovery policy; the noisy gain is proposal diversification,
> not improved state fidelity. Immediate gates are replication and shot
> scaling, 24q-then-28q MPS-emulator smokes, and a same-Hamiltonian matched
> classical comparison. Canonical roadmap:
> `docs/GRAND_PROJECT_ROADMAP.md`. Audited state:
> `results/thesis_critical_audit/AUDIT.md`.

A running record of what's built, how, the results, and next steps. Companion to
`README.md` (overview), `docs/` (plans), and `HELIOS_DEV_GUIDE.md` (how to code for Helios).

> **Historical handoff (2026-07-24): N₂ sampler validation.** Start with the
> 2026-07-27 overlay above; this paragraph records the state before the local
> tournament and emulator campaign were completed. Reference files:
> `docs/N2_CAMPAIGN.md` (state, open questions, next actions) ·
> `docs/N2_PROBLEM.md` (what the problem is and why it's hard) ·
> `docs/INFRA_STATE.md` (how to run the suite, machine limits, what was fixed).
> The classical N₂ depth campaign is complete on this machine: gaopt/M=1000 gives
> **−108.961272389335 Ha**, 0.043689 mHa below HI-VQE, with stable natural orbitals but a
> strict `converged:false` flag. At that time the next job was the free/local
> N₂ reduced-model tournament; it has since completed. No paid Helios hardware
> run is authorised by the current evidence. The [2Fe-2S]
> certification track remains paused under the current profile; see `docs/INFRA_STATE.md` §4.
> [4Fe-4S] is opt-in and Anderson impurity is problem three.

**Goal:** a rigorous, hardware-validated **SQD** (sample-based quantum diagonalization)
workflow for strongly-correlated iron-sulfur clusters, running on **Quantinuum Helios**,
benchmarked against DMRG/FCI — for the Chemistry theme.

**Environment:** `.venv-qtm` (Python 3.11) — pytket 2.18, qnexus, pyscf 2.14, ffsim 0.0.83,
qiskit-addon-sqd 0.12.1, guppylang 0.21. DMRG screening uses the separate block2 env
(Python 3.13) in `../qat-submissions`. Pinned in `requirements-qtm.txt`.

---

## ★ N₂ R=3.0 classical baseline and handoff (2026-07-24)

Canonical result:
`results/n2_3p0_gaopt_s24_20260724T093411Z/`, tracker FCIDUMP SHA-256
`5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb`.

| quantity | value |
|---|---:|
| gaopt/M=1000 latest saved-state energy | **−108.961272389335 Ha** |
| discarded weight | 4.026073e−06 |
| gap to HI-VQE | **−0.043689 mHa** |
| gap to HCI reference | +0.223811 mHa |
| strict status | partial / unconverged |
| wall time / peak RSS | 7,971 s / 20.40 GB |

The 24-sweep result improves the earlier 12-sweep bound by only 0.002682 mHa. The final
five energy changes remain above the 1e−08 Ha stable-sweep threshold, so the strict flag is
correct; the diagnostic two-point DW extrapolation is not a result. Natural occupations
changed by at most 1.29e−05 and the correlated-orbital projector changed by only 4.98e−05,
so the orbital basis is stable enough for the quantum-design handoff.

The WSL speedup came from setting `RESULTS_ROOT` under `$HOME`, which moved the block2 scratch
tree from `/mnt/c` 9p to native ext4. The native run completed 68 sweeps in 7,971 s versus
36 sweeps in 15,800 s on `/mnt/c`: about 3.7× aggregate sweep throughput, with average CPU
occupancy rising from 1.87 to 7.42 cores. Exact launch and caveats are in
`docs/INFRA_STATE.md` §2.1.

**Historical next gate, now completed:** guarded retained-MPS analysis and the
12q/16q/24q/28q multi-seed tournament. Current gates are listed in the
2026-07-27 overlay and `docs/GRAND_PROJECT_ROADMAP.md`.

---

## What's built (historical component log; current Helios results are in the overlay)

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

### 8. Frozen-core downfolding of 4Fe-4S — `chemistry/reduced/downfold.py`
**How:** full-system RHF does NOT converge on the 36-orbital 4Fe-4S FCIDUMP (multireference).
So we downfold the *integrals directly*: frontier window of `ncas` orbitals (aufbau filling),
fold the frozen core into an effective 1-body + constant, then run RHF/CCSD/FCI on the *small*
active-space Hamiltonian (which converges). Kept in one active-RHF basis so SQD integrals and
LUCJ CCSD amplitudes are consistent. Nested sizes 8/12/14/16 orbitals = 16/24/28/32 qubits.
**Result (validation):** the downfolded **HF = −326.547415 matches the tracker's RHF reference
(−326.5474155) exactly** — the transformation is correct. CAS(8o) FCI −326.5829, CAS(12o)
FCI −326.5879 (more active space → more correlation, correct ordering).

---

## ★ Results on the REAL 4Fe-4S system (reduced models, all free/local)

The whole pipeline (downfold → CCSD-seeded LUCJ → local sim → SQD → S-CORE) now runs
end-to-end on genuine iron-sulfur data. **4Fe-4S CAS(8o) = 16 qubits, FCI −326.582923:**

| variant | shots | noise | postselect err | S-CORE err |
|---|---|---|---|---|
| S  | 2000 | 0.03 | +11.7 mHa | **+1.3 mHa** |
| D1 | 500  | 0.03 | +12.1 mHa | **+1.4 mHa** |
| **D1** | **2000** | **0.03** | +1.35 mHa | **+0.78 mHa** (below chemical accuracy) |
| D2 | 2000 | 0.03 | +1.35 mHa | +1.09 mHa |

**Decisions this fixes for the campaign:**
1. **S-CORE recovery is transformative** — turns +12 mHa noise-degraded energies into ~+1 mHa
   (≈9× on the real system). Not optional; load-bearing.
2. **D1 (screened dense) is the winning variant** — best energy/shot, reaches **+0.78 mHa**
   (below chemical accuracy) with S-CORE at 2000 shots on the reduced model.

## ★★ Campaign-shaping cost finding — the full 72-qubit LUCJ is expensive
Built the full 36-orbital LUCJ (structure) and measured: even the **sparse S variant at n_reps=1**
transpiles to **7048 cx, depth 549** on 72 qubits. The first local model estimated ~14 HQC/shot;
the later live Helios-1SC query gives **19.76 HQC/shot → only 121 shots per 2400 HQC**.
**The orbital rotations (full 36×36 Givens ≈ 7000 cx) dominate; the S/D1/D2
Jastrow screening (35-380 pairs) barely changes the cost.** Implications:
- The hardware shot budget is *even tighter* than the earlier ~1000-shot estimate → screening +
  S-CORE recovery + CCSD seeding are essential (all validated above).
- **The ansatz likely needs cheaper orbital rotations** (shallower/local/truncated Givens, or
  fewer reps) to afford useful shot counts. This is the key open design question.
- Helios-1SC native costing is complete; see the live table below.

## ★★★ RESOLVED — cheap ansatz beats full LUCJ for SQD (`chemistry/reduced/ansatz_compare.py`)
Compared ansätze on the real 4Fe-4S CAS(8o), 72q cost projected, SQD noisy+S-CORE:

| ansatz | 72q 2q | HQC/shot | shots/2400 | err@2000 (mHa) |
|---|---|---|---|---|
| LUCJ-D1 r2 | 14036 | 28.1 | 85 | +0.78 |
| LUCJ-D1 r1 | 7972 | 16.0 | 149 | +1.60 |
| LUCJ-S r1  | 7048 | 14.2 | 169 | +11.76 |
| brick L=4  | 560  | 1.2  | 2013 | +1.04 |
| **brick L=6** | **840** | **1.8** | **1369** | **+0.09** |

**The hardware-efficient brick-wall (HF + layers of nearest-orbital number-preserving hops) is
~17× cheaper than full LUCJ AND more accurate.** Reason: SQD only needs the ansatz to *sample
diverse valid determinants*, not to be a good variational state — LUCJ's dense orbital rotations
are largely wasted for SQD. **This resolves the 72q viability problem: use the brick-wall.**

## ★★★★ CORRECTION — the "brick-wall wins" claim does NOT survive scaling (`verify_scaling.py`)
Tested random vs correlation-guided brick vs LUCJ across sizes (SQD noisy+S-CORE, 2000 shots):

| size | LUCJ-D1 r2 | brick random L6 | brick MI-only L6 | brick NN+corr L6 |
|---|---|---|---|---|
| 16q | 0.78 | 0.09 | 12.92 | 0.00 |
| 24q | 3.61 | 3.07 | 37.74 | **135.31** |
| 28q | 7.57 | 7.99 | 40.12 | — |

**Conclusions (these overturn the earlier over-claim):**
1. **MI-only hops break sampling connectivity** — some orbitals get no hop → whole determinant
   classes unreachable → terrible (13-40 mHa). Correlation-focus without a *spanning* graph fails.
2. **Random-parameter cheap ansätze are UNRELIABLE at scale** — NN+corr swings 0.00 mHa (16q) →
   135 mHa (24q). A single random-seed run cannot be trusted; the variance is huge.
3. **LUCJ degrades *smoothly and predictably* (0.78→3.61→7.57)** because it is CCSD-seeded — good
   parameters concentrate amplitude on the physically important determinants. This reliability is
   *why the SQD literature uses LUCJ*, not (only) its energy.
4. **All ansätze degrade with system size at fixed shots** — the determinant space grows and 2000
   shots cover less of it. This is the fundamental SQD-at-scale challenge, ansatz-independent, and
   the real risk at 72q.

**Corrected takeaway:** "random cheap ansatz" is NOT the answer (the user's skepticism was right).
The real tension is *cheap + reliable + samples-the-right-determinants*, which is an open problem.
Candidates: a **shallow/truncated LUCJ** (keep the CCSD-seeded chemistry, cut depth/reps to reduce
cost) or parameter-*optimizing* a cheap ansatz. This must be resolved on the reduced models (and
confirmed at the hardware pilot with a strict stop condition) before committing 72q budget.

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
| Downfold 4Fe-4S → nested active spaces | ✅ (HF matches ref exactly) |
| Reduced-model sweep on REAL 4Fe-4S | ✅ (D1+S-CORE → +0.78 mHa) |
| 72q LUCJ cost measured (Helios-1SC) | ✅ (S r1: 19.76 HQC/shot → 121 shots/2400) |
| block2 MI for 4Fe-4S FCIDUMP | ✅ (`results/mi_4fe4s_36o.npy`; top pairs = frontier Fe-3d/S-3p) |
| Cheaper-ansatz question | ⚠️ **NUANCED — random cheap ansatz is UNRELIABLE at scale (see CORRECTION)** |
| Ansatz scaling verification (16/24/28q) | ✅ done — LUCJ reliable; random cheap erratic (0→135 mHa) |
| **Cheap + reliable ansatz (shallow/truncated LUCJ)** | ☐ the real open problem |
| Full-72q cost on Helios-1SC (free) | ✅ 95%-confidence native cost estimate |
| Converged 4Fe-4S DMRG accuracy anchor | ☐ (partial checkpoint only) |

**Every generic capability is built and validated on toy/real small systems.** What remains is
applying them to the *actual* 4Fe-4S 36-orbital problem and running the campaign
(`docs/CAMPAIGN_WORKPLAN.md`).

## Key findings that shape the campaign
1. **Guppy/HUGR is the only Helios path** — pytket and pytket-qir do not work.
2. **Hardware noise breaks particle number in ~2/3 of shots** (measured on Helios-1E) — so
   S-CORE recovery is not optional, it's load-bearing.
3. **Shots are the scarce resource** (Helios-1SC: ~20 HQC/shot for S r1, ~22 for D1 r1,
   ~38 for D1 r2) — so full LUCJ cannot supply the ~2000 shots that worked on reduced models.
4. **DMRG density-density covariance** is a robust screening signal (block2's entropy code is
   broken in 0.5.3 — documented workaround in place).

## Next plans (all free / low-HQC) — for whoever picks this up

**The reduced-model DRIVER is done and validated on real small systems** (N₂). The next
step is to point it at *nested active spaces of the actual 4Fe-4S* and to screen with real
DMRG correlations. Concretely, in order:

**DONE this session:** downfold (✅), reduced sweep on real 4Fe-4S (✅), 72q cost (✅),
block2 MI on 36o (✅), **cheaper-ansatz question resolved — brick-wall wins (✅)**.
Remaining, in order:

1. **[THE open problem] A cheap AND reliable ansatz.** Scaling showed random cheap ansätze are
   erratic and MI-only breaks connectivity; LUCJ is reliable but ~17× too expensive at 72q. Try:
   (a) **shallow/truncated LUCJ** — keep the CCSD-seeded orbital rotations but cap the Givens
   depth / use `n_reps=1` / drop small-angle gates, and measure the accuracy-vs-cost curve on the
   reduced models; (b) **parameter-optimize** a cheap connected ansatz (VQE-lite) so it isn't
   random. Resolve on 16/24/28q with **multiple seeds** (single runs are untrustworthy — see the
   135 mHa swing). Only a *reliable* cheap ansatz justifies the 72q run.
2. **Shot-scaling study** at fixed ansatz: how many shots to hold chemical accuracy as size grows
   16→24→28q? Extrapolate to 72q to see if the HQC budget can reach it *for any ansatz*. This is
   the go/no-go for the whole 72q SQD approach.
3. **Full-72q candidate-ansatz cost on Helios-1SC** (free): full LUCJ is now costed; repeat the
   same native cost query for whichever truncated/optimized ansatz survives reduced-model tests.
4. **Converged 4Fe-4S DMRG accuracy anchor** (block2, `../qat-submissions`).
5. Only then the **hardware campaign** (2Fe-2S 40q de-risk → 4Fe-4S pilots → matched variants →
   main + shot-prefix curve → replication), per `docs/CAMPAIGN_WORKPLAN.md`, strict 5,000-HQC cap.
   **Do not commit to full LUCJ or the unreliable brick-wall until the cheap-reliable study passes.**

## Helios cost of full 72-qubit LUCJ (live Helios-1SC estimate)

Queried with `qnexus.hugr.cost_confidence` at 1 and 100 shots on 23 Jul 2026. The marginal
cost removes the fitted ~5–6 HQC fixed overhead. Nexus reported **95% confidence** for every
point. CX counts are pre-fusion circuit counts; the HQC figures are the Helios-native estimate.

| ansatz | pre-fusion CX | marginal HQC/shot | shots/2400 | shots/5000 | shots/7000 |
|---|---|---|---|---|---|
| LUCJ S r1 | 7048 | 19.76 | 121 | 252 | 354 |
| LUCJ D1 r1 | 7972 | 21.97 | 108 | 227 | 318 |
| LUCJ D1 r2 | 14036 | 38.47 | 62 | 129 | 181 |

**LUCJ is genuinely expensive at 72q (~60–250 shots for the stated budgets).** All-to-all keeps
these O(norb²) orbital-rotation gates native (no SWAP
inflation — the Helios advantage; on heavy-hex they'd balloon further), but the absolute count is
high. Decision-relevant: with S-CORE the reduced models reached chemical accuracy at ~2000 shots —
72q affords far fewer, so the **shot-scaling extrapolation is the real go/no-go**, and LUCJ-r1 (not
r2) is the affordability sweet spot.

> ✅ **TOOLING BLOCKER RESOLVED (23 Jul 2026):** the environment had drifted from the checked-in
> pins: `hugr==0.18.2` was installed although `requirements-qtm.txt` specifies `hugr==0.16.0`.
> That mismatch breaks Guppy compilation (`AttributeError: 'Node' object has no attribute
> 'metadata'`). Restoring HUGR 0.16.0 fixes the complete path: LUCJ construction → Guppy/HUGR →
> qnexus 0.46.0 → Helios-1SC. **Pydantic 2.13.4 is working and was not the root cause; no separate
> Nexus environment is needed.** The 8-qubit LUCJ smoke passed Helios-1SC after the repair. Use
> `uv pip sync requirements.txt` plus `python scripts/check_environment.py --compile-smoke`
> before Nexus work. The full 72-qubit costing jobs now succeed; raw results are in
> `results/lucj_helios_cost.json` and the reusable driver is `chemistry/sqd/cost_full_lucj.py`.

## How to resume (orientation for a future agent)
- **Read order:** this file → `README.md` → `docs/CAMPAIGN_WORKPLAN.md` → `HELIOS_DEV_GUIDE.md`.
- **Envs:** `.venv-qtm` (Py3.11, pytket/ffsim/qiskit-addon-sqd) for everything except DMRG;
  `../qat-submissions/.venv` (Py3.13) for block2 DMRG + the MI helper.
- **Entry points that already work:** `chemistry/sqd/run_lucj_helios.py` (`--local` free,
  `--device Helios-1SC` free, `--device Helios-1E` costs HQC), `chemistry/reduced/run_reduced.py`
  (all free), `chemistry/sqd/sqd_recovery.py` (self-test), `chemistry/screening/dmrg_mutual_info.py`.
- **Do NOT** spend hardware HQC without an explicit go; validate on local sim + Helios-1SC first.
- **Balances (23 Jul 2026):** hardware 7,000 HQC (working campaign cap 5,000; reserve 2,000);
  Helios-1E 186,109.24 HQC (initial development cap 50,000).
