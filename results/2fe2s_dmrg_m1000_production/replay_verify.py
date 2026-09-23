#!/usr/bin/env python3
"""Fresh-process, read-only energy replay from a cloned durable Block2 scratch."""
import hashlib, json, sys, time
from pathlib import Path
import numpy as np
from pyblock2.driver.core import DMRGDriver, SymmetryTypes
ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
cfg = json.loads((OUT / "configuration.json").read_text())
prod = json.loads((OUT / "production_summary.json").read_text())
fcidump = Path(cfg["fcidump"])
digest = hashlib.sha256(fcidump.read_bytes()).hexdigest()
if digest != cfg["fcidump_sha256"] or prod["fcidump_sha256"] != digest:
    raise SystemExit("Replay Hamiltonian hash mismatch")
if prod["status"] != "complete" or not prod["converged"]:
    raise SystemExit("Refusing replay: production run did not converge")
scratch = OUT / "replay_scratch"
if not scratch.is_dir():
    raise SystemExit(f"Replay scratch clone is missing: {scratch}")
driver = DMRGDriver(scratch=str(scratch), symm_type=SymmetryTypes.SU2,
                    n_threads=18, stack_mem=10_000_000_000)
try:
    driver.read_fcidump(filename=str(fcidump), pg="c1", iprint=0)
    h1e = np.asarray(driver.h1e)
    g2e = driver.unpack_g2e(driver.g2e, n_sites=int(driver.n_sites))
    ix = np.asarray(driver.orbital_reordering(h1e, g2e, method="fiedler"), dtype=int)
    if ix.tolist() != cfg["ordering_indices"]:
        raise RuntimeError(f"Replay Fiedler ordering mismatch: {ix.tolist()}")
    h1e = h1e[np.ix_(ix, ix)]
    g2e = g2e[np.ix_(ix, ix, ix, ix)]
    orb_sym = [int(x) for x in driver.orb_sym] if driver.orb_sym is not None else None
    if orb_sym is not None:
        orb_sym = [orb_sym[i] for i in ix]
    driver.initialize_system(n_sites=int(driver.n_sites), n_elec=int(driver.n_elec),
                             spin=int(driver.spin), orb_sym=orb_sym)
    mpo = driver.get_qc_mpo(h1e=h1e, g2e=g2e, ecore=float(driver.ecore),
                            unpack_g2e=False, iprint=0)
    ket = driver.load_mps("KET", nroots=1)
    driver.fix_restarting_mps(ket)
    replay_energy = float(np.real(driver.expectation(ket, mpo, ket, iprint=0)))
finally:
    driver.finalize()
production_energy = float(prod["persisted_checkpoint_energy_eh"])
diff = abs(replay_energy - production_energy)
record = {"production_final_energy": production_energy,
          "replayed_energy": replay_energy,
          "absolute_difference": diff,
          "tolerance_eh": 1e-8,
          "passed": diff <= 1e-8,
          "mps_source": str(OUT / "replay_scratch") + "::KET",
          "production_mps": str(OUT / "scratch") + "::KET",
          "hamiltonian_sha256": digest,
          "verified_unix": time.time(),
          "optimization_rerun": False}
(OUT / "replay_verification.json").write_text(json.dumps(record, indent=2) + "\n")
print("REPLAY_RESULT " + json.dumps(record), flush=True)
if diff > 1e-8:
    raise SystemExit("Fresh-process MPS replay did not meet the 1e-8 Eh tolerance")
