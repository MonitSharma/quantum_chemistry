"""Basis-safe integral transformations for N2 reduced-space experiments.

The tracker FCIDUMP stores spatial-orbital integrals in chemist notation.  A
block2 1-RDM, however, is expressed in the *DMRG site order*.  Consequently a
natural-orbital matrix obtained from a reordered DMRG calculation cannot be
applied directly to the FCIDUMP: the recorded site permutation must first be
composed with the natural-orbital coefficients.

This module keeps that convention explicit and writes no scientific claims.  It
contains only deterministic transformations and frozen-core contractions.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Iterable

import numpy as np


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_orbital_rotation(coefficients: np.ndarray, atol: float = 1e-9) -> None:
    """Require a square real/complex unitary orbital coefficient matrix."""
    coefficients = np.asarray(coefficients)
    if coefficients.ndim != 2 or coefficients.shape[0] != coefficients.shape[1]:
        raise ValueError("Orbital coefficients must be a square matrix")
    identity = np.eye(coefficients.shape[0], dtype=coefficients.dtype)
    residual = np.linalg.norm(coefficients.conj().T @ coefficients - identity)
    if residual > atol * max(1, coefficients.shape[0]):
        raise ValueError(f"Orbital coefficients are not unitary (residual={residual:.3e})")


def compose_dmrg_ordering(
    natural_orbitals_in_site_order: np.ndarray,
    ordering_indices: Iterable[int] | None,
) -> np.ndarray:
    """Map DMRG-site natural orbitals back to the original FCIDUMP basis.

    ``ordering_indices[j]`` is the original FCIDUMP orbital placed at DMRG site
    ``j``.  If ``C_site`` diagonalizes the site-ordered 1-RDM, the coefficient
    matrix applicable to original FCIDUMP integrals is ``P @ C_site`` with
    ``P[ordering_indices[j], j] = 1``.
    """
    coefficients = np.asarray(natural_orbitals_in_site_order)
    validate_orbital_rotation(coefficients)
    norb = coefficients.shape[0]
    if ordering_indices is None:
        return coefficients.copy()
    ordering = np.asarray(list(ordering_indices), dtype=int)
    if ordering.shape != (norb,) or not np.array_equal(np.sort(ordering), np.arange(norb)):
        raise ValueError("ordering_indices must be a permutation of all orbitals")
    mapped = np.empty_like(coefficients)
    mapped[ordering, :] = coefficients
    validate_orbital_rotation(mapped)
    return mapped


def rotate_spatial_integrals(
    h1: np.ndarray, eri: np.ndarray, coefficients: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Rotate one- and two-electron spatial integrals.

    ``eri[p,q,r,s]`` uses PySCF/FCIDUMP chemist notation ``(pq|rs)`` and columns
    of ``coefficients`` define the new orbitals in the old basis.
    """
    h1 = np.asarray(h1)
    eri = np.asarray(eri)
    coefficients = np.asarray(coefficients)
    validate_orbital_rotation(coefficients)
    norb = coefficients.shape[0]
    if h1.shape != (norb, norb) or eri.shape != (norb,) * 4:
        raise ValueError("Integral and orbital-coefficient dimensions do not match")
    h1_new = coefficients.conj().T @ h1 @ coefficients
    eri_new = np.einsum(
        "pa,qb,rc,sd,pqrs->abcd",
        coefficients.conj(),
        coefficients,
        coefficients.conj(),
        coefficients,
        eri,
        optimize=True,
    )
    return np.real_if_close(h1_new), np.real_if_close(eri_new)


def frozen_core_reduce(
    h1: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    core_indices: Iterable[int],
    active_indices: Iterable[int],
) -> tuple[np.ndarray, np.ndarray, float]:
    """Fold specified doubly occupied orbitals into an active Hamiltonian."""
    h1 = np.asarray(h1)
    eri = np.asarray(eri)
    core = np.asarray(list(core_indices), dtype=int)
    active = np.asarray(list(active_indices), dtype=int)
    norb = h1.shape[0]
    if h1.shape != (norb, norb) or eri.shape != (norb,) * 4:
        raise ValueError("Invalid integral shapes")
    if len(np.unique(np.concatenate((core, active)))) != len(core) + len(active):
        raise ValueError("Core and active orbital indices must be unique and disjoint")
    if np.any(core < 0) or np.any(active < 0) or np.any(core >= norb) or np.any(active >= norb):
        raise ValueError("Orbital index is outside the integral basis")

    e_eff = float(ecore)
    if core.size:
        e_eff += float(
            2.0 * np.einsum("ii->", h1[np.ix_(core, core)])
            + 2.0 * np.einsum("iijj->", eri[np.ix_(core, core, core, core)])
            - np.einsum("ijji->", eri[np.ix_(core, core, core, core)])
        )
    h1_eff = h1[np.ix_(active, active)].copy()
    if core.size:
        h1_eff += 2.0 * np.einsum(
            "pqii->pq", eri[np.ix_(active, active, core, core)]
        )
        h1_eff -= np.einsum(
            "piiq->pq", eri[np.ix_(active, core, core, active)]
        )
    eri_eff = np.ascontiguousarray(eri[np.ix_(active, active, active, active)])
    return np.real_if_close(h1_eff), np.real_if_close(eri_eff), e_eff


def frontier_partition(nelec: int, ncas: int, nelecas: int, norb: int) -> tuple[list[int], list[int]]:
    """Return occupied-core and frontier-active indices in occupation order."""
    if nelec < nelecas or (nelec - nelecas) % 2:
        raise ValueError("Frozen electrons must form doubly occupied spatial orbitals")
    ncore = (nelec - nelecas) // 2
    if ncore + ncas > norb:
        raise ValueError("Requested core plus active space exceeds available orbitals")
    return list(range(ncore)), list(range(ncore, ncore + ncas))
