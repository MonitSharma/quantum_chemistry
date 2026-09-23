#!/usr/bin/env python3
"""Two-sweep M=1000 CPU scaling benchmark using the canonical 2Fe-2S FCIDUMP."""
import argparse
import json
import shutil
import time
from pathlib import Path
import numpy as np
from pyblock2.driver.core import DMRGDriver, SymmetryTypes

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
EXPECTED_SHA = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
ORDERING = [3, 2, 18, 17, 19, 16, 12, 13, 9, 10, 8, 5, 4, 6, 7, 1, 14, 11, 0, 15]
SEED = 1234
M = 1000


def prepare(driver):
    driver.read_fcidump(filename=str(FCIDUMP), pg="c1", iprint=0)
    h1e = np.asarray(driver.h1e)
    g2e = driver.unpack_g2e(driver.g2e, n_sites=int(driver.n_sites))
    indices = np.asarray(driver.orbital_reordering(h1e, g2e, method="fiedler"), dtype=int)
    if indices.tolist() != ORDERING:
        raise RuntimeError(f"Fiedler ordering mismatch: {indices.tolist()}")
    h1e = h1e[np.ix_(indices, indices)]
    g2e = g2e[np.ix_(indices, indices, indices, indices)]
    orb_sym = [int(x) for x in driver.orb_sym] if driver.orb_sym is not None else None
    if orb_sym is not None:
        orb_sym = [orb_sym[i] for i in indices]
    driver.initialize_system(n_sites=int(driver.n_sites), n_elec=int(driver.n_elec),
                             spin=int(driver.spin), orb_sym=orb_sym)
    mpo = driver.get_qc_mpo(h1e=h1e, g2e=g2e, ecore=float(driver.ecore),
                            unpack_g2e=False, iprint=0)
    return mpo


def init_state():
    import hashlib
    got = hashlib.sha256(FCIDUMP.read_bytes()).hexdigest()
    if got != EXPECTED_SHA:
        raise RuntimeError(f"Hamiltonian SHA256 mismatch: {got}")
    scratch = OUT / "initial_scratch"
    if scratch.exists():
        raise FileExistsError(scratch)
    np.random.seed(SEED)
    driver = DMRGDriver(scratch=str(scratch), symm_type=SymmetryTypes.SU2,
                        n_threads=1, stack_mem=10_000_000_000)
    mpo = prepare(driver)
    ket = driver.get_random_mps(tag="BENCH_INIT", bond_dim=M, nroots=1)
    initial_energy = float(np.real(driver.expectation(ket, mpo, ket, iprint=0)))
    driver.copy_mps(ket, "BENCH_INIT")
    meta = {"initial_energy": initial_energy, "initial_state_tag": "BENCH_INIT",
            "seed": SEED, "bond_dimension": M, "hamiltonian_sha256": got,
            "ordering": ORDERING, "symmetry": "SU2", "point_group": "c1"}
    (OUT / "initial_state.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2), flush=True)


def run_one(cores: int, nthreads: int, scratch: Path):
    driver = DMRGDriver(scratch=str(scratch), symm_type=SymmetryTypes.SU2,
                        n_threads=nthreads, stack_mem=10_000_000_000)
    mpo = prepare(driver)
    ket = driver.load_mps("BENCH_INIT", nroots=1)
    initial_energy = float(np.real(driver.expectation(ket, mpo, ket, iprint=0)))
    rows = []
    for index in (1, 2):
        t0 = time.perf_counter()
        driver.dmrg(mpo, ket, n_sweeps=1, bond_dims=[M], noises=[1e-5],
                    thrds=[1e-6], tol=1e-8, iprint=1)
        elapsed = time.perf_counter() - t0
        bond_dims, discarded, energies = driver.get_dmrg_results()
        es = np.asarray(energies, dtype=float)
        if es.ndim > 1:
            es = es[:, 0]
        rows.append({"sweep": index, "seconds": elapsed, "energy": float(es[-1]),
                     "actual_bond_dimension": int(np.asarray(bond_dims).ravel()[-1]),
                     "discarded_weight": (float(np.asarray(discarded).ravel()[-1])
                                          if len(discarded) else None)})
        print(json.dumps(rows[-1]), flush=True)
    result = {"physical_cores": cores, "numa_nodes": [0] if cores == 18 else [0, 1],
              "block2_n_threads": nthreads, "bond_dimension": M,
              "starting_energy": initial_energy, "sweeps": rows,
              "final_energy": rows[-1]["energy"],
              "timed_sweep_seconds": sum(x["seconds"] for x in rows),
              "mean_seconds_per_sweep": sum(x["seconds"] for x in rows) / len(rows),
              "peak_rss_bytes": None}
    try:
        import psutil
        result["peak_rss_bytes"] = int(psutil.Process().memory_info().rss)
    except Exception:
        pass
    (OUT / f"run_{cores}core.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("init", "run"))
    parser.add_argument("--cores", type=int, choices=(18, 36))
    args = parser.parse_args()
    if args.mode == "init":
        init_state()
    else:
        if args.cores is None:
            parser.error("run requires --cores")
        scratch = OUT / f"scratch_{args.cores}core"
        if scratch.exists():
            raise FileExistsError(scratch)
        shutil.copytree(OUT / "initial_scratch", scratch, symlinks=True)
        run_one(args.cores, args.cores, scratch)
