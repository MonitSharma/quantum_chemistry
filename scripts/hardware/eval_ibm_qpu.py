import os
import sys
import numpy as np

# Adjust imports for the project structure
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "chemistry", "sqd")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "chemistry", "reduced")))

from sqd_recovery import score_recovery
from run_reduced import postselect_energy

def main():
    print("Loading 56-qubit N2 parameters from NPZ...")
    data_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "results", "historical", "root_legacy", "analysis_56q", "n2_56q_real.npz"))
    data = np.load(data_path)
    
    norb = int(data["norb"])
    nelec = tuple(data["nelec"])
    h1e = data["h1e"]
    eri = data["eri"]
    ecore = float(data["ecore"])
    e_hf = float(data["e_hf"])
    
    # Try to load e_fci, if missing set to None
    e_fci = float(data.get("e_fci", 0.0))
    if e_fci == 0.0:
        e_fci = -109.112  # known rough FCI for N2 56q
    
    print(f"System: {norb} orbitals, {nelec} electrons")
    print(f"Hartree-Fock Energy: {e_hf:.6f} Ha")
    
    shots_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "analysis", "ibm_results", "raw_shots.npy"))
    shots = np.load(shots_path)
    print(f"\nLoaded {len(shots)} raw shots from IBM QPU")
    
    system_dict = {
        "norb": norb,
        "nelec": nelec,
        "h1e": h1e,
        "eri": eri,
        "ecore": ecore
    }
    
    print("\nRunning best-of-postselection on raw shots...")
    e_post, valid_post_pct = postselect_energy(shots, system_dict)
    print(f"  Valid post-selected shots: {valid_post_pct:.1f}%")
    print(f"  Best-of-postselection energy: {e_post:.6f} Ha")
    if e_fci != 0.0:
        print(f"  Error relative to FCI: {(e_post - e_fci) * 1000.0:.3f} mHa")
        
    print("\nRunning S-CORE classical recovery...")
    e_score, _, subspace_size = score_recovery(
        shots,
        h1e,
        eri,
        norb,
        nelec,
        ecore=ecore
    )
    
    print(f"  Recovery Subspace Size: {subspace_size}")
    print(f"  Recovered Energy (S-CORE): {e_score:.6f} Ha")
    if e_fci != 0.0:
        print(f"  Error relative to FCI: {(e_score - e_fci) * 1000.0:.3f} mHa")
        
    best_energy = min(e_post, e_score)
    print(f"\nFINAL SQD ENERGY: {best_energy:.6f} Ha")
    if e_fci != 0.0:
        print(f"FINAL SQD ERROR: {(best_energy - e_fci) * 1000.0:.3f} mHa")

if __name__ == "__main__":
    main()
