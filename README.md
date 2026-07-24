# Quantinuum Singapore Grand Challenge — Chemistry & Molecular Simulation

**Team:** MettleQ · **Theme:** Chemistry & Molecular Simulation
**Target hardware:** Quantinuum **Helios** (98 physical qubits, all-to-all, trapped-ion) via Nexus; emulator **Helios-1E** for development.
**Finale:** Singapore, 19 Nov 2026 · **Grand prize:** Helios Hardware Quantum Credits.

---

## Thesis

We demonstrate a **rigorous, hardware-validated quantum-chemistry workflow** for
**strongly-correlated transition-metal systems** — the class of problems that
genuinely frustrate classical methods and that carry real industrial weight
(nitrogen fixation, catalysis, correlated materials for batteries). The campaign
now focuses on **[2Fe-2S] CAS(30e,20o)**: it has an exact active-space FCI anchor,
fits in about 40 qubits, and has a published hardware result that gives us a clear
number to beat. We are *not* claiming quantum advantage today; we are building an
honest, reproducible Helios SQD result whose error and resource cost can both be
measured.

This framing scores directly on the two hardest judging axes — **commercial
impact** and **scientific impact** — while our validation stack and Quantinuum-native
implementation cover **accuracy**, **hardware utilization**, and **code quality**.

### Active N₂ benchmark campaign

The `n2-campaign` branch is currently being used to validate the sampler strategy before it
is applied to the larger flagship chemistry. At R=3.0 Å, gaopt DMRG/M=1000 reached
**−108.961272389335 Ha**, 0.043689 mHa below the tracked HI-VQE entry. The 24-sweep stage did
not pass the repository's strict convergence gate, but the energy is practically stable and
the natural-orbital subspace is stable across the 12- and 24-sweep runs.

This does **not** authorize an immediate quantum-hardware run. The next gate is a free/local,
multi-seed N₂ reduced-model comparison of shallow/truncated LUCJ and optimized spanning
ansätze. Only its winner is compiled and costed on Helios-1SC; emulator and hardware pilots
follow only if accuracy, shot scaling and cost all pass. See
[`docs/N2_CAMPAIGN.md`](docs/N2_CAMPAIGN.md).

## Current decision: lead with [2Fe-2S], defer [4Fe-4S]

The earlier plan made the 72-qubit [4Fe-4S] cluster the flagship and used
[2Fe-2S] only as a de-risking run. Evidence gathered in this repository reverses
that priority.

- **Exact reference:** direct PySCF FCI gives
  **−116.6054788854 Eh** for [2Fe-2S], in a space of **240,374,016
  determinants**. This makes every SQD error directly measurable. The FCI result
  is the first submission candidate, pending the verification metadata listed
  below.
- **A concrete hardware target:** the existing HI-VQE result is
  **−116.6046821 Eh**. A Helios result below it requires an error of less than
  **0.7968 mEh** relative to FCI. Our stretch targets are 0.5 mEh and 0.1 mEh.
- **Lower execution risk:** [2Fe-2S] needs about 40 qubits rather than 72. We must
  still measure its native cost and shot scaling, but it leaves materially more
  room for samples, recovery, ansatz comparisons, and independent replication.
- **Methodological novelty:** a Helios-native, non-Gaussian chemistry-guided
  ansatz followed by spin-aware SQD is distinct from the existing HI-VQE entry.

We are **not running a full [4Fe-4S] hardware campaign now** because the measured
economics and validation quality are unfavorable:

- full 72-qubit LUCJ costs **19.76–38.47 marginal HQC per shot** on Helios-1SC;
  a 5,000-HQC cap buys only about **129–252 shots**, while reduced-model SQD tests
  needed roughly 2,000 shots;
- the dense orbital rotations dominate the cost, so screening only the Jastrow
  edges does not fix the shot shortage;
- cheap random brick-wall ansätze were unstable when scaled from 16 to 24–28
  qubits, while LUCJ was more reliable but too expensive;
- the full [4Fe-4S] calculation still lacks a converged exact-quality classical
  anchor, making a hardware energy harder to interpret than the exactly calibrated
  [2Fe-2S] result.

[4Fe-4S] remains a **future stretch target**, not an abandoned scientific goal.
We revisit it only if the 40-qubit campaign demonstrates a cheap, reliable sampler
and a shot-scaling curve compatible with the available HQC budget.

## Why iron-sulfur chemistry, why Quantinuum

- **Iron-sulfur clusters** ([2Fe-2S], [4Fe-4S]) are canonical "why quantum
  matters for chemistry" systems: strong static correlation, large active spaces,
  and a direct line to **nitrogenase / FeMoco** — biological nitrogen fixation, i.e.
  the quantum route to ammonia/fertilizer without the Haber–Bosch energy cost.
- **All-to-all connectivity** is the differentiator: chemistry ansätze contain
  non-local orbital interactions that can incur substantial routing overhead on
  sparse-connectivity hardware. Helios lets us test the method without that
  connectivity bottleneck, while still reporting the absolute native gate and HQC
  cost honestly.
- **SQD (sample-based quantum diagonalization)** is the right method for this
  hardware: prepare an approximate correlated state, **sample bitstrings** (robust
  to noise — no fragile expectation values), then **classically diagonalize** in the
  sampled subspace. High fidelity + all-to-all is exactly what makes the sampling
  clean.

