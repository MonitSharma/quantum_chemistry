"""Full-CAS residual evaluation for a selected joint-determinant state.

The eigensolver residual of a projected selected-space Hamiltonian is not the
same as the residual of that state in the complete active space.  This module
enumerates only Hamiltonian-connected external determinants and accumulates
their coupling to the selected state, avoiding a scan of the full Hilbert
space.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from .determinants import Determinant
from .dynamic_sci import connected_determinants, joint_matrix_element


@dataclass(frozen=True)
class ExternalResidualResult:
    """External and complete-space residual diagnostics.

    ``projected_residual_norm`` is the eigensolver residual inside the
    selected space. ``external_residual_norm`` is the norm of the residual
    components on determinants outside that space. Their quadrature sum is
    ``full_residual_norm``.
    """

    projected_residual_norm: float
    external_residual_norm: float
    full_residual_norm: float
    external_candidate_count: int
    candidate_determinants: tuple[Determinant, ...]
    candidate_couplings: np.ndarray


def evaluate_external_residual(
    determinants: Sequence[Determinant],
    coefficients: Sequence[float],
    energy: float,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    nelec: tuple[int, int],
    projected_residual_norm: float = 0.0,
) -> ExternalResidualResult:
    """Evaluate the selected state's residual outside its selected space.

    For a normalized selected-space state ``c`` and selected determinant set
    ``S``, this computes

    ``r_a = sum_i H[a, i] * c_i`` for every ``a`` outside ``S`` that is
    connected to at least one selected determinant by the electronic
    Hamiltonian.  Since the Hamiltonian connects only singles and doubles,
    this is exact without enumerating all determinants in the CAS.

    The complete-space residual obeys

    ``||r_full||^2 = ||r_projected||^2 + sum_a |r_a|^2``.

    The returned external candidates are sorted by determinant bit pattern so
    callers can hash and compare them deterministically.
    """
    dets = list(determinants)
    coeffs = np.asarray(coefficients, dtype=float)
    if not dets:
        raise ValueError("selected determinant space cannot be empty")
    if coeffs.shape != (len(dets),):
        raise ValueError("coefficient length must equal selected determinant count")
    if len(set(dets)) != len(dets):
        raise ValueError("duplicate determinants")
    if not np.all(np.isfinite(coeffs)) or not np.isfinite(float(energy)):
        raise ValueError("energy and coefficients must be finite")
    if not np.isfinite(float(projected_residual_norm)) or projected_residual_norm < 0:
        raise ValueError("projected_residual_norm must be finite and non-negative")

    norb = int(h1e.shape[0])
    if h1e.shape != (norb, norb):
        raise ValueError("h1e must be square")
    for det in dets:
        det.validate(norb, nelec)

    selected = set(dets)
    couplings: dict[Determinant, float] = {}
    for det, coefficient in zip(dets, coeffs):
        if coefficient == 0.0:
            continue
        for target in connected_determinants(det, norb):
            if target in selected:
                continue
            value = joint_matrix_element(det, target, norb, h1e, eri, ecore)
            if value != 0.0:
                couplings[target] = couplings.get(target, 0.0) + float(value) * float(coefficient)

    ordered = tuple(sorted(couplings, key=lambda det: (det.alpha, det.beta)))
    values = np.asarray([couplings[det] for det in ordered], dtype=np.float64)
    external_norm = float(np.linalg.norm(values))
    projected_norm = float(projected_residual_norm)
    full_norm = float(np.hypot(projected_norm, external_norm))
    return ExternalResidualResult(
        projected_residual_norm=projected_norm,
        external_residual_norm=external_norm,
        full_residual_norm=full_norm,
        external_candidate_count=len(ordered),
        candidate_determinants=ordered,
        candidate_couplings=values,
    )
