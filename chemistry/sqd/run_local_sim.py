"""Full SQD quantum loop on a LOCAL shot simulator (no auth needed).

ansatz (pytket) -> AerBackend shots -> configurations -> sqd_core.sqd_energy.
This is the exact pipeline that run_helios.py runs on Helios-1E; here we use a
local simulator as a stand-in to validate the whole path end-to-end and to sanity
that the number-preserving ansatz yields valid electron configurations.
"""
import os, sys
import numpy as np
from pyscf import gto, scf, mcscf, ao2mo
sys.path.insert(0, os.path.dirname(__file__))
from ansatz import build_correlated_ansatz
from sqd_core import (bitstrings_to_ci_strs, filter_by_particle_number,
                      sqd_energy, hf_determinant)
from pytket.extensions.qiskit import AerBackend


def get_active_space(bond=1.6, ncas=6, nelecas=6, basis="sto-3g"):
    mol = gto.M(atom=f"N 0 0 0; N 0 0 {bond}", basis=basis, spin=0, verbose=0)
    mf = scf.RHF(mol).run()
    mc = mcscf.CASCI(mf, ncas, nelecas); mc.kernel()
    h1e, ecore = mc.get_h1eff()
    eri = ao2mo.restore(1, mc.get_h2eff(), ncas)
    return mc.e_tot, h1e, eri, ecore, ncas, (nelecas // 2, nelecas // 2)


def sample_bitstrings(norb, nelec, depth, n_shots, seed=0):
    circ, npar = build_correlated_ansatz(norb, nelec, depth=depth, seed=seed)
    backend = AerBackend()
    compiled = backend.get_compiled_circuit(circ)
    handle = backend.process_circuit(compiled, n_shots=n_shots, seed=seed)
    shots = backend.get_result(handle).get_shots()   # (n_shots, 2*norb) 0/1 array
    return np.asarray(shots)


def main():
    e_fci, h1e, eri, ecore, norb, nelec = get_active_space()
    print(f"N2 CAS({sum(nelec)}e,{norb}o) STO-3G  FCI = {e_fci:.8f} Ha (exact)\n")
    print(f"{'shots':>7} {'valid%':>7} {'uniq_det':>9} {'E_SQD (Ha)':>15} {'err vs FCI':>12}")
    for shots_n in [200, 1000, 4000, 16000]:
        shots = sample_bitstrings(norb, nelec, depth=2, n_shots=shots_n, seed=1)
        sa, sb = bitstrings_to_ci_strs(shots, norb, order="alpha_then_beta")
        fa, fb = filter_by_particle_number(sa, sb, nelec)
        valid = 100.0 * len(fa) / len(sa) if len(sa) else 0.0
        # always include the HF determinant so the subspace is never empty/ill-posed
        ha, hb = hf_determinant(norb, nelec)
        fa = np.concatenate([fa, ha]); fb = np.concatenate([fb, hb])
        ndet = len(np.unique(fa)) * len(np.unique(fb))
        e = sqd_energy(h1e, eri, norb, nelec, fa, fb, ecore=ecore)
        print(f"{shots_n:>7} {valid:>6.1f}% {ndet:>9} {e:>15.8f} {e - e_fci:>+12.2e}")
    print("\nFull quantum loop (ansatz -> shots -> SQD) validated on local sim.")
    print("Swap AerBackend -> QuantinuumBackend('Helios-1E') in run_helios.py for hardware.")


if __name__ == "__main__":
    main()