## Submission programme

| Priority | Submission | Purpose | Exit criterion |
|---:|---|---|---|
| **1** | **Exact [2Fe-2S] FCI** | Immediate classical reference | verified convergence, spin, hash, tolerance, iterations, memory, version, code and logs |
| **2** | **Helios SQD on [2Fe-2S]** | Main quantum project | primary: E < −116.6046821 Eh; report error/shot, error/unique determinant and error/HQC |
| **3** | **Anderson DMRG** | Reproducible classical resource baseline | rerun at M=2500–4000 or defensible discarded-weight extrapolation |
| **4** | **N₂ sampler benchmark** | De-risk ansatz scaling on a 56-qubit target with a strong DMRG anchor | reduced 12–28q multi-seed gate → Helios-1SC cost → emulator pilot before hardware |
| **Deferred** | **[4Fe-4S] hardware SQD** | Future scale-up | only after a 2Fe–2S sampler and shot-scaling evidence pass the 72-qubit cost gate |

The older 4Fe–4S campaign documents record useful experiments and lessons, but
their hardware priority is superseded by this decision. Per-problem background is
in [`docs/BACKGROUND.md`](docs/BACKGROUND.md), and the evidence trail is in
[`PROGRESS.md`](PROGRESS.md). Until the detailed planning documents are rewritten,
this README is the source of truth for campaign priority.

### Stage gates for the main Helios result

1. **Lock the reference:** archive the FCIDUMP SHA-256 and a reproducible FCI run
   with `cisolver.converged`, solver tolerance, Davidson iterations, electron and
   spin sector, ⟨S²⟩/multiplicity, peak memory, wall time and PySCF version.
2. **Compare samplers for free first:** Hartree–Fock, sparse and screened-dense
   LUCJ, random valid determinants, DMRG-MPS samples and selected-CI determinants.
3. **Validate on Helios-1E:** measure valid-shot rate, unique determinants, spin
   contamination, S-CORE recovery gain and energy convergence versus shots.
4. **Cost before hardware:** obtain the native 40-qubit Helios-1SC gate counts and
   marginal HQC/shot. Proceed only if the 5,000-HQC cap can support the shot count
   inferred from emulator scaling, including a replication reserve.
5. **Run and report honestly:** the headline result uses hardware samples plus
   deterministic recovery only. Plot E_SQD − E_FCI against shots, unique
   determinants and HQC, with independent replication.

## Method spine

```
             FCIDUMP (tracker)                    ┌─────────────── CLASSICAL VALIDATION ───────────────┐
                   │                              │  block2 DMRG (SU(2), Fiedler)  →  variational E     │
   pyscf ──────────┼──────────────────────────────┤  pyscf FCI (small spaces)     →  exact E           │
   (integrals)     │                              │  MettleQ (CPU/laptop tensor-network cross-check)   │
                   ▼                              └─────────────────────────────────────────────────────┘
  chemistry-guided ansatz / sampler                                   ▲
                   │                                                    │ compare, error bars
        compile → Helios-1E emulator ──(good?)──►  Helios hardware      │
                   │                                                    │
         sample bitstrings ──► classical subspace diagonalization ──────┘  = SQD energy
```

- **Quantum side:** chemistry-guided LUCJ/truncated variants → Guppy/HUGR +
  `qnexus` → run on **Helios-1E** first, then Helios hardware after the cost gate.
- **Classical validation (no HPC needed):** `block2` DMRG + `pyscf` FCI as exact
  anchors; **MettleQ** for an independent laptop-scale cross-check.
- **SQD post-processing:** sampled configuration interaction / subspace
  diagonalization in `pyscf`.

## Repo layout

```
quantinuum-challenge/
  README.md                  # this file
  docs/
    SUBMISSION_PLAN.md        # earlier problem ranking; retained for context
    BACKGROUND.md             # the science + industrial relevance
    WORKPLAN.md               # earlier timeline and reusable risk register
  chemistry/
    validate/                 # DMRG / FCI classical anchors (block2, pyscf)
    sqd/                      # SQD pipeline (pytket → Helios → pyscf diagonalization)
  requirements.txt            # canonical install entrypoint
  requirements-qtm.txt        # exact 103-package Python 3.11 lock
```

## Environment

```bash
uv venv --python 3.11 .venv-qtm && source .venv-qtm/bin/activate
uv pip sync requirements.txt                 # install the exact tested stack
python scripts/check_environment.py --compile-smoke
```

Use `uv pip sync requirements.txt` again after experimenting with additional
packages. In particular, Guppy 0.21.16 requires the pinned `hugr==0.16.0` at
runtime even though the published transitive constraints allow newer HUGR releases.

**Available balance (23 Jul 2026):** 7,000 Helios hardware HQC and 186,109.24
Helios-1E HQC. The working hardware cap is **5,000 HQC**, with 2,000 HQC held in
reserve. The full 72-qubit LUCJ costs 19.76–38.47 marginal HQC/shot, which is why
the hardware campaign now centers on 40-qubit [2Fe-2S]; see `PROGRESS.md`.

Classical DMRG anchors use the separate block2 environment (Python 3.13) in
`../qat-submissions`. Quantinuum access is via **Nexus** (already connected).
InQuanto (Quantinuum's chemistry platform) is optional and portal-gated — the
pipeline here runs on the open pytket + pyscf stack.
