"""Deterministic explicit-joint dynamic selected-CI utilities.

The B2 prefix curves were useful diagnostics but were not selected-CI
searches.  This module implements the B3 core loop: connected excitation
generation from the current variational space, coefficient-dependent scoring,
deterministic batch selection, and sparse variational diagonalization.
"""
from __future__ import annotations

import itertools
import multiprocessing
import os
import sys
import time
from dataclasses import dataclass, asdict
from typing import Iterable, Iterator, Literal, Sequence

import numpy as np
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.linalg import eigsh

from .determinants import Determinant


ExcitationKind = Literal["alpha_single", "beta_single", "alpha_double", "beta_double", "mixed_double"]


@dataclass(frozen=True)
class Excitation:
    """A connected sector-preserving determinant excitation."""

    source: Determinant
    target: Determinant
    kind: ExcitationKind
    alpha_holes: tuple[int, ...]
    alpha_particles: tuple[int, ...]
    beta_holes: tuple[int, ...]
    beta_particles: tuple[int, ...]

    @property
    def rank(self) -> int:
        return len(self.alpha_holes) + len(self.beta_holes)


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


def iter_connected_excitations(
    det: Determinant,
    norb: int,
    *,
    include_doubles: bool = True,
) -> Iterator[Excitation]:
    """Yield all unique connected singles/doubles with stable provenance."""
    alpha_occ = _occupied(det.alpha, norb)
    beta_occ = _occupied(det.beta, norb)
    alpha_vir = [p for p in range(norb) if p not in alpha_occ]
    beta_vir = [p for p in range(norb) if p not in beta_occ]
    generated: dict[Determinant, Excitation] = {}

    def replace(bits: int, holes: Sequence[int], particles: Sequence[int]) -> int:
        result = bits
        for p in holes:
            result &= ~(1 << p)
        for p in particles:
            result |= 1 << p
        return result

    for hole in alpha_occ:
        for particle in alpha_vir:
            target = Determinant(replace(det.alpha, (hole,), (particle,)), det.beta)
            generated[target] = Excitation(det, target, "alpha_single", (hole,), (particle,), (), ())
    for hole in beta_occ:
        for particle in beta_vir:
            target = Determinant(det.alpha, replace(det.beta, (hole,), (particle,)))
            generated[target] = Excitation(det, target, "beta_single", (), (), (hole,), (particle,))
    if include_doubles:
        for holes in itertools.combinations(alpha_occ, 2):
            for particles in itertools.combinations(alpha_vir, 2):
                target = Determinant(replace(det.alpha, holes, particles), det.beta)
                generated[target] = Excitation(det, target, "alpha_double", tuple(holes), tuple(particles), (), ())
        for holes in itertools.combinations(beta_occ, 2):
            for particles in itertools.combinations(beta_vir, 2):
                target = Determinant(det.alpha, replace(det.beta, holes, particles))
                generated[target] = Excitation(det, target, "beta_double", (), (), tuple(holes), tuple(particles))
        for ah in alpha_occ:
            for ap in alpha_vir:
                for bh in beta_occ:
                    for bp in beta_vir:
                        target = Determinant(replace(det.alpha, (ah,), (ap,)), replace(det.beta, (bh,), (bp,)))
                        generated[target] = Excitation(det, target, "mixed_double", (ah,), (ap,), (bh,), (bp,))
    for target in sorted(generated, key=lambda d: (d.alpha, d.beta)):
        yield generated[target]


def connected_determinants(det: Determinant, norb: int, *, include_doubles: bool = True) -> Iterable[Determinant]:
    """Yield unique connected targets in deterministic order."""
    return (excitation.target for excitation in iter_connected_excitations(det, norb, include_doubles=include_doubles))


@dataclass
class SparseBuildStats:
    determinant_count: int
    raw_connected_candidates: int
    stored_off_diagonal_elements: int
    wall_time_s: float


