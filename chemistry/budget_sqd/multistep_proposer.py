"""Residual-driven, bounded two-hop selected-CI proposal controls.

The multistep score is a frozen first-order external-amplitude propagation:

    rho[a] = sum(i in S) H[a,i] c[i]
    t[a]   = rho[a] / (E - H[a,a])                    for a in beam
    pi[b]  = sum(a in beam) H[b,a] t[a]
    rho2[b]= rho[b] + pi[b]
    score[b] = |rho2[b]|**2 / (H[b,b] - E)            (CIPSI/EN ranking)

EN intruders (H[b,b] - E <= denominator_tolerance) receive infinite
priority, matching ``chemistry.embedding.core_hamiltonian.en_importance``.
For propagation only, small denominators are clipped with their sign to keep
the first-order amplitudes finite. All path contributions are signed and
summed before ranking, so duplicate paths interfere rather than being counted
as independent absolute weights. Ties are broken by (alpha, beta) bitstrings.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from .determinants import Determinant
from .dynamic_sci import generate_candidate_partials, joint_matrix_element
from .external_residual import ExternalResidualResult, evaluate_external_residual


RANKING_RULE = "signed_residual_plus_beam_propagation_EN_v1"


@dataclass(frozen=True)
class SelectedCICandidate:
    """One novel determinant and the quantities used to rank it."""

    determinant: Determinant
    score: float
    direct_residual: float
    propagated_residual: float
    combined_residual: float
    diagonal_energy: float


@dataclass(frozen=True)
class SelectedCIProposal:
    """Exactly ``requested_count`` novel determinants and provenance stats."""

    method: str
    candidates: tuple[SelectedCICandidate, ...]
    requested_count: int
    direct_candidate_count: int
    propagated_candidate_count: int
    expanded_path_count: int
    beam: tuple[Determinant, ...]
    ranking_rule: str = RANKING_RULE

    @property
    def determinants(self) -> tuple[Determinant, ...]:
        return tuple(candidate.determinant for candidate in self.candidates)


@dataclass(frozen=True)
class _PreparedState:
    determinants: tuple[Determinant, ...]
    selected: frozenset[Determinant]
    coefficients: np.ndarray
    energy: float
    residual: ExternalResidualResult
    residual_map: dict[Determinant, float]
    norb: int


def _positive_int(name: str, value: int) -> int:
    if not isinstance(value, (int, np.integer)) or isinstance(value, (bool, np.bool_)) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return int(value)


def _prepare_state(
    determinants: Sequence[Determinant],
    coefficients: Sequence[float],
    energy: float,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    nelec: tuple[int, int],
    residual: ExternalResidualResult | None,
) -> _PreparedState:
    dets = tuple(determinants)
    coeffs = np.asarray(coefficients, dtype=np.float64)
    h = np.asarray(h1e)
    g = np.asarray(eri)
    if not dets:
        raise ValueError("selected determinant space cannot be empty")
    if len(set(dets)) != len(dets):
        raise ValueError("selected determinant space contains duplicates")
    if coeffs.shape != (len(dets),):
        raise ValueError("coefficient length must equal selected determinant count")
    if not np.all(np.isfinite(coeffs)):
        raise ValueError("coefficients must be finite")
    norm = float(np.linalg.norm(coeffs))
    if not np.isclose(norm, 1.0, rtol=0.0, atol=1e-8):
        raise ValueError("selected-state coefficients must be normalized")
    if not np.isfinite(float(energy)) or not np.isfinite(float(ecore)):
        raise ValueError("energy and ecore must be finite")
    if h.ndim != 2 or h.shape[0] != h.shape[1]:
        raise ValueError("h1e must be square")
    norb = int(h.shape[0])
    if g.shape != (norb, norb, norb, norb):
        raise ValueError("eri shape must be (norb, norb, norb, norb)")
    if not np.all(np.isfinite(h)) or not np.all(np.isfinite(g)):
        raise ValueError("integrals must be finite")
    for det in dets:
        det.validate(norb, nelec)

    selected = frozenset(dets)
    if residual is None:
        residual = evaluate_external_residual(
            dets, coeffs, float(energy), h, g, float(ecore), nelec
        )
    candidates = residual.candidate_determinants
    values = np.asarray(residual.candidate_couplings, dtype=np.float64)
    if len(candidates) != residual.external_candidate_count or values.shape != (len(candidates),):
        raise ValueError("external residual candidate/coupling arrays are inconsistent")
    if len(set(candidates)) != len(candidates):
        raise ValueError("external residual contains duplicate candidates")
    if any(det in selected for det in candidates):
        raise ValueError("external residual candidates must be novel to the selected space")
    if not np.all(np.isfinite(values)):
        raise ValueError("external residual couplings must be finite")
    residual_map = {det: float(value) for det, value in zip(candidates, values) if value != 0.0}
    return _PreparedState(dets, selected, coeffs, float(energy), residual, residual_map, norb)


def _en_score(residual: float, diagonal: float, energy: float, tolerance: float) -> float:
    gap = float(diagonal) - energy
    if gap <= tolerance:
        return float("inf")
    return float(residual * residual / gap)


def _rank_candidates(
    direct: dict[Determinant, float],
    propagated: dict[Determinant, float],
    state: _PreparedState,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    requested_count: int,
    denominator_tolerance: float,
    method: str,
    beam: tuple[Determinant, ...],
    expanded_path_count: int,
) -> SelectedCIProposal:
    rows: list[SelectedCICandidate] = []
    for det in direct.keys() | propagated.keys():
        if det in state.selected:
            continue
        direct_value = direct.get(det, 0.0)
        propagated_value = propagated.get(det, 0.0)
        combined = direct_value + propagated_value
        if combined == 0.0:
            continue
        diagonal = joint_matrix_element(det, det, state.norb, h1e, eri, ecore)
        score = _en_score(combined, diagonal, state.energy, denominator_tolerance)
        rows.append(SelectedCICandidate(
            determinant=det,
            score=score,
            direct_residual=direct_value,
            propagated_residual=propagated_value,
            combined_residual=combined,
            diagonal_energy=diagonal,
        ))
    rows.sort(key=lambda item: (-item.score, item.determinant.alpha, item.determinant.beta))
    if len(rows) < requested_count:
        raise ValueError(
            f"requested exactly {requested_count} novel determinants, but only "
            f"{len(rows)} nonzero candidates were generated"
        )
    return SelectedCIProposal(
        method=method,
        candidates=tuple(rows[:requested_count]),
        requested_count=requested_count,
        direct_candidate_count=len(direct),
        propagated_candidate_count=len(propagated),
        expanded_path_count=expanded_path_count,
        beam=beam,
    )


def propose_residual_cipsi(
    determinants: Sequence[Determinant],
    coefficients: Sequence[float],
    energy: float,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    nelec: tuple[int, int],
    *,
    budget: int,
    denominator_tolerance: float = 1e-8,
    residual: ExternalResidualResult | None = None,
) -> SelectedCIProposal:
    """Return exactly ``budget`` direct residual/CIPSI candidates.

    ``residual`` may be supplied when the exact external residual for this
    same normalized state and Hamiltonian has already been evaluated.
    """
    budget = _positive_int("budget", budget)
    if not np.isfinite(denominator_tolerance) or denominator_tolerance <= 0:
        raise ValueError("denominator_tolerance must be finite and positive")
    state = _prepare_state(determinants, coefficients, energy, h1e, eri, ecore, nelec, residual)
    return _rank_candidates(
        state.residual_map, {}, state, np.asarray(h1e), np.asarray(eri), float(ecore),
        budget, float(denominator_tolerance), "residual_cipsi", (), 0,
    )


def propose_residual_multistep(
    determinants: Sequence[Determinant],
    coefficients: Sequence[float],
    energy: float,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    nelec: tuple[int, int],
    *,
    budget: int,
    beam_size: int,
    denominator_tolerance: float = 1e-8,
    residual: ExternalResidualResult | None = None,
    workers: int = 1,
) -> SelectedCIProposal:
    """Return exactly ``budget`` residual-plus-bounded-two-hop candidates.

    First rank exact direct residual candidates by CIPSI EN importance and
    retain a fixed beam of ``beam_size`` intermediates. Estimate each beam
    determinant's first-order external amplitude as rho[a]/(E-H[a,a]), expand
    it through one additional Hamiltonian hop, and sum signed duplicate paths.
    For final ranking, add that propagated residual to the exact direct
    residual wherever both exist, then apply the same EN score and deterministic
    determinant-bitstring tie break as the direct residual/CIPSI baseline.

    The beam is fixed before path expansion. Thus the proposer does not use
    oracle identities, exact external-space eigenvectors, or post-hoc energies.
    A precomputed ``residual`` is accepted only as caller-asserted provenance
    for this exact state/Hamiltonian; its values are still structurally checked.
    """
    budget = _positive_int("budget", budget)
    beam_size = _positive_int("beam_size", beam_size)
    workers = _positive_int("workers", workers)
    if not np.isfinite(denominator_tolerance) or denominator_tolerance <= 0:
        raise ValueError("denominator_tolerance must be finite and positive")
    state = _prepare_state(determinants, coefficients, energy, h1e, eri, ecore, nelec, residual)
    h = np.asarray(h1e)
    g = np.asarray(eri)

    diagonal: dict[Determinant, float] = {}
    direct_scored: list[tuple[float, Determinant]] = []
    for det, value in state.residual_map.items():
        diagonal[det] = joint_matrix_element(det, det, state.norb, h, g, ecore)
        direct_scored.append((
            _en_score(value, diagonal[det], state.energy, denominator_tolerance), det
        ))
    direct_scored.sort(key=lambda row: (-row[0], row[1].alpha, row[1].beta))
    beam = tuple(det for _, det in direct_scored[:beam_size])
    if not beam:
        raise ValueError("the exact external residual produced no beam candidates")

    # The perturbative amplitude is c_a^(1) = rho_a / (E - H_aa).
    # Clip only near-zero denominators; retain their sign and their high EN rank.
    sources: list[tuple[int, Determinant, float]] = []
    for index, det in enumerate(beam):
        denominator = state.energy - diagonal[det]
        if abs(denominator) < denominator_tolerance:
            denominator = -denominator_tolerance if denominator <= 0.0 else denominator_tolerance
        amplitude = state.residual_map[det] / denominator
        sources.append((index, det, float(amplitude)))

    propagated_partials, stats = generate_candidate_partials(
        sources, state.norb, h, g, float(ecore), workers=workers, current=set(state.selected)
    )
    propagated = {
        det: float(partial[1])
        for det, partial in propagated_partials.items()
        if partial[1] != 0.0 and det not in state.selected
    }
    return _rank_candidates(
        state.residual_map, propagated, state, h, g, float(ecore), budget,
        float(denominator_tolerance), "residual_multistep", beam,
        int(stats["coupling_evaluations"]),
    )
