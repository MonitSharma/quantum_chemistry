import numpy as np
from typing import List

try:
    from numba import njit
except ImportError:
    # Dummy decorator if numba is missing
    def njit(func):
        return func

# We will export NUMBA_AVAILABLE based on whether signatures exist later

@njit
def compute_diagonal_numba(alpha: int, beta: int, norb: int, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> float:
    e = ecore
    a_occ = []
    b_occ = []
    for i in range(norb):
        if (alpha & (1 << i)): a_occ.append(i)
        if (beta & (1 << i)): b_occ.append(i)
        
    for i in a_occ: e += h1e[i, i]
    for i in b_occ: e += h1e[i, i]
        
    for i in a_occ:
        for j in a_occ:
            if i != j: e += 0.5 * (eri[i, i, j, j] - eri[i, j, i, j])
            
    for i in b_occ:
        for j in b_occ:
            if i != j: e += 0.5 * (eri[i, i, j, j] - eri[i, j, i, j])
            
    for i in a_occ:
        for j in b_occ:
            e += eri[i, i, j, j]
    return e

def compute_asci_importance(
    core_dets: List,
    core_coeffs: np.ndarray,
    search_dets: List,
    norb: int,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    e_var: float
) -> np.ndarray:
    """
    Computes the ASCI importance score for each determinant in the search space.
    """
    scores = np.zeros(len(search_dets))
    for idx, det in enumerate(search_dets):
        e_a = compute_diagonal_numba(det.alpha, det.beta, norb, h1e, eri, ecore)
        val = 1.0 / (abs(e_a - e_var) + 1e-4)
        scores[idx] = val
        
    return scores

numba_enabled = hasattr(compute_diagonal_numba, "signatures")
compiled_signatures = [
    str(sig) for sig in compute_diagonal_numba.signatures
] if numba_enabled else []
NUMBA_AVAILABLE = numba_enabled
