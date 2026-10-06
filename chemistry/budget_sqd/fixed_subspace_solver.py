"""
Diagonalizes the fixed selected subspace using identical tolerance and constraints
for both quantum-derived and classical-derived determinant pools.
"""
from __future__ import annotations
import time
import tracemalloc
import sys
import math
import os
import threading
from dataclasses import dataclass
import numpy as np
from typing import Any, Tuple, Sequence

from .determinants import Determinant

@dataclass
class CartesianSCIResult:
    variational_energy: float
    sci_state: Any  # SCIState from qiskit_addon_sqd
    orbital_occupancies: Tuple[np.ndarray, np.ndarray]
    spin_squared: float
    
    input_joint_rows: int
    unique_alpha_strings: int
    unique_beta_strings: int
    cartesian_dimension: int
    
    wall_time_seconds: float
    cpu_time_seconds: float
    peak_rss_bytes: int
    
    eigensolver_tolerance: float
    residual_norm: float | None
    convergence_verified: bool
    effective_tolerance: float | None

def get_process_rss_bytes() -> int:
    """Returns the current process RSS in bytes."""
    try:
        import psutil
        return int(psutil.Process().memory_info().rss)
    except ImportError:
        try:
            import resource
            scale = 1024 if sys.platform != "darwin" else 1
            return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * scale)
        except ImportError:
            return 0


class _RssSampler:
    """Sample process RSS during a solve so transient matrix peaks are visible."""

    def __init__(self, interval_seconds: float = 0.005):
        self.interval_seconds = interval_seconds
        self.stop_event = threading.Event()
        self.peak = 0
        self.thread = None
        self.process = None

    def start(self) -> None:
        try:
            import psutil
            self.process = psutil.Process()
        except ImportError:
            self.process = None
        self.peak = get_process_rss_bytes()
        if self.process is not None:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def _run(self) -> None:
        while not self.stop_event.is_set():
            try:
                self.peak = max(self.peak, int(self.process.memory_info().rss))
            except Exception:
                pass
            self.stop_event.wait(self.interval_seconds)

    def stop(self) -> int:
        self.stop_event.set()
        if self.thread is not None:
            self.thread.join(timeout=max(0.1, self.interval_seconds * 4))
        self.peak = max(self.peak, get_process_rss_bytes())
        return int(self.peak)

def solve_cartesian_sqd_subspace(
    determinants: np.ndarray,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    nelec: Tuple[int, int],
    spin_sq: float = 0.0,
    tolerance: float = 1e-8
) -> CartesianSCIResult:
    """
    Cartesian BUDGET-SQD Eigensolver.
    
    This passes the determinants to qiskit_addon_sqd, which forms the Cartesian product
    of unique alpha and beta strings, producing a state of dimension M x N.
    """
    tracemalloc.start()
    wall_start = time.time()
    cpu_start = time.process_time()
    rss_start = get_process_rss_bytes()
    
    try:
        from qiskit_addon_sqd.fermion import solve_fermion
    except ImportError as exc:
        raise RuntimeError("qiskit-addon-sqd is required for the secondary Cartesian solver") from exc
    try:
        # solve_fermion returns e_val, sci_state, occs, spin_val
        e_val, sci_state, occs, spin_val = solve_fermion(
            determinants, 
            h1e, 
            eri, 
            open_shell=True, 
            spin_sq=spin_sq,
            tol=tolerance,
        )
    finally:
        wall_end = time.time()
        cpu_end = time.process_time()
        rss_end = get_process_rss_bytes()
        tracemalloc.stop()
        
    wall_time = wall_end - wall_start
    cpu_time = cpu_end - cpu_start
    peak_rss = max(rss_start, rss_end)
    
    total_energy = e_val + ecore
    
    n_alpha = len(sci_state.ci_strs_a)
    n_beta = len(sci_state.ci_strs_b)

    cartesian_determinants = [
        Determinant(int(alpha), int(beta))
        for alpha in sci_state.ci_strs_a
        for beta in sci_state.ci_strs_b
    ]
    coefficients = np.asarray(sci_state.amplitudes, dtype=float).reshape(-1)
    if len(cartesian_determinants) != len(coefficients):
        raise RuntimeError("SCI coefficient shape does not match Cartesian determinant space")
    from .slater_condon import joint_hamiltonian_matvec
    h_times_coeffs = joint_hamiltonian_matvec(
        cartesian_determinants,
        coefficients,
        h1e.shape[0],
        h1e,
        eri,
        ecore,
        nelec,
    )
    residual_norm = float(np.linalg.norm(h_times_coeffs - total_energy * coefficients))
    convergence_verified = bool(np.isfinite(residual_norm) and residual_norm <= tolerance)
    effective_tolerance = float(tolerance)
    
    return CartesianSCIResult(
        variational_energy=total_energy,
        sci_state=sci_state,
        orbital_occupancies=occs,
        spin_squared=spin_val,
        input_joint_rows=len(determinants),
        unique_alpha_strings=n_alpha,
        unique_beta_strings=n_beta,
        cartesian_dimension=n_alpha * n_beta,
        wall_time_seconds=wall_time,
        cpu_time_seconds=cpu_time,
        peak_rss_bytes=peak_rss,
        eigensolver_tolerance=tolerance,
        residual_norm=residual_norm,
        convergence_verified=convergence_verified,
        effective_tolerance=effective_tolerance
    )

