from __future__ import annotations
from dataclasses import dataclass
import hashlib
import numpy as np
from typing import List, Set, Iterable, Tuple, Sequence

@dataclass(frozen=True)
class Determinant:
    """
    Canonical representation of a joint Slater determinant using integer bitstrings.
    Bit 0 represents spatial orbital 0. 
    """
    alpha: int
    beta: int
    
    def is_valid(self, n_alpha: int, n_beta: int) -> bool:
        """Validates that the determinant has the correct particle number."""
        return self.alpha.bit_count() == n_alpha and self.beta.bit_count() == n_beta

    def validate(self, norb: int, nelec: Tuple[int, int]) -> None:
        """Raise a useful error if this joint determinant is not in the sector."""
        if self.alpha < 0 or self.beta < 0:
            raise ValueError("occupation bitstrings must be non-negative")
        if self.alpha.bit_length() > norb or self.beta.bit_length() > norb:
            raise ValueError(f"occupation outside active space ({norb} orbitals)")
        if not self.is_valid(*nelec):
            raise ValueError(f"determinant is not in particle sector {nelec}: {self}")

    def excitation_rank(self, other: Determinant) -> int:
        """
        Computes the excitation rank relative to another determinant.
        Since each differing bit means one annihilation and one creation, 
        the rank is the number of differing bits divided by 2.
        """
        if self.alpha.bit_count() != other.alpha.bit_count() or self.beta.bit_count() != other.beta.bit_count():
            raise ValueError("excitation rank requires matching alpha and beta particle sectors")
        diff_alpha_bits = (self.alpha ^ other.alpha).bit_count()
        diff_beta_bits = (self.beta ^ other.beta).bit_count()
        if diff_alpha_bits % 2 or diff_beta_bits % 2:
            raise ValueError("occupation difference is not a valid particle-conserving excitation")
        diff_alpha = diff_alpha_bits // 2
        diff_beta = diff_beta_bits // 2
        return diff_alpha + diff_beta

    def to_bool_array(self, norb: int) -> np.ndarray:
        """Converts to a 1D boolean array of length 2*norb: [alpha_0..N, beta_0..N]"""
        if norb <= 0 or self.alpha < 0 or self.beta < 0:
            raise ValueError("norb must be positive and occupation bitstrings non-negative")
        if self.alpha.bit_length() > norb or self.beta.bit_length() > norb:
            raise ValueError("determinant does not fit in requested active space")
        # Convert integers to binary strings, reverse them (so index 0 is orbital 0), pad to norb
        a_str = bin(self.alpha)[2:].zfill(norb)[::-1]
        b_str = bin(self.beta)[2:].zfill(norb)[::-1]
        
        a_bool = np.array([char == '1' for char in a_str], dtype=bool)
        b_bool = np.array([char == '1' for char in b_str], dtype=bool)
        
        return np.concatenate([a_bool, b_bool])

    @staticmethod
    def from_bool_array(arr: np.ndarray) -> Determinant:
        """Converts from a 1D boolean array of length 2*norb: [alpha, beta]"""
        arr = np.asarray(arr, dtype=bool)
        if arr.ndim != 1 or len(arr) == 0 or len(arr) % 2:
            raise ValueError("Boolean determinant array must be a non-empty 1D even-length array")
        norb = len(arr) // 2
        a_bool = arr[:norb]
        b_bool = arr[norb:]
        
        # Convert boolean array to integer (little-endian: index 0 is least significant bit)
        alpha = int("".join('1' if b else '0' for b in a_bool[::-1]), 2)
        beta = int("".join('1' if b else '0' for b in b_bool[::-1]), 2)
        return Determinant(alpha=alpha, beta=beta)
        
    def to_sqd_convention(self, norb: int) -> np.ndarray:
        """
        Converts to the qiskit-addon-sqd convention.
        qiskit-addon-sqd expects a boolean row of [beta_{norb-1..0} | alpha_{norb-1..0}]
        """
        if norb <= 0 or self.alpha < 0 or self.beta < 0:
            raise ValueError("norb must be positive and occupation bitstrings non-negative")
        if self.alpha.bit_length() > norb or self.beta.bit_length() > norb:
            raise ValueError("determinant does not fit in requested active space")
        a_str = bin(self.alpha)[2:].zfill(norb) # already big-endian (norb-1 .. 0)
        b_str = bin(self.beta)[2:].zfill(norb)
        
        # Combine beta then alpha
        combined = b_str + a_str
        return np.array([char == '1' for char in combined], dtype=bool)
        
    @staticmethod
    def from_sqd_convention(arr: np.ndarray) -> Determinant:
        """Converts from the qiskit-addon-sqd convention."""
        arr = np.asarray(arr, dtype=bool)
        if arr.ndim != 1 or len(arr) == 0 or len(arr) % 2:
            raise ValueError("SQD determinant array must be a non-empty 1D even-length array")
        norb = len(arr) // 2
        # SQD format: [beta_{norb-1..0} | alpha_{norb-1..0}]
        b_bool = arr[:norb]
        a_bool = arr[norb:]
        
        # These are already big-endian binary strings
        beta = int("".join('1' if b else '0' for b in b_bool), 2)
        alpha = int("".join('1' if b else '0' for b in a_bool), 2)
        return Determinant(alpha=alpha, beta=beta)
        
    def to_occ_list(self, norb: int) -> Tuple[List[int], List[int]]:
        """Returns lists of occupied spatial orbital indices for alpha and beta."""
        a_occ = [i for i in range(norb) if (self.alpha & (1 << i))]
        b_occ = [i for i in range(norb) if (self.beta & (1 << i))]
        return a_occ, b_occ
        
    @staticmethod
    def from_occ_list(a_occ: List[int], b_occ: List[int]) -> Determinant:
        """Creates a Determinant from lists of occupied spatial orbital indices."""
        for label, occupations in (("alpha", a_occ), ("beta", b_occ)):
            if len(set(occupations)) != len(occupations):
                raise ValueError(f"duplicate {label} occupation index")
            if any(not isinstance(i, (int, np.integer)) or isinstance(i, (bool, np.bool_)) or i < 0 for i in occupations):
                raise ValueError(f"{label} occupations must be non-negative integer indices")
        alpha = sum(1 << i for i in a_occ)
        beta = sum(1 << i for i in b_occ)
        return Determinant(alpha=alpha, beta=beta)

def canonical_sort(determinants: Iterable[Determinant]) -> List[Determinant]:
    """Sorts determinants lexicographically by alpha integer, then beta integer."""
    return sorted(list(determinants), key=lambda d: (d.alpha, d.beta))

def deduplicate(determinants: Iterable[Determinant]) -> List[Determinant]:
    """Returns a unique, canonically sorted list of determinants."""
    return canonical_sort(set(determinants))

def hash_determinant_set(determinants: Iterable[Determinant]) -> str:
    """Generates a stable SHA-256 hash for a set of determinants."""
    canon = canonical_sort(set(determinants))
    hasher = hashlib.sha256(b"budget-sqd/joint-determinants/v1\0")
    for d in canon:
        for value in (d.alpha, d.beta):
            raw = value.to_bytes(max(1, (value.bit_length() + 7) // 8), 'little')
            hasher.update(len(raw).to_bytes(4, 'little'))
            hasher.update(raw)
    return hasher.hexdigest()

def get_hf_determinant(n_alpha: int, n_beta: int) -> Determinant:
    """Returns the Aufbau Hartree-Fock determinant (lowest indices occupied)."""
    alpha = (1 << n_alpha) - 1
    beta = (1 << n_beta) - 1
    return Determinant(alpha=alpha, beta=beta)
