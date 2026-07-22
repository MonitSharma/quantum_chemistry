# Quantinuum Singapore Grand Challenge — Chemistry & Molecular Simulation

**Team:** MettleQ · **Theme:** Chemistry & Molecular Simulation
**Target hardware:** Quantinuum **Helios** (98 physical qubits, all-to-all, trapped-ion) via Nexus; emulator **Helios-1E** for development.
**Finale:** Singapore, 19 Nov 2026 · **Grand prize:** Helios Hardware Quantum Credits.

---

## Thesis

We demonstrate a **rigorous, hardware-validated quantum-chemistry workflow** for
**strongly-correlated transition-metal systems** — the class of problems that
genuinely frustrate classical methods and that carry real industrial weight
(nitrogen fixation, catalysis, correlated materials for batteries). We are *not*
claiming quantum advantage today; we are showing an honest, reproducible pipeline
that **uses Quantinuum's hardware where it is genuinely appropriate** (SQD +
LUCJ-style ansätze on all-to-all connectivity), **benchmarked against exact/DMRG
references**, with a credible path to advantage as Helios scales.

This framing scores directly on the two hardest judging axes — **commercial
impact** and **scientific impact** — while our validation stack and Quantinuum-native
implementation cover **accuracy**, **hardware utilization**, and **code quality**.

## Why these systems, why Quantinuum

- **Iron-sulfur clusters** ([2Fe-2S], [4Fe-4S]) are the canonical "why quantum
  matters for chemistry" systems: strong static correlation, large active spaces,
  and a direct line to **nitrogenase / FeMoco** — biological nitrogen fixation, i.e.
  the quantum route to ammonia/fertilizer without the Haber–Bosch energy cost.
- **All-to-all connectivity** is the differentiator: the published [4Fe-4S] SQD
  result ran on IBM Heron (heavy-hex), which forces heavy SWAP overhead to lay down
  a chemistry ansatz. On Helios the same ansatz compiles to **far fewer two-qubit
  gates** → better fidelity and cleaner samples. That is a legitimate,
  Quantinuum-native accuracy/resource story.
- **SQD (sample-based quantum diagonalization)** is the right method for this
  hardware: prepare an approximate correlated state, **sample bitstrings** (robust
  to noise — no fragile expectation values), then **classically diagonalize** in the
  sampled subspace. High fidelity + all-to-all is exactly what makes the sampling
  clean.

## Problems we tackle (all from the Quantum Advantage Tracker's variational pathway)

| # | System | Active space | ~Qubits | Role | Industry hook |
|---|--------|-------------|--------:|------|---------------|
| **1** | **[2Fe-2S]** | (30e, 20o) | ~40 | **De-risking twin** — first hardware run | iron-sulfur / N-fixation |
| **2** | **[4Fe-4S]** | (54e, 36o) | ~72 | **Flagship** — hardest published IS-cluster case, fits Helios | nitrogenase, catalysis |
| **3** | **Anderson impurity** | (4i, 28b, 32e) | ~64 | **Differentiated materials play** | DMFT → batteries, high-Tc, magnetism |
| **4** | **N₂ dissociation** | (14e, 28o) × 9 | ~56 | **Supporting** — clean strong-correlation showcase | bond-breaking benchmark |

Ranking rationale and per-problem method in [`docs/SUBMISSION_PLAN.md`](docs/SUBMISSION_PLAN.md).
The science and industrial framing in [`docs/BACKGROUND.md`](docs/BACKGROUND.md).
Timeline and milestones in [`docs/WORKPLAN.md`](docs/WORKPLAN.md).

## Method spine

```
             FCIDUMP (tracker)                    ┌─────────────── CLASSICAL VALIDATION ───────────────┐
                   │                              │  block2 DMRG (SU(2), Fiedler)  →  variational E     │
   pyscf ──────────┼──────────────────────────────┤  pyscf FCI (small spaces)     →  exact E           │
   (integrals)     │                              │  MettleQ (CPU/laptop tensor-network cross-check)   │
                   ▼                              └─────────────────────────────────────────────────────┘
        LUCJ / correlated ansatz (pytket)                              ▲
                   │                                                    │ compare, error bars
        compile → Helios-1E emulator ──(good?)──►  Helios hardware      │
                   │                                                    │
         sample bitstrings ──► classical subspace diagonalization ──────┘  = SQD energy
```

- **Quantum side:** `pytket` + `pytket-quantinuum` + `qnexus` → run on **Helios-1E**
  emulator first, then Helios hardware.
- **Classical validation (no HPC needed):** `block2` DMRG + `pyscf` FCI as exact
  anchors; **MettleQ** for an independent laptop-scale cross-check.
- **SQD post-processing:** sampled configuration interaction / subspace
  diagonalization in `pyscf`.

## Repo layout

```
quantinuum-challenge/
  README.md                  # this file
  docs/
    SUBMISSION_PLAN.md        # problems × methods × the 5 judging axes
    BACKGROUND.md             # the science + industrial relevance
    WORKPLAN.md               # Aug→Nov timeline, milestones, risks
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
Helios-1E HQC. The full 72-qubit LUCJ costs 19.76–38.47 marginal HQC/shot, so it
is a diagnostic baseline, not the primary hardware ansatz; see `PROGRESS.md`.

Classical DMRG anchors use the separate block2 environment (Python 3.13) in
`../qat-submissions`. Quantinuum access is via **Nexus** (already connected).
InQuanto (Quantinuum's chemistry platform) is optional and portal-gated — the
pipeline here runs on the open pytket + pyscf stack.
