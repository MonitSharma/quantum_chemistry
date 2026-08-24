import numpy as np
from typing import Sequence
from .determinants import Determinant
import warnings

try:
    from numba import njit, prange
    NUMBA_AVAILABLE = True
except ImportError:
    NUMBA_AVAILABLE = False
    def njit(*args, **kwargs):
        def wrapper(func):
            return func
        if len(args) == 1 and callable(args[0]):
            return args[0]
        return wrapper
    prange = range

@njit
def popcount(x: np.uint64) -> int:
    count = 0
    while x:
        x &= x - np.uint64(1)
        count += 1
    return count

@njit
def parity(string: np.uint64, idx1: int, idx2: int) -> int:
    """Returns the parity of permutations needed to bring fermions at idx1 and idx2 together."""
    if idx1 > idx2:
        idx1, idx2 = idx2, idx1
    # Count bits strictly between idx1 and idx2
    one = np.uint64(1)
    mask = ((one << np.uint64(idx2)) - one) ^ ((one << np.uint64(idx1 + 1)) - one)
    if idx1 == idx2:
        return 1
    return 1 if (popcount(string & mask) % 2 == 0) else -1

@njit
def parity_single(string: np.uint64, idx: int) -> int:
    mask = (np.uint64(1) << np.uint64(idx)) - np.uint64(1)
    return 1 if (popcount(string & mask) % 2 == 0) else -1

@njit
def get_bit_positions(x: np.uint64, out: np.ndarray) -> int:
    count = 0
    idx = 0
    while x:
        if x & 1:
            out[count] = idx
            count += 1
        x >>= 1
        idx += 1
    return count

@njit(parallel=True)
def _build_H_matrix_numba(
    alpha_ints: np.ndarray,
    beta_ints: np.ndarray,
    norb: int,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float
) -> np.ndarray:
    K = len(alpha_ints)
    H = np.zeros((K, K), dtype=np.float64)
    
    # We preallocate temporary arrays for each thread if possible, but numba parallel 
    # doesn't easily allow per-thread allocation without explicit thread indices.
    # We will just do local array allocations in the loop, which Numba optimizes well.

    for i in prange(K):
        a_i = alpha_ints[i]
        b_i = beta_ints[i]
        
        # Diagonal element
        occ_a = np.zeros(norb, dtype=np.int32)
        occ_b = np.zeros(norb, dtype=np.int32)
        na = get_bit_positions(a_i, occ_a)
        nb = get_bit_positions(b_i, occ_b)
        
        e_diag = ecore
        for p_idx in range(na):
            p = occ_a[p_idx]
            e_diag += h1e[p, p]
            for q_idx in range(p_idx + 1, na):
                q = occ_a[q_idx]
                e_diag += eri[p, p, q, q] - eri[p, q, p, q]
        
        for p_idx in range(nb):
            p = occ_b[p_idx]
            e_diag += h1e[p, p]
            for q_idx in range(p_idx + 1, nb):
                q = occ_b[q_idx]
                e_diag += eri[p, p, q, q] - eri[p, q, p, q]
                
        for p_idx in range(na):
            p = occ_a[p_idx]
            for q_idx in range(nb):
                q = occ_b[q_idx]
                e_diag += eri[p, p, q, q]
                
        H[i, i] = e_diag
        
        # Off-diagonal elements
        for j in range(i + 1, K):
            a_j = alpha_ints[j]
            b_j = beta_ints[j]
            
            diff_a = a_i ^ a_j
            diff_b = b_i ^ b_j
            
            n_diff_a = popcount(diff_a)
            n_diff_b = popcount(diff_b)
            
            if n_diff_a + n_diff_b == 2:
                # Single excitation
                val = 0.0
                if n_diff_a == 2:
                    # Alpha single
                    a_holes = np.zeros(norb, dtype=np.int32)
                    get_bit_positions(diff_a, a_holes)
                    p, q = a_holes[0], a_holes[1]
                    # Ensure p is the one in a_i and q is in a_j
                    if (a_j & (np.uint64(1) << np.uint64(p))):
                        p, q = q, p
                    
                    phase = parity(a_i, p, q)
                    val = h1e[p, q]
                    for r_idx in range(na):
                        r = occ_a[r_idx]
                        if r != p:
                            val += eri[p, q, r, r] - eri[p, r, r, q]
                    for r_idx in range(nb):
                        r = occ_b[r_idx]
                        val += eri[p, q, r, r]
                    H[i, j] = val * phase
                    H[j, i] = val * phase
                    
                elif n_diff_b == 2:
                    # Beta single
                    b_holes = np.zeros(norb, dtype=np.int32)
                    get_bit_positions(diff_b, b_holes)
                    p, q = b_holes[0], b_holes[1]
                    if (b_j & (np.uint64(1) << np.uint64(p))):
                        p, q = q, p
                        
                    phase = parity(b_i, p, q)
                    val = h1e[p, q]
                    for r_idx in range(nb):
                        r = occ_b[r_idx]
                        if r != p:
                            val += eri[p, q, r, r] - eri[p, r, r, q]
                    for r_idx in range(na):
                        r = occ_a[r_idx]
                        val += eri[p, q, r, r]
                    H[i, j] = val * phase
                    H[j, i] = val * phase
                    
            elif n_diff_a + n_diff_b == 4:
                # Double excitation
                val = 0.0
                if n_diff_a == 4:
                    # Alpha double
                    a_holes = np.zeros(norb, dtype=np.int32)
                    get_bit_positions(diff_a, a_holes)
                    # Find which are in i and j
                    i_pos = []
                    j_pos = []
                    for h_idx in range(4):
                        h = a_holes[h_idx]
                        if (a_i & (np.uint64(1) << np.uint64(h))):
                            i_pos.append(h)
                        else:
                            j_pos.append(h)
                    p, r = i_pos[0], i_pos[1]
                    q, s = j_pos[0], j_pos[1]
                    
                    phase = parity(a_i, p, r) * parity(a_j, q, s)
                    val = eri[p, q, r, s] - eri[p, s, r, q]
                    H[i, j] = val * phase
                    H[j, i] = val * phase
                    
                elif n_diff_b == 4:
                    # Beta double
                    b_holes = np.zeros(norb, dtype=np.int32)
                    get_bit_positions(diff_b, b_holes)
                    i_pos = []
                    j_pos = []
                    for h_idx in range(4):
                        h = b_holes[h_idx]
                        if (b_i & (np.uint64(1) << np.uint64(h))):
                            i_pos.append(h)
                        else:
                            j_pos.append(h)
                    p, r = i_pos[0], i_pos[1]
                    q, s = j_pos[0], j_pos[1]
                    
                    phase = parity(b_i, p, r) * parity(b_j, q, s)
                    val = eri[p, q, r, s] - eri[p, s, r, q]
                    H[i, j] = val * phase
                    H[j, i] = val * phase
                    
                elif n_diff_a == 2 and n_diff_b == 2:
                    # Mixed double
                    a_holes = np.zeros(norb, dtype=np.int32)
                    get_bit_positions(diff_a, a_holes)
                    p, q = a_holes[0], a_holes[1]
                    if (a_j & (np.uint64(1) << np.uint64(p))):
                        p, q = q, p
                        
                    b_holes = np.zeros(norb, dtype=np.int32)
                    get_bit_positions(diff_b, b_holes)
                    r, s = b_holes[0], b_holes[1]
                    if (b_j & (np.uint64(1) << np.uint64(r))):
                        r, s = s, r
                        
                    phase = parity(a_i, p, q) * parity(b_i, r, s)
                    val = eri[p, q, r, s]
                    H[i, j] = val * phase
                    H[j, i] = val * phase

    return H

