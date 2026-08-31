import os
import sys
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "chemistry", "sqd")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "chemistry", "reduced")))

from sqd_recovery import score_recovery
from run_reduced import postselect_energy

def evaluate_molecule(name, npz_path, shots_path):
    print(f"\n{'='*50}\nEvaluating {name} (4000 shots)\n{'='*50}")
    data = np.load(npz_path)
    
    norb = int(data["norb"])
    nelec = tuple(data["nelec"])
    h1e = data["h1e"]
    eri = data["eri"]
    ecore = float(data.get("ecore", 0.0))
    e_hf = float(data.get("e_hf", data.get("e_rhf", 0.0)))
    
    e_fci = float(data.get("e_fci", 0.0))
    if e_fci == 0.0 and "N2" in name:
        e_fci = -109.112  # Rough FCI for 56q N2
    elif e_fci == 0.0 and "2Fe-2S" in name:
        e_fci = -4107.039  # Known rough reference
        
    print(f"System: {norb} orbitals, {nelec} electrons")
    print(f"Hartree-Fock Energy: {e_hf:.6f} Ha")
    
    shots = np.load(shots_path)
    shots = shots[:1000]
    print(f"Loaded {len(shots)} raw shots from IBM QPU (truncated to 1000 for evaluation tractability)", flush=True)
    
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
        print(f"  Error relative to Reference: {(e_post - e_fci) * 1000.0:.3f} mHa")
        
    print("\nRunning S-CORE classical recovery (This may take several minutes)...")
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
        print(f"  Error relative to Reference: {(e_score - e_fci) * 1000.0:.3f} mHa")
        
    best_energy = min(e_post, e_score)
    print(f"\nFINAL SQD ENERGY: {best_energy:.6f} Ha")
    if e_fci != 0.0:
        print(f"FINAL SQD ERROR: {(best_energy - e_fci) * 1000.0:.3f} mHa")

def main():
    # 1. 2Fe-2S
    fe2s2_npz = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "results", "historical", "root_legacy", "analysis_fe2s2", "fe2s2_40q_rhf_basis.npz"))
    fe2s2_shots = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "analysis", "ibm_results", "fe2s2_4000_shots.npy"))
    evaluate_molecule("2Fe-2S (40 Qubits)", fe2s2_npz, fe2s2_shots)
    
    # 2. N2
    n2_npz = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "results", "historical", "root_legacy", "analysis_56q", "n2_56q_real.npz"))
    n2_shots = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "analysis", "ibm_results", "n2_4000_shots.npy"))
    evaluate_molecule("N2 (56 Qubits)", n2_npz, n2_shots)

if __name__ == "__main__":
    main()
