"""Signed sparse wavefunctions with paired occupations; never allocate a Cartesian grid."""
from dataclasses import dataclass, field
from math import comb
import numpy as np


def validate_occupations(alpha, beta, norb, nelec):
    if not 1 <= norb <= 63:
        raise ValueError("paired signed words support 1..63 spatial orbitals")
    for strings, number in zip((alpha, beta), nelec):
        if strings.ndim != 1 or strings.dtype.kind not in "iu":
            raise ValueError("occupations must be one-dimensional integer arrays")
        if np.any(strings < 0) or np.any(strings >= 1 << norb):
            raise ValueError("occupation outside orbital range")
        # Check every entry, including entries beyond the old 4096-element prefix.
        if any(int(x).bit_count() != number for x in strings):
            raise ValueError("incorrect electron number")
    if alpha.shape != beta.shape:
        raise ValueError("alpha/beta lengths disagree")


@dataclass
class SparseTeacher:
    name: str
    lane: str
    norb: int
    nelec: tuple
    U: np.ndarray
    alpha: np.ndarray
    beta: np.ndarray
    coefficients: np.ndarray
    fcidump: str
    fcidump_sha256: str
    recorded: dict = field(default_factory=dict)
    manifest: dict = field(default_factory=dict)

    def __post_init__(self):
        validate_occupations(self.alpha, self.beta, self.norb, self.nelec)
        if self.coefficients.shape != self.alpha.shape or not np.isfinite(self.coefficients).all():
            raise ValueError("invalid sparse coefficients")
        order = np.lexsort((self.beta, self.alpha))
        self.alpha, self.beta = self.alpha[order], self.beta[order]
        self.coefficients = self.coefficients[order]
        if np.any((np.diff(self.alpha) == 0) & (np.diff(self.beta) == 0)):
            raise ValueError("duplicate sparse determinants")
        norm = float(np.linalg.norm(self.coefficients))
        if not np.isfinite(norm) or norm == 0:
            raise ValueError("wavefunction must have finite nonzero norm")
        self.recorded["source_norm"] = norm
        self.coefficients = self.coefficients / norm

    def determinants(self, tol=0.0):
        keep = np.abs(self.coefficients) > tol
        return self.alpha[keep], self.beta[keep], self.coefficients[keep]

    def top_determinants(self, k):
        if k < 1:
            raise ValueError("k must be positive")
        order = np.argsort(-np.abs(self.coefficients), kind="stable")[:k]
        return self.alpha[order], self.beta[order], self.coefficients[order]

    def probabilities(self):
        p = np.abs(self.coefficients) ** 2
        return p / p.sum()

    def sample(self, shots, seed=0):
        if int(shots) != shots or shots < 0:
            raise ValueError("shots must be a nonnegative integer")
        idx = np.random.default_rng(seed).choice(len(self.alpha), size=int(shots), p=self.probabilities())
        return self.alpha[idx], self.beta[idx]

    def coefficient(self, alpha, beta):
        """Lookup without a full-grid address table; absent determinants have coefficient zero."""
        lo, hi = np.searchsorted(self.alpha, alpha, side="left"), np.searchsorted(self.alpha, alpha, side="right")
        j = lo + np.searchsorted(self.beta[lo:hi], beta)
        return self.coefficients[j] if j < hi and self.beta[j] == beta else 0.0


def load_sparse_arrays(z, norb, nelec):
    if "alpha" in z.files and "beta" in z.files:
        return np.asarray(z["alpha"]), np.asarray(z["beta"]), np.asarray(z["x"])
    # Legacy retained vector adapter: unrank only the selected addresses.
    from pyscf.fci import cistring
    if norb > 63:
        raise ValueError("legacy index adapter supports at most 63 orbitals")
    idx = np.asarray(z["idx"])
    n_a, n_b = comb(norb, nelec[0]), comb(norb, nelec[1])
    if idx.dtype.kind not in "iu" or idx.ndim != 1 or np.any(idx < 0) or np.any(idx >= n_a * n_b):
        raise ValueError("invalid sparse grid indices")
    if np.any(np.diff(idx) <= 0):
        raise ValueError("sparse grid indices must be sorted and unique")
    return (cistring.addrs2str(norb, nelec[0], idx // n_b),
            cistring.addrs2str(norb, nelec[1], idx % n_b), np.asarray(z["x"]))
