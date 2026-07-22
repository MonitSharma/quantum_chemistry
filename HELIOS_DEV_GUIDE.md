# Helios developer guide (for coding agents)

Everything you need to write, validate, cost, and run quantum programs on
**Quantinuum Helios** via **Nexus**. This is verified against real runs (a Guppy
SQD circuit that passed Helios-1SC and executed on Helios-1E), not docs-guessing.

> **The one-line rule:** Helios runs **HUGR** programs (write them in **Guppy**),
> submitted through **`qnexus`**. Not pytket circuits, not pytket-qir. Everything
> else below is detail.

---

## 0. TL;DR working recipe

```python
import qnexus as qnx
# 1. write the circuit in Guppy, in a real .py file (Guppy parses source):
#      @guppy def main() -> None: ... result("q00", measure(q0)) ...
# 2. compile to HUGR:            hugr_pkg = main.compile()
# 3. upload:                     ref = qnx.hugr.upload(hugr_package=hugr_pkg, name=..., project=proj)
# 4. validate FREE:             qnx.execute(programs=[ref], backend_config=qnx.QuantinuumConfig(device_name="Helios-1SC"),
#                                           n_shots=[10], n_qubits=[NQ], max_cost=[10])
# 5. run:                        ...QuantinuumConfig(device_name="Helios-1E") or device_name="Helios-1", with a real max_cost
# 6. parse QsysResult:           per-shot tagged values q00..q{NQ-1}
```

---

## 1. Device landscape

List devices with `qnexus.devices.get_all()` (NOT `QuantinuumBackend.available_devices()`,
which is the legacy API and **cannot see Helios**).

| Device | What it is | Cost | Use for |
|--------|-----------|------|---------|
| **Helios-1SC** | syntax checker / compiler | **free** (still needs `max_cost>5` arg) | compile + cost/metric estimate for ANY size (incl. 72q) |
| **Helios-1E** | full emulator (noise models) | HQC (emulator quota) | reduced models with realistic noise |
| **Helios-1E** *(lite/no-noise cfg)* | emulator, `NoErrorModel` | cheaper HQC | fast noiseless iteration |
| **Helios-1** | real hardware, 98 qubits, all-to-all | HQC (hardware quota) | primary evidence |

**Emulator qubit limits (Helios-1E), by simulator (`HeliosEmulatorConfig.simulator`):**
- `StatevectorSimulator` — exact, memory-bound → **~32 qubits practical** (2³² complex ≈ 64 GB).
- `StabilizerSimulator` — many qubits but **Clifford only** → cannot run arbitrary-angle
  LUCJ/`RZZ(θ)` (non-Clifford). Useless for chemistry ansätze.
- `MatrixProductStateSimulator` — **can exceed 32 qubits if entanglement is bounded**
  (bond-dim-limited). Viable for *sparse/low-depth* circuits; dense LUCJ will blow up χ.
- `CoinflipSimulator`, `ClassicalReplaySimulator` — testing only.

Error models (`HeliosEmulatorConfig.error_model`): `NoErrorModel` (noiseless / "lite"),
`DepolarizingErrorModel`, `QSystemErrorModel` (realistic Helios), `HeliosCustomErrorModel`.

---

## 2. Program format: Guppy → HUGR (the only reliable path)

### What does NOT work
- **pytket `CircuitRef` → Helios:** `"Pytket circuits are not supported for this
  BackendConfig."`
- **pytket → QIR (`pytket_to_qir`) → Helios:** rejected — pytket-qir emits
  `__quantum__qis__read_result__body` (`Unsupported QIR QIS function`, code 422) under
  every profile (BASE/AZUREBASE/ADAPTIVE), and Helios QIR also rejects `phasedx`.
- **Local Selene emulator** may fail on macOS (`ConnectionRefused` socket panic) — use the
  free **Helios-1SC** for validation instead.

### What works: Guppy
```python
# file: my_ansatz.py  (MUST be a real file — Guppy introspects the source)
from guppylang import guppy
from guppylang.std.quantum import qubit, cx, rz, ry, x, measure  # cx, cz, crz, rx/ry/rz, h, x/y/z, s/t...
from guppylang.std.angles import angle, pi                       # angle(...)/pi ONLY inside @guppy
from guppylang.std.builtins import result

@guppy
def main() -> None:
    q0 = qubit(); q1 = qubit()
    x(q0)                       # state prep
    rz(q1, angle(0.3))          # NOTE arg order: gate(qubit, angle) — NOT (angle, qubit)
    cx(q0, q1)                  # 2q gates take qubits by ref (still live after)
    result("q00", measure(q0))  # measure() consumes the qubit; tag each result
    result("q01", measure(q1))

hugr_pkg = main.compile()       # .compile()  (guppy.compile(fn) is deprecated)
```

