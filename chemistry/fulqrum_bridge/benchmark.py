"""Reproducible Fulqrum validation/scaling helpers for frozen 2Fe-2S Q1."""
from __future__ import annotations

import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import tempfile
import threading
import time
from typing import Sequence

import numpy as np
import scipy
from scipy.sparse.linalg import eigsh

from chemistry.budget_sqd.determinants import Determinant, hash_determinant_set
from chemistry.budget_sqd.dynamic_sci import (
    build_sparse_hamiltonian,
    solve_sparse_ground_state,
)
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
from .bridge import (
    CORE_ENERGY_EH,
    FrozenProblem,
    build_fulqrum_operator,
    build_fulqrum_subspace,
    determinant_to_fulqrum_full_string,
    load_frozen_problem,
    nested_arm_a_space,
)


ENERGY_TOL = 1e-9
RESIDUAL_TOL = 2e-8
SOLVER_TOL = 1e-12


class PeakRSS:
    def __init__(self, interval=0.01):
        self.interval = interval
        self.stop_event = threading.Event()
        self.peak = 0
        self.thread = None
        try:
            import psutil
            self.process = psutil.Process()
        except ImportError:
            self.process = None

    def _sample(self):
        while not self.stop_event.wait(self.interval):
            try:
                self.peak = max(self.peak, self.process.memory_info().rss)
            except Exception:
                pass

    def __enter__(self):
        self.peak = self.process.memory_info().rss if self.process else 0
        if self.process:
            self.thread = threading.Thread(target=self._sample, daemon=True)
            self.thread.start()
        return self

    def __exit__(self, *exc):
        if self.thread:
            self.stop_event.set()
            self.thread.join(timeout=1)
            self.peak = max(self.peak, self.process.memory_info().rss)
        return False


def peak_rss_bytes() -> int:
    # Linux ru_maxrss is KiB.
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)


def environment_record() -> dict:
    try:
        affinity = sorted(os.sched_getaffinity(0))
    except AttributeError:
        affinity = None
    return {
        "host": platform.node(),
        "platform": platform.platform(),
        "python": sys.version,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "fulqrum": __import__("fulqrum").__version__,
        "cpu_affinity": affinity,
        "numactl_physical_cpu_set": os.environ.get("Q1_CPUSET"),
        "numactl_memory_nodes": os.environ.get("Q1_NUMA_NODES"),
        "OMP_NUM_THREADS": os.environ.get("OMP_NUM_THREADS"),
        "OMP_PROC_BIND": os.environ.get("OMP_PROC_BIND"),
        "OMP_PLACES": os.environ.get("OMP_PLACES"),
        "OMP_DYNAMIC": os.environ.get("OMP_DYNAMIC"),
        "MKL_NUM_THREADS": os.environ.get("MKL_NUM_THREADS"),
        "OPENBLAS_NUM_THREADS": os.environ.get("OPENBLAS_NUM_THREADS"),
        "NUMEXPR_NUM_THREADS": os.environ.get("NUMEXPR_NUM_THREADS"),
        "NUMBA_NUM_THREADS": os.environ.get("NUMBA_NUM_THREADS"),
        "CORE_ORACLE_WORKERS": os.environ.get("CORE_ORACLE_WORKERS"),
        "FQ_BLK": os.environ.get("FQ_BLK", "64 (upstream default unless overridden)"),
        "FQ_LADDER_WIDTH": os.environ.get("FQ_LADDER_WIDTH", "2 (upstream default unless overridden)"),
        "exact_argv": sys.argv,
        "exact_command": os.environ.get("Q1_EXACT_COMMAND"),
    }


def _pick_parity_pairs(dets: Sequence[Determinant], h: np.ndarray, per_class=12):
    categories = {
        "diagonal": [],
        "alpha_single": [],
        "beta_single": [],
        "alpha_double": [],
        "beta_double": [],
        "opposite_spin_double": [],
        "disconnected": [],
    }
    for i in range(len(dets)):
        if len(categories["diagonal"]) < per_class:
            categories["diagonal"].append((i, i))
        for j in range(i + 1, len(dets)):
            da = (dets[i].alpha ^ dets[j].alpha).bit_count()
            db = (dets[i].beta ^ dets[j].beta).bit_count()
            category = None
            if da == 2 and db == 0:
                category = "alpha_single"
            elif da == 0 and db == 2:
                category = "beta_single"
            elif da == 4 and db == 0:
                category = "alpha_double"
            elif da == 0 and db == 4:
                category = "beta_double"
            elif da == 2 and db == 2:
                category = "opposite_spin_double"
            elif da + db >= 6:
                category = "disconnected"
            if category and len(categories[category]) < per_class:
                if category == "disconnected" or abs(float(h[i, j])) > 1e-10:
                    categories[category].append((i, j))
        if all(len(x) >= per_class for x in categories.values()):
            break
    return categories


