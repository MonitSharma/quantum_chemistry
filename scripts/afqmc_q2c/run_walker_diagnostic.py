#!/usr/bin/env python3
"""Q2c-A read-only walker diagnostic using frozen Q2b inputs."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import resource
import sys
import time
from pathlib import Path

import numpy as np
import h5py

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.fulqrum_bridge.bridge import load_frozen_problem
from chemistry.afqmc_bridge.trials import make_particle_hole_trial, support_hash
from chemistry.afqmc_bridge.analysis import parse_ipie_estimates
from chemistry.afqmc_bridge.q2b_protocol import (
    EXPECTED_HAMILTONIAN_SHA256, EXPECTED_CHOL_SHA256, EXPECTED_TRIAL_SHA256, assert_actual_k,
    imaginary_time, walker_layout,
)
from chemistry.afqmc_bridge.q2b_analysis import population_diagnostics
from chemistry.budget_sqd.determinants import Determinant
from ipie.qmc.afqmc import AFQMC
from ipie.estimators.estimator_base import EstimatorBase
from ipie.utils.mpi import MPIHandler
from ipie.hamiltonians.generic import GenericRealChol
from ipie.systems.generic import Generic as IpieSystem

class WalkerDiagnosticsEstimator(EstimatorBase):
    # Read-only summaries evaluated after ipie's ordinary guide EnergyEstimator.
    def __init__(self, norb):
        super().__init__()
        names = ["weight_sum", "weight_square_sum", "walker_count", "log_overlap_sum", "log_overlap_square_sum", "near_zero_overlap_count"]
        names += [f"occ_a_num_{i:02d}" for i in range(norb)]
        names += [f"occ_b_num_{i:02d}" for i in range(norb)]
        names += [f"occ_a_square_num_{i:02d}" for i in range(norb)]
        names += [f"occ_b_square_num_{i:02d}" for i in range(norb)]
        self._data = {n: 0.0j for n in names}
        self.scalar_estimator = True
        self._shape = (len(names),)

    def compute_estimator(self, system=None, walkers=None, hamiltonian=None, trial=None):
        fields = ("weight", "ovlp", "Ga", "Gb", "phia", "phib")
        before = {k: hashlib.sha256(np.asarray(getattr(walkers, k)).tobytes()).digest() for k in fields}
        w = np.asarray(walkers.weight).real.astype(np.float64, copy=False)
        ov = np.asarray(walkers.ovlp)
        logov = np.log(np.maximum(np.abs(ov), np.finfo(float).tiny))
        ga = np.real(np.diagonal(np.asarray(walkers.Ga), axis1=1, axis2=2))
        gb = np.real(np.diagonal(np.asarray(walkers.Gb), axis1=1, axis2=2))
        vals = [np.sum(w), np.sum(w*w), len(w), np.sum(logov), np.sum(logov*logov), np.count_nonzero(np.abs(ov) < 1e-12)]
        vals.extend(np.sum(w[:, None]*ga, axis=0)); vals.extend(np.sum(w[:, None]*gb, axis=0))
        vals.extend(np.sum(w[:, None]*ga*ga, axis=0)); vals.extend(np.sum(w[:, None]*gb*gb, axis=0))
        for key, value in zip(self._data, vals): self._data[key] = complex(value)
        after = {k: hashlib.sha256(np.asarray(getattr(walkers, k)).tobytes()).digest() for k in fields}
        if before != after: raise RuntimeError("Q2c walker diagnostic mutated propagation walker state")
        return self.data


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n")
    tmp.replace(path)


def read_population_series(path: Path) -> dict:
    with h5py.File(path, "r") as f:
        names = sorted(k for k in f.keys() if k.startswith("block_size_"))
        if not names:
            raise RuntimeError("AFQMC estimator has no population-control block data")
        group = f[names[0]]
        max_block = max(int(v[()]) for v in group["max_block"].values())
        data_name = sorted(group["data"].keys())[0]
        arr = np.asarray(group["data"][data_name][:max_block + 1])
        header = [v.decode() if isinstance(v, bytes) else str(v) for v in group["walker_prop_header"][:]]
        index = {v: i for i, v in enumerate(header)}
        if "Weight" not in index or "WeightFactor" not in index:
            raise RuntimeError(f"AFQMC walker properties lack population weights: {header}")
        # Walker properties lead the row; estimator-energy columns follow.
        return {"global_weight_series": np.real(arr[:, index["Weight"]]).astype(float).tolist(),
                "global_weight_factor_series": np.real(arr[:, index["WeightFactor"]]).astype(float).tolist(),
                "walker_property_header": header}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, choices=(100, 250, 500, 1000), required=True)
    ap.add_argument("--total-walkers", type=int, required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--dt", type=float, default=0.005)
    ap.add_argument("--steps-per-block", type=int, default=5)
    ap.add_argument("--blocks", type=int, required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--root", type=Path, default=ROOT)
    a = ap.parse_args()

    mpi = MPIHandler(verbose=False)
    size, rank = mpi.comm.size, mpi.comm.rank
    layout = walker_layout(a.total_walkers, size)
    wpr = layout["walkers_per_rank"]
    out = a.root / "results/afqmc_q2c_2fe2s" / a.label / f"k{a.k}_w{a.total_walkers}_seed{a.seed}_r{size}"
    out.mkdir(parents=True, exist_ok=True)
    complete = out / "completed.json"
    if complete.exists():
        if rank == 0:
            print("SKIP_ALREADY_COMPLETE", complete, flush=True)
        return
    start = time.time()
    try:
        problem = load_frozen_problem(a.root)
        if problem.hamiltonian_sha256 != EXPECTED_HAMILTONIAN_SHA256:
            raise RuntimeError(f"Q2 Hamiltonian changed: {problem.hamiltonian_sha256}")
        chol_path = a.root / "results/afqmc_q2_2fe2s/inputs/chol_vectors.npy"
        if sha256(chol_path) != EXPECTED_CHOL_SHA256:
            raise RuntimeError("validated Q2a Cholesky artifact hash changed")
        chol = np.load(chol_path, mmap_mode="r")
        factorization = json.loads((a.root / "results/afqmc_q2_2fe2s/validation/cholesky.json").read_text())
        if factorization["hamiltonian_sha256"] != EXPECTED_HAMILTONIAN_SHA256 or chol.shape != (problem.norb * problem.norb, 210):
            raise RuntimeError("validated Q2a Cholesky metadata/shape mismatch")
        h1 = np.stack((problem.h1e, problem.h1e), axis=0).astype(np.float64, copy=False)
        system = IpieSystem(problem.nelec, verbose=False)
        ham = GenericRealChol(h1, chol, ecore=problem.ecore, verbose=False)
        trial_path = a.root / "results/afqmc_q2_2fe2s/inputs" / f"trial_reoptimized_topK_k{a.k}.json"
        trial_file_sha = sha256(trial_path)
        if trial_file_sha != EXPECTED_TRIAL_SHA256[a.k]:
            raise RuntimeError(f"frozen K={a.k} trial file hash changed: {trial_file_sha}")
        x = json.loads(trial_path.read_text())
        if x.get("family", "reoptimized_topK") != "reoptimized_topK":
            raise RuntimeError("Q2b requires the existing reoptimized_topK trial family")
        if x["hamiltonian_sha256"] != EXPECTED_HAMILTONIAN_SHA256:
            raise RuntimeError("trial Hamiltonian hash mismatch")
        dets = [Determinant(int(d["alpha"]), int(d["beta"])) for d in x["determinants"]]
        coeffs = np.asarray(x["coefficients"], dtype=np.float64)
        trial, loaded = make_particle_hole_trial(dets, coeffs, problem.norb, problem.nelec, a.k)
        assert_actual_k(a.k, loaded["actual_ndets"])
        trial.half_rotate(ham, mpi.scomm)
        afqmc = AFQMC.build(
            num_elec=problem.nelec,
            hamiltonian=ham,
            trial_wavefunction=trial,
            num_walkers=wpr,
            seed=a.seed,
            num_steps_per_block=a.steps_per_block,
            num_blocks=a.blocks,
            timestep=a.dt,
            stabilize_freq=5,
            pop_control_freq=5,
            verbose=False,
            mpi_handler=mpi,
        )
        est = out / "estimators.h5"
        if est.exists():
            raise RuntimeError(f"refusing to overwrite existing estimator file {est}")
        mpi.comm.barrier()
        propagation_start = time.time()
        afqmc.run(estimator_filename=str(est), verbose=False, additional_estimators={"walker_diagnostics": WalkerDiagnosticsEstimator(problem.norb)})
        propagation_seconds = time.time() - propagation_start
        mpi.comm.barrier()
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        affinities = mpi.comm.allgather(sorted(os.sched_getaffinity(0)))
        rss_values = mpi.comm.gather(int(rss), root=0)
        if rank == 0:
            records = parse_ipie_estimates(est)
            pop = read_population_series(est)
            energies = [float(v) for group in records for v in group["energy_Eh"]]
            if not energies or not np.all(np.isfinite(energies)):
                raise RuntimeError("missing/non-finite aggregated estimator series")
            coeff_hash = hashlib.sha256(np.asarray(coeffs, dtype="<f8").tobytes()).hexdigest()
            result = {
                "status": "COMPLETE", "label": a.label, "family": "reoptimized_topK", "K": a.k,
                "requested_total_walkers": a.total_walkers, "total_walkers": wpr * size,
                "walkers_per_rank": wpr, "mpi_ranks": size, "rank_affinities": affinities,
                "seed": a.seed, "dt": a.dt, "steps_per_block": a.steps_per_block,
                "blocks": a.blocks, "total_steps": a.blocks * a.steps_per_block,
                "tau": imaginary_time(a.blocks, a.steps_per_block, a.dt),
                "energy_series_Eh": energies, "estimator_rows": len(energies),
                **pop,
                "population_control": population_diagnostics(pop["global_weight_series"], a.total_walkers),
                "estimator_sha256": sha256(est), "wall_seconds": time.time() - start,
                "propagation_seconds": propagation_seconds,
                "propagation_seconds_per_tau": propagation_seconds / imaginary_time(a.blocks, a.steps_per_block, a.dt),
                "rank_peak_rss_bytes": rss_values, "aggregate_peak_rss_bytes_sum": int(sum(rss_values)),
                "trial_file_sha256": trial_file_sha, "coefficients_sha256": coeff_hash,
                "support_sha256": support_hash(dets), "loaded_ndets": loaded["actual_ndets"],
                "Hamiltonian_sha256": problem.hamiltonian_sha256, "nchol": int(chol.shape[1]),
                "factorization": factorization,
                "cpu_affinity": affinities,
                "numa_binding": os.environ.get("Q2_NUMA_BINDING", "unspecified"),
                "env": {n: os.environ.get(n) for n in (
                    "OMP_NUM_THREADS", "OMP_PROC_BIND", "OMP_PLACES", "OMP_DYNAMIC",
                    "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMBA_NUM_THREADS")},
                "mpi_library": __import__("mpi4py").MPI.Get_library_version().splitlines()[0],
                "mpi4py_version": __import__("mpi4py").__version__,
                "ipie_version": importlib.metadata.version("ipie"),
                "command": os.environ.get("Q2_EXACT_LAUNCH", "unknown"),
            }
            atomic_json(complete, result)
            print(json.dumps({k: result[k] for k in (
                "status", "K", "total_walkers", "walkers_per_rank", "mpi_ranks",
                "tau", "estimator_rows", "wall_seconds", "aggregate_peak_rss_bytes_sum")}, indent=2), flush=True)
    finally:
        mpi.comm.barrier()


if __name__ == "__main__":
    main()
