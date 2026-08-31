"""Reproducible PySCF FCI benchmark for the [2Fe-2S] CAS(30e,20o) instance.

The script uses the singlet-specialized ``direct_spin0`` solver when possible,
with an automatic fallback to the more robust ``direct_spin1`` solver.  It
records convergence, total spin, the 1-RDM, natural occupations, immutable
input hashes, and measured resource usage.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import os
import platform
import socket
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Optional


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fcidump", type=Path, help="Explicit FCIDUMP path")
    parser.add_argument(
        "--search-root",
        type=Path,
        default=Path.cwd(),
        help="Root searched only when --fcidump is omitted",
    )
    parser.add_argument(
        "--filename",
        default="2fe_2s_30e_20o.fcidump",
        help="Expected FCIDUMP filename",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("results/2fe2s_fci_results_v2.json"),
    )
    parser.add_argument(
        "--solver",
        choices=("auto", "spin0", "spin1"),
        default="auto",
        help="auto uses direct_spin0 for a singlet and falls back to direct_spin1",
    )
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--max-memory-mb", type=int, default=30000)
    parser.add_argument("--conv-tol", type=float, default=1e-10)
    parser.add_argument(
        "--conv-tol-residual",
        type=float,
        default=1e-8,
        help="Explicit Davidson residual convergence threshold",
    )
    parser.add_argument("--max-cycle", type=int, default=200)
    parser.add_argument("--max-space", type=int, default=10)
    parser.add_argument("--pspace-size", type=int, default=400)
    parser.add_argument("--save-ci-vector", action="store_true")
    parser.add_argument(
        "--wavefunction-statistics",
        action="store_true",
        help="Scan the full CI vector for inverse participation statistics",
    )
    parser.add_argument(
        "--initial-ci-vector",
        type=Path,
        help="Optional path to a saved numpy .npy CI vector to resume/seed the Davidson solver",
    )
    parser.add_argument(
        "--checkpoint-dir",
        type=Path,
        help=(
            "Directory for periodic Davidson CI checkpoints. Defaults to "
            "$PYSCF_TMPDIR/<output stem>_ckpt so the multi-GB writes stay on "
            "the native scratch filesystem, falling back to the analysis dir"
        ),
    )
    parser.add_argument(
        "--checkpoint-min-interval-s",
        type=float,
        default=120.0,
        help=(
            "Minimum wall seconds between CI checkpoint writes. A CAS(30e,20o) "
            "vector is ~1.9 GB, so writing every Davidson cycle is pure I/O "
            "cost; 0 disables throttling"
        ),
    )
    parser.add_argument("--skip-rdm", action="store_true")
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def configure_threads(n_threads: int) -> None:
    if n_threads <= 0:
        raise ValueError("--threads must be positive")
    value = str(n_threads)
    # OMP drives the PySCF parallel region and always follows --threads.
    os.environ["OMP_NUM_THREADS"] = value
    # The BLAS layers default to serial so they cannot oversubscribe that
    # region; a value already set in the environment is left untouched.
    for name in (
        "MKL_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        os.environ.setdefault(name, "1")


def setup_logging(output: Path) -> logging.Logger:
    output.parent.mkdir(parents=True, exist_ok=True)
    log_path = output.with_suffix(".log")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(log_path, mode="a")],
        force=True,
    )
    return logging.getLogger("2fe2s_fci")


def resolve_fcidump(explicit: Optional[Path], search_root: Path, filename: str) -> Path:
    if explicit is not None:
        path = explicit.expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"FCIDUMP does not exist: {path}")
        return path

    root = search_root.expanduser().resolve()
    matches = sorted(path.resolve() for path in root.rglob(filename) if path.is_file())
    if not matches:
        raise FileNotFoundError(f"Could not find {filename!r} below {root}")
    if len(matches) > 1:
        rendered = "\n".join(f"  - {path}" for path in matches)
        raise RuntimeError(
            "Multiple matching FCIDUMPs were found. Pass --fcidump explicitly:\n"
            + rendered
        )
    return matches[0]


def sha256_file(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def stable_hash(payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path = path.expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def atomic_save_npy(path: Path, array: Any) -> None:
    """Write a .npy through a temp file so an interrupt cannot corrupt it.

    ``np.save`` truncates the destination in place, which would leave a
    half-written checkpoint exactly in the case checkpointing exists for.
    The temp file is opened by handle because ``np.save`` appends ``.npy``
    to any path that does not already end in it.
    """
    import numpy as np

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("wb") as handle:
        np.save(handle, array)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def _first_scalar(value: Any) -> float | None:
    """Return the first finite scalar from a Davidson callback value."""
    import numpy as np

    if value is None:
        return None
    array = np.asarray(value)
    if array.size == 0:
        return None
    scalar = float(array.reshape(-1)[0])
    return scalar if math.isfinite(scalar) else None


def _callback_residual_norm(value: Any) -> float | None:
    """Normalize PySCF's scalar, root-list, or vector residual callback forms."""
    import numpy as np

    if value is None:
        return None
    array = np.asarray(value)
    if array.size == 0:
        return None
    if array.ndim == 0 or array.size == 1:
        residual = float(array.reshape(-1)[0])
    elif array.ndim == 1:
        residual = float(np.linalg.norm(array))
    else:
        residual = float(np.linalg.norm(array[0]))
    return residual if math.isfinite(residual) else None