def matrix_element_parity(problem: FrozenProblem, qop) -> dict:
    from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix
    dets = problem.core
    start = time.perf_counter()
    with PeakRSS() as rss:
        h_existing = build_hamiltonian_matrix(
            dets, problem.norb, problem.h1e, problem.eri,
            problem.ecore, problem.nelec,
        )
    existing_build_s = time.perf_counter() - start

    import fulqrum as fq
    strings = [determinant_to_fulqrum_full_string(d, problem.norb) for d in dets]
    fq_start = time.perf_counter()
    h_fq = fq.SubspaceHamiltonian(qop, fq.Subspace([strings]))
    fq_subspace_s = time.perf_counter() - fq_start
    # Use Fulqrum's actual index-to-string map; do not infer the operator
    # ordering from the input list, which the Subspace constructor sorts.
    fq_strings = [h_fq.get_n_th_bitstring(i) for i in range(len(dets))]
    original_by_string = {
        determinant_to_fulqrum_full_string(d, problem.norb): i
        for i, d in enumerate(dets)
    }
    if set(fq_strings) != set(original_by_string):
        raise RuntimeError("Fulqrum subspace changed the determinant support")
    fq_to_original = [original_by_string[s] for s in fq_strings]
    original_to_fq = {orig: idx for idx, orig in enumerate(fq_to_original)}

    pairs = _pick_parity_pairs(dets, h_existing)
    required = 8
    too_few = {name: len(value) for name, value in pairs.items() if len(value) < required}
    if too_few:
        raise RuntimeError(f"frozen core lacks enough deterministic examples: {too_few}")

    columns = {}
    for _, original_j in [pair for group in pairs.values() for pair in group]:
        fq_j = original_to_fq[original_j]
        if fq_j not in columns:
            unit = np.zeros(len(dets), dtype=float)
            unit[fq_j] = 1.0
            columns[fq_j] = np.asarray(h_fq.matvec(unit), dtype=float)

    summary = {}
    all_errors = []
    for name, group in pairs.items():
        errors = []
        for original_i, original_j in group:
            fq_i = original_to_fq[original_i]
            fq_j = original_to_fq[original_j]
            ref = float(h_existing[original_i, original_j])
            val = float(columns[fq_j][fq_i])
            errors.append(abs(ref - val))
            all_errors.append(abs(ref - val))
            if name == "disconnected" and abs(ref) > 1e-14:
                raise RuntimeError("existing solver says disconnected pair is nonzero")
        summary[name] = {
            "pairs_checked": len(group),
            "max_abs_error_Eh": max(errors),
            "mean_abs_error_Eh": float(np.mean(errors)),
        }
    max_error = max(all_errors)
    return {
        "status": "PASS" if max_error < 1e-10 else "REPRESENTATION_FAILURE",
        "tolerance_Eh": 1e-10,
        "maximum_absolute_error_Eh": max_error,
        "categories": summary,
        "existing_dense_build_seconds": existing_build_s,
        "fulqrum_subspace_initialization_seconds": fq_subspace_s,
        "fulqrum_qop_groups": int(h_fq.num_groups),
        "matrix_build_peak_rss_bytes": rss.peak,
        "interpretation": (
            "Parity indices mapped through Fulqrum get_n_th_bitstring; operator built directly "
            "from SHA-verified NPZ integrals."
        ),
    }


