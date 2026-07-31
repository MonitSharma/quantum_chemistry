import numpy as np
import time
from pathlib import Path
from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.matched_proposal_baselines import (
    generate_uniform_proposals,
    generate_hf_singles_doubles,
    generate_diagonal_connected_proposals,
    generate_ccsd_amplitude_proposals,
    generate_denominator_proxy_proposals,
    generate_asci_proposals,
    generate_shci_proposals,
    generate_dmrg_topk_proposals,
    generate_dmrg_sampled_proposals
)
from chemistry.budget_sqd.fixed_subspace_solver import solve_cartesian_sqd_subspace, solve_exact_joint_subspace
from chemistry.budget_sqd.determinants import get_hf_determinant

def run_n2_test():
    print("1. Loading N2 CAS(8e, 8o) Hamiltonian from canonical file...")
    
    # Path inside WSL where the original file is stored
    npz_path = "/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z/R3p0000/gaopt_seed1234/retained_mps_analysis/n2_16q.npz"
    EXPECTED_HASH = "c69163f118534117291b20edb8330348bd44a6b6a95b71ce43e90b03e678adfc"
    
    try:
        system = CanonicalSystem.load(npz_path)
    except FileNotFoundError:
        print(f"File not found: {npz_path}. Are you running in WSL and does the file exist?")
        return

    print("Verifying canonical invariants...")
    system.verify_hashes(EXPECTED_HASH)
    system.verify_particle_numbers((4, 4))
    system.verify_integral_symmetries()
    assert system.norb == 8, f"Expected 8 orbitals, got {system.norb}"
    print("Invariants verified successfully!")
    
    norb = system.norb
    nelec = system.nelec
    k_max = 50
    
    print(f"Active space: {norb} orbitals, {nelec} electrons")
    
    generators = [
        ("Uniform", lambda: generate_uniform_proposals(norb, nelec, k_max, seed=42)),
        ("HF Singles/Doubles (Random)", lambda: generate_hf_singles_doubles(norb, nelec, k_max, ranking="random", seed=42)),
        ("HF Singles/Doubles (Diagonal)", lambda: generate_hf_singles_doubles(norb, nelec, k_max, h1e=system.h1e, eri=system.eri, ecore=system.ecore, ranking="diagonal", seed=42)),
        ("HF Singles/Doubles (MP2 Proxy)", lambda: generate_hf_singles_doubles(norb, nelec, k_max, h1e=system.h1e, eri=system.eri, ecore=system.ecore, ranking="mp2_proxy", seed=42)),
        ("Diagonal Connected", lambda: generate_diagonal_connected_proposals(norb, nelec, system.h1e, system.eri, system.ecore, k_max)),
        ("CCSD Amplitudes", lambda: generate_ccsd_amplitude_proposals(norb, nelec, system.h1e, system.eri, system.ecore, k_max)),
        ("Denominator Proxy", lambda: generate_denominator_proxy_proposals(norb, nelec, system.h1e, system.eri, system.ecore, k_max)),
        ("ASCI Numba", lambda: generate_asci_proposals(norb, nelec, system.h1e, system.eri, system.ecore, k_max, n_iterations=2)),
        ("SHCI (Dice)", lambda: generate_shci_proposals(norb, nelec, system.h1e, system.eri, system.ecore, k_max, 1e-4)),
        ("DMRG Top-K", lambda: generate_dmrg_topk_proposals(norb, nelec, system.h1e, system.eri, system.ecore, k_max, 64)),
        ("DMRG Sampled", lambda: generate_dmrg_sampled_proposals(norb, nelec, system.h1e, system.eri, system.ecore, k_max, 64, 100, 42))
    ]
    
    print("\n2. Evaluating Generators...")
    
    for name, gen_func in generators:
        print(f"\n--- Generator: {name} ---")
        try:
            prop_set = gen_func()
            if not prop_set.converged and prop_set.warnings:
                print(f"  [Warning/Failure]: {prop_set.warnings[0]}")
                if "BackendUnavailable" in prop_set.warnings[0] or "CCSD did not converge" in prop_set.warnings[0]:
                    continue
                
            print(f"  Returned K: {prop_set.returned_k} (Requested: {prop_set.requested_k})")
            print(f"  Generation Time: {prop_set.wall_time_seconds:.4f} s")
            
            det_bools = []
            determinants = []
            for item in prop_set.items:
                det_bools.append(item.determinant.to_sqd_convention(norb))
                determinants.append(item.determinant)
            
            if not det_bools:
                print("  No determinants returned.")
                continue
                
            det_matrix = np.array(det_bools)
            
            # Exact Joint Solver
            res_exact = solve_exact_joint_subspace(
                determinants=determinants,
                h1e=system.h1e,
                eri=system.eri,
                ecore=system.ecore,
                nelec=nelec,
                tolerance=1e-6
            )
            print(f"  [Exact Joint] Converged: {res_exact.converged} | E = {res_exact.variational_energy:.6f} Ha | Size = {res_exact.basis_size}")
            
            # Cartesian SQD Solver
            res_sqd = solve_cartesian_sqd_subspace(
                determinants=det_matrix,
                h1e=system.h1e,
                eri=system.eri,
                ecore=system.ecore,
                nelec=nelec,
                spin_sq=0.0,
                tolerance=1e-6
            )
            print(f"  [Cartesian] Converged: {res_sqd.convergence_verified} | E = {res_sqd.variational_energy:.6f} Ha | "
                  f"Dim = {res_sqd.cartesian_dimension} (A:{res_sqd.unique_alpha_strings}, B:{res_sqd.unique_beta_strings})")
            
        except Exception as e:
            print(f"  [ERROR]: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    run_n2_test()
