"""Deployable natural orbitals from a fresh, ramped SU(2) DMRG of the canonical FCIDUMP (block2).

The schedule ramps the bond dimension (100, 250, then M) with decreasing noise, which avoids the trapped low-M
solutions seen with a fixed small M from a random start. The spin-summed 1-RDM is mapped from DMRG site
order back to FCIDUMP orbitals and diagonalized. U holds the natural orbitals as columns, ordered by
decreasing occupation, so that phi'_a = sum_p phi_p U[p, a], the convention of chemistry/teacher/hamiltonian.rotate.
Only the Hamiltonian is used (deployable lane).

Writes <out>/dmrg_no_M<M>.npz (U, occ, energy_eh, fcidump_sha256, rotated_fcidump_sha256), the rotated
FCIDUMP <out>/dmrg_no_M<M>.fcidump and a JSON record.

  python scripts/phase0/dmrg_natural_orbitals.py <fcidump> --bond-dims 250,500 --out <dir>
"""
import argparse
import json
import os
import shutil
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402

from chemistry.teacher.hamiltonian import load_fcidump, rotate  # noqa: E402
from chemistry.teacher.basis import basis_identity, provenance
from chemistry.teacher.package import sha256_file  # noqa: E402


def schedule(M, sweeps_per_stage=4, final_sweeps=10):
    stages = [m for m in (100, 250) if m < M] + [M]
    bdims, noises, thrds = [], [], []
    for m in stages[:-1]:
        bdims += [m] * sweeps_per_stage
        noises += [1e-4] * sweeps_per_stage
        thrds += [1e-6] * sweeps_per_stage
    bdims += [M] * final_sweeps
    noises += [1e-5] * (final_sweeps // 2) + [0.0] * (final_sweeps - final_sweeps // 2)
    thrds += [1e-7] * (final_sweeps // 2) + [1e-9] * (final_sweeps - final_sweeps // 2)
    return bdims, noises, thrds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fcidump")
    ap.add_argument("--bond-dims", default="250,500")
    ap.add_argument("--reorder", default="fiedler", choices=["none", "fiedler", "gaopt"])
    ap.add_argument("--threads", type=int, default=18)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes
    from pyscf.tools import fcidump as fd
    os.makedirs(a.out, exist_ok=True)
    H = load_fcidump(a.fcidump)
    for M in (int(x) for x in a.bond_dims.split(",")):
        t0 = time.time()
        scratch = os.path.join(a.out, f"scratch_no_M{M}")
        import block2
        block2.Random.rand_seed(a.seed)
        np.random.seed(a.seed)
        driver = DMRGDriver(scratch=scratch, symm_type=SymmetryTypes.SU2, n_threads=a.threads, stack_mem=int(16e9))
        driver.read_fcidump(filename=a.fcidump, pg="c1", iprint=0)
        n = int(driver.n_sites)
        h1e = np.asarray(driver.h1e)
        g2e = driver.unpack_g2e(driver.g2e, n_sites=n)
        order = list(range(n))
        if a.reorder != "none":
            order = [int(i) for i in driver.orbital_reordering(h1e, g2e, method=a.reorder)]
            h1e = h1e[np.ix_(order, order)]
            g2e = g2e[np.ix_(order, order, order, order)]
        driver.initialize_system(n_sites=n, n_elec=int(driver.n_elec), spin=int(driver.spin))
        mpo = driver.get_qc_mpo(h1e=h1e, g2e=g2e, ecore=float(driver.ecore), unpack_g2e=False, iprint=0)
        ket = driver.get_random_mps(tag=f"NO{M}", bond_dim=min(M, 100), nroots=1)
        bdims, noises, thrds = schedule(M)
        energy = float(driver.dmrg(mpo, ket, n_sweeps=len(bdims), bond_dims=bdims, noises=noises, thrds=thrds,
                                   iprint=0))
        # Energy stopping alone can leave a noisy 1-RDM, especially in near-degenerate blocks.
        energy = float(driver.dmrg(mpo, ket, n_sweeps=4, bond_dims=[M] * 4,
                                   noises=[0.0] * 4, thrds=[1e-13] * 4, tol=1e-13, iprint=0))
        t1 = time.time()
        pdm_site = np.asarray(driver.get_1pdm(ket))
        if pdm_site.ndim == 3:  # some versions return (alpha, beta)
            pdm_site = pdm_site.sum(0)
        pdm = np.zeros((n, n))
        o = np.asarray(order)
        pdm[np.ix_(o, o)] = pdm_site  # site i is orbital order[i]
        pdm = (pdm + pdm.T) / 2
        occ, U = np.linalg.eigh(pdm)
        idx = np.argsort(-occ, kind="stable")
        occ, U = occ[idx], U[:, idx]
        for k in range(n):  # deterministic sign: largest component positive
            if U[np.argmax(np.abs(U[:, k])), k] < 0:
                U[:, k] *= -1
        h, g = rotate(H, U)
        rot = os.path.join(a.out, f"dmrg_no_M{M}.fcidump")
        fd.from_integrals(rot, h, g, n, int(driver.n_elec), nuc=H["ecore"], ms=0, tol=1e-15)
        npz = os.path.join(a.out, f"dmrg_no_M{M}.npz")
        prov = provenance("su2-dmrg-natural-orbitals", H["sha256"], a.seed)
        bid = basis_identity(H["sha256"], U, n, H["nelec"])
        np.savez(npz, provenance_json=json.dumps(prov), basis_identity_json=json.dumps(bid), U=U, occ=occ, energy_eh=energy, fcidump_sha256=H["sha256"],
                 rotated_fcidump_sha256=sha256_file(rot), rotated_fcidump=os.path.abspath(rot))
        rec = dict(seed=a.seed, provenance=prov, basis_identity=bid, bond_dim=M, schedule=dict(bond_dims=bdims, noises=noises, thrds=thrds), reorder=a.reorder,
                   site_to_orbital=order, dmrg_energy_eh=energy, pdm_trace=float(np.trace(pdm)),
                   occupations=occ.tolist(), orthogonality_error=float(np.abs(U.T @ U - np.eye(n)).max()),
                   fcidump=os.path.abspath(a.fcidump), fcidump_sha256=H["sha256"], rotated_fcidump=os.path.abspath(rot),
                   rotated_fcidump_sha256=sha256_file(rot), basis=os.path.abspath(npz), basis_sha256=sha256_file(npz),
                   lane="deployable", dmrg_wall_s=t1 - t0, wall_s=time.time() - t0)
        with open(os.path.join(a.out, f"dmrg_no_M{M}.json"), "w") as f:
            json.dump(rec, f, indent=1)
        print(time.strftime("%H:%M:%S"), f"M={M} E_DMRG={energy:.10f} trace={np.trace(pdm):.8f} "
              f"occ[13:17]={np.round(occ[13:17], 4).tolist()} ({time.time() - t0:.0f}s)", flush=True)
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    main()