def _validate_common_sector(
    determinants: Sequence[Determinant],
    norb: int,
    nelec: tuple[int, int] | None,
) -> tuple[int, int] | None:
    """Validate that every determinant belongs to one common spin sector."""
    if not determinants:
        return nelec
    sector = nelec or (determinants[0].alpha.bit_count(), determinants[0].beta.bit_count())
    for determinant in determinants:
        determinant.validate(norb, sector)
    return sector


def build_hamiltonian_matrix(
    determinants: Sequence[Determinant],
    norb: int,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    nelec: tuple[int, int] | None = None,
) -> np.ndarray:
    """
    Builds the dense Hamiltonian matrix for the exact joint basis using Slater-Condon rules.
    """
    _validate_common_sector(determinants, norb, nelec)
    K = len(determinants)
    alpha_ints = np.array([d.alpha for d in determinants], dtype=np.uint64)
    beta_ints = np.array([d.beta for d in determinants], dtype=np.uint64)
    
    return _build_H_matrix_numba(alpha_ints, beta_ints, norb, h1e, eri, ecore)


def joint_hamiltonian_matvec(
    determinants: Sequence[Determinant],
    vector: np.ndarray,
    norb: int,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    nelec: tuple[int, int] | None = None,
) -> np.ndarray:
    """Apply the joint-determinant Hamiltonian without storing a KxK matrix.

    This deliberately uses the same Slater--Condon implementation as the
    small dense oracle, but evaluates one diagonal or connected pair at a
    time.  It is a correctness-first matrix-free path for Davidson/Lanczos;
    callers should use a compiled/chunked implementation for very large
    production spaces.
    """
    dets = list(determinants)
    x = np.asarray(vector, dtype=float)
    if x.ndim != 1 or x.shape[0] != len(dets):
        raise ValueError("vector length must equal the joint determinant count")
    if len(set(dets)) != len(dets):
        raise ValueError("duplicate determinants")
    _validate_common_sector(dets, norb, nelec)

    y = np.zeros_like(x, dtype=float)
    for i, determinant in enumerate(dets):
        y[i] += float(build_hamiltonian_matrix([determinant], norb, h1e, eri, ecore, nelec)[0, 0]) * x[i]
        for j in range(i + 1, len(dets)):
            other = dets[j]
            alpha_diff = (determinant.alpha ^ other.alpha).bit_count()
            beta_diff = (determinant.beta ^ other.beta).bit_count()
            if alpha_diff + beta_diff not in (2, 4):
                continue
            if alpha_diff not in (0, 2, 4) or beta_diff not in (0, 2, 4):
                continue
            if alpha_diff == 4 and beta_diff != 0:
                continue
            if beta_diff == 4 and alpha_diff != 0:
                continue
            hij = float(build_hamiltonian_matrix([determinant, other], norb, h1e, eri, ecore, nelec)[0, 1])
            y[i] += hij * x[j]
            y[j] += hij * x[i]
    return y
