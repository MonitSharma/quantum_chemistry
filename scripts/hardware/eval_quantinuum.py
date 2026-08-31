import os
import sys
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "chemistry", "sqd")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "chemistry", "reduced")))

from sqd_recovery import score_recovery
from run_reduced import postselect_energy

def evaluate_molecule(name, npz_path, shots_path):
    print(f"\n{'='*50}\nEvaluating {name}\n{'='*50}")
    data = np.load(npz_path)
    
    norb = int(data["norb"])
    nelec = tuple(data["nelec"])
    h1e = data["h1e"]
    eri = data["eri"]
    ecore = float(data.get("ecore", 0.0))
    e_hf = float(data.get("e_hf", data.get("e_rhf", 0.0)))
    
    e_fci = float(data.get("e_fci", 0.0))
    if e_fci == 0.0:
        print("WARNING: No exact FCI or DMRG reference energy (e_fci) found in NPZ! Error bounds will not be computed.")
        
    print(f"System: {norb} orbitals, {nelec} electrons")
    print(f"Hartree-Fock Energy: {e_hf:.6f} Ha")
    
    shots = np.load(shots_path)
    print(f"Loaded {len(shots)} raw shots from Quantinuum QPU", flush=True)
    
    system_dict = {
        "norb": norb,
        "nelec": nelec,
        "h1e": h1e,
        "eri": eri,
        "ecore": ecore
    }
    
    print("\n--- 1. Pure Post-Selection (Zero-Error Sector) ---")
    e_post, valid_post_pct = postselect_energy(shots, system_dict)
    print(f"  Valid post-selected shots: {valid_post_pct:.1f}%")
    if not np.isnan(e_post):
        print(f"  Post-selected Energy: {e_post:.6f} Ha")
        if e_fci != 0.0:
            print(f"  Error relative to Reference: {(e_post - e_fci) * 1000.0:.3f} mHa")
    else:
        print("  Post-selected Energy: NaN (No shots passed parity check)")
        e_post = float("inf")
        
    print("\n--- 2. S-CORE Amplitude Recovery E(K) Curve ---")
    caps = [100, 250, 500, 1000, 2000, None]
    best_score_energy = float('inf')
    
    for cap in caps:
        cap_str = str(cap) if cap is not None else "Uncapped"
        print(f"\n  >> Evaluating Determinant Cap K = {cap_str}")
        e_score, _, subspace_size = score_recovery(
            shots,
            h1e,
            eri,
            norb,
            nelec,
            ecore=ecore,
            n_iter=1,
            seed=0,
            initialization="hf",
            determinant_cap=cap
        )
        print(f"     Recovery Subspace Size: {subspace_size}")
        print(f"     Recovered Energy (S-CORE): {e_score:.6f} Ha")
        if e_fci != 0.0:
            print(f"     Error relative to Reference: {(e_score - e_fci) * 1000.0:.3f} mHa")
        
        if e_score < best_score_energy:
            best_score_energy = e_score
            
    best_energy = min(e_post, best_score_energy)
    print(f"\nFINAL BEST SQD ENERGY: {best_energy:.6f} Ha")
    if e_fci != 0.0:
        print(f"FINAL BEST SQD ERROR: {(best_energy - e_fci) * 1000.0:.3f} mHa")

def main():
    fe2s2_npz = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "results", "historical", "root_legacy", "analysis_fe2s2", "fe2s2_40q_rhf_basis.npz"))
    quantinuum_shots = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "quantinuum_job_shots.npy"))
    evaluate_molecule("2Fe-2S (40 Qubits) on Quantinuum", fe2s2_npz, quantinuum_shots)
    
if __name__ == "__main__":
    main()
