import numpy as np
import os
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

def run_fe2s2_test():
    print("1. Loading 2Fe-2S (30e, 20o) Hamiltonian...")
    npz_path = os.path.join("analysis_fe2s2", "fe2s2_40q_rhf_basis.npz")
    if not os.path.exists(npz_path):
        print(f"Skipping test: {npz_path} not found.")
        return
        
    data = np.load(npz_path)
    h1e = data['h1e']
    eri = data['eri']
    ecore = float(data['ecore'])
    
    norb = h1e.shape[0]
    # For Fe2S2 CAS(30, 20), norb=20, n_alpha=15, n_beta=15
    nelec = (15, 15)
    k_max = 100
    
    print(f"Active space: {norb} orbitals, {nelec} electrons")
    print(f"Ecore: {ecore:.6f}")
    
    generators = [
        ("Uniform", lambda: generate_uniform_proposals(norb, nelec, k_max, seed=42)),
        ("HF Singles/Doubles", lambda: generate_hf_singles_doubles(norb, nelec, k_max, seed=42)),
        ("Diagonal Connected", lambda: generate_diagonal_connected_proposals(norb, nelec, h1e, eri, ecore, k_max)),
        ("CCSD Amplitudes", lambda: generate_ccsd_amplitude_proposals(norb, nelec, h1e, eri, ecore, k_max)),
        ("ASCI Numba", lambda: generate_asci_proposals(norb, nelec, h1e, eri, ecore, k_max)),
        ("SHCI (Dice)", lambda: generate_shci_proposals(norb, nelec, h1e, eri, ecore, k_max, 1e-4)),
        ("DMRG Top-K", lambda: generate_dmrg_topk_proposals(norb, nelec, h1e, eri, ecore, k_max, 64)),
        ("DMRG Sampled", lambda: generate_dmrg_sampled_proposals(norb, nelec, h1e, eri, ecore, k_max, 64, 100, 42))
    ]
    
    print("\n2. Evaluating Generators (K=100)...")
    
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
                h1e=h1e,
                eri=eri,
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
    run_fe2s2_test()