def record_best_ritz_vector(
    envs: dict[str, Any],
    best_state: dict[str, Any],
    best_vector_path: Path,
    best_cycle_path: Path,
    best_hash_path: Path,
) -> bool:
    """Persist a newly improved internal Ritz vector and replay metadata."""
    import numpy as np

    residual = _callback_residual_norm(envs.get("residual"))
    vectors = envs.get("x0")
    if residual is None or vectors is None:
        return False
    try:
        current = np.asarray(vectors[0])
    except (IndexError, KeyError, TypeError):
        return False
    if current.ndim != 1 or current.size == 0:
        return False
    previous = best_state.get("residual")
    if previous is not None and residual >= previous:
        return False
    atomic_save_npy(best_vector_path, current)
    vector_sha = sha256_file(best_vector_path)
    metadata = {
        "cycle": envs.get("icyc"),
        "energy_eh": _first_scalar(envs.get("e")),
        "internal_residual_norm_eh": residual,
        "vector_path": str(best_vector_path),
        "vector_sha256": vector_sha,
        "vector_shape": list(current.shape),
        "vector_dtype": str(current.dtype),
    }
    atomic_write_json(best_cycle_path, metadata)
    best_hash_path.write_text(f"{vector_sha}  {best_vector_path.name}\n", encoding="utf-8")
    best_state.update(metadata)
    best_state["residual"] = residual
    return True


class ProcessMonitor:
    def __init__(self, interval_s: float = 0.5) -> None:
        self.interval_s = interval_s
        self.peak_rss_bytes = 0
        self.cpu_time_s = 0.0
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        try:
            import psutil  # type: ignore

            self._process = psutil.Process()
        except Exception:
            self._process = None

    def start(self) -> None:
        def loop() -> None:
            while not self._stop.is_set():
                self.sample()
                self._stop.wait(self.interval_s)
            self.sample()

        self._thread = threading.Thread(target=loop, daemon=True)
        self._thread.start()

    def sample(self) -> None:
        if self._process is None:
            return
        try:
            procs = [self._process]
            try:
                procs.extend(self._process.children(recursive=True))
            except Exception:
                pass
            total_rss = 0
            total_cpu = 0.0
            for proc in procs:
                try:
                    total_rss += proc.memory_info().rss
                    times = proc.cpu_times()
                    total_cpu += times.user + times.system
                except Exception:
                    pass
            self.peak_rss_bytes = max(self.peak_rss_bytes, int(total_rss))
            self.cpu_time_s = max(self.cpu_time_s, float(total_cpu))
        except Exception:
            pass

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self.sample()


def package_version(name: str) -> Optional[str]:
    try:
        from importlib.metadata import version

        return version(name)
    except Exception:
        return None


def hardware_metadata() -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
    }
    try:
        import psutil  # type: ignore

        metadata["physical_cpus"] = psutil.cpu_count(logical=False)
        metadata["ram_bytes"] = int(psutil.virtual_memory().total)
    except Exception:
        metadata["physical_cpus"] = None
        metadata["ram_bytes"] = None
    return metadata


