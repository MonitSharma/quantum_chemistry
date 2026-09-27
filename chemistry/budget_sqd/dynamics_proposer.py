"""Classical exact/Krylov controls for the 2Fe--2S dynamics proposal study.

The full (30e,20o) fixed-spin determinant sector is far too large to build.
Propagation is therefore exact *inside an explicitly supplied joint-
determinant subspace*, with no circuit or Trotter approximation.  The basis
must be fixed and recorded before comparing arms; all determinants are
validated to have the same ``(n_alpha, n_beta)`` sector.

The five arms are:

* A: direct external residual plus a bounded second Hamiltonian hop;
* B: an incoherent determinant ensemble (the dephased initial CI density);
* C: coherent packets of ``packet_size`` CI references;
* D: the static ``|c_i|^2`` joint-determinant distribution;
* E: coherent propagation with independently sampled determinant-basis phase
  kicks between equal time slices.  Averaging trajectories estimates the
  completely-dephased channel after each slice, and is deterministic for a
  fixed seed and trajectory count.

Arms B, C, and E return exact state-vector/Krylov distributions for the
specified projected Hamiltonian, apart from the explicit Monte Carlo average
in E.  B is the exact incoherent density-matrix mixture for its computed
probabilities.  These functions deliberately do not load a Hamiltonian,
checkpoint, or choose a propagation subspace: the caller must supply the
same canonical integrals, K_C state, and fixed propagation basis to every arm.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import expm_multiply

from .determinants import Determinant
from .dynamic_sci import (
    build_sparse_hamiltonian,
    generate_candidate_partials,
    joint_matrix_element,
)
from .external_residual import evaluate_external_residual


@dataclass(frozen=True)
class ProbabilityDistribution:
    """Normalized determinant probabilities in a deterministic basis order."""

    determinants: tuple[Determinant, ...]
    probabilities: np.ndarray
    arm: str
    metadata: dict

    def __post_init__(self) -> None:
        p = np.asarray(self.probabilities, dtype=float)
        if p.shape != (len(self.determinants),):
            raise ValueError("probability vector and determinant list have different sizes")
        if not np.all(np.isfinite(p)) or np.any(p < -1e-13):
            raise ValueError("probabilities must be finite and non-negative")
        if len(set(self.determinants)) != len(self.determinants):
            raise ValueError("distribution basis contains duplicate determinants")
        if not np.isclose(float(p.sum()), 1.0, atol=1e-10, rtol=0):
            raise ValueError("probabilities must sum to one")

    def ranked(self, *, exclude: Iterable[Determinant] = ()) -> list[tuple[Determinant, float]]:
        """Return determinant/probability pairs in stable descending order."""
        excluded = set(exclude)
        indices = [i for i, det in enumerate(self.determinants) if det not in excluded]
        indices.sort(key=lambda i: (-float(self.probabilities[i]),
                                    self.determinants[i].alpha,
                                    self.determinants[i].beta))
        return [(self.determinants[i], float(self.probabilities[i])) for i in indices]

    def sample_counts(self, shots: int, *, seed: int) -> dict[Determinant, int]:
        """Draw reproducible with-replacement samples from the exact distribution."""
        if not isinstance(shots, int) or shots < 1:
            raise ValueError("shots must be a positive integer")
        rng = np.random.default_rng(seed)
        draws = rng.choice(len(self.determinants), size=shots, replace=True,
                           p=np.asarray(self.probabilities, dtype=float))
        counts: dict[Determinant, int] = {}
        for index in draws:
            det = self.determinants[int(index)]
            counts[det] = counts.get(det, 0) + 1
        return counts


@dataclass(frozen=True)
class ClassicalTwoHopResult:
    determinants: tuple[Determinant, ...]
    scores: np.ndarray
    direct_residual_norm: float
    beam_size: int
    candidate_count: int
    ranking_rule: str = "signed_direct_plus_beam_first_order_amplitude_EN_v1"


def _checked_state(
    core_determinants: Sequence[Determinant],
    coefficients: Sequence[float],
    norb: int,
    nelec: tuple[int, int],
) -> tuple[tuple[Determinant, ...], np.ndarray]:
    dets = tuple(core_determinants)
    coeff = np.asarray(coefficients, dtype=float)
    if not dets or len(set(dets)) != len(dets):
        raise ValueError("core determinants must be non-empty and unique")
    if coeff.shape != (len(dets),) or not np.all(np.isfinite(coeff)):
        raise ValueError("finite coefficient vector must match the core")
    norm = float(np.linalg.norm(coeff))
    if norm <= 0 or not np.isclose(norm, 1.0, atol=1e-8, rtol=0):
        raise ValueError("SCI coefficient vector must be normalized")
    for det in dets:
        det.validate(norb, nelec)
    return dets, coeff


def _diagonal(det: Determinant, norb: int, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> float:
    return float(joint_matrix_element(det, det, norb, h1e, eri, ecore))


def _diagonal_values(
    determinants: Sequence[Determinant],
    norb: int,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    *,
    chunk_size: int = 50_000,
) -> np.ndarray:
    """Vectorized diagonal energies, chunked to bound memory on large pools."""
    dets = tuple(determinants)
    if not dets:
        return np.empty(0, dtype=float)
    orbitals = np.arange(norb, dtype=np.uint64)
    one = np.diag(np.asarray(h1e, dtype=float))
    same = np.zeros((norb, norb), dtype=float)
    cross = np.empty((norb, norb), dtype=float)
    for p in range(norb):
        for q in range(norb):
            cross[p, q] = float(eri[p, p, q, q])
            if p < q:
                value = float(eri[p, p, q, q] - eri[p, q, p, q]) * 0.5
                same[p, q] = value
                same[q, p] = value
    out = np.empty(len(dets), dtype=float)
    for start in range(0, len(dets), chunk_size):
        stop = min(len(dets), start + chunk_size)
        alpha = np.fromiter((d.alpha for d in dets[start:stop]), dtype=np.uint64, count=stop-start)
        beta = np.fromiter((d.beta for d in dets[start:stop]), dtype=np.uint64, count=stop-start)
        occ_a = ((alpha[:, None] >> orbitals[None, :]) & 1).astype(float)
        occ_b = ((beta[:, None] >> orbitals[None, :]) & 1).astype(float)
        values = float(ecore) + (occ_a + occ_b) @ one
        values += np.einsum("bi,ij,bj->b", occ_a, same, occ_a, optimize=True)
        values += np.einsum("bi,ij,bj->b", occ_b, same, occ_b, optimize=True)
        values += np.einsum("bi,ij,bj->b", occ_a, cross, occ_b, optimize=True)
        out[start:stop] = values
    return out


def _rank_by_en(
    residuals: dict[Determinant, float],
    energy: float,
    norb: int,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    denominator_floor: float,
) -> tuple[list[Determinant], np.ndarray]:
    dets = list(residuals)
    diagonals = _diagonal_values(dets, norb, h1e, eri, ecore)
    rho = np.fromiter((float(residuals[d]) for d in dets), dtype=float, count=len(dets))
    gaps = diagonals - float(energy)
    scores = np.full(len(dets), np.inf, dtype=float)
    regular = gaps > denominator_floor
    scores[regular] = rho[regular] ** 2 / gaps[regular]
    alpha = np.fromiter((d.alpha for d in dets), dtype=np.int64, count=len(dets))
    beta = np.fromiter((d.beta for d in dets), dtype=np.int64, count=len(dets))
    order = np.lexsort((beta, alpha, -scores))
    return [dets[int(i)] for i in order], scores[order]


def _en_score(residual: float, diagonal: float, energy: float, denominator_floor: float) -> float:
    gap = float(diagonal - energy)
    if gap <= denominator_floor:
        return float("inf")
    return float(residual * residual / gap)


def propose_residual_two_hop(
    core_determinants: Sequence[Determinant],
    coefficients: Sequence[float],
    energy: float,
    norb: int,
    nelec: tuple[int, int],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    *,
    budget: int,
    beam_size: int,
    denominator_floor: float = 1e-8,
) -> ClassicalTwoHopResult:
    """Strong deterministic residual-plus-two-hop proposal baseline.

    Exact signed external residuals are computed from the supplied K_C state.
    The M beam members with highest direct EN score get first-order amplitudes
    ``r_a/(E-H_aa)``.  A second exact Hamiltonian expansion aggregates signed
    duplicate paths.  Final candidates rank on the square of direct residual
    plus propagated amplitude, divided by the positive EN denominator.  Ties
    use determinant bit patterns.  Returns exactly ``budget`` novel items.
    """
    if not isinstance(budget, int) or budget < 1:
        raise ValueError("budget must be a positive integer")
    if not isinstance(beam_size, int) or beam_size < 1:
        raise ValueError("beam_size must be a positive integer")
    if not np.isfinite(energy) or not np.isfinite(denominator_floor) or denominator_floor <= 0:
        raise ValueError("energy must be finite and denominator_floor positive")
    core, coeff = _checked_state(core_determinants, coefficients, norb, nelec)
    residual = evaluate_external_residual(core, coeff, energy, h1e, eri, ecore, nelec)
    core_set = set(core)
    rho = dict(zip(residual.candidate_determinants,
                   map(float, residual.candidate_couplings)))
    direct_order, _direct_scores = _rank_by_en(
        rho, energy, norb, h1e, eri, ecore, denominator_floor
    )
    beam = direct_order[:beam_size]
    sources = []
    for i, det in enumerate(beam):
        gap = energy - _diagonal(det, norb, h1e, eri, ecore)
        if abs(gap) < denominator_floor:
            gap = -denominator_floor if gap <= 0 else denominator_floor
        amp = rho[det] / gap
        if amp != 0.0:
            sources.append((i, det, amp))
    propagated, _stats = generate_candidate_partials(
        sources, norb, h1e, eri, ecore, workers=1, current=core_set
    )
    combined: dict[Determinant, float] = dict(rho)
    for det, (_largest_path, signed_sum) in propagated.items():
        combined[det] = combined.get(det, 0.0) + float(signed_sum)
    ranked, ranked_scores = _rank_by_en(
        combined, energy, norb, h1e, eri, ecore, denominator_floor
    )
    if len(ranked) < budget:
        raise ValueError(f"two-hop proposal pool has {len(ranked)} items; {budget} requested")
    chosen = ranked[:budget]
    scores = np.asarray(ranked_scores[:budget], dtype=float)
    return ClassicalTwoHopResult(tuple(chosen), scores, residual.external_residual_norm,
                                 min(beam_size, len(direct_order)), len(combined))


def build_projected_hamiltonian(
    determinants: Sequence[Determinant],
    norb: int,
    nelec: tuple[int, int],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
) -> tuple[tuple[Determinant, ...], csr_matrix]:
    """Build the connected Hamiltonian projected into one fixed N_alpha/N_beta sector."""
    dets = tuple(determinants)
    if not dets or len(set(dets)) != len(dets):
        raise ValueError("propagation basis must be non-empty and unique")
    for det in dets:
        det.validate(norb, nelec)
    matrix, _ = build_sparse_hamiltonian(dets, norb, h1e, eri, ecore, nelec)
    return dets, matrix


def _unitary_at_times(matrix: csr_matrix, vector: np.ndarray, times: Sequence[float]) -> list[np.ndarray]:
    """Krylov-propagate a state to requested real times under exp(-i H t)."""
    out = []
    for t in times:
        if not np.isfinite(float(t)) or float(t) < 0:
            raise ValueError("times must be finite and non-negative")
        if float(t) == 0:
            state = np.asarray(vector, dtype=np.complex128).copy()
        else:
            state = expm_multiply((-1j * float(t)) * matrix, np.asarray(vector, dtype=np.complex128))
        norm = float(np.linalg.norm(state))
        if not np.isfinite(norm) or norm == 0:
            raise RuntimeError("Krylov propagation produced a non-finite or zero state")
        out.append(state / norm)
    return out


def _remove_global_phase_shift(matrix: csr_matrix) -> tuple[csr_matrix, float]:
    """Subtract the mean diagonal from H; this changes only global phase."""
    shift = float(np.asarray(matrix.diagonal(), dtype=float).mean())
    centered = matrix.copy().tocsr()
    centered.setdiag(centered.diagonal() - shift)
    centered.eliminate_zeros()
    return centered, shift


def _validated_times(times: Sequence[float]) -> tuple[float, ...]:
    values = tuple(float(t) for t in times)
    if not values or any(not np.isfinite(t) or t < 0 for t in values):
        raise ValueError("times must be a non-empty sequence of finite non-negative values")
    return values


def coherent_packet_dynamics(
    core_determinants: Sequence[Determinant],
    coefficients: Sequence[float],
    propagation_determinants: Sequence[Determinant],
    matrix: csr_matrix,
    times: Sequence[float],
    *,
    packet_size: int = 8,
) -> ProbabilityDistribution:
    """Average coherent evolution over small, norm-weighted CI-reference packets."""
    if not isinstance(packet_size, int) or packet_size < 1:
        raise ValueError("packet_size must be positive")
    core = tuple(core_determinants)
    times = _validated_times(times)
    coeff = np.asarray(coefficients, dtype=float)
    basis = tuple(propagation_determinants)
    if coeff.shape != (len(core),) or not np.all(np.isfinite(coeff)):
        raise ValueError("coefficients must match core determinant count")
    if len(set(basis)) != len(basis) or matrix.shape != (len(basis), len(basis)):
        raise ValueError("propagation basis and Hamiltonian dimensions do not match")
    index = {det: i for i, det in enumerate(basis)}
    if any(det not in index for det in core):
        raise ValueError("propagation basis must contain every core determinant")
    # Stable descending-weight order; signed coefficients retain CI phase.
    ordered = sorted(range(len(core)), key=lambda i: (-abs(coeff[i]) ** 2,
                                                       core[i].alpha, core[i].beta))
    accum = np.zeros(len(basis), dtype=float)
    core_weight = float(np.dot(coeff, coeff))
    if core_weight <= 0:
        raise ValueError("core state must have positive norm")
    propagation_matrix, energy_shift = _remove_global_phase_shift(matrix)
    for start in range(0, len(ordered), packet_size):
        group = ordered[start:start + packet_size]
        packet = np.zeros(len(basis), dtype=np.complex128)
        for i in group:
            packet[index[core[i]]] = coeff[i]
        weight = float(np.vdot(packet, packet).real / core_weight)
        if weight == 0:
            continue
        packet /= np.sqrt(np.vdot(packet, packet).real)
        evolved = _unitary_at_times(propagation_matrix, packet, times)
        accum += weight * np.mean([np.abs(psi) ** 2 for psi in evolved], axis=0)
    accum /= accum.sum()
    return ProbabilityDistribution(basis, accum, "C_coherent_packets",
                                  {"packet_size": packet_size, "times": list(map(float, times)),
                                   "global_phase_energy_shift_Eh": energy_shift})


def determinant_ensemble_dynamics(
    core_determinants: Sequence[Determinant],
    coefficients: Sequence[float],
    propagation_determinants: Sequence[Determinant],
    matrix: csr_matrix,
    times: Sequence[float],
    *,
    chunk_size: int = 32,
) -> ProbabilityDistribution:
    """Propagate the incoherent mixture sum_i |c_i|^2 |i><i|.

    This is exactly the ensemble probability (up to floating-point Krylov
    error), evaluated in chunks to bound temporary dense state storage.
    """
    core = tuple(core_determinants)
    times = _validated_times(times)
    coeff = np.asarray(coefficients, dtype=float)
    basis = tuple(propagation_determinants)
    if coeff.shape != (len(core),) or not np.all(np.isfinite(coeff)):
        raise ValueError("coefficients must match core determinant count")
    if not isinstance(chunk_size, int) or chunk_size < 1:
        raise ValueError("chunk_size must be positive")
    if len(set(basis)) != len(basis) or matrix.shape != (len(basis), len(basis)):
        raise ValueError("propagation basis and Hamiltonian dimensions do not match")
    index = {det: i for i, det in enumerate(basis)}
    if any(det not in index for det in core):
        raise ValueError("propagation basis must contain every core determinant")
    weight_sum = float(np.dot(coeff, coeff))
    if weight_sum <= 0:
        raise ValueError("core state must have positive norm")
    probabilities = np.zeros(len(basis), dtype=float)
    weights = np.abs(coeff) ** 2 / weight_sum
    propagation_matrix, energy_shift = _remove_global_phase_shift(matrix)
    for start in range(0, len(core), chunk_size):
        stop = min(len(core), start + chunk_size)
        rhs = np.zeros((len(basis), stop - start), dtype=np.complex128)
        for col, ci in enumerate(range(start, stop)):
            rhs[index[core[ci]], col] = 1.0
        for t in times:
            evolved = rhs if float(t) == 0 else expm_multiply((-1j * float(t)) * propagation_matrix, rhs)
            probabilities += np.sum(np.abs(evolved) ** 2 * weights[start:stop][None, :], axis=1) / len(times)
    probabilities /= probabilities.sum()
    return ProbabilityDistribution(basis, probabilities, "B_determinant_ensemble",
                                  {"times": list(map(float, times)), "chunk_size": chunk_size,
                                   "global_phase_energy_shift_Eh": energy_shift,
                                   "coherence": "initial determinant-basis density is diagonal"})


def static_joint_distribution(
    core_determinants: Sequence[Determinant], coefficients: Sequence[float]
) -> ProbabilityDistribution:
    """Correct static joint sampler: exact SCI joint probabilities |c_i|^2."""
    core = tuple(core_determinants)
    coeff = np.asarray(coefficients, dtype=float)
    if not core or coeff.shape != (len(core),) or not np.all(np.isfinite(coeff)):
        raise ValueError("finite coefficients must match a non-empty core")
    if len(set(core)) != len(core):
        raise ValueError("core determinants must be unique")
    probabilities = np.abs(coeff) ** 2
    if probabilities.sum() <= 0:
        raise ValueError("state must have positive norm")
    probabilities /= probabilities.sum()
    return ProbabilityDistribution(core, probabilities, "D_static_joint",
                                  {"probability_rule": "normalized |c_i|^2"})


def phase_scrambled_dynamics(
    core_determinants: Sequence[Determinant],
    coefficients: Sequence[float],
    propagation_determinants: Sequence[Determinant],
    matrix: csr_matrix,
    total_time: float,
    *,
    slices: int = 8,
    trajectories: int = 128,
    seed: int = 20260927,
) -> ProbabilityDistribution:
    """Monte Carlo unraveling of unitary propagation plus complete dephasing.

    Each trajectory begins with the same coherent SCI state.  It propagates
    for ``total_time / slices`` then receives independent uniform phases in
    the determinant basis.  Averaging trajectories estimates the result of
    inserting a complete determinant-basis dephasing channel between slices.
    """
    core = tuple(core_determinants)
    coeff = np.asarray(coefficients, dtype=float)
    basis = tuple(propagation_determinants)
    if coeff.shape != (len(core),) or not np.all(np.isfinite(coeff)):
        raise ValueError("coefficients must match core determinant count")
    if not np.isfinite(total_time) or total_time < 0:
        raise ValueError("total_time must be finite and non-negative")
    if not isinstance(slices, int) or slices < 1 or not isinstance(trajectories, int) or trajectories < 1:
        raise ValueError("slices and trajectories must be positive integers")
    if matrix.shape != (len(basis), len(basis)) or len(set(basis)) != len(basis):
        raise ValueError("propagation basis and Hamiltonian dimensions do not match")
    index = {det: i for i, det in enumerate(basis)}
    if any(det not in index for det in core):
        raise ValueError("propagation basis must contain every core determinant")
    norm = float(np.linalg.norm(coeff))
    if norm <= 0:
        raise ValueError("core state must have positive norm")
    state0 = np.zeros(len(basis), dtype=np.complex128)
    for det, coefficient in zip(core, coeff / norm):
        state0[index[det]] = coefficient
    rng = np.random.default_rng(seed)
    dt = float(total_time) / slices
    probabilities = np.zeros(len(basis), dtype=float)
    sum_squares = np.zeros(len(basis), dtype=float)
    propagation_matrix, energy_shift = _remove_global_phase_shift(matrix)
    propagator = (-1j * dt) * propagation_matrix
    for _ in range(trajectories):
        state = state0.copy()
        for _slice in range(slices):
            if dt:
                state = expm_multiply(propagator, state)
            phases = rng.uniform(0.0, 2.0 * np.pi, size=len(basis))
            state *= np.exp(1j * phases)
        trajectory_probabilities = np.abs(state) ** 2
        probabilities += trajectory_probabilities / trajectories
        sum_squares += trajectory_probabilities ** 2
    probabilities /= probabilities.sum()
    if trajectories > 1:
        variance = np.maximum(
            (sum_squares - trajectories * probabilities ** 2) / (trajectories - 1), 0.0
        )
        max_probability_stderr = float(np.sqrt(variance / trajectories).max())
    else:
        max_probability_stderr = None
    return ProbabilityDistribution(basis, probabilities, "E_phase_scrambled",
                                  {"total_time": float(total_time), "slices": slices,
                                   "trajectories": trajectories, "seed": seed,
                                   "global_phase_energy_shift_Eh": energy_shift,
                                   "max_probability_standard_error": max_probability_stderr,
                                   "dephasing_basis": "joint determinants"})


def run_dynamics_arms(
    core_determinants: Sequence[Determinant],
    coefficients: Sequence[float],
    energy: float,
    propagation_determinants: Sequence[Determinant],
    norb: int,
    nelec: tuple[int, int],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    *,
    times: Sequence[float],
    candidate_budget: int,
    classical_beam_size: int,
    packet_size: int = 8,
    dephasing_slices: int = 8,
    dephasing_trajectories: int = 128,
    seed: int = 20260927,
) -> dict[str, object]:
    """Run comparable A--E mathematical controls on one caller-frozen basis.

    ``len(core_determinants)==1000`` is enforced for the intended Stage 2
    experiment.  ``propagation_determinants`` must contain that core and the
    explicitly preselected external support.  This makes all propagation
    arms use the same projected H and avoids silently favoring an arm with a
    larger Krylov/configuration space.
    """
    if len(core_determinants) != 1000:
        raise ValueError("Stage 2 experiment requires exactly K_C=1000 core determinants")
    core, coeff = _checked_state(core_determinants, coefficients, norb, nelec)
    basis, matrix = build_projected_hamiltonian(
        propagation_determinants, norb, nelec, h1e, eri, ecore
    )
    if not set(core).issubset(basis):
        raise ValueError("propagation basis must include all 1000 core determinants")
    two_hop = propose_residual_two_hop(
        core, coeff, energy, norb, nelec, h1e, eri, ecore,
        budget=candidate_budget, beam_size=classical_beam_size,
    )
    return {
        "A_residual_two_hop": two_hop,
        "B_determinant_ensemble": determinant_ensemble_dynamics(
            core, coeff, basis, matrix, times
        ),
        "C_coherent_packets": coherent_packet_dynamics(
            core, coeff, basis, matrix, times, packet_size=packet_size
        ),
        "D_static_joint": static_joint_distribution(core, coeff),
        "E_phase_scrambled": _phase_scrambled_time_average(
            core, coeff, basis, matrix, times, slices=dephasing_slices,
            trajectories=dephasing_trajectories, seed=seed,
        ),
        "metadata": {
            "core_size": len(core), "core_determinant_hash": _determinant_hash(core),
            "propagation_basis_size": len(basis),
            "propagation_basis_hash": _determinant_hash(basis),
            "projected_hamiltonian_nnz": int(matrix.nnz), "times": list(map(float, times)),
            "candidate_budget": candidate_budget, "classical_beam_size": classical_beam_size,
            "energy_Eh": float(energy), "nelec": list(nelec),
            "evolution": "exact projected sparse H; scipy expm_multiply Krylov",
        },
    }


def _determinant_hash(determinants: Sequence[Determinant]) -> str:
    from .determinants import hash_determinant_set
    return hash_determinant_set(determinants)


def _phase_scrambled_time_average(
    core: Sequence[Determinant],
    coeff: Sequence[float],
    basis: Sequence[Determinant],
    matrix: csr_matrix,
    times: Sequence[float],
    *,
    slices: int,
    trajectories: int,
    seed: int,
) -> ProbabilityDistribution:
    """Average E over the same requested times as B and C."""
    times = _validated_times(times)
    distributions = [
        phase_scrambled_dynamics(
            core, coeff, basis, matrix, t, slices=slices,
            trajectories=trajectories, seed=seed + i,
        )
        for i, t in enumerate(times)
    ]
    probabilities = np.mean([d.probabilities for d in distributions], axis=0)
    probabilities /= probabilities.sum()
    time_average_stderr = None
    if all(d.metadata.get("max_probability_standard_error") is not None for d in distributions):
        time_average_stderr = float(np.sqrt(sum(
            d.metadata["max_probability_standard_error"] ** 2 for d in distributions
        )) / len(distributions))
    return ProbabilityDistribution(
        tuple(basis), probabilities, "E_phase_scrambled",
        {"times": list(times), "slices": slices, "trajectories_per_time": trajectories,
         "seed": seed, "dephasing_basis": "joint determinants",
         "max_probability_standard_error": time_average_stderr,
         "time_aggregation": "uniform mean, matched to B and C"},
    )
