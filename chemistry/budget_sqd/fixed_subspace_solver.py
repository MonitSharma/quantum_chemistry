"""
Diagonalizes the fixed selected subspace using identical tolerance and constraints
for both quantum-derived and classical-derived determinant pools.
"""
from __future__ import annotations
import time
import tracemalloc
from dataclasses import dataclass
import numpy as np
from typing import Any, Tuple

from qiskit_addon_sqd.fermion import solve_fermion

@dataclass
class SCIResult:
    variational_energy: float
    coefficients: np.ndarray
    orbital_occupancies: Tuple[np.ndarray, np.ndarray]
    spin_squared: float
    subspace_dimension: int
    nonzero_matrix_elements: int
    runtime_seconds: float
    peak_memory_mb: float

def solve_joint_subspace(
    determinants: np.ndarray,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    nelec: Tuple[int, int],
    spin_sq: float = 0.0,
    tolerance: float = 1e-8
) -> SCIResult:
    """
    Primary BUDGET-SQD Eigensolver.
    
    Given a fixed list of boolean determinants (which must already be filtered
    by particle number and valid for the system), this constructs the sparse 
    Hamiltonian and solves for the lowest eigenvalue (the variational energy).
    
    Args:
        determinants: (K, 2*norb) bool array representing the basis of K determinants.
        h1e: One-electron integrals.
        eri: Two-electron integrals.
        ecore: Core/nuclear repulsion energy.
        nelec: (N_alpha, N_beta).
        spin_sq: Target spin squared.
        tolerance: Eigensolver tolerance.
        
    Returns:
        SCIResult containing full profiling and physics metrics.
    """
    # Start profiling
    tracemalloc.start()
    start_time = time.time()
    
    # solve_fermion internally builds the Slater-Condon sparse matrix and diagonalizes it
    # We force open_shell=True for general Fe-S clusters
    try:
        e_val, coeffs, occs, spin_val = solve_fermion(
            determinants, 
            h1e, 
            eri, 
            open_shell=True, 
            spin_sq=spin_sq
        )
    finally:
        end_time = time.time()
        current_mem, peak_mem = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        
    runtime = end_time - start_time
    peak_mb = peak_mem / (1024 * 1024)
    
    # The true variational energy includes the core energy
    total_energy = e_val + ecore
    
    # We don't have direct access to the scipy sparse matrix size from inside solve_fermion,
    # but the dimension is exactly len(determinants). 
    # Nonzero matrix elements can be roughly estimated or we can just report N/A 
    # since qiskit-addon-sqd abstracts the matrix construction.
    dim = len(determinants)
    
    # A conservative upper bound on nonzeros is dim * (1 + N_single_excitations + N_double_excitations)
    # but we will just report 0 for now as it's abstracted in the C++ extension of qiskit-addon-sqd.
    nonzeros = 0 
    
    return SCIResult(
        variational_energy=total_energy,
        coefficients=coeffs,
        orbital_occupancies=occs,
        spin_squared=spin_val,
        subspace_dimension=dim,
        nonzero_matrix_elements=nonzeros,
        runtime_seconds=runtime,
        peak_memory_mb=peak_mb
    )