def parse_electron_numbers(nelec_raw: Any, ms2: int) -> tuple[int, int]:
    if isinstance(nelec_raw, (tuple, list)):
        if len(nelec_raw) != 2:
            raise ValueError(f"Unexpected NELEC tuple: {nelec_raw}")
        return int(nelec_raw[0]), int(nelec_raw[1])
    total = int(nelec_raw)
    if (total + ms2) % 2 != 0:
        raise ValueError(f"NELEC={total} and MS2={ms2} have incompatible parity")
    n_alpha = (total + ms2) // 2
    n_beta = total - n_alpha
    if n_alpha < 0 or n_beta < 0:
        raise ValueError("Invalid alpha/beta electron counts")
    return n_alpha, n_beta


def make_solver(fci_module: Any, requested: str, ms2: int, nelec: tuple[int, int]) -> tuple[Any, str]:
    is_singlet_sector = ms2 == 0 and nelec[0] == nelec[1]
    if requested == "spin0" and not is_singlet_sector:
        raise ValueError("direct_spin0 can only be used for the singlet sector")
    if requested == "spin0" or (requested == "auto" and is_singlet_sector):
        return fci_module.direct_spin0.FCI(), "direct_spin0"
    return fci_module.direct_spin1.FCI(), "direct_spin1"


def scan_ci_statistics(civec: Any, row_chunk: int = 256) -> dict[str, float]:
    """Scan the CI tensor without creating a second full-size temporary array."""
    import numpy as np

    array = np.asarray(civec)
    matrix = array.reshape(array.shape[0], -1)
    norm2 = 0.0
    fourth_moment = 0.0
    maximum = 0.0
    for start in range(0, matrix.shape[0], row_chunk):
        block = np.asarray(matrix[start : start + row_chunk])
        magnitude2 = np.abs(block) ** 2
        norm2 += float(np.sum(magnitude2))
        fourth_moment += float(np.sum(magnitude2 * magnitude2))
        maximum = max(maximum, float(np.sqrt(np.max(magnitude2))))
    participation_ratio = float(norm2 * norm2 / fourth_moment) if fourth_moment > 0 else math.inf
    return {
        "norm_squared": norm2,
        "max_abs_coefficient": maximum,
        "inverse_participation_ratio": participation_ratio,
    }