@dataclass
class ExactJointSCIResult:
    variational_energy: float
    coefficients: np.ndarray
    basis_size: int
    
    wall_time_seconds: float
    cpu_time_seconds: float
    peak_rss_bytes: int
    
    residual_acceptance_tolerance: float
    effective_eigensolver_tolerance: float | None
    residual_norm: float | None
    converged: bool | None
    nonzero_count: int | None = None
    peak_python_allocated_bytes: int | None = None
    peak_rss_sampling_interval_ms: float | None = None
    peak_rss_sampling_method: str | None = None
    sparse_build_workers: int | None = None
    sparse_build_wall_time_s: float | None = None
    backend_name: str = "legacy_auto"
    matrix_build_seconds: float | None = None
    eigensolver_iterations: int | None = None
    matrix_nnz: int | None = None
    matrix_bytes: int | None = None
    ncv: int | None = None
    warm_start_used: bool = False

def solve_exact_joint_subspace(
    determinants: Sequence[Determinant],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    nelec: Tuple[int, int],
    tolerance: float = 1e-8,
    dense_limit: int = 500,
    backend: str = "legacy_auto",
    initial_vector: np.ndarray | None = None,
) -> ExactJointSCIResult:
    """
    Primary matched solver.
    Evaluates exactly the KxK matrix over the given joint determinants.
    """
    if not math.isfinite(float(tolerance)) or float(tolerance) <= 0.0:
        raise ValueError("tolerance must be a finite positive number")
    if not isinstance(dense_limit, int) or dense_limit <= 0:
        raise ValueError("dense_limit must be a positive integer")
    if backend != "legacy_auto":
        from .projected_solver_backends import BACKENDS, solve_projected
        if backend not in BACKENDS:
            raise ValueError(f"backend must be 'legacy_auto' or one of {BACKENDS}")
        norb = h1e.shape[0]
        solved = solve_projected(determinants,norb,h1e,eri,ecore,nelec,backend=backend,
                                 tolerance=tolerance,v0=initial_vector)
        return ExactJointSCIResult(
            variational_energy=solved.energy,coefficients=solved.coefficients,
            basis_size=len(determinants),wall_time_seconds=solved.wall_seconds,
            cpu_time_seconds=solved.cpu_seconds,peak_rss_bytes=get_process_rss_bytes(),
            residual_acceptance_tolerance=tolerance,effective_eigensolver_tolerance=tolerance,
            residual_norm=solved.residual_norm,converged=solved.converged,
            nonzero_count=solved.matrix_nnz,backend_name=solved.backend,
            matrix_build_seconds=solved.matrix_build_seconds,
            eigensolver_iterations=solved.matvec_count,matrix_nnz=solved.matrix_nnz,
            matrix_bytes=solved.matrix_bytes,ncv=solved.ncv,warm_start_used=solved.warm_start_used)
    wall_start = time.time()
    cpu_start = time.process_time()
    rss_start = get_process_rss_bytes()
    tracemalloc.start()
    rss_sampler = _RssSampler()
    rss_sampler.start()
    
    from .slater_condon import build_hamiltonian_matrix, joint_hamiltonian_matvec
    from scipy.sparse.linalg import eigsh
    from scipy.linalg import eigh
    
    norb = h1e.shape[0]
    
    try:
        if not determinants:
            raise ValueError("Empty determinant basis")
        
        if len(set(determinants)) != len(determinants):
            raise ValueError("Duplicate determinants")
        
        for d in determinants:
            d.validate(norb, nelec)

        K = len(determinants)
        H_matrix = None
        if K <= dense_limit:
            H_matrix = build_hamiltonian_matrix(determinants, norb, h1e, eri, ecore)
            if not np.allclose(H_matrix, H_matrix.T, atol=1e-12):
                raise ValueError("Projected Hamiltonian is not Hermitian")

        converged = True
        residual_norm = None
        effective_solver_tolerance = tolerance
    
        if K == 1:
            assert H_matrix is not None
            e_val = H_matrix[0, 0]
            coeffs = np.array([1.0])
            residual_norm = 0.0
        else:
            if K <= dense_limit:
                assert H_matrix is not None
                evals, evecs = eigh(H_matrix, subset_by_index=[0, 0], driver="evr")
                e_val = evals[0]
                coeffs = evecs[:, 0]
            else:
                # Build the selected-space sparse Hamiltonian once. Rebuilding
                # connected excitations inside every Davidson matvec is costly
                # as K grows; CSR reuses exact Slater-Condon edges and remains
                # O(nnz), without allocating a dense K-by-K matrix.
                from .dynamic_sci import build_sparse_hamiltonian

                sparse_workers = max(1, int(os.environ.get("CORE_ORACLE_WORKERS", "1")))
                H_matrix, sparse_stats = build_sparse_hamiltonian(
                    determinants, norb, h1e, eri, ecore, nelec, workers=sparse_workers
                )
                effective_solver_tolerance = float(tolerance)
                ncv = min(K - 1, max(40, min(200, K // 2)))
                maxiter = max(1000, 20 * K)
                evals, evecs = eigsh(
                    H_matrix, k=1, which="SA", tol=effective_solver_tolerance,
                    ncv=ncv, maxiter=maxiter,
                )
                e_val = evals[0]
                coeffs = evecs[:, 0]
                
            # Verify residual against the declared acceptance tolerance, not
            # a looser undocumented multiple of it.
            if H_matrix is not None:
                h_times_coeffs = H_matrix @ coeffs
            else:
                from .dynamic_sci import connected_joint_matvec
                h_times_coeffs = connected_joint_matvec(
                    determinants, coeffs, norb, h1e, eri, ecore, nelec
                )
            residual = h_times_coeffs - e_val * coeffs
            residual_norm = np.linalg.norm(residual)
            if residual_norm > tolerance:
                converged = False
            if not np.isfinite(e_val) or not np.all(np.isfinite(coeffs)):
                raise RuntimeError("exact-joint eigensolver returned non-finite values")
    finally:
        _, peak_python_allocated = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        peak_rss = rss_sampler.stop()
    wall_end = time.time()
    cpu_end = time.process_time()
    
    return ExactJointSCIResult(
        variational_energy=e_val,
        coefficients=coeffs,
        basis_size=K,
        wall_time_seconds=wall_end - wall_start,
        cpu_time_seconds=cpu_end - cpu_start,
        peak_rss_bytes=max(rss_start, peak_rss),
        residual_acceptance_tolerance=tolerance,
        effective_eigensolver_tolerance=effective_solver_tolerance,
        residual_norm=residual_norm,
        converged=converged,
        nonzero_count=None if K > dense_limit else int(np.count_nonzero(H_matrix)),
        peak_python_allocated_bytes=int(peak_python_allocated),
        peak_rss_sampling_interval_ms=rss_sampler.interval_seconds * 1000.0,
        peak_rss_sampling_method="psutil_background_sampler" if rss_sampler.process is not None else "start_end_snapshot",
        sparse_build_workers=(sparse_workers if K > dense_limit else None),
        sparse_build_wall_time_s=(sparse_stats.wall_time_s if K > dense_limit else None),
        backend_name="legacy_auto",
    )
