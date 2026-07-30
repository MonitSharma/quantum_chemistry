# Quantinuum Nexus / Helios — platform notes (hard-won)

> **2026-07-27 verified additions:** omit `target_region` unless entitled;
> omit ignored simulator/error-model seeds; translate Qiskit radians to Guppy
> half-turns with `theta / pi`; require returned shot count and particle-sector
> validation; and distinguish 98-qubit Helios hardware capacity from the
> selected classical emulator's statevector/MPS capacity. The corrected
> 16q ideal/noisy campaign and larger MPS-smoke workflow are summarized in
> `GRAND_PROJECT_ROADMAP.md`.

Findings from wiring up the SQD pipeline. These are non-obvious and cost real
iteration to discover; read before submitting.

## 1. Two different access paths — use qnexus, not the legacy backend
- `QuantinuumBackend.available_devices()` (pytket-quantinuum, legacy Quantinuum
  Systems API) only lists **H1-1, H2-1, H2-2** — it does **not** see Helios or the
  emulators. That's why Helios "didn't show up".
- **Helios is Nexus-native.** List devices with `qnexus.devices.get_all()`. Your
  account has: **Helios-1E** (emulator), **Helios-1** (hardware), **Helios-1SC**
  (syntax checker), plus `H2-1E/H2-2E/H2-1/H2-2`, `H1-1`, Aer sims, etc.

## 2. Helios needs HUGR/Guppy, NOT pytket circuits — SOLVED with Guppy ✅
- Submitting a pytket `CircuitRef` to `QuantinuumConfig(device_name="Helios-1E")`
  → **"Pytket circuits are not supported for this BackendConfig."** Helios runs the
  new **HUGR/Guppy** stack. (The "Guppy or QIR?" question — answer: Guppy/HUGR.)
- **pytket-qir does NOT work:** it emits `__quantum__qis__read_result__body`, which
  the Helios checker rejects (code 422) under every profile (BASE/AZUREBASE/ADAPTIVE);
  it also rejects `phasedx`.
- **WORKING PATH — write the ansatz in Guppy, compile to HUGR, upload via
  `qnexus.hugr.upload`:** see `chemistry/sqd/guppy_ansatz.py`. Gotchas: Guppy rotation
  arg order is `ry(qubit, angle(x))`; `angle(...)`/`pi` only inside a `@guppy`
  function; Guppy parses function *source* so it must live in a real file (generate
  + import, not `python -c`). This **passed Helios-1SC and ran on Helios-1E** (98%
  valid configs). Local Selene emulator is broken on this Mac (socket ConnectionRefused)
  — validate on the free **Helios-1SC** syntax checker instead.
- **Qiskit and Guppy use different angle units.** Qiskit rotations are in
  radians, while Guppy `angle(x)` stores half-turns (`angle(1) == π` radians).
  Emit a Qiskit angle θ as `angle(θ / π)`. Direct copying caused a 16q ideal
  run to return samples with 6–11 electrons even though the source Qiskit
  circuit exactly conserves eight electrons.

## 3. H1/H2 accept pytket (server-side QIR conversion) — use for dev now
- `H2-1E` etc. accept a pytket `CircuitRef`; they convert server-side. **Supported
  gate set** (from the compiler error) — rebase to this before upload:
  `Measure, Reset, PhasedX, Barrier, ZZMax, ZZPhase, Z, X, Y, S/Sdg, T/Tdg, H,
   Rx, Ry, Rz, TK2, CX, CZ, Conditional, ...`
  → i.e. `AutoRebase({ZZPhase, PhasedX, Rz})`. **Do not** leave `XXPhase/YYPhase` in
  the circuit (unsupported).

## 4. Every Helios/H2 job requires, per item:
- `n_shots=[...]`, `n_qubits=[circ.n_qubits]`, and a **`max_cost=[...]`** guard
  (HQC). Without `max_cost` → 400 "Please specify a maximum cost". Jobs whose cost
  exceeds the cap are rejected **before** running (no spend) → code 1002.
- **Compile errors (400/422) do not spend credits.** Only a job that passes the
  cost guard and runs consumes HQC.

### Current Helios submission API and region rule

For the pinned `qnexus==0.46.0` environment, use a HUGR reference with
`qnx.models.HeliosConfig` and `qnx.start_execute_job`; then wait with
`qnx.jobs.wait_for` and download via `qnx.jobs.results`. The older
`QuantinuumConfig`/`qnx.execute` examples remain useful historical context but
are not the production N2 runner.

Helios-1E rejects user seeds on its simulator and error models because the
service ignores them. Omit those seeds. Also omit `target_region` by default so
Nexus selects a region allowed for the account. Explicitly requesting `sg` on
an account without Singapore entitlement returns HTTP 403 before job creation.

## 5. Cost reality (credits are bottlenecked — spend deliberately)
- A 12-qubit, ~40-2q-gate, 200-shot H2-1E job costs **>30 HQC** (guard tripped at 30).
  Rough H-series model: `HQC ≈ 5 + (N_1q + 10·N_2q + 5·N_meas)·N_shots/5000`.
- **Recommendation:** validate ansatz quality on the **local AerBackend** (free) and
  spend emulator/hardware credits only once the ansatz is good (CCSD-seeded LUCJ),
  so credits buy a meaningful number, not a plateau.

## Working commands
```bash
uv pip sync requirements.txt
python scripts/check_environment.py --compile-smoke                   # dependency + HUGR preflight
python chemistry/sqd/run_helios.py --list                          # devices (qnexus)
python chemistry/sqd/run_helios.py --device H2-1E --shots 200 --max-cost 60   # dev emulator (pytket)
python chemistry/sqd/run_helios.py --device Helios-1E --shots 200 --max-cost 60  # needs Guppy path (see #2)
```

### Environment compatibility note (23 Jul 2026)

Keep `hugr==0.16.0` with the pinned Guppy 0.21.16 stack. HUGR 0.18.2 imports but
fails during Guppy compilation with `Node.metadata` missing. qnexus 0.46.0 and
pydantic 2.13.4 have been verified together through a Helios-1SC submission; an
isolated qnexus environment is not required.
Local, free, already validated:
```bash
python chemistry/sqd/demo_local.py        # SQD core -> FCI
python chemistry/sqd/run_local_sim.py     # full loop on AerBackend
```
