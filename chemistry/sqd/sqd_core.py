"""SQD core: sample-based quantum diagonalization post-processing.

The reusable, hardware-agnostic heart of the method. Given a set of electron
configurations (bitstrings sampled in the computational basis — from the Helios
emulator/hardware, or, for local validation, from a classical sampler), build the
Hamiltonian in the spanned determinant subspace and diagonalize it. The lowest
eigenvalue is the SQD energy, a variational upper bound that improves as the
sampled subspace grows toward the full CI space.

Uses pyscf's selected-CI fixed-space diagonalization for the subspace solve.
"""
from __future__ import annotations
import numpy as np
from pyscf import fci
from pyscf.fci import selected_ci, cistring
from qiskit_addon_sqd.fermion import solve_fermion


def bitstrings_to_ci_strs(samples, norb, order="alpha_then_beta"):
    """Convert measured basis-state bitstrings -> unique (strsa, strsb) determinants.

    Each sample is a length-2*norb 0/1 array. Convention `alpha_then_beta`: the
    first `norb` bits are alpha spin-orbital occupations, the next `norb` beta.
    Returns sorted unique alpha and beta occupation integers (pyscf determinant
    string format: bit i set == orbital i occupied). Determinants that violate the
    target electron/spin count should be filtered by the caller.
    """
    samples = np.asarray(samples, dtype=int)
    strsa, strsb = [], []
    for s in samples:
        if order == "alpha_then_beta":
            a, b = s[:norb], s[norb:]
        else:  # interleaved: orbital i -> bits 2i (alpha), 2i+1 (beta)
            a, b = s[0::2], s[1::2]
        ia = int("".join(map(str, a[::-1])), 2) if a.any() else 0
        ib = int("".join(map(str, b[::-1])), 2) if b.any() else 0
        strsa.append(ia)
        strsb.append(ib)
    return np.array(strsa), np.array(strsb)


def filter_by_particle_number(strsa, strsb, nelec):
    """Keep only determinants with the correct (n_alpha, n_beta) electron count."""
    na, nb = nelec
    keep = [(a, b) for a, b in zip(strsa, strsb)
            if bin(a).count("1") == na and bin(b).count("1") == nb]
    if not keep:
        return np.array([], dtype=int), np.array([], dtype=int)
    a, b = zip(*keep)
    return np.array(a), np.array(b)


def sqd_energy(h1e, eri, norb, nelec, strsa, strsb, ecore=0.0, return_civec=False):
    """Diagonalize H in the subspace spanned by the given determinants.

    strsa/strsb: 1-D arrays of alpha/beta occupation-string integers (need not be a
    product space; the routine forms the union of unique strings per spin, which is
    the standard SQD subspace). Returns the SQD energy (incl. ecore).
    """
    na, nb = nelec
    # unique determinant strings per spin sector (SQD uses the product of the
    # unique alpha and unique beta strings that appeared in the samples)
    ua = np.unique(strsa)
    ub = np.unique(strsb)
    if len(ua) == 0 or len(ub) == 0:
        raise ValueError("no valid determinants in the sampled subspace")
    ci_strs = (ua, ub)
    myci = selected_ci.SelectedCI()
    e, civec = selected_ci.kernel_fixed_space(
        myci, h1e, eri, norb, (na, nb), ci_strs, ecore=ecore, verbose=0
    )
    e = float(np.ravel(e)[0]) if np.ndim(e) else float(e)
    if return_civec:
        return e, civec, (len(ua), len(ub))
    return e


def qiskit_sqd_energy(h1e, eri, norb, nelec, strsa, strsb, ecore=0.0):
    """Diagonalize the Cartesian alpha/beta SQD subspace with Qiskit's solver.

    The input arrays may contain paired samples, but SQD forms the product of
    their unique alpha and beta strings.  This is the same convention used by
    ``qiskit-addon-sqd`` recovery and must be reflected in resource accounting.
    """
    strsa = np.asarray(strsa, dtype=np.int64)
    strsb = np.asarray(strsb, dtype=np.int64)
    if len(strsa) == 0 or len(strsb) == 0:
        raise ValueError("alpha and beta determinant sets must be nonempty")
    energy, _, _, _ = solve_fermion(
        (np.unique(strsa), np.unique(strsb)),
        h1e,
        eri,
        open_shell=True,
        spin_sq=0.0,
    )
    return float(energy + ecore)


def hf_determinant(norb, nelec):
    """Aufbau (Hartree-Fock) determinant strings for seeding a subspace."""
    na, nb = nelec
    a = int("1" * na, 2) if na else 0
    b = int("1" * nb, 2) if nb else 0
    return np.array([a]), np.array([b])