def connected_joint_matvec(
    determinants: Sequence[Determinant],
    vector: np.ndarray,
    norb: int,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    nelec: tuple[int, int] | None = None,
) -> np.ndarray:
    """Apply H by direct connected-neighbor enumeration, without K² storage or scan."""
    dets = list(dict.fromkeys(determinants))
    values = np.asarray(vector, dtype=float)
    if values.shape != (len(dets),):
        raise ValueError("vector length must equal the unique selected-space size")
    if nelec is not None:
        for det in dets:
            det.validate(norb, nelec)
    index = {det: i for i, det in enumerate(dets)}
    result = np.zeros(len(dets), dtype=float)
    for i, source in enumerate(dets):
        result[i] += _diagonal(source, norb, h1e, eri, ecore) * values[i]
        for excitation in iter_connected_excitations(source, norb):
            j = index.get(excitation.target)
            if j is None:
                continue
            result[i] += joint_matrix_element(source, excitation.target, norb, h1e, eri, ecore) * values[j]
    return result


_SPARSE_BUILDER_CONTEXT = None

def _sparse_builder_chunk(bounds: tuple[int, int]):
    """Build one deterministic source-row chunk from inherited read-only context."""
    if _SPARSE_BUILDER_CONTEXT is None:
        raise RuntimeError("sparse-builder worker context is not initialized")
    dets, index, norb, h1e, eri, ecore = _SPARSE_BUILDER_CONTEXT
    start, stop = bounds
    rows: list[int] = []
    cols: list[int] = []
    values: list[float] = []
    raw = 0
    edges = 0
    for i in range(start, stop):
        det = dets[i]
        for excitation in iter_connected_excitations(det, norb):
            raw += 1
            candidate = excitation.target
            j = index.get(candidate)
            if j is None or j <= i:
                continue
            value = joint_matrix_element(det, candidate, norb, h1e, eri, ecore)
            if value == 0.0:
                continue
            rows.extend((i, j))
            cols.extend((j, i))
            values.extend((value, value))
            edges += 1
    return rows, cols, values, raw, edges


def build_sparse_hamiltonian(
    determinants: Sequence[Determinant],
    norb: int,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    nelec: tuple[int, int] | None = None,
    workers: int | None = None,
) -> tuple[csr_matrix, SparseBuildStats]:
    """Build exact selected-space edges, optionally using fork workers.

    Serial execution is the default. Set CORE_ORACLE_WORKERS for a large
    oracle solve; fork shares the immutable index and ERIs copy-on-write.
    """
    global _SPARSE_BUILDER_CONTEXT
    dets = list(dict.fromkeys(determinants))
    if nelec is not None:
        for det in dets:
            det.validate(norb, nelec)
    if not dets:
        raise ValueError("determinants must be non-empty")
    index = {det: i for i, det in enumerate(dets)}
    if workers is None:
        workers = int(os.environ.get("CORE_ORACLE_WORKERS", "1"))
    if not isinstance(workers, int) or workers < 1:
        raise ValueError("workers must be a positive integer")
    if hasattr(os, "sched_getaffinity"):
        workers = min(workers, len(os.sched_getaffinity(0)))
    workers = min(workers, len(dets))
    started = time.perf_counter()
    rows: list[int] = list(range(len(dets)))
    cols: list[int] = list(range(len(dets)))
    values: list[float] = [_diagonal(det, norb, h1e, eri, ecore) for det in dets]
    raw = 0
    edges = 0
    _SPARSE_BUILDER_CONTEXT = (dets, index, norb, h1e, eri, ecore)
    chunks = [(start, min(start + 64, len(dets))) for start in range(0, len(dets), 64)]
    try:
        if workers == 1:
            results = map(_sparse_builder_chunk, chunks)
            for rr, cc, vv, nraw, nedges in results:
                rows.extend(rr); cols.extend(cc); values.extend(vv)
                raw += nraw; edges += nedges
        else:
            # HPC execution is Linux; fork preserves shared read-only inputs.
            context = multiprocessing.get_context("fork")
            with context.Pool(processes=workers) as pool:
                for rr, cc, vv, nraw, nedges in pool.imap(_sparse_builder_chunk, chunks, chunksize=1):
                    rows.extend(rr); cols.extend(cc); values.extend(vv)
                    raw += nraw; edges += nedges
    finally:
        _SPARSE_BUILDER_CONTEXT = None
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
    coupling_evaluations: int
    wall_time_s: float
    sparse_build_s: float
    raw_connected_candidates: int
    stored_space_edges: int
    near_zero_denominator_candidates: int = 0
    termination_status: str = "iteration_in_progress"


