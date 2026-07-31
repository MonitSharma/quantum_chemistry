import numpy as np
import pytest
from pyscf import gto, scf, fci
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix
import random

def build_pyscf_fci_matrix(mol, mf):
    """
    Constructs the exact FCI Hamiltonian matrix using PySCF.
    Returns (H, h1e, eri, ecore, na, nb).
    """
    norb = mf.mo_coeff.shape[1]
    nelec = mol.nelec
    
    h1e = mf.mo_coeff.T @ mf.get_hcore() @ mf.mo_coeff
    eri = gto.ao2mo.kernel(mol, mf.mo_coeff, compact=False).reshape(norb, norb, norb, norb)
    ecore = mol.energy_nuc()
    
    cisolver = fci.direct_spin1.FCI(mol, mf.mo_coeff)
    na = fci.cistring.num_strings(norb, nelec[0])
    nb = fci.cistring.num_strings(norb, nelec[1])
    
    # We construct the FCI matrix explicitly
    dim = na * nb
    H = np.zeros((dim, dim))
    for i in range(dim):
        vec = np.zeros(dim)
        vec[i] = 1.0
        hc = cisolver.contract_2e(eri, vec, norb, nelec)
        hc += cisolver.contract_1e(h1e, vec, norb, nelec)
        H[:, i] = hc.reshape(-1)
        
    return H, h1e, eri, ecore, na, nb

@pytest.mark.integration
def test_pyscf_oracle():
    """
    Test the custom Slater-Condon evaluator against the exact PySCF FCI matrix.
    """
    # 1. Build a small molecule
    mol = gto.M(atom='H 0 0 0; H 0 0 0.74; H 0 0 1.5; H 0 0 2.2', basis='sto-3g', spin=0)
    mf = scf.RHF(mol).run()
    
    norb = mf.mo_coeff.shape[1]
    nelec = mol.nelec
    
    H_pyscf, h1e, eri, ecore, na, nb = build_pyscf_fci_matrix(mol, mf)
    
    # Generate all valid alpha and beta strings
    strs_a = fci.cistring.gen_strings4orblist(range(norb), nelec[0])
    strs_b = fci.cistring.gen_strings4orblist(range(norb), nelec[1])
    
    # Randomly select a subset of determinants to form a joint space
    random.seed(42)
    sample_indices = random.sample(range(na * nb), min(50, na * nb))
    
    determinants = []
    for idx in sample_indices:
        idx_a = idx // nb
        idx_b = idx % nb
        str_a = strs_a[idx_a]
        str_b = strs_b[idx_b]
        determinants.append(Determinant(alpha=int(str_a), beta=int(str_b)))
        
    # Build custom Hamiltonian matrix
    H_custom = build_hamiltonian_matrix(determinants, norb, h1e, eri, 0.0)
    
    # Build the corresponding submatrix from PySCF H
    H_ref = np.zeros((len(determinants), len(determinants)))
    for i, idx_i in enumerate(sample_indices):
        for j, idx_j in enumerate(sample_indices):
            H_ref[i, j] = H_pyscf[idx_i, idx_j]
            
    # Max difference
    max_diff = np.max(np.abs(H_custom - H_ref))
    assert max_diff < 1e-10, f"Matrix elements differ by {max_diff}"
    
    # Test eigenvalues
    evals_custom, _ = np.linalg.eigh(H_custom)
    evals_ref, _ = np.linalg.eigh(H_ref)
    
    max_eval_diff = np.max(np.abs(evals_custom - evals_ref))
    assert max_eval_diff < 1e-10, f"Eigenvalues differ by {max_eval_diff}"
    print("PySCF Oracle test passed!")
    
if __name__ == "__main__":
    test_pyscf_oracle()
