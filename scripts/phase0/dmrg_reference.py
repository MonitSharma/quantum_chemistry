"""Ordinary deployable SU(2) DMRG, retained checkpoints and fresh-process replay.

The --replay mode reads the run record, rebuilds the operator from pinned inputs,
and evaluates a copied checkpoint. No oracle wavefunction is loaded in either mode.
"""
import argparse
import json
import os
import sys
import time
import resource
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
from chemistry.teacher.hamiltonian import load_fcidump, rotate
from chemistry.teacher.package import sha256_file
from chemistry.teacher.basis import basis_identity
from chemistry.spinsafe.workflow import write_json
from scripts.phase0.dmrg_natural_orbitals import schedule


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fcidump")
    ap.add_argument("--basis", help="optional npz containing U in FCIDUMP orbital order")
    ap.add_argument("--bond-dim", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--threads", type=int, default=18)
    ap.add_argument("--out", required=True)
    ap.add_argument("--replay", action="store_true")
    a = ap.parse_args()
    import block2
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    record_path = out / "reference.json"
    if a.replay:
        record = json.loads(record_path.read_text())
        if record["fcidump_sha256"] != sha256_file(a.fcidump):
            raise ValueError("replay Hamiltonian mismatch")
        a.basis = record["basis_file"]
        if a.basis and sha256_file(a.basis) != record["basis_file_sha256"]:
            raise ValueError("replay basis changed")
    elif record_path.exists():
        raise FileExistsError("refuse to overwrite a retained DMRG run")
    t = time.time()
    H = load_fcidump(a.fcidump)
    U = np.asarray(np.load(a.basis)["U"]) if a.basis else np.eye(H["norb"])
    bid = basis_identity(H["sha256"], U, H["norb"], H["nelec"])
    h, g = rotate(H, U)
    driver = DMRGDriver(scratch=str(out / "mps"), symm_type=SymmetryTypes.SU2,
                        n_threads=a.threads, stack_mem=8 * 2**30)
    driver.initialize_system(n_sites=H["norb"], n_elec=sum(H["nelec"]), spin=0)
    order = record["site_to_orbital"] if a.replay else list(map(int, driver.orbital_reordering(h, g, method="fiedler")))
    mpo = driver.get_qc_mpo(h1e=h[np.ix_(order, order)], g2e=g[np.ix_(order, order, order, order)],
                            ecore=H["ecore"], iprint=0)
    if a.replay:
        ket = driver.copy_mps(driver.load_mps(tag="KET"), tag="REPLAY")
    else:
        block2.Random.rand_seed(a.seed)
        ket = driver.get_random_mps(tag="KET", bond_dim=min(100, a.bond_dim), nroots=1)
        dims, noises, thresholds = schedule(a.bond_dim, final_sweeps=14)
        sweep_energy = float(driver.dmrg(mpo, ket, n_sweeps=len(dims), bond_dims=dims,
                                        noises=noises, thrds=thresholds, tol=1e-10, iprint=1))
        polish_energy = float(driver.dmrg(mpo, ket, n_sweeps=4, bond_dims=[a.bond_dim] * 4,
                                         noises=[0.0] * 4, thrds=[1e-10] * 4,
                                         twosite_to_onesite=1, tol=0, iprint=1))
    norm = float(driver.expectation(ket, driver.get_identity_mpo(), ket))
    energy = float(driver.expectation(ket, mpo, ket) / norm)
    spin = float(driver.expectation(ket, driver.get_spin_square_mpo(iprint=0), ket) / norm)
    if a.replay:
        result = dict(energy_eh=energy, s2=spin, norm=norm, delta_eh=energy - record["energy_eh"],
                      wall_s=time.time() - t, checkpoint="REPLAY", source_record_sha256=sha256_file(record_path))
        result["passed"] = bool(np.isfinite(energy) and abs(result["delta_eh"]) < 1e-8 and
                                abs(spin) < 1e-5 and abs(norm - 1) < 1e-8)
        write_json(str(out / "replay.json"), result)
        print(json.dumps(result), flush=True)
        if not result["passed"]:
            raise SystemExit(1)
    else:
        record = dict(method="ordinary-su2-dmrg", fcidump=os.path.abspath(a.fcidump),
                      fcidump_sha256=H["sha256"], basis_file=a.basis,
                      basis_file_sha256=sha256_file(a.basis) if a.basis else None,
                      basis_identity=bid, seed=a.seed, random_generator="block2.Random", bond_dim=a.bond_dim,
                      site_to_orbital=order, energy_eh=energy, sweep_energy_eh=sweep_energy,
                      polish_energy_eh=polish_energy, norm=norm, s2=spin, wall_s=time.time() - t,
                      peak_rss_gib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20,
                      checkpoint=str(out / "mps"), tag="KET", ground_state_convergence_claim=False)
        record["passed"] = bool(np.isfinite(energy) and abs(spin) < 1e-5 and
                                abs(norm - 1) < 1e-8 and abs(energy - polish_energy) < 1e-7)
        write_json(str(record_path), record)
        print(json.dumps(record), flush=True)
        if not record["passed"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