# The worker context is initialized once per process.  Keeping the integral
# tensors out of every task payload is important on the later NUMA server.
_CANDIDATE_CONTEXT: tuple[int, np.ndarray, np.ndarray, float, set[Determinant] | None] | None = None


def _init_candidate_worker(norb: int, h1e: np.ndarray, eri: np.ndarray, ecore: float, targets: set[Determinant] | None = None) -> None:
    global _CANDIDATE_CONTEXT
    _CANDIDATE_CONTEXT = (norb, h1e, eri, ecore, targets)


def _candidate_partials(task: tuple[int, Determinant, float]) -> tuple[int, int, list[tuple[Determinant, float, float]]]:
    """Generate one source's external-candidate contributions.

    The source index is returned so the parent can merge contributions in the
    exact serial order.  This makes floating-point accumulation and tie
    breaking reproducible across worker counts.
    """
    if _CANDIDATE_CONTEXT is None:
        raise RuntimeError("candidate worker was not initialized")
    norb, h1e, eri, ecore, targets = _CANDIDATE_CONTEXT
    source_index, source, coefficient = task
    rows: list[tuple[Determinant, float, float]] = []
    generated = 0
    for candidate in connected_determinants(source, norb):
        generated += 1
        if targets is not None and candidate not in targets:
            continue
        coupling = joint_matrix_element(candidate, source, norb, h1e, eri, ecore)
        rows.append((candidate, abs(coupling * coefficient), coupling * coefficient))
    return source_index, generated, rows


def generate_candidate_partials(
    sources: Sequence[tuple[int, Determinant, float]],
    norb: int,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    *,
    workers: int = 1,
    current: set[Determinant] | None = None,
    targets: set[Determinant] | None = None,
) -> tuple[dict[Determinant, tuple[float, float]], dict[str, int]]:
    """Generate external candidates serially or with deterministic processes."""
    if not isinstance(workers, int) or workers < 1:
        raise ValueError("workers must be a positive integer")
    current = current or set()
    started = time.perf_counter()
    tasks = [(int(i), det, float(c)) for i, det, c in sources]
    if hasattr(os, "sched_getaffinity"):
        workers = min(workers, len(os.sched_getaffinity(0)))
    workers = min(workers, max(1, len(tasks)))
    if workers == 1:
        _init_candidate_worker(norb, h1e, eri, ecore, targets)
        results = [_candidate_partials(task) for task in tasks]
    else:
        ctx = multiprocessing.get_context("spawn" if multiprocessing.current_process().name == "MainProcess" and sys.platform == "win32" else None)
        with ctx.Pool(processes=workers, initializer=_init_candidate_worker, initargs=(norb, h1e, eri, ecore, targets)) as pool:
            results = pool.map(_candidate_partials, tasks)
    generated_finished = time.perf_counter()
    candidates: dict[Determinant, tuple[float, float]] = {}
    generated = 0
    couplings = 0
    for _, count, rows in sorted(results, key=lambda item: item[0]):
        generated += count
        for candidate, hci, numerator in rows:
            if candidate in current:
                continue
            couplings += 1
            old_hci, old_num = candidates.get(candidate, (0.0, 0.0))
            candidates[candidate] = (max(old_hci, hci), old_num + numerator)
    merged_finished = time.perf_counter()
    try:
        import psutil
        peak_rss = int(psutil.Process().memory_info().rss)
    except Exception:
        peak_rss = None
    return candidates, {"generated": generated, "coupling_evaluations": couplings, "source_count": len(tasks), "workers": workers, "candidate_generation_s": generated_finished - started, "merge_s": merged_finished - generated_finished, "peak_rss_bytes": peak_rss}


