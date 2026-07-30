# SQD pipeline (sample-based quantum diagonalization)

> **Current N₂ status (2026-07-27):** the production path is
> `run_n2_spanning_helios.py`, with frozen 24q/28q costing in
> `cost_n2_finalists_helios.py` and fail-closed larger-emulator preparation in
> `run_n2_finalist_mps_smoke.py`. Corrected 500-shot ideal/noisy Helios-1E jobs
> completed at 53.815/9.348 mHa under the frozen recovery policy. The older
> CAS(6,6) placeholder example below remains a plumbing example, not the
> campaign headline. See `../../docs/GRAND_PROJECT_ROADMAP.md`.

The quantum method for the chemistry submission. Same code path for local
validation and Helios — only the backend changes.

## Files
| File | Role | Status |
|------|------|--------|
| `sqd_core.py` | subspace solver: sampled configs → energy (pyscf selected-CI) | ✅ validated → FCI |
| `ansatz.py` | number-preserving ansatz (pytket, for local sim) | ✅ 100% valid configs |
| `guppy_ansatz.py` | **same ansatz as Guppy → HUGR (the Helios path)** | ✅ **runs on Helios-1E** |
| `lucj.py` / `lucj_to_guppy.py` | CCSD-seeded screened LUCJ → Guppy/HUGR | ✅ local + Helios-1SC |
| `sqd_recovery.py` | open-shell S-CORE configuration recovery | ✅ validated |
| `cost_full_lucj.py` | free 72q Helios-1SC native cost query | ✅ live costs recorded |
| `run_n2_helios.py` | 56q N₂ brick-wall preflight + Helios-1SC syntax/cost check | ✅ depths 1/2/4 passed |
| `demo_local.py` | SQD core check: *ideal* samples → recovers FCI | ✅ err 4e-10 @ 5k shots |
| `run_local_sim.py` | full loop on local shot sim (AerBackend) | ✅ 100% valid configs |
| `run_helios.py` | full loop on **Helios** via Nexus (Guppy/HUGR) | ✅ **ran on Helios-1E** |

## ✅ Ran on Helios-1E (N₂ CAS(6,6), placeholder ansatz)
`{shots: 100, valid_config_pct: 98.0, E_SQD: -107.283, E_FCI: -107.513}` — the
pipeline executes end-to-end on the Helios emulator; the 98% valid-config rate
confirms the Guppy number-preserving ansatz is correct on real Helios. The +230 mHa
gap is the placeholder ansatz (see "Next").

## Run

```bash
# from the repository root
uv venv --python 3.11 .venv-qtm
uv pip sync --python .venv-qtm/bin/python requirements.txt
.venv-qtm/bin/python scripts/check_environment.py --compile-smoke

# local validation (no auth)
.venv-qtm/bin/python chemistry/sqd/demo_local.py
.venv-qtm/bin/python chemistry/sqd/run_local_sim.py

# Helios (after one-time login: python -c "import qnexus; qnexus.login()")
.venv-qtm/bin/python chemistry/sqd/run_helios.py --list
.venv-qtm/bin/python chemistry/sqd/run_lucj_helios.py --device Helios-1SC --shots 1 --max-cost 10
# Helios-1E and Helios-1 spend credits: always supply a deliberate --max-cost.
```

## Full N₂ preflight

The N₂ benchmark is CAS(14e,28o): 56 qubits in the fixed 7-alpha/7-beta
sector. Prepare and validate the cheap number-preserving baseline without
spending emulator or hardware credits:

```bash
# Local invariants and Guppy -> HUGR compilation only
.venv-qtm/bin/python chemistry/sqd/run_n2_helios.py --local-only

# Free Helios-1SC syntax checks and 1/100-shot cost estimates
.venv-qtm/bin/python chemistry/sqd/run_n2_helios.py --depths 1,2,4
```

The generated report is `results/n2_helios_preflight.json`. Passing this
preflight proves that the circuits are valid Helios programs and establishes
their native cost. It does **not** establish chemical accuracy: the baseline
uses deterministic random angles and must be compared with
chemistry-informed/optimised parameters after the classical N₂ reference is
ready.

## Validated so far
- **SQD core recovers exact FCI** as the sampled subspace grows (N₂ CAS(6,6)).
- **Full quantum loop runs** end-to-end; the number-preserving ansatz yields
  **100% valid electron configurations**; the ansatz compiles to Quantinuum's
  native trapped-ion `ZZPhase` gateset (40 2q-gates for the 12-qubit test).

## Current decision point

CCSD-seeded LUCJ and S-CORE are implemented, but live 72q cost is 19.76–38.47
HQC/shot. Reduced models needed roughly 2,000 shots while the complete 7,000-HQC
hardware balance buys at most ~181–354 full-LUCJ shots. The next milestone is a
chemistry-guided truncated LUCJ or shallow-circuit ensemble that retains reliable
determinant sampling, followed by shot scaling and the 2Fe-2S hardware de-risk.
