# SQD pipeline (sample-based quantum diagonalization)

The quantum method for the chemistry submission. Same code path for local
validation and Helios — only the backend changes.

## Files
| File | Role | Status |
|------|------|--------|
| `sqd_core.py` | subspace solver: sampled configs → energy (pyscf selected-CI) | ✅ validated → FCI |
| `ansatz.py` | number-preserving LUCJ-lite ansatz (pytket, JW) | ✅ compiles to Quantinuum native |
| `demo_local.py` | SQD core check: *ideal* samples → recovers FCI | ✅ err 4e-10 @ 5k shots |
| `run_local_sim.py` | full loop on local shot sim (AerBackend) | ✅ 100% valid configs |
| `run_helios.py` | same loop on **Helios-1E** emulator / hardware via Nexus | ready (needs login) |

## Run

```bash
# local validation (no auth)
python demo_local.py          # SQD core -> FCI
python run_local_sim.py       # full ansatz->shots->SQD loop on a local simulator

# Helios (after one-time login: python -c "import qnexus; qnexus.login()")
python run_helios.py --list-devices          # confirm the emulator's exact name
python run_helios.py --device Helios-1E --shots 4000     # emulator
python run_helios.py --device Helios-1  --shots 2000     # hardware (spends credits)
```

## Validated so far
- **SQD core recovers exact FCI** as the sampled subspace grows (N₂ CAS(6,6)).
- **Full quantum loop runs** end-to-end; the number-preserving ansatz yields
  **100% valid electron configurations**; the ansatz compiles to Quantinuum's
  native trapped-ion `ZZPhase` gateset (40 2q-gates for the 12-qubit test).

## Next (M2 milestone)
The current random-parameter ansatz plateaus ~170 mHa above FCI — **accuracy is
ansatz-limited**, not post-processing-limited. Upgrade path:
1. Seed the ansatz from **CCSD amplitudes** (proper LUCJ), so it samples the
   important correlated determinants.
2. Add SQD **configuration recovery** (iterative subspace expansion).
3. Scale from the N₂ toy to the real **2Fe-2S** active space on Helios-1E.