def solve_sparse_ground_state(matrix: csr_matrix, tolerance: float = 1e-8, *, v0: np.ndarray | None = None,
                              ncv: int | None = None) -> tuple[float, np.ndarray, float]:
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or matrix.shape[0] == 0:
        raise ValueError("matrix must be a non-empty square matrix")
    if not np.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("tolerance must be a finite positive number")
    if matrix.shape[0] <= 4:
        values, vectors = np.linalg.eigh(matrix.toarray())
        energy = float(values[0])
        vector = np.asarray(vectors[:, 0], dtype=float)
        residual = float(np.linalg.norm(matrix @ vector - energy * vector))
        return energy, vector, residual
    if v0 is None:
        v0 = np.ones(matrix.shape[0], dtype=float)
    else:
        v0 = np.asarray(v0, dtype=float).copy()
        if v0.shape != (matrix.shape[0],):
            raise ValueError("initial vector shape does not match matrix")
    norm = np.linalg.norm(v0)
    if not np.isfinite(norm) or norm == 0.0:
        raise ValueError("initial vector must have finite nonzero norm")
    v0 /= norm
    # Large selected spaces do not benefit from the historical ncv=K//2
    # setting: it creates a very large Krylov basis and can dominate the
    # recovery runtime.  A bounded subspace is also used by the matched exact
    # solver; the residual below remains the acceptance check.
    if ncv is None:
        ncv = min(max(20, matrix.shape[0] // 2, 0), 200, matrix.shape[0] - 1)
    elif not isinstance(ncv, int) or not (2 <= ncv < matrix.shape[0]):
        raise ValueError("ncv must satisfy 2 <= ncv < matrix dimension")
    values, vectors = eigsh(matrix, k=1, which="SA", tol=tolerance, v0=v0, ncv=ncv)
    energy = float(values[0])
    vector = np.asarray(vectors[:, 0], dtype=float)
    residual = float(np.linalg.norm(matrix @ vector - energy * vector))
    if not np.isfinite(residual):
        raise RuntimeError("sparse eigensolver returned a non-finite residual")
    return energy, vector, residual


def _score_candidates(
    candidates: dict[Determinant, tuple[float, float]],
    energy: float,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    norb: int,
    method: str,
    diagonal_cache: dict[Determinant, float] | None = None,
) -> tuple[list[tuple[float, Determinant]], int]:
    scored: list[tuple[float, Determinant]] = []
    near_zero = 0
    for det, (hci_score, numerator) in candidates.items():
        if diagonal_cache is not None and det in diagonal_cache:
            diagonal = diagonal_cache[det]
        else:
            diagonal = _diagonal(det, norb, h1e, eri, ecore)
            if diagonal_cache is not None:
                diagonal_cache[det] = diagonal
        denominator = energy - diagonal
        if abs(denominator) < 1e-8 and method in {"EN_TOP_B", "ASCI_STYLE_TOP_B"}:
            near_zero += 1
            continue
        safe_denominator = denominator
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
    return scored, near_zero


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
    coefficient_core: int | None = 50,
    hci_threshold: float = 1e-4,
    max_iterations: int = 20,
    trace: dict[Determinant, dict] | None = None,
) -> tuple[list[Determinant], list[DynamicSCIRecord], dict[Determinant, float]]:
    """Run a true coefficient-dependent selected-CI loop."""
    if method not in {"HCI_THRESHOLD", "HCI_TOP_B", "EN_TOP_B", "ASCI_STYLE_TOP_B"}:
        raise ValueError(f"unknown dynamic SCI method: {method}")
    if not isinstance(max_determinants, int) or max_determinants <= 0:
        raise ValueError("max_determinants must be a positive integer")
    if not isinstance(batch_size, int) or batch_size <= 0:
        raise ValueError("batch_size must be a positive integer")
    if not isinstance(max_iterations, int) or max_iterations <= 0:
        raise ValueError("max_iterations must be a positive integer")
    if coefficient_core is not None and (not isinstance(coefficient_core, int) or coefficient_core <= 0):
        raise ValueError("coefficient_core must be None or a positive integer")
    if not np.isfinite(hci_threshold) or hci_threshold < 0:
        raise ValueError("hci_threshold must be finite and non-negative")
    dets = list(initial_determinants)
    if not dets:
        raise ValueError("initial_determinants must not be empty")
    if len(set(dets)) != len(dets):
        raise ValueError("initial_determinants contains duplicates")
    if len(dets) > max_determinants:
        raise ValueError("initial_determinants exceeds max_determinants")
    for det in dets:
        det.validate(h1e.shape[0], nelec)
    records: list[DynamicSCIRecord] = []
    discovered: dict[Determinant, float] = {}
    if trace is not None:
        for det in dets:
            trace.setdefault(det, {
                "first_generated_iteration": -1,
                "first_generated_candidate_count": 0,
                "first_score": None,
                "selected_iteration": -1,
            })
    cumulative_generated = 0
    diagonal_cache: dict[Determinant, float] = {}
    for iteration in range(max_iterations):
        if len(dets) > max_determinants:
            dets = dets[:max_determinants]
        matrix, stats = build_sparse_hamiltonian(dets, h1e.shape[0], h1e, eri, ecore, nelec)
        started = time.perf_counter()
        energy, coefficients, residual = solve_sparse_ground_state(matrix)
        if coefficient_core is None:
            core_indices = np.arange(len(dets), dtype=int)
        else:
            core_indices = np.argsort(-np.abs(coefficients))[: min(coefficient_core, len(dets))]
        current = set(dets)
        candidates: dict[Determinant, tuple[float, float]] = {}
        generated = 0
        coupling_evaluations = 0
        for index in core_indices:
            source = dets[int(index)]
            coefficient = float(coefficients[int(index)])
            for candidate in connected_determinants(source, h1e.shape[0]):
                generated += 1
                cumulative_generated += 1
                if candidate in current:
                    continue
                coupling_evaluations += 1
                coupling = joint_matrix_element(candidate, source, h1e.shape[0], h1e, eri, ecore)
                hci, numerator = candidates.get(candidate, (0.0, 0.0))
                candidates[candidate] = (max(hci, abs(coupling * coefficient)), numerator + coupling * coefficient)
                if trace is not None:
                    trace.setdefault(candidate, {
                        "first_generated_iteration": iteration,
                        "first_generated_candidate_count": cumulative_generated,
                        "first_score": None,
                        "selected_iteration": None,
                    })
        scored, near_zero_denominators = _score_candidates(
            candidates, energy, h1e, eri, ecore, h1e.shape[0], method,
            diagonal_cache=diagonal_cache,
        )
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
            if trace is not None:
                trace[candidate]["selected_iteration"] = iteration
                trace[candidate]["first_score"] = float(score)
        termination = "iteration_in_progress"
        if not selected:
            termination = "support_shortfall"
        elif len(dets) >= max_determinants:
            termination = "target_reached"
        elif iteration + 1 >= max_iterations:
            termination = "iteration_cap"
        records.append(DynamicSCIRecord(
            method=method, iteration=iteration, determinant_count=len(dets) - len(selected),
            energy_Eh=energy, residual_norm=residual, generated_candidates=generated,
            unique_external_candidates=len(candidates), scored_candidates=len(scored),
            passing_candidates=len(passing), retained_candidates=len(selected),
            coupling_evaluations=coupling_evaluations,
            wall_time_s=time.perf_counter() - started, sparse_build_s=stats.wall_time_s,
            raw_connected_candidates=stats.raw_connected_candidates,
            stored_space_edges=stats.stored_off_diagonal_elements,
            near_zero_denominator_candidates=near_zero_denominators,
            termination_status=termination,
        ))
        if not selected or len(dets) >= max_determinants:
            break
    # Solve the final space once so returned coefficients match the final list.
    matrix, stats = build_sparse_hamiltonian(dets, h1e.shape[0], h1e, eri, ecore, nelec)
    _, coefficients, _ = solve_sparse_ground_state(matrix)
    return dets, records, {det: float(coefficients[i]) for i, det in enumerate(dets)}


def records_to_dict(records: Sequence[DynamicSCIRecord]) -> list[dict]:
    return [asdict(record) for record in records]
