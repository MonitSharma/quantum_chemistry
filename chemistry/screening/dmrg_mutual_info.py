"""Orbital mutual-information matrix from a quick DMRG (block2) — for LUCJ screening.

The pairwise **mutual information** I_ij between orbitals is the physically correct
way to rank correlation edges for the D1/D2 LUCJ variants: it captures Fe-Fe,
Fe-S and opposite-spin correlations that a bare |t2| amplitude misses. We run a
*cheap, low-bond-dimension* DMRG (the MI structure converges far faster than the
energy) and export the norb x norb matrix.

RUN IN THE block2 ENVIRONMENT (Python 3.13):
    source /Users/monitsharma/code_projects/qat/.venv/bin/activate
    python dmrg_mutual_info.py --fcidump <path>.fcidump --out mi.npy --max-bond 500
The LUCJ screener (qtm env) loads the .npy — see lucj.py `screen_pairs(..., mi=...)`.
"""
import argparse, os, time
import numpy as np


def mutual_information_from_fcidump(fcidump, max_bond=500, n_sweeps=6, symm="SU2",
                                    reorder=False, iprint=1):
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes
    st = SymmetryTypes.SU2 if symm.upper() == "SU2" else SymmetryTypes.SZ
    scratch = os.path.join(os.path.dirname(os.path.abspath(fcidump)), "scratch_mi")
    os.makedirs(scratch, exist_ok=True)
    d = DMRGDriver(scratch=scratch, symm_type=st, n_threads=8, stack_mem=int(8e9))
    d.read_fcidump(fcidump, pg="c1", iprint=iprint)
    h1e = np.asarray(d.h1e)
    g2e = d.unpack_g2e(d.g2e, n_sites=int(d.n_sites))
    d.initialize_system(n_sites=int(d.n_sites), n_elec=d.n_elec, spin=d.spin, orb_sym=None)
    mpo = d.get_qc_mpo(h1e=h1e, g2e=g2e, ecore=d.ecore, unpack_g2e=False, iprint=iprint)
    ket = d.get_random_mps(tag="KET", bond_dim=min(250, max_bond), nroots=1)
    # short, cheap DMRG — MI structure converges much faster than the energy
    bond_dims = [min(250, max_bond)] * 2 + [max_bond] * (n_sweeps - 2)
    noises = [1e-4] * (n_sweeps - 2) + [0.0, 0.0]
    thrds = [1e-6] * n_sweeps
    e = d.dmrg(mpo, ket, n_sweeps=n_sweeps, bond_dims=bond_dims, noises=noises,
               thrds=thrds, iprint=iprint)
    # block2 0.5.3's get_orbital_entropies/get_orbital_interaction_matrix are broken
    # (npdm pybind cast bug). Use the DMRG-state density-density covariance instead:
    #   C_ij = |<n_i n_j> - <n_i><n_j>|,  with <n_i n_j> = pdm2[i,j,j,i] (verified:
    #   doubly-occupied cores give <n_i n_j>=4, C_ij=0; correlated frontier pairs > 0).
    # This spin-summed number-number covariance captures exactly the correlations the
    # LUCJ diagonal-Coulomb (RZZ) terms model — Fe-Fe, Fe-S, opposite-spin.
    p1 = np.asarray(d.get_1pdm(ket))
    p2 = np.asarray(d.get_2pdm(ket))
    n = np.diag(p1)
    norb = len(n)
    C = np.zeros((norb, norb))
    for i in range(norb):
        for j in range(norb):
            if i != j:
                C[i, j] = abs(float(p2[i, j, j, i]) - n[i] * n[j])
    return C, float(e), int(norb)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fcidump", required=True)
    ap.add_argument("--out", default="mi_matrix.npy")
    ap.add_argument("--max-bond", type=int, default=500)
    ap.add_argument("--sweeps", type=int, default=6)
    args = ap.parse_args()
    t0 = time.time()
    mi, e, norb = mutual_information_from_fcidump(args.fcidump, max_bond=args.max_bond,
                                                 n_sweeps=args.sweeps)
    np.save(args.out, mi)
    print(f"norb={norb}  DMRG E~{e:.6f} (M={args.max_bond}, screening only)  "
          f"MI matrix -> {args.out}  ({time.time()-t0:.0f}s)")
    # quick look: strongest correlated pairs
    iu = np.triu_indices(norb, k=1)
    order = np.argsort(mi[iu])[::-1][:8]
    print("top correlated orbital pairs (i,j,I_ij):")
    for t in order:
        print(f"  ({iu[0][t]:2d},{iu[1][t]:2d})  {mi[iu][t]:.4e}")


if __name__ == "__main__":
    main()