def _solve_fulqrum(qop, dets, problem, v0, *, backend="matrix_free"):
    import fulqrum as fq
    from scipy.sparse.linalg import LinearOperator

    start = time.perf_counter()
    with PeakRSS() as rss:
        subspace = build_fulqrum_subspace(qop, dets, problem.norb)
        hq = fq.SubspaceHamiltonian(qop, subspace)
    init_s = time.perf_counter() - start
    k = len(dets)
    string_to_original = {
        determinant_to_fulqrum_full_string(d, problem.norb): i
        for i, d in enumerate(dets)
    }
    fq_strings = [hq.get_n_th_bitstring(i) for i in range(k)]
    if set(fq_strings) != set(string_to_original):
        raise RuntimeError("Fulqrum subspace changed the determinant support")
    order = np.asarray([string_to_original[s] for s in fq_strings], dtype=int)
    v0_fq = np.asarray(v0)[order]
    ncv = min(k - 1, max(40, min(200, k // 2))) if k > 2 else None
    v0 = np.asarray(v0_fq, dtype=float)
    v0 = v0 / np.linalg.norm(v0)

    rep_s = 0.0
    matrix_nnz = None
    matrix_bytes = None
    if backend in ("csr", "fast_csr"):
        t = time.perf_counter()
        h_solver = (
            hq.to_csr_linearoperator()
            if backend == "csr"
            else hq.to_csr_linearoperator_fast()
        )
        rep_s = time.perf_counter() - t
        matrix = h_solver.matrix
        matrix_nnz = int(matrix.nnz)
        matrix_bytes = int(matrix.data.nbytes + matrix.indices.nbytes + matrix.indptr.nbytes)
    elif backend == "matrix_free":
        h_solver = hq
    else:
        raise ValueError(f"unknown Fulqrum backend: {backend}")

    t = time.perf_counter()
    if k <= 2:
        vals, vecs = np.linalg.eigh(np.column_stack([h_solver.matvec(np.eye(k)[:, j]) for j in range(k)]))
        energy, coeff = float(vals[0]), np.asarray(vecs[:, 0], dtype=float)
    else:
        vals, vecs = eigsh(
            h_solver, k=1, which="SA", tol=SOLVER_TOL,
            v0=v0, ncv=ncv, maxiter=max(1000, 10 * k),
        )
        energy, coeff = float(vals[0]), np.asarray(vecs[:, 0], dtype=float)
    eig_s = time.perf_counter() - t
    coeff /= np.linalg.norm(coeff)
    residual = float(np.linalg.norm(h_solver.matvec(coeff) - energy * coeff))
    coeff_original_order = np.empty_like(coeff)
    coeff_original_order[np.asarray(order, dtype=int)] = coeff
    return {
        "energy_Eh": energy,
        "coefficients": coeff_original_order,
        "residual_norm_Eh": residual,
        "subspace_build_seconds": init_s,
        "representation_conversion_seconds": rep_s,
        "eigensolve_seconds": eig_s,
        "ncv": ncv,
        "matrix_nnz": matrix_nnz,
        "matrix_bytes": matrix_bytes,
        "peak_rss_bytes": rss.peak,
        "operator_groups": int(hq.num_groups),
        "backend": backend,
    }


def solve_existing(problem: FrozenProblem, dets: Sequence[Determinant], v0):
    workers = int(os.environ.get("CORE_ORACLE_WORKERS", "1"))
    start = time.perf_counter()
    with PeakRSS() as rss:
        matrix, stats = build_sparse_hamiltonian(
            dets, problem.norb, problem.h1e, problem.eri,
            problem.ecore, problem.nelec, workers=workers,
        )
    build_s = time.perf_counter() - start
    ncv = min(len(dets) - 1, max(40, min(200, len(dets) // 2)))
    start = time.perf_counter()
    energy, coeff, residual = solve_sparse_ground_state(
        matrix, SOLVER_TOL, v0=v0, ncv=ncv,
    )
    eig_s = time.perf_counter() - start
    coeff = np.asarray(coeff, dtype=float)
    coeff /= np.linalg.norm(coeff)
    return {
        "backend": "existing sparse_connected (build_sparse_hamiltonian + solve_sparse_ground_state)",
        "energy_Eh": float(energy),
        "coefficients": coeff,
        "residual_norm_Eh": float(residual),
        "hamiltonian_build_seconds": build_s,
        "eigensolve_seconds": eig_s,
        "total_seconds": build_s + eig_s,
        "matrix_nnz": int(matrix.nnz),
        "matrix_bytes": int(matrix.data.nbytes + matrix.indices.nbytes + matrix.indptr.nbytes),
        "raw_connected_candidates": int(stats.raw_connected_candidates),
        "stored_off_diagonal_elements": int(stats.stored_off_diagonal_elements),
        "build_workers": workers,
        "ncv": ncv,
        "peak_rss_bytes": rss.peak,
    }


def _initial_vector(problem: FrozenProblem, k: int):
    v = np.zeros(k, dtype=float)
    v[:1000] = problem.core_coefficients
    return v


def run_point(problem: FrozenProblem, qop, k: int, *, backend="matrix_free") -> dict:
    dets = nested_arm_a_space(problem, k)
    v0 = _initial_vector(problem, k)
    existing = solve_existing(problem, dets, v0)
    fq_result = _solve_fulqrum(qop, dets, problem, v0, backend=backend)
    dot = float(np.dot(existing["coefficients"], fq_result["coefficients"]))
    phase = 1.0 if dot >= 0 else -1.0
    overlap = abs(dot)
    max_coeff_diff = float(np.max(np.abs(existing["coefficients"] - phase * fq_result["coefficients"])))
    delta = fq_result["energy_Eh"] - existing["energy_Eh"]
    result = {
        "status": "PASS" if abs(delta) <= ENERGY_TOL and existing["residual_norm_Eh"] <= RESIDUAL_TOL and fq_result["residual_norm_Eh"] <= RESIDUAL_TOL else "EIGENSOLVER_PARITY_FAILURE",
        "K": k,
        "hamiltonian_sha256": problem.hamiltonian_sha256,
        "determinant_set_hash": hash_determinant_set(dets),
        "ordered_determinant_hash": ordered_determinant_hash(dets),
        "determinants_unique": len(set(dets)) == k,
        "support_source": "frozen historical K=1000 core + prefix of frozen Stage 2b Arm A top-10000 residual/two-hop list",
        "arm_a_list_sha256": problem.arm_a_sha256,
        "existing": {key: value for key, value in existing.items() if key != "coefficients"},
        "fulqrum": {key: value for key, value in fq_result.items() if key != "coefficients"},
        "energy_difference_Fulqrum_minus_existing_Eh": delta,
        "absolute_wavefunction_overlap": overlap,
        "max_abs_coefficient_difference_after_global_sign": max_coeff_diff,
        "overlap_gate_preferred": overlap >= 1.0 - 1e-9,
        "thread_and_numa_environment": environment_record(),
    }
    return result


def run_validation(root: str | Path, out_dir: str | Path) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    problem = load_frozen_problem(root)
    fq_start = time.perf_counter()
    with PeakRSS() as fq_rss:
        fop, qop = build_fulqrum_operator(problem)
    op_s = time.perf_counter() - fq_start
    parity = matrix_element_parity(problem, qop)
    result = {
        "schema_version": 1,
        "hamiltonian_sha256": problem.hamiltonian_sha256,
        "hamiltonian_path": str(problem.hamiltonian_path),
        "core_hash": hash_determinant_set(problem.core),
        "ordered_core_hash": ordered_determinant_hash(problem.core),
        "core_size": len(problem.core),
        "core_energy_manifest_Eh": CORE_ENERGY_EH,
        "core_coefficients_file_sha256": problem.core_coefficients_file_sha256,
        "core_coefficients_norm": float(np.linalg.norm(problem.core_coefficients)),
        "core_coefficients_note": (
            "The historical manifest's recorded coefficient digest differs from the currently committed file; "
            "the adjacent recovery manifest records the recovered vector as unit-overlap with an independent "
            "sparse_connected solve. The committed core_coefficients.npy specified by this protocol is used verbatim."
        ),
        "arm_a_top_10000_sha256": problem.arm_a_sha256,
        "fulqrum": {
            "version": __import__("fulqrum").__version__,
            "fermionic_terms": int(fop.size()),
            "qubit_terms": int(qop.size()),
            "operator_width": int(qop.width),
            "operator_build_seconds": op_s,
            "operator_build_peak_rss_bytes": fq_rss.peak,
            "git_sha": subprocess.check_output(
                ["git", "-C", "/home/hclau/software/fulqrum", "rev-parse", "HEAD"],
                text=True,
            ).strip(),
            "sqd_hpc_sha": subprocess.check_output(
                ["git", "-C", "/home/hclau/software/fulqrum/qiskit-addon-sqd-hpc", "rev-parse", "HEAD"],
                text=True,
            ).strip(),
        },
        "matrix_element_parity": parity,
        "status": parity["status"],
        "thread_and_numa_environment": environment_record(),
        "starting_repository_commit": os.environ.get("Q1_STARTING_COMMIT"),
    }
    if parity["status"] == "PASS":
        point = run_point(problem, qop, 1000, backend="matrix_free")
        result["k1000_reproduction"] = point
        if point["status"] != "PASS":
            result["status"] = "EIGENSOLVER_PARITY_FAILURE"
        else:
            result["status"] = "PASS"
        if abs(point["existing"]["energy_Eh"] - CORE_ENERGY_EH) > ENERGY_TOL:
            result["status"] = "EIGENSOLVER_PARITY_FAILURE"
            result["frozen_energy_check"] = "FAIL"
        else:
            result["frozen_energy_check"] = "PASS"
    result["process_peak_rss_bytes"] = peak_rss_bytes()
    atomic_json(out_dir / "validation.json", result)
    return result


def run_scaling(root: str | Path, out_dir: str | Path, sizes=(1000, 2000, 5000, 10000)) -> list[dict]:
    root = Path(root).resolve()
    out_dir = Path(out_dir)
    validation_path = out_dir / "validation.json"
    if not validation_path.is_file() or json.loads(validation_path.read_text()).get("status") != "PASS":
        raise RuntimeError("Q1-A/Q1-B validation.json must pass before scaling")
    problem = load_frozen_problem(root)
    fop, qop = build_fulqrum_operator(problem)
    (out_dir / "scaling").mkdir(parents=True, exist_ok=True)
    completed = []
    progress_path = out_dir / "scaling_progress.json"
    for k in sizes:
        atomic_json(progress_path, {"status": "RUNNING", "current_K": k, "completed_K": [x.get("K") for x in completed], "started_unix": time.time()})
        path = out_dir / "scaling" / f"k{k}.json"
        if path.is_file():
            old = json.loads(path.read_text())
            expected_hash = hash_determinant_set(nested_arm_a_space(problem, k))
            if old.get("determinant_set_hash") == expected_hash and old.get("status") == "PASS":
                completed.append(old)
                continue
            raise RuntimeError(f"existing scaling checkpoint identity/status mismatch at K={k}")
        result = run_point(problem, qop, k, backend="matrix_free")
        atomic_json(path, result)
        completed.append(result)
        atomic_json(progress_path, {"status": result["status"], "current_K": k, "completed_K": [x.get("K") for x in completed], "updated_unix": time.time()})
        if result["status"] != "PASS":
            break
    return completed


def atomic_json(path: Path, obj: dict):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(obj, f, indent=2, sort_keys=True, allow_nan=False)
            f.write("\n")
        os.replace(name, path)
    except BaseException:
        try:
            os.unlink(name)
        except FileNotFoundError:
            pass
        raise


def run_backend_comparison(root: str | Path, out_dir: str | Path, k=1000) -> dict:
    root = Path(root).resolve()
    out_dir = Path(out_dir)
    problem = load_frozen_problem(root)
    dets = nested_arm_a_space(problem, k)
    v0 = _initial_vector(problem, k)
    _, qop = build_fulqrum_operator(problem)
    rows = []
    for backend in ("matrix_free", "csr", "fast_csr"):
        res = _solve_fulqrum(qop, dets, problem, v0, backend=backend)
        rows.append({
            key: value for key, value in res.items()
            if key != "coefficients"
        })
    base = json.loads((out_dir / "scaling" / f"k{k}.json").read_text())
    ref_e = float(base["existing"]["energy_Eh"])
    for row in rows:
        row["delta_Eh_vs_existing"] = row["energy_Eh"] - ref_e
        row["passes_energy_gate"] = abs(row["delta_Eh_vs_existing"]) <= ENERGY_TOL
        row["passes_residual_gate"] = row["residual_norm_Eh"] <= RESIDUAL_TOL
    result = {
        "schema_version": 1,
        "K": k,
        "hamiltonian_sha256": problem.hamiltonian_sha256,
        "determinant_set_hash": hash_determinant_set(dets),
        "backends": rows,
        "thread_and_numa_environment": environment_record(),
    }
    atomic_json(out_dir / "performance" / f"backends_k{k}.json", result)
    return result


def run_performance_point(root: str | Path, out_dir: str | Path, k=2000) -> dict:
    root = Path(root).resolve()
    out_dir = Path(out_dir)
    problem = load_frozen_problem(root)
    fop, qop = build_fulqrum_operator(problem)
    result = run_point(problem, qop, k, backend="matrix_free")
    result["fulqrum"]["fermionic_terms"] = int(fop.size())
    result["fulqrum"]["qubit_terms"] = int(qop.size())
    atomic_json(out_dir / "performance" / f"tune_{os.environ.get('OMP_NUM_THREADS','unset')}_blk{os.environ.get('FQ_BLK','default')}_ladder{os.environ.get('FQ_LADDER_WIDTH','default')}.json", result)
    return result