**Guppy gotchas (all cost real iteration to find):**
- Rotation **arg order is `ry(qubit, angle(x))`** — qubit first.
- `angle(...)` and `pi` can only be evaluated **inside** a `@guppy` function.
- Guppy parses the function **source**, so it must live in a **file on disk**
  (generate → import via `importlib`, don't use `python -c`).
- Qubits are **linear**: apply gates (by-ref) then `measure()` each exactly once.
- **Native `RZZ(θ)`**: Guppy std has `rx/ry/rz/cx/cz/crz` but no direct `rzz`. Express the
  number–number Jastrow as `cx(a,b); rz(b, angle(θ)); cx(a,b)` — the Helios compiler fuses
  this to the **native parameterized `RZZ`** (confirmed: Helios reports native `RZZ`/`U1q`).
  This is exactly what makes LUCJ cheap on Helios.
- Number-preserving hop (orbital-rotation Givens) from `cx`+`ry`:
  `cx(a,b); ry(a, angle(θ)); cx(b,a); ry(a, angle(-θ)); cx(b,a); cx(a,b)`.

---

## 3. Submitting via qnexus

```python
import qnexus as qnx
proj   = qnx.projects.get_or_create(name="my-project")
config = qnx.QuantinuumConfig(device_name="Helios-1E")   # or "Helios-1SC" / "Helios-1"
ref    = qnx.hugr.upload(hugr_package=hugr_pkg, name="ansatz", project=proj)
results = qnx.execute(
    programs=[ref],
    backend_config=config,
    n_shots=[N_SHOTS],       # list, one per program
    n_qubits=[NQ],           # REQUIRED per item on Helios
    max_cost=[BUDGET_HQC],   # REQUIRED, must be > 5
    project=proj, name="run",
)
```

**Mandatory per-job fields** (each omission is a 400 error):
- `n_shots=[...]`, `n_qubits=[NQ]`, `max_cost=[>5]`.
- Jobs whose *dynamic* cost would exceed `max_cost` are **terminated** (code 1002) — no runaway.
- **Compile/validation errors (400/422) do NOT spend HQC.** Only a job that passes the cost
  guard and runs consumes credits. Iterate on Helios-1SC for free.

### Parsing results (HUGR → `QsysResult`)
`qnx.execute(...)` returns `QsysResult` for HUGR jobs (not pytket `BackendResult`). Extract
per-shot tagged values:
```python
res = results[0]                       # QsysResult
tags = [f"q{i:02d}" for i in range(NQ)]
shots = [[int(dict(shot.entries).get(t, 0)) for t in tags] for shot in res.results]
```
(Helios-1SC returns an **empty** result list — that just means "compiled OK".)

---

## 4. Cost model & shot budgeting

Per-job HQC ≈ `5 (overhead) + (N_1q + 10·N_2q + 5·N_meas)·N_shots / 5000` (empirical H-series
form; **get the real number from Helios-1SC**, which reports a predicted cost).

Recipe (do this before choosing shots):
```
1. Compile S/D1/D2 on Helios-1SC → predicted cost C_v(n) for some n.
2. Variable cost/shot:  c_v = (C_v(n) - 5) / n
3. Max shots for budget B:  n_max = floor((B - 5) / c_v)
```
Observed anchor: a 12-qubit, 40-native-2q, 100-shot job cost < 40 HQC. The live Helios-1SC
estimator for the full 72-qubit LUCJ gives **19.76 HQC/shot (S r1), 21.97 (D1 r1), and 38.47
(D1 r2)** at 95% confidence. A 2400-HQC job therefore buys only 121, 108, or 62 shots after
fixed overhead. Full LUCJ is not viable at the reduced-model's ~2000-shot accuracy point;
truncation and shot-scaling are the go/no-go work (see PLAN doc).

---

## 5. Minimal end-to-end template

See `chemistry/sqd/guppy_ansatz.py` (generates a Guppy ansatz → HUGR) and
`chemistry/sqd/run_helios.py` (upload → Helios-1SC/1E/1 → parse → post-process). Verified:
passed Helios-1SC and executed on Helios-1E (98% valid configs).

## 6. Checklist before spending hardware HQC
- [ ] Circuit conserves particle number / `N_α`, `N_β`, `S_z` (verify in the ansatz construction).
- [ ] Compiles on **Helios-1SC** (free) → record native `RZZ` count, 2q depth, predicted cost.
- [ ] Shots chosen from the syntax-checker cost, not guessed.
- [ ] `max_cost` set to a hard cap per job.
- [ ] Validated behaviour on a **reduced model** (≤32q) on Helios-1E first.
