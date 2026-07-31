import numpy as np
from pyscf import gto, scf, mcscf, ao2mo
import time
from chemistry.budget_sqd.matched_proposal_baselines import (
    generate_uniform_proposals,
    generate_hf_singles_doubles,
    generate_diagonal_connected_proposals,
    generate_ccsd_amplitude_proposals,
    generate_asci_proposals,
    generate_shci_proposals,
    generate_dmrg_topk_proposals,
    generate_dmrg_sampled_proposals
)
from chemistry.budget_sqd.fixed_subspace_solver import solve_joint_subspace
from chemistry.budget_sqd.determinants import get_hf_determinant

def run_n2_test():
    print("1. Generating N2 CAS(8e, 8o) Hamiltonian...")
    mol = gto.M(atom='N 0 0 0; N 0 0 1.0977', basis='sto-3g')
    mf = scf.RHF(mol).run()
    
    # CAS(6e, 6o)
    mc = mcscf.CASSCF(mf, 6, 6)
    h1e_cas, ecore = mc.get_h1eff()
    eri_cas = mc.get_h2eff()
    eri_cas = ao2mo.restore(1, eri_cas, 6)
    
    norb = 6
    nelec = (3, 3)
    k_max = 50
    
    print(f"Active space: {norb} orbitals, {nelec} electrons")
    
    generators = [
        ("Uniform", lambda: generate_uniform_proposals(norb, nelec, k_max, seed=42)),
        ("HF Singles/Doubles", lambda: generate_hf_singles_doubles(norb, nelec, k_max, seed=42)),
        ("Diagonal Connected", lambda: generate_diagonal_connected_proposals(norb, nelec, h1e_cas, eri_cas, ecore, k_max)),
        ("CCSD Amplitudes", lambda: generate_ccsd_amplitude_proposals(norb, nelec, h1e_cas, eri_cas, ecore, k_max)),
        ("ASCI Numba", lambda: generate_asci_proposals(norb, nelec, h1e_cas, eri_cas, ecore, k_max)),
        ("SHCI (Dice)", lambda: generate_shci_proposals(norb, nelec, h1e_cas, eri_cas, ecore, k_max, 1e-4)),
        ("DMRG Top-K", lambda: generate_dmrg_topk_proposals(norb, nelec, h1e_cas, eri_cas, ecore, k_max, 64)),
        ("DMRG Sampled", lambda: generate_dmrg_sampled_proposals(norb, nelec, h1e_cas, eri_cas, ecore, k_max, 64, 100, 42))
    ]
    
    print("\n2. Evaluating Generators...")
    
    for name, gen_func in generators:
        print(f"\n--- Generator: {name} ---")
        try:
            prop_set = gen_func()
            if not prop_set.converged and prop_set.warnings:
                print(f"  [Warning/Failure]: {prop_set.warnings[0]}")
                continue
                
            print(f"  Returned K: {prop_set.returned_k} (Requested: {prop_set.requested_k})")
            print(f"  Generation Time: {prop_set.wall_time_seconds:.4f} s")
            
            # Extract bool matrix
            det_bools = []
            for item in prop_set.items:
                det_bools.append(item.determinant.to_sqd_convention(norb))
            
            if not det_bools:
                print("  No determinants returned.")
                continue
                
            det_matrix = np.array(det_bools)
            
            # Pass to eigensolver
            res = solve_joint_subspace(
                determinants=det_matrix,
                h1e=h1e_cas,
                eri=eri_cas,
                ecore=ecore,
                nelec=nelec,
                spin_sq=0.0,
                tolerance=1e-6
            )
            print(f"  Solver Converged: {res.converged}")
            print(f"  Variational Energy: {res.variational_energy:.6f} Ha")
            print(f"  Solver Time: {res.wall_time_seconds:.4f} s")
            
        except Exception as e:
            print(f"  [ERROR]: {e}")

if __name__ == "__main__":
    run_n2_test()
