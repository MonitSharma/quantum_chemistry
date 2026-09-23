#!/usr/bin/env python3
"""Run the established canonical 2Fe-2S M=500->1000 Block2 schedule."""
from __future__ import annotations
import hashlib, json, socket, sys, time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "chemistry" / "validate"))
from dmrg import run_dmrg

cfg = json.loads((OUT / "configuration.json").read_text())
fcidump = Path(cfg["fcidump"])
digest = hashlib.sha256(fcidump.read_bytes()).hexdigest()
if digest != cfg["fcidump_sha256"]:
    raise SystemExit(f"FCIDUMP SHA-256 mismatch: {digest}")
start = time.time()
result = run_dmrg(
    fcidump_path=fcidump,
    instance="2fe_2s_30e_20o",
    bond_dims=[500, 1000],
    reverse_bond_dims=[],
    symm="SU2",
    point_group="c1",
    reorder="fiedler",
    n_threads=18,
    scratch=OUT / "scratch",
    checkpoint_path=OUT / "result.json",
    seed=1234,
    minimum_sweeps=6,
    maximum_sweeps=20,
    zero_noise_sweeps=4,
    n_stable_sweeps=3,
    energy_tolerance=1e-8,
    final_davidson_threshold=1e-9,
    early_davidson_threshold=1e-6,
    stack_mem_gb=10.0,
    resume=False,
    skip_if_complete=False,
    compute_observables=False,
    iprint=1,
)
if result.fcidump_sha256 != cfg["fcidump_sha256"]:
    raise RuntimeError("Run result Hamiltonian hash does not match configuration")
if result.ordering_indices != cfg["ordering_indices"]:
    raise RuntimeError(f"Orbital ordering mismatch: {result.ordering_indices}")
if result.completed_bond_dimensions != [500, 1000]:
    raise RuntimeError(f"Expected completed M=500 and 1000 stages; got {result.completed_bond_dimensions}")
if not result.converged or result.status != "complete":
    raise RuntimeError(f"DMRG did not meet the convergence gate: status={result.status}; see result.json")
if result.persisted_checkpoint_energy is None or result.persisted_checkpoint_path is None:
    raise RuntimeError("A persisted canonical KET checkpoint was not recorded")
summary = {
    "status": result.status,
    "converged": result.converged,
    "started_unix": start,
    "finished_unix": time.time(),
    "hostname": socket.gethostname(),
    "git_sha": result.git_sha,
    "fcidump_sha256": result.fcidump_sha256,
    "ordering_indices": result.ordering_indices,
    "n_threads": result.n_threads,
    "completed_bond_dimensions": result.completed_bond_dimensions,
    "stages": [asdict(x) for x in result.forward_stages],
    "latest_final_sweep_energy_eh": result.final_variational_energy,
    "persisted_checkpoint_energy_eh": result.persisted_checkpoint_energy,
    "mps_location": result.mps_location,
    "persisted_checkpoint_path": result.persisted_checkpoint_path,
    "peak_rss_bytes": result.peak_rss_bytes,
    "wall_time_s": result.wall_time_s,
    "historical_m1000_reference_eh": cfg["historical_m1000_reference_eh"],
    "difference_from_historical_m1000_mEh": (result.persisted_checkpoint_energy - cfg["historical_m1000_reference_eh"]) * 1000.0,
}
(OUT / "production_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
print("PRODUCTION_COMPLETE " + json.dumps({k: summary[k] for k in ("status", "converged", "persisted_checkpoint_energy_eh", "mps_location", "difference_from_historical_m1000_mEh")}), flush=True)
