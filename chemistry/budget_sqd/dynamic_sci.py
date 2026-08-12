"""Deterministic explicit-joint dynamic selected-CI utilities.

The B2 prefix curves were useful diagnostics but were not selected-CI
searches.  This module implements the B3 core loop: connected excitation
generation from the current variational space, coefficient-dependent scoring,
deterministic batch selection, and sparse variational diagonalization.
"""
from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, asdict
from typing import Iterable, Sequence

import numpy as np
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.linalg import eigsh

from .determinants import Determinant


def _parity(bits: int, left: int, right: int) -> float:
    if left > right:
        left, right = right, left
    between = ((1 << right) - 1) ^ ((1 << (left + 1)) - 1)
    return -1.0 if (bits & between).bit_count() % 2 else 1.0


def _occupied(bits: int, norb: int) -> list[int]:
    return [i for i in range(norb) if bits & (1 << i)]


def _diagonal(det: Determinant, norb: int, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> float:
    alpha = _occupied(det.alpha, norb)
    beta = _occupied(det.beta, norb)
    energy = float(ecore)
    for p in alpha + beta:
        energy += float(h1e[p, p])
    for occ in (alpha, beta):
        for p, q in itertools.combinations(occ, 2):
            energy += float(eri[p, p, q, q] - eri[p, q, p, q])
    for p in alpha:
        for q in beta:
            energy += float(eri[p, p, q, q])
    return energy


def joint_matrix_element(
    left: Determinant,
    right: Determinant,
    norb: int,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
) -> float:
    """Evaluate a joint determinant matrix element through double excitations."""
    if left == right:
        return _diagonal(left, norb, h1e, eri, ecore)
    # The real Hamiltonian is symmetric, but excitation phases are written
    # for one deterministic source/target orientation.  Canonicalizing the
    # pair makes both H(left,right) and H(right,left) use the same convention.
    if (left.alpha, left.beta) > (right.alpha, right.beta):
        left, right = right, left
    da = left.alpha ^ right.alpha
    db = left.beta ^ right.beta
    na = da.bit_count()
    nb = db.bit_count()
    if na + nb not in (2, 4):
        return 0.0
    if na == 2 and nb == 0:
        holes = [p for p in range(norb) if da & (1 << p) and left.alpha & (1 << p)]
        particles = [p for p in range(norb) if da & (1 << p) and right.alpha & (1 << p)]
        p, q = holes[0], particles[0]
        value = float(h1e[p, q])
        for r in _occupied(left.alpha, norb):
            if r != p:
                value += float(eri[p, q, r, r] - eri[p, r, r, q])
        for r in _occupied(left.beta, norb):
            value += float(eri[p, q, r, r])
        return _parity(left.alpha, p, q) * value
    if nb == 2 and na == 0:
        holes = [p for p in range(norb) if db & (1 << p) and left.beta & (1 << p)]
        particles = [p for p in range(norb) if db & (1 << p) and right.beta & (1 << p)]
        p, q = holes[0], particles[0]
        value = float(h1e[p, q])
        for r in _occupied(left.beta, norb):
            if r != p:
                value += float(eri[p, q, r, r] - eri[p, r, r, q])
        for r in _occupied(left.alpha, norb):
            value += float(eri[p, q, r, r])
        return _parity(left.beta, p, q) * value
    if na == 4 and nb == 0:
        holes = [p for p in range(norb) if da & (1 << p) and left.alpha & (1 << p)]
        particles = [p for p in range(norb) if da & (1 << p) and right.alpha & (1 << p)]
        p, r = holes
        q, s = particles
        return _parity(left.alpha, p, r) * _parity(right.alpha, q, s) * float(eri[p, q, r, s] - eri[p, s, r, q])
    if nb == 4 and na == 0:
        holes = [p for p in range(norb) if db & (1 << p) and left.beta & (1 << p)]
        particles = [p for p in range(norb) if db & (1 << p) and right.beta & (1 << p)]
        p, r = holes
        q, s = particles
        return _parity(left.beta, p, r) * _parity(right.beta, q, s) * float(eri[p, q, r, s] - eri[p, s, r, q])
    if na == 2 and nb == 2:
        ah = [p for p in range(norb) if da & (1 << p) and left.alpha & (1 << p)]
        ap = [p for p in range(norb) if da & (1 << p) and right.alpha & (1 << p)]
        bh = [p for p in range(norb) if db & (1 << p) and left.beta & (1 << p)]
        bp = [p for p in range(norb) if db & (1 << p) and right.beta & (1 << p)]
        p, q = ah[0], ap[0]
        r, s = bh[0], bp[0]
        return _parity(left.alpha, p, q) * _parity(left.beta, r, s) * float(eri[p, q, r, s])
    return 0.0


def connected_determinants(det: Determinant, norb: int, *, include_doubles: bool = True) -> Iterable[Determinant]:
    """Yield unique sector-valid singles and doubles in deterministic order."""
    alpha_occ = _occupied(det.alpha, norb)
    beta_occ = _occupied(det.beta, norb)
    alpha_vir = [p for p in range(norb) if p not in alpha_occ]
    beta_vir = [p for p in range(norb) if p not in beta_occ]
    generated: set[Determinant] = set()

    def replace(bits: int, holes: Sequence[int], particles: Sequence[int]) -> int:
        result = bits
        for p in holes:
            result &= ~(1 << p)
        for p in particles:
            result |= 1 << p
        return result

    for hole in alpha_occ:
        for particle in alpha_vir:
            generated.add(Determinant(replace(det.alpha, (hole,), (particle,)), det.beta))
    for hole in beta_occ:
        for particle in beta_vir:
            generated.add(Determinant(det.alpha, replace(det.beta, (hole,), (particle,))))
    if include_doubles:
        for holes in itertools.combinations(alpha_occ, 2):
            for particles in itertools.combinations(alpha_vir, 2):
                generated.add(Determinant(replace(det.alpha, holes, particles), det.beta))
        for holes in itertools.combinations(beta_occ, 2):
            for particles in itertools.combinations(beta_vir, 2):
                generated.add(Determinant(det.alpha, replace(det.beta, holes, particles)))
        for ah in alpha_occ:
            for ap in alpha_vir:
                for bh in beta_occ:
                    for bp in beta_vir:
                        generated.add(Determinant(replace(det.alpha, (ah,), (ap,)), replace(det.beta, (bh,), (bp,))))
    for candidate in sorted(generated, key=lambda d: (d.alpha, d.beta)):
        yield candidate


@dataclass
class SparseBuildStats:
    determinant_count: int
    raw_connected_candidates: int
    stored_off_diagonal_elements: int
    wall_time_s: float


def build_sparse_hamiltonian(
    determinants: Sequence[Determinant],
    norb: int,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    nelec: tuple[int, int] | None = None,
) -> tuple[csr_matrix, SparseBuildStats]:
    """Build only selected-space connected edges; never scan determinant pairs."""
    dets = list(dict.fromkeys(determinants))
    if nelec is not None:
        for det in dets:
            det.validate(norb, nelec)
    index = {det: i for i, det in enumerate(dets)}
    started = time.perf_counter()
    rows: list[int] = []
    cols: list[int] = []
    values: list[float] = []
    for i, det in enumerate(dets):
        rows.append(i); cols.append(i); values.append(_diagonal(det, norb, h1e, eri, ecore))
    raw = 0
    edges = 0
    for i, det in enumerate(dets):
        for candidate in connected_determinants(det, norb):
            raw += 1
            j = index.get(candidate)
            if j is None or j <= i:
                continue
            value = joint_matrix_element(det, candidate, norb, h1e, eri, ecore)
            if value == 0.0:
                continue
            rows.extend((i, j)); cols.extend((j, i)); values.extend((value, value)); edges += 1
    matrix = coo_matrix((values, (rows, cols)), shape=(len(dets), len(dets)), dtype=float).tocsr()
    return matrix, SparseBuildStats(len(dets), raw, edges, time.perf_counter() - started)


@dataclass
class DynamicSCIRecord:
    method: str
    iteration: int
    determinant_count: int
    energy_Eh: float
    residual_norm: float
    generated_candidates: int
    unique_external_candidates: int
    scored_candidates: int
    passing_candidates: int
    retained_candidates: int
    wall_time_s: float
    sparse_build_s: float
    raw_connected_candidates: int
    stored_space_edges: int


def solve_sparse_ground_state(matrix: csr_matrix, tolerance: float = 1e-8) -> tuple[float, np.ndarray, float]:
    if matrix.shape[0] <= 4:
        values, vectors = np.linalg.eigh(matrix.toarray())
        energy = float(values[0])
        vector = np.asarray(vectors[:, 0], dtype=float)
        residual = float(np.linalg.norm(matrix @ vector - energy * vector))
        return energy, vector, residual
    v0 = np.ones(matrix.shape[0], dtype=float)
    v0 /= np.linalg.norm(v0)
    values, vectors = eigsh(matrix, k=1, which="SA", tol=tolerance, v0=v0, ncv=min(max(20, matrix.shape[0] // 2), matrix.shape[0] - 1))
    energy = float(values[0])
    vector = np.asarray(vectors[:, 0], dtype=float)
    residual = float(np.linalg.norm(matrix @ vector - energy * vector))
    return energy, vector, residual


def _score_candidates(
    candidates: dict[Determinant, tuple[float, float]],
    energy: float,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    norb: int,
    method: str,
) -> list[tuple[float, Determinant]]:
    scored: list[tuple[float, Determinant]] = []
    for det, (hci_score, numerator) in candidates.items():
        diagonal = _diagonal(det, norb, h1e, eri, ecore)
        denominator = energy - diagonal
        safe_denominator = denominator if abs(denominator) >= 1e-8 else (-1e-8 if denominator < 0 else 1e-8)
        if method == "HCI_THRESHOLD" or method == "HCI_TOP_B":
            score = abs(hci_score)
        elif method == "EN_TOP_B":
            score = abs(numerator) ** 2 / abs(safe_denominator)
        elif method == "ASCI_STYLE_TOP_B":
            score = abs(numerator / safe_denominator)
        else:
            raise ValueError(f"unknown dynamic SCI method: {method}")
        scored.append((float(score), det))
    scored.sort(key=lambda item: (-item[0], item[1].alpha, item[1].beta))
    return scored


def run_dynamic_sci(
    initial_determinants: Sequence[Determinant],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    nelec: tuple[int, int],
    *,
    method: str = "HCI_TOP_B",
    max_determinants: int = 500,
    batch_size: int = 50,
    coefficient_core: int = 50,
    hci_threshold: float = 1e-4,
    max_iterations: int = 20,
) -> tuple[list[Determinant], list[DynamicSCIRecord], dict[Determinant, float]]:
    """Run a true coefficient-dependent selected-CI loop."""
    dets = list(dict.fromkeys(initial_determinants))
    for det in dets:
        det.validate(h1e.shape[0], nelec)
    records: list[DynamicSCIRecord] = []
    discovered: dict[Determinant, float] = {}
    for iteration in range(max_iterations):
        if len(dets) > max_determinants:
            dets = dets[:max_determinants]
        matrix, stats = build_sparse_hamiltonian(dets, h1e.shape[0], h1e, eri, ecore, nelec)
        started = time.perf_counter()
        energy, coefficients, residual = solve_sparse_ground_state(matrix)
        core_indices = np.argsort(-np.abs(coefficients))[: min(coefficient_core, len(dets))]
        current = set(dets)
        candidates: dict[Determinant, tuple[float, float]] = {}
        generated = 0
        for index in core_indices:
            source = dets[int(index)]
            coefficient = float(coefficients[int(index)])
            for candidate in connected_determinants(source, h1e.shape[0]):
                generated += 1
                if candidate in current:
                    continue
                coupling = joint_matrix_element(candidate, source, h1e.shape[0], h1e, eri, ecore)
                hci, numerator = candidates.get(candidate, (0.0, 0.0))
                candidates[candidate] = (max(hci, abs(coupling * coefficient)), numerator + coupling * coefficient)
        scored = _score_candidates(candidates, energy, h1e, eri, ecore, h1e.shape[0], method)
        if method == "HCI_THRESHOLD":
            passing = [item for item in scored if item[0] >= hci_threshold]
            selected = passing[:batch_size]
        else:
            passing = scored
            selected = scored[:batch_size]
        remaining = max_determinants - len(dets)
        selected = selected[: max(0, remaining)]
        for score, candidate in selected:
            dets.append(candidate)
            discovered.setdefault(candidate, float(score))
        records.append(DynamicSCIRecord(
            method=method, iteration=iteration, determinant_count=len(dets) - len(selected),
            energy_Eh=energy, residual_norm=residual, generated_candidates=generated,
            unique_external_candidates=len(candidates), scored_candidates=len(scored),
            passing_candidates=len(passing), retained_candidates=len(selected),
            wall_time_s=time.perf_counter() - started, sparse_build_s=stats.wall_time_s,
            raw_connected_candidates=stats.raw_connected_candidates,
            stored_space_edges=stats.stored_off_diagonal_elements,
        ))
        if not selected or len(dets) >= max_determinants:
            break
    # Solve the final space once so returned coefficients match the final list.
    matrix, stats = build_sparse_hamiltonian(dets, h1e.shape[0], h1e, eri, ecore, nelec)
    _, coefficients, _ = solve_sparse_ground_state(matrix)
    return dets, records, {det: float(coefficients[i]) for i, det in enumerate(dets)}


def records_to_dict(records: Sequence[DynamicSCIRecord]) -> list[dict]:
    return [asdict(record) for record in records]
