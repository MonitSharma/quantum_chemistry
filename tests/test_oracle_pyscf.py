import numpy as np
import pytest
from pyscf import gto, scf, fci, ao2mo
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
    eri = ao2mo.kernel(mol, mf.mo_coeff, compact=False).reshape(norb, norb, norb, norb)
    ecore = mol.energy_nuc()
    
    cisolver = fci.direct_spin1.FCI(mol)
    na = fci.cistring.num_strings(norb, nelec[0])
    nb = fci.cistring.num_strings(norb, nelec[1])
    
    # pspace uses PySCF's compiled Slater–Condon implementation and returns the
    # exact projected matrix when np is at least the full FCI dimension.
    addr, H = fci.direct_spin1.pspace(h1e, eri, norb, nelec, np=na * nb)
    return H, h1e, eri, ecore, na, nb, addr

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
    
    H_pyscf, h1e, eri, ecore, na, nb, addr = build_pyscf_fci_matrix(mol, mf)
    
    # Generate all valid alpha and beta strings in PySCF's address convention.
    strs_a = fci.cistring.gen_strings4orblist(range(norb), nelec[0])
    strs_b = fci.cistring.gen_strings4orblist(range(norb), nelec[1])
    
    # Randomly select a subset of determinants to form a joint space.
    random.seed(42)
    sample_indices = random.sample(range(na * nb), min(50, na * nb))
    
    determinants = []
    for idx in sample_indices:
        idx_a = idx // nb
        idx_b = idx % nb
        str_a = strs_a[idx_a]
        str_b = strs_b[idx_b]
        determinants.append(Determinant(alpha=int(str_a), beta=int(str_b)))
        
    # Build the same projected matrix using the custom implementation.
    H_custom = build_hamiltonian_matrix(determinants, norb, h1e, eri, ecore)

    # Map each sampled determinant back to the full PySCF address.  PySCF's
    # pspace matrix is ordered by flattened (alpha-address, beta-address).
    addr_to_pos = {int(a): i for i, a in enumerate(addr)}
    sample_addresses = []
    for d in determinants:
        ia = list(map(int, strs_a)).index(d.alpha)
        ib = list(map(int, strs_b)).index(d.beta)
        sample_addresses.append(ia * nb + ib)
    H_ref = H_pyscf[np.ix_([addr_to_pos[a] for a in sample_addresses],
                            [addr_to_pos[a] for a in sample_addresses])]
    H_ref = H_ref + np.eye(len(determinants)) * ecore
    assert np.max(np.abs(H_custom - H_ref)) < 1e-10

    e_ref = fci.direct_spin1.kernel(h1e, eri, norb, nelec, ecore=ecore)[0]
    assert np.isclose(np.linalg.eigvalsh(H_pyscf + np.eye(H_pyscf.shape[0]) * ecore)[0], e_ref, atol=1e-10)
    print("PySCF Oracle test passed!")
    
if __name__ == "__main__":
    test_pyscf_oracle()