def main() -> int:
    args = parse_args()
    configure_threads(args.threads)
    output = args.output.expanduser().resolve()
    logger = setup_logging(output)

    monitor = ProcessMonitor()
    monitor.start()
    started = time.perf_counter()
    result: dict[str, Any] = {
        "schema_version": 2,
        "instance": "2fe_2s_30e_20o",
        "method": "PySCF direct FCI",
        "status": "running",
        "converged": False,
        "error_message": None,
        "traceback": None,
    }

    try:
        import numpy as np
        # pyrefly: ignore [missing-import]
        from pyscf import fci, lib, tools

        lib.num_threads(args.threads)
        fcidump = resolve_fcidump(args.fcidump, args.search_root, args.filename)
        digest = sha256_file(fcidump)
        config = {
            "fcidump_sha256": digest,
            "solver": args.solver,
            "threads": args.threads,
            "max_memory_mb": args.max_memory_mb,
            "conv_tol": args.conv_tol,
            "conv_tol_residual": args.conv_tol_residual,
            "max_cycle": args.max_cycle,
            "max_space": args.max_space,
            "pspace_size": args.pspace_size,
            "skip_rdm": args.skip_rdm,
            "wavefunction_statistics": args.wavefunction_statistics,
        }
        config_hash = stable_hash(config)

        if output.exists() and not args.force:
            try:
                existing = json.loads(output.read_text(encoding="utf-8"))
                if (
                    existing.get("status") == "complete"
                    and existing.get("converged") is True
                    and existing.get("config_hash") == config_hash
                    and existing.get("fcidump_sha256") == digest
                ):
                    logger.info("Matching completed result already exists: %s", output)
                    return 0
            except Exception:
                pass

        logger.info("Reading FCIDUMP: %s", fcidump)
        data = tools.fcidump.read(str(fcidump))
        h1e = np.asarray(data["H1"])
        eri = np.asarray(data["H2"])
        ecore = float(data["ECORE"])
        norb = int(data["NORB"])
        ms2 = int(data.get("MS2", 0))
        nelec = parse_electron_numbers(data["NELEC"], ms2)

        n_alpha_strings = math.comb(norb, nelec[0])
        n_beta_strings = math.comb(norb, nelec[1])
        determinant_count = n_alpha_strings * n_beta_strings
        one_vector_bytes = determinant_count * np.dtype(np.float64).itemsize

        solver, solver_name = make_solver(fci, args.solver, ms2, nelec)
        solver.max_memory = int(args.max_memory_mb)
        solver.conv_tol = float(args.conv_tol)
        solver.conv_tol_residual = float(args.conv_tol_residual)
        solver.max_cycle = int(args.max_cycle)
        solver.max_space = int(args.max_space)
        solver.pspace_size = int(args.pspace_size)
        solver.verbose = 5

        ci0 = None
        warm_start_info = None
        if args.initial_ci_vector is not None:
            ci_path = args.initial_ci_vector.expanduser().resolve()
            if ci_path.is_file():
                logger.info("Loading initial CI vector from %s", ci_path)
                loaded_civec = np.load(ci_path)
                expected_shape = (n_alpha_strings, n_beta_strings)
                if loaded_civec.size != n_alpha_strings * n_beta_strings:
                    raise ValueError(
                        f"CI vector has {loaded_civec.size} elements; expected {n_alpha_strings * n_beta_strings}"
                    )
                ci_matrix = np.asarray(
                    loaded_civec.reshape(expected_shape),
                    dtype=np.float64,
                    order="C",
                )
                norm_before = float(np.linalg.norm(ci_matrix))
                projected_to_singlet = False

                if solver_name.startswith("direct_spin0"):
                    # Project general Ms=0 vector into singlet-symmetric CI form
                    ci_matrix = 0.5 * (ci_matrix + ci_matrix.T)
                    norm_after = float(np.linalg.norm(ci_matrix))
                    if norm_after == 0.0:
                        raise ValueError("Singlet projection of initial CI vector has zero norm")
                    ci_matrix /= norm_after
                    projected_to_singlet = True
                    logger.info("Projected initial CI vector into symmetric singlet state (norm %.6f -> %.6f)", norm_before, norm_after)
                else:
                    norm_after = norm_before

                ci0 = ci_matrix
                warm_start_info = {
                    "initial_ci_vector_path": str(ci_path),
                    "initial_ci_vector_sha256": sha256_file(ci_path),
                    "initial_ci_vector_source_solver": (
                        "direct_spin1" if "spin1" in str(ci_path) else "previous_run"
                    ),
                    "initial_ci_vector_projected_to_singlet": projected_to_singlet,
                    "initial_ci_vector_norm_before_projection": norm_before,
                    "initial_ci_vector_norm_after_projection": norm_after,
                }
                config["warm_start"] = warm_start_info
            else:
                logger.warning("Initial CI vector file not found: %s", ci_path)

        result.update(
            {
                "fcidump_path": str(fcidump),
                "fcidump_sha256": digest,
                "config_hash": config_hash,
                "n_orbitals": norb,
                "n_electrons": int(sum(nelec)),
                "n_alpha": nelec[0],
                "n_beta": nelec[1],
                "ms2": ms2,
                "ecore": ecore,
                "n_alpha_strings": n_alpha_strings,
                "n_beta_strings": n_beta_strings,
                "fci_determinants": determinant_count,
                "minimum_bytes_per_real_ci_vector": one_vector_bytes,
                "settings": config,
                "warm_start": warm_start_info,
                "hardware": hardware_metadata(),
                "software": {
                    "python": sys.version.replace("\n", " "),
                    "numpy": np.__version__,
                    "pyscf": package_version("pyscf"),
                    "psutil": package_version("psutil"),
                },
            }
        )
        analysis_dir = output.parent / f"{output.stem}_analysis"
        analysis_dir.mkdir(parents=True, exist_ok=True)

        # A CAS(30e,20o) CI vector is ~1.9 GB, so keep the periodic checkpoints
        # off the 9p /mnt/c mount and on the native scratch filesystem.
        if args.checkpoint_dir is not None:
            checkpoint_dir = args.checkpoint_dir.expanduser().resolve()
        elif os.environ.get("PYSCF_TMPDIR"):
            checkpoint_dir = (
                Path(os.environ["PYSCF_TMPDIR"]).expanduser().resolve()
                / f"{output.stem}_ckpt"
            )
        else:
            checkpoint_dir = analysis_dir
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        ci_checkpoint_path = checkpoint_dir / "ci_vector.npy"
        best_vector_path = checkpoint_dir / "best_ci_vector.npy"
        best_cycle_path = checkpoint_dir / "best_cycle.json"
        best_hash_path = checkpoint_dir / "best_vector.sha256"
        # Do not advertise a checkpoint that this invocation was not asked to
        # create.  The previous unconditional path made a scalar-only run
        # look independently auditable when no vector existed on disk.
        result["ci_checkpoint_path"] = (
            str(ci_checkpoint_path) if args.save_ci_vector else None
        )
        checkpoint_state = {"last_write": 0.0, "count": 0}
        best_state: dict[str, Any] = {"residual": None}

        def davidson_checkpoint_callback(envs: dict[str, Any]) -> None:
            # lib.davidson1 exposes the current Ritz vectors as ``x0`` and has
            # no ``civec``/``ci0`` locals. ``x0`` is a 2-D (nroots, ndet) array
            # at the in-loop callback site and a list of vectors at the later
            # one, so index it rather than testing it for truthiness.
            vectors = envs.get("x0")
            if vectors is None:
                return
            try:
                current = np.asarray(vectors[0])
            except (IndexError, KeyError, TypeError):
                return
            if current.ndim != 1 or current.size == 0:
                return
            try:
                if record_best_ritz_vector(
                    envs,
                    best_state,
                    best_vector_path,
                    best_cycle_path,
                    best_hash_path,
                ):
                    logger.info(
                        "Best Ritz vector updated at Davidson cycle %s: residual=%s",
                        envs.get("icyc"),
                        best_state["residual"],
                    )
            except Exception:
                logger.warning("Best Ritz vector write failed", exc_info=True)
            now = time.perf_counter()
            elapsed = now - checkpoint_state["last_write"]
            if checkpoint_state["count"] and elapsed < args.checkpoint_min_interval_s:
                return
            try:
                atomic_save_npy(ci_checkpoint_path, current)
            except Exception:
                logger.warning("CI checkpoint write failed", exc_info=True)
                return
            checkpoint_state["last_write"] = time.perf_counter()
            checkpoint_state["count"] += 1
            logger.info(
                "CI checkpoint %d written at Davidson cycle %s: %s",
                checkpoint_state["count"],
                envs.get("icyc"),
                ci_checkpoint_path,
            )

        # PySCF's FCI solvers never read a ``callback`` attribute; the hook only
        # reaches lib.davidson1 when forwarded through kernel(**kwargs).
        checkpoint_callback = (
            davidson_checkpoint_callback if args.save_ci_vector else None
        )

        logger.info(
            "Starting %s: %d alpha strings x %d beta strings = %d determinants",
            solver_name,
            n_alpha_strings,
            n_beta_strings,
            determinant_count,
        )
        solver_started = time.perf_counter()
        try:
            energy, civec = solver.kernel(
                h1e,
                eri,
                norb,
                nelec,
                ecore=ecore,
                ci0=ci0,
                callback=checkpoint_callback,
            )
        except Exception as first_error:
            if args.solver != "auto" or solver_name != "direct_spin0":
                raise
            logger.warning(
                "direct_spin0 failed (%r); retrying with robust direct_spin1",
                first_error,
            )
            solver = fci.direct_spin1.FCI()
            solver_name = "direct_spin1_fallback"
            solver.max_memory = int(args.max_memory_mb)
            solver.conv_tol = float(args.conv_tol)
            solver.conv_tol_residual = float(args.conv_tol_residual)
            solver.max_cycle = int(args.max_cycle)
            solver.max_space = int(args.max_space)
            solver.pspace_size = int(args.pspace_size)
            solver.verbose = 5
            energy, civec = solver.kernel(
                h1e,
                eri,
                norb,
                nelec,
                ecore=ecore,
                ci0=ci0,
                callback=checkpoint_callback,
            )

        solver_wall = time.perf_counter() - solver_started
        converged = bool(getattr(solver, "converged", True))
        spin_square, multiplicity = solver.spin_square(civec, norb, nelec)

        result.update(
            {
                "solver_used": solver_name,
                "final_energy": float(energy),
                "units": "Hartree (Eh)",
                "solver_wall_time_s": round(solver_wall, 3),
                "converged": converged,
                "spin_square": float(spin_square),
                "multiplicity": float(multiplicity),
            }
        )

        result["ci_checkpoints_written"] = checkpoint_state["count"]
        result["best_ritz_vector_path"] = (
            str(best_vector_path) if args.save_ci_vector else None
        )
        result["best_ritz_cycle_path"] = (
            str(best_cycle_path) if args.save_ci_vector else None
        )
        result["best_ritz_vector_sha256_path"] = (
            str(best_hash_path) if args.save_ci_vector else None
        )
        result["best_ritz_internal_residual_eh"] = best_state.get("residual")

        if not args.skip_rdm:
            rdm_started = time.perf_counter()
            one_rdm = np.asarray(solver.make_rdm1(civec, norb, nelec))
            one_rdm = 0.5 * (one_rdm + one_rdm.T.conj())
            one_rdm_path = analysis_dir / "one_rdm.npy"
            np.save(one_rdm_path, one_rdm)
            natural_occupations = np.linalg.eigvalsh(one_rdm)[::-1]
            occupations_path = analysis_dir / "natural_occupations.json"
            atomic_write_json(
                occupations_path,
                {
                    "natural_occupations": natural_occupations.tolist(),
                    "trace": float(np.trace(one_rdm).real),
                },
            )
            result["one_rdm_path"] = str(one_rdm_path)
            result["natural_occupations_path"] = str(occupations_path)
            result["one_rdm_trace"] = float(np.trace(one_rdm).real)
            result["rdm_wall_time_s"] = round(time.perf_counter() - rdm_started, 3)

        if args.wavefunction_statistics:
            stats_started = time.perf_counter()
            result["wavefunction_statistics"] = scan_ci_statistics(civec)
            result["wavefunction_statistics_wall_time_s"] = round(
                time.perf_counter() - stats_started,
                3,
            )

        if args.save_ci_vector:
            vector_path = analysis_dir / "ci_vector.npy"
            vector = np.asarray(civec)
            atomic_save_npy(vector_path, vector)
            result["ci_vector_path"] = str(vector_path)
            result["ci_vector_sha256"] = sha256_file(vector_path)
            result["ci_vector_shape"] = list(vector.shape)
            result["ci_vector_dtype"] = str(vector.dtype)
            result["ci_vector_bytes"] = vector.nbytes
        else:
            result["ci_vector_path"] = None
            result["ci_vector_sha256"] = None
            result["ci_vector_shape"] = None
            result["ci_vector_dtype"] = None
            result["ci_vector_bytes"] = 0

        monitor.sample()
        result.update(
            {
                "status": "complete" if converged else "unconverged",
                "wall_time_s": round(time.perf_counter() - started, 3),
                "cpu_time_s": monitor.cpu_time_s,
                "peak_rss_bytes": monitor.peak_rss_bytes,
            }
        )
        atomic_write_json(output, result)
        logger.info("FCI energy: %.12f Eh", float(energy))
        logger.info("<S^2>: %.10f; multiplicity: %.10f", spin_square, multiplicity)
        logger.info("Result written to %s", output)
        return 0 if converged else 2

    except Exception as exc:
        result.update(
            {
                "status": "failed",
                "converged": False,
                "error_message": str(exc),
                "traceback": traceback.format_exc(),
                "wall_time_s": round(time.perf_counter() - started, 3),
                "cpu_time_s": monitor.cpu_time_s,
                "peak_rss_bytes": monitor.peak_rss_bytes,
            }
        )
        atomic_write_json(output, result)
        logger.exception("FCI calculation failed")
        return 1

    finally:
        monitor.stop()


if __name__ == "__main__":
    raise SystemExit(main())
